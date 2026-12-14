import pyogrio
import pandas as pd
import os
import geopandas as gpd
import py7zr
import glob
import numpy as np
import data.census.dwelling_attributes as dwelling_attributes

"""
This stage loads the raw data from the French building registry (BD-TOPO).
"""

# Date at which the building appeared (construction date). Not to be confused
# with date_creation and date_modification, which describe the database record.
CONSTRUCTION_DATE_FIELD = "date_d_apparition"
 
def configure(context):
    context.config("data_path")
    context.config("bdtopo_path", "bdtopo_idf")

    context.stage("data.spatial.departments")
    context.config("crs", "EPSG:2154")

def get_department_string(department_id):
    department_id = str(department_id)

    if len(department_id) == 2:
        return "0{}".format(department_id)
    elif len(department_id) == 3:
        return department_id
    else:
        raise RuntimeError("Department identifier should have at least two characters")

def execute(context):
    df_departments = context.stage("data.spatial.departments")
    print("Expecting data for {} departments".format(len(df_departments)))
    
    source_paths = find_bdtopo("{}/{}".format(context.config("data_path"), context.config("bdtopo_path")))
    requested_departments = set(df_departments["departement_id"].astype(str).unique())
    filtered_paths = []

    for source_path in source_paths:
        filename = os.path.basename(source_path)
        if any(f"D{get_department_string(department_id)}" in filename for department_id in requested_departments):
            filtered_paths.append(source_path)

    source_paths = filtered_paths
    if len(source_paths) == 0:
        raise RuntimeError("No BD-TOPO archives match the requested departments")

    df_bdtopo = []
    known_ids = set()

    for source_path in source_paths:
        print("Loading {}".format(source_path.split("/")[-1]))
        geometry_path = None

        with py7zr.SevenZipFile(source_path) as archive:
            # Find the path inside the archive
            internal_path = [path for path in archive.getnames() if path.endswith(".gpkg")]
            
            if len(internal_path) != 1:
                print("  Skipping: No unambiguous geometry source found!")

            else:
                print("  Extracting ...")
                archive.extract(context.path(), [internal_path[0]])
                geometry_path = "{}/{}".format(context.path(), internal_path[0])

        if geometry_path is not None:
            columns = ["cleabs", "nombre_de_logements"]

            has_construction_date = CONSTRUCTION_DATE_FIELD in pyogrio.read_info(geometry_path, layer = "batiment")["fields"]
            if has_construction_date:
                columns.append(CONSTRUCTION_DATE_FIELD)
            else:
                print("  ATTENTION: no construction date ({}) available".format(CONSTRUCTION_DATE_FIELD))

            df_buildings = pyogrio.read_dataframe(geometry_path, layer = "batiment", columns = columns).to_crs(context.config("crs"))
            
            df_buildings["building_id"] = df_buildings["cleabs"].apply(lambda x: int(x[8:]))
            df_buildings["housing"] = df_buildings["nombre_de_logements"].fillna(0).astype(int)

            df_buildings["construction_period"] = dwelling_attributes.construction_period_from_year(
                get_construction_year(df_buildings[CONSTRUCTION_DATE_FIELD]) if has_construction_date
                else np.full(len(df_buildings), np.nan))

            df_buildings["centroid"] = df_buildings["geometry"].centroid
            df_buildings = df_buildings.set_geometry("centroid")

            print("  Filtering ...")

            initial_count = len(df_buildings)
            df_buildings = df_buildings[~df_buildings["building_id"].isin(known_ids)]
            final_count = len(df_buildings)
            print("    {}/{} filtered duplicates".format(initial_count - final_count, initial_count))

            initial_count = len(df_buildings)
            df_buildings = gpd.sjoin(df_buildings, df_departments, predicate = "within")
            final_count = len(df_buildings)
            print("    {}/{} filtered spatially".format(initial_count - final_count, initial_count))

            # special fix for Ardennes
            fix_ardennes(df_buildings)

            initial_count = len(df_buildings)
            df_buildings = df_buildings[df_buildings["housing"] > 0]
            final_count = len(df_buildings)
            print("    {}/{} filtered by dwellings".format(initial_count - final_count, initial_count))

            df_buildings["department_id"] = df_buildings["departement_id"]
            df_buildings = df_buildings.set_geometry("geometry")

            df_bdtopo.append(df_buildings[["building_id", "housing", "construction_period", "department_id", "geometry"]])
            known_ids |= set(df_buildings["building_id"].unique())

            os.remove(geometry_path)

    df_bdtopo = pd.concat(df_bdtopo)

    for department_id in df_departments["departement_id"].values:
        assert np.count_nonzero(df_bdtopo["department_id"] == department_id) > 0

    # The construction dates are incomplete and the coverage varies between departments
    print("Buildings without construction period:")
    f_unknown = df_bdtopo["construction_period"] == dwelling_attributes.UNKNOWN_CONSTRUCTION_PERIOD

    for department_id in sorted(df_bdtopo["department_id"].unique()):
        f_department = df_bdtopo["department_id"] == department_id
        unknown_count = np.count_nonzero(f_department & f_unknown)
        department_count = np.count_nonzero(f_department)

        print("  {}: {}/{} ({:.2f}%)".format(
            department_id, unknown_count, department_count, 100 * unknown_count / department_count))

    return df_bdtopo[["building_id", "housing", "construction_period", "geometry"]]

def get_construction_year(dates):
    """
    Returns the year of the given dates, which are either provided as time
    stamps or as strings (YYYY-MM-DD). Missing or unparsable dates yield NaN.
    """
    if pd.api.types.is_datetime64_any_dtype(dates):
        return dates.dt.year

    return pd.to_numeric(dates.astype(str).str[:4], errors = "coerce")

def find_bdtopo(path):
    candidates = sorted(list(glob.glob("{}/*.7z".format(path))))

    if len(candidates) == 0:
        raise RuntimeError("BD TOPO data is not available in {}".format(path))
    
    return candidates

def fix_ardennes(df_buildings):
    """
    Attention: In Ardennes (08) no information on the number of housing units is
    available. To be sure that we don't throw away all buildings, we set the 
    number of housing units to one by default. This has, however, implications
    in later steps: All buildings are considered as residential candidates and
    all buildings are weighted uniformly.
    """
    f = df_buildings["departement_id"] == "08"

    if np.count_nonzero(f) > 0:
        print("    ATTENTION: fixing missing information for Ardennes (08), assigning one housing unit to each building")
        df_buildings.loc[f, "housing"] = 1

def validate(context):
    paths = find_bdtopo("{}/{}".format(context.config("data_path"), context.config("bdtopo_path")))
    return sum([os.path.getsize(path) for path in paths])
