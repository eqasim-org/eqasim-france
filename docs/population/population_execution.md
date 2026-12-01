# Running the pipeline

The pipeline code is available in [this repository](https://github.com/eqasim-org/eqasim-france).

## Preparing the project structure

It is best to start with a clean directory sturcture. We recommend the following set-up:

```
/project
  /code (contains the cloned repository)
  /data (contains the raw input data)
  /cache (contains the cache data of the pipeline)
  /output (contains the pipeline output data)
```

Check [Gathering the data](population_data.md) on how to collect the input data that should be placed in `/project/data`.

## Preparing the processing pipeline

To obtain the code, go into the folder `/project` and clone the repository with `git`:

```bash
cd /project
git clone https://github.com/eqasim-org/eqasim-france code
```

which will create the `/project/code` folder containing the pipeline code.

## Preparing the environment

We use `uv` for dependency management. [Here](https://docs.astral.sh/uv/getting-started/) is a guide for getting started. Make sure that you can call `uv` from your working environment. You can set-up all dependencies by calling:

```bash
cd /project/code
uv sync
```

In particular, the dependencies contain the [synpp](https://github.com/eqasim-org/synpp) package, which is the computational backbone of the pipeline.

## Preparing the configuration

Now let's have a look at `config.yml` in `/project/code`. This is likely the only file you will need to modify in case you don't plan to do any development. It contains, in particular, the paths that point to where to find the input data and where to put temporary caching data.

In case you want to learn more about the structure of this configuration file, have a look at the documentation of [synpp](https://github.com/eqasim-org/synpp).

To run the pipeline, open `config.yml` and set the following options. While relative parts with respect to the directory from where you will call the pipeline should work, we recommend setting absolute paths.

- Set `working_directory` to your `/project/cache` directory. The pipeline will create various cache files that will be placed in that directory.
- Set `data_path` in the `config` section to your `/project/data` directory. This is where your input data is located.
- Set `output_path` in the `config` section to your `/project/output` directory. This is where we want the pipeline to create output data for us.

Note that the directories, even if they are empty, must exist before running the pipeline.

## Executing the pipeline

To run the pipeline, go to the `/project/code` directory, enter the `mamba` environment, and call the `synpp` execution script:

```bash
cd /project/code
uv run -m synpp config.yml
```

It will read the configuration file, run the processing pipeline and eventually create the synthetic population inside the output directory.

:::{warning} 

**Windows users:** The cache file paths can get very long and may break the 256 characters limit in the Microsoft Windows OS. In order to avoid any issue make sure the following regitry entry is set to **1**: `HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Control\FileSystem\LongPathsEnabled`

You should also set git into *long path mode* by calling: 
`git config --system core.longpaths true`
:::

## Checking the output

After running, you should be able to see a couple of files in the output directory:

- `ile_de_france_meta.json` contains some meta data, e.g. with which random seed or sampling
rate the population was created and when.
- `ile_de_france_persons.csv` and `ile_de_france_households.csv` contain all persons and households in the
population with their respective sociodemographic attributes.
- `ile_de_france_activities.csv` and `ile_de_france_trips.csv` contain all activities and trips in the
daily mobility patterns of these people including attributes on the purposes
of activities.
- `ile_de_france_activities.gpkg` and `ile_de_france_trips.gpkg` represent the same trips and
activities, but in the spatial *GPKG* format. Activities contain point
geometries to indicate where they happen and the trips file contains line
geometries to indicate origin and destination of each trip.
- `ile_de_france_homes.gpkg` contains the places of residence of all households as point geometries.

## Updating the configuration

There are various options that can be changed in the configuration file. To generate a second synthetic population with different settings, it may be useful to add the `output_prefix` option to the `config` section:

```yaml
config:
  output_prefix: my_prefix_
```

All output files will then be prepended by the given prefix instead of the default value `ile_de_france_`.

Note that the `synpp` script allows you to pass any configuration option via the command line, for instance:

```bash
uv run -m synpp config.yml --output_prefix my_prefix_ --output_path /alternative/path
```

In the following, various configuration options will be presented.

### Output format

You may switch from `csv` to `parquet` format by giving a list of desiresd output formats:

```bash
config:
  output_formats: ["csv", "gpkg", "parquet"]
```

### Mode choice

The synthetic data generated by the pipeine so far does not include transport modes (car, bike, walk, pt, ...) for the individual trips as assigning them consistently is a more computation-heavy process (including routing the individual trips for the modes). To add modes to the trip table, a light-weight MATSim simulation needs to be performed. For that, please configure the additional data requirements as described in the procedure to run a MATSim simulation:

- [Running a MATSim simulation](https://github.com/eqasim-org/eqasim-france/blob/main/docs/simulation.md)

After that, you can change the `mode_choice` entry in the pipeline configuration file `config.yml` to `true`:

```yaml
config:
  mode_choice: true
```

Running the pipeline again will add the `mode` colum to the `trips.csv` file and its spatial equivalent.

### Population projections

The pipeline allows to make use of population projections from INSEE up to 2070. The same methodology can also be used to scale down the population. The process takes into account the marginal distribution of sex, age, their combination, and the total number of persons. The census data for the base year (see above) is reweighted according to those marginals using *Iterative Proportional Updating*.

- To make use of the scaling, [download the projection data from INSEE](https://www.insee.fr/fr/statistiques/7747107?sommaire=6652140). Download *Les tableaux en Excel* which contain all projection scenarios in Excel format. There are various scenarios in Excel format that you can choose from. The default is the *Scénario centrale*, the central scenario. 
- Put the downloaded file into `data/projections`, so you will have the file `data/projections/donnees_detaillees_departementales.zip`

Then, activate the projection procedure by defining the projection scenario and year in the configuration:

```yaml
config: 
  # [...]
  projection_scenario: Central
  projection_year: 2030
```

You may choose any year (past or future) that is contained in the Excel files (sheet *Population*) in the downloaded archive. The same is true for the projection scenarios, which are based on the file names and documented in the Excel files' *Documentation* sheet.

### Urban type

The pipeline allows to work with INSEE's urban type classification (unité urbaine) that distinguishes municipalities in *center cities*, *suburbs*, *isolated cities*, and unclassified ones. To impute the data (currently only for some HTS), activate it via the configuration:

```yaml
config:
  # [...]
  use_urban_type: true
```

In order to make use of it for activity chain matching, you can set a custom list of matching attributes like so:

```yaml
config:
  # [...]
  matching_attributes: ["urban_type", "*default*"]
```

The `*default*` trigger will be replaced by the default list of matching attributes.

Note that not all HTS implement the urban type, so matching may not work with some implementations. Most of them, however, contain the data, we just need to update the code to read them in.

To make use of the urban type, the following data is needed:
- [Download the urban type data from INSEE](https://www.insee.fr/fr/information/4802589). The pipeline is currently compatible with the 2024 data set (referencing 2020 boundaries). 
- Put the downloaded *zip* file into `data/urban_type`, so you will have the file `data/urban_type/UU2020_au_01-01-2024.zip`

Then, you should be able to run the pipeline with the configuration explained above.

### Filter household travel survey data

By default, the pipeline filters out observations from the HTS that correspond to persons living or working outside the configured area (given as departments or regions).
However, the national HTS (ENTD and EMP) may be very sparse in rural and undersampled areas.
The parameters `filter_hts` (default `true`) allows disabling the prefiltering such that the whole set of persons and activity chains is used for generating a regional population when set to `false`:


```yaml
config:
  # [...]
  filter_hts: false
```

For validation, a table of person volumes by age range and trip purpose can be generated from the `analysis.synthesis.population` stage, as explained at the end of this documentation. 

### Assigning activities to children

By default, the pipeline excludes children under 5 years old from activity and trip assignments, as household travel surveys rarely include data for this age group.

To override this behavior, use the `matching_minimum_age` parameter in the configuration.
Setting it to `0` ensures activities and trips are assigned to all persons, including children under 5, by matching them to older surveyed children.

```yaml
config:
  # [...]
  matching_minimum_age: 0
```

### Exclude entreprise with no employee

The pipeline allows to exclude all entreprise without any employee (trancheEffectifsEtablissement is NA, "NN" or "00") indicated in Sirene data for working place distribution. It can be activate via this configuration :

```yaml
config:
  # [...]
  exclude_no_employee: true
```

### INSEE 200m tiles data

The pipeline allows to use INSEE 200m tiles data in order to locate population instead of using BAN or BDTOPO data. Population is located in the center of the tiles with the INSEE population weight for each tile.

- In order to use of this location,[download the 200m grid data from INSEE](https://www.insee.fr/fr/statistiques/7655475?sommaire=7655515). The pipeline is currently compatible with 2019 data set.
- Put the downloaded *zip* file into `data/tiles_2019`, so you will have the file `data/tiles_2019/Filosofi2019_carreaux_200m_gpkg.zip`

Then, activate it via the configuration :

```yaml
config:
  # [...]
  home_location_source: tiles
```

This parameter can also activate use of BDTOPO data only or with BAN data to locate population with respectively `building` and `addresses` values.

### Education activities locations

The synthetic data generated by the pipeline so far distribute population to education locations without any distinction of age or type of educational institution.
To avoid to send yound children to high school for example, a matching of educational institution and person by age range can be activated via configuration :

```yaml
config:
  # [...]
  education_location_source: weighted
```

For each educational institution, a weight is attributed in the pipeline based on the numbers of students provided in BPE data. The pipeline can also work with a list of educational institution from external geojson or geopackage file with `addresses` as parameter value.
This file must include `education_type`, `commune_id`,`weight`and `geometry` as column with `weight` number of student and `education_type` type of educational institution code similar as BPE ones.

```yaml
config:
  # [...]
  education_location_source: addresses
  education_file: education/education_addresses.geojson
```

### Income

This pipeline allows using the [Bhepop2](https://github.com/tellae/bhepop2) package for income assignation. 

By default, Eqasim infers income from the global income distribution by municipality from the Filosofi data set. 
An income value is drawn from this distribution, independent of the household characteristics. This method is called
`uniform`.

Bhepop2 uses income distributions on subpopulations. For instance, Filosofi provides distributions depending on household size.
Bhepop2 tries to match all the available distributions, instead of just the global one. This results in more
accurate income assignation on subpopulations, but also on the global synthetic population. 
See the [documentation](https://bhepop2.readthedocs.io/en/latest/) for more information on the affectation algorithm.

To use the `bhepop2` method, provide the following config:

```yaml
config:
  income_assignation_method: bhepop2
```

Caution, this method will fail on communes where the Filosofi subpopulation distributions are missing. In this case,
we fall back to the `uniform` method.

### Enriching person attributes

By default, the pipeline "enriches" generated persons with variables such as
`has_license` and `has_pt_subscription`.
These attributes are derived from the Household Travel Survey (HTS) using
statistical matching.

If you import the HTS using
[MobiSurvStd](../cases/cases_summary.md#generic-process), you can further
enrich person attributes with additional variables.
These variables are specified in the configuration file using the
`extra_enriched_attributes` parameter.

```yaml
config:
  extra_enriched_attributes:
    - "detailed_education_level"
    - "work_only_at_home"
```

For a complete list of possible attributes, refer to the
[MobiSurvStd documentation](https://mobisurvstd.github.io/MobiSurvStd/format/persons.html).

### Additional output attributes

The French census provides a multitude of additional variables that are not directly used in the standard configuration of the pipeline. However, since the population generation is based on direct sampling, these attributes can be directly routed per-person or per-household to the output. The `census_attributes` configuration option can be used to do so:

```yaml
census_attributes:
  - name: household_type
    raw: MODV
    scope: household # optional: by default attributes are added to persons, but you can choose households
  - name: rooms
    raw: NBPI
```

The field `raw` specifies the census attribute that should be copied, `name` specifies the final name of the field in the synthetic population. Some attributes are household-level. If `scope = household` the attributes will be found in the households file rather than in the persons file.

In the example above, for instance, the `MODV` is routed to the output which contains information on the household structure and `NBPI` which describes the number of rooms. In this example, `household_type` will be a household-level attribute while `rooms` will be written per-person.

### Secondary location assignment

The model for the assignment of secondary activities is described in 

> Hörl, S., & Axhausen, K. W. (2023). Relaxation–discretization algorithm for spatially constrained secondary location assignment. Transportmetrica A: Transport Science, 19(2), 1982068. https://doi.org/10.1080/23249935.2021.1982068

It can be configured using the following parameters:

```yaml
secondary_activities:
  maximum_iterations: 1000 # defines how many attempts are made to find the best chain
  chain_solver: default
```

The default model finds viable locations by secondary activity type such that the chain structure (expected Euclidean distance between activities) is maintained. It has been extended in the following paper with weighted destinations to distinguish, for instance, small from large shops, which should be visited more frequently:

> Langrognet, P.-A., Côme, É., Hörl, S., & Oukhellou, L. (2026). Improving the spatial distribution of secondary activities in synthetic populations through guidance forces. Computers, Environment and Urban Systems, 127, 102431. https://doi.org/10.1016/j.compenvurbsys.2026.102431

This model (with weights being based on location density) can be activated by setting the `chain_solver` to `force_model`.

### Imputing home zones based on census dwellings

The census does not provide the home zone of all households. Two cases need to be distinguished:

- For households that live in a municipality which is not covered by IRIS, the municipality is not known, only the department and the canton (*canton-ou-ville*).
- For households that live in an IRIS with less than 200 inhabitants, only the municipality is known.

By default, the pipeline draws a municipality without IRIS from the whole department of the household in the first case, and an IRIS with less than 200 inhabitants from the municipality in the second case. In both cases, the zones are weighted by their population.

Alternatively, the zones can be imputed based on the census dwellings (*Logements ordinaires*). In contrast to the individuals, the dwellings are located by IRIS, including those with less than 200 inhabitants, and by municipality if it is not covered by IRIS. To use this approach, two additional data sets need to be made available (see [Gathering the data](population_data.md)), and the option needs to be activated:

```yaml
config:
  home_zone_imputation: dwellings # default is population
```

The process works as follows:

- In the first case, the candidates are the municipalities without IRIS of the canton of the household, and no longer of the whole department. The department is only used if the canton is not found in the geographic reference table.
- In the second case, the candidates are the IRIS with less than 200 inhabitants of the municipality, as before.
- The candidates are weighted by their number of main residences (using the dwelling weights) that have the same attributes as the household. Hence, a household living in a detached house from the 1970s is located in a zone proportionally to the number of such houses.

The following attributes of the household and its dwelling are available in both data sets: `housing_type`, `construction_period`, `household_size_class`, `rooms_class`, and `number_of_cars_class`. As combining many attributes leads to few or no observed dwellings among the candidates, the attributes are defined in levels. The first level for which a minimum number of dwellings is observed among the candidates is used. The levels and the minimum can be configured, the following values are the default:

```yaml
config:
  home_zone_imputation_levels:
    - [housing_type, construction_period, household_size_class, rooms_class]
    - [housing_type, construction_period, household_size_class]
    - [housing_type, construction_period]
    - [housing_type]
    - [] # all main residences
  home_zone_imputation_minimum_observations: 10
```

If none of the levels is applicable, the candidates are weighted by their population, as in the default approach. This is also the case for persons that are not living in an ordinary dwelling, as they are not covered by the census dwellings. The pipeline reports how many households are imputed on each level, and how the resulting number of households per zone compares to the number of main residences.

**Attention**: This process is a statistical matching between two independent and anonymized data sets. They do not share any identifier, and no individual household is linked to an individual dwelling: a household is only located where dwellings of the same kind are frequent.

### Matching home locations by housing type

By default, the home allocation algorithm gathers all persons that are supposed to live in municipality *M* and then finds all housing units inside this municipality *M*. Each person is then assigned a randomly drawn housing unit. Note that one housing unit represents one appartment or individual home, each building can have multiple units.

One can apply a matching process that takes into account the expected housing type (based on census information) for each person:

```yaml
config:
  use_housing_type: true # default is false
```

The process will make use of the `TYPC` variable of the census which describes the building type in which a household is living (single, double, collective). We then match this variable with the available home locations (usually from BD-TOPO) according to the following process:

- We perform a random assignment of home locations to households as before, to have a robust baseline.
- We then examine single, double, collective households and overriding the home locations by drawing from the location candidates with 1, 2, or 3+ housing units.

This process covers some edge cases:

- In case one type of housing (1/2/3+) is not available, we just fall back to randomly sampled locations from the first step in this process.
- In the current version of BD-TOPO, there is no housing information for Ardennes. The result of both processes is equivalent.

**Attention**: This process does not ensure that in a building with one housing unit there is really only one household assigned. The opposite is true: With a high probability we make sure that a household that, according to the census, should live in a single home is assigned to a single home building!

### Matching home locations by construction period

The census also describes when the building of each household has been completed (variable `ACHLR`), and BD TOPO provides the date at which a building has appeared (attribute `date_d_apparition`). Both can be used to assign households to buildings of the corresponding construction period:

```yaml
config:
  use_construction_period: true # default is false
  construction_period_tolerance: 1 # default
```

The construction periods are those of the census: before 1919, 1919 to 1945, 1946 to 1970, 1971 to 1990, 1991 to 2005, 2006 to 2019, and 2020 or later. The matching is applied after the processes described above, and it can be combined with `use_housing_type`:

- We perform the random assignment of home locations as before, including the matching by housing type if it is activated.
- For every construction period, we then override the home locations of the respective households by drawing from the location candidates of the same period, weighted as before.
- If `use_housing_type` is activated, the households are first drawn from the candidates that have the same construction period *and* the same housing type (1, 2, or 3+ housing units).

If no candidate is available in the zone of the household, the following fallbacks are applied in this order:

1. Candidates of the same construction period, whatever their housing type (only relevant in combination with `use_housing_type`).
2. Candidates of an adjacent construction period (for instance, 1919 to 1945 and 1971 to 1990 for a household living in a building from 1946 to 1970), first with the same housing type, then whatever their housing type. The option `construction_period_tolerance` defines how many periods before and after are examined, the closest ones first. The fallback is deactivated by setting the option to `0`.
3. The home location from the first step is kept.

The pipeline reports how many households have been assigned on each of these levels. The following edge cases should be considered:

- The construction dates in BD TOPO are incomplete, and the coverage varies between departments. The share of residential buildings without a date is reported when loading the data. These buildings are not removed: they remain candidates in the first step of the process, hence for the households that fall back to it.
- Persons that are not living in an ordinary dwelling have no construction period in the census. Their home location from the first step is kept.
- The date in BD TOPO refers to the building, while the census refers to the dwelling and is declared by the inhabitants. The two sources do not always agree, especially for old buildings, for which the date is often approximate.
- Homes that are generated at the centroid of zones without any building have no construction period.
- The option is not available with `home_location_source: tiles`, as no building information is known in that case.

When the option is activated, the `construction_period` of the census is written out as an attribute of the households.

### Writing location identifiers to the output

By default, we don't write out identifiers of locations as it bloats up the output. However, sometimes, for instance if one wants to match persons living or working at exactly the same location, it is convenient to work with thos identifiers rather than with geographic coordinates.

To write location identifiers to the output files (mainly activities), activate `output_location_ids`:

```yaml
config:
  output_location_ids: true # default false
```

The locations with their geographic coordinates can be written using the following stages:

- `synthesis.locations.output.home` writes `home_locations.gpkg`
- `synthesis.locations.output.work` writes `work_locations.gpkg`
- `synthesis.locations.output.education` writes `education_locations.gpkg`
- `synthesis.locations.output.secondary` writes `secondary_locations.gpkg`

In particular, `home_locations.gpkg` contains either `building_id` or `tile_id`, depending on whether BD-TOPO or population grid data is used to generate the home locations.

When using buildings from BD-TOPO, there is additionally

- `synthesis.locations.output.building` writes `buildings.gpkg`

### Activity purposes

By default, the activity purposes are *home*, *work*, *education*, *shop*, *leisure*, *other*. For most travel surveys, more types exist, but anything that does not appear in

```yaml
config:
  activity_purposes: ["leisure", "shop"] # default value
```

is interpreted as *other*. You can add, for instance the specific *task* and *escort* purposes, especially when using *MobiSurvStd* as the survey source:

```yaml
config:
  activity_purposes: ["leisure", "shop", "task", "escort"]
```

### Weekday selection

If you are using a household travel survey that provides weekday information, you can restrict the used observations to a specific weekday.

You can do so either by selecting a specific type of day:

```
weekday: workday # any, workday, weekend, monday, tuesday, wednesday, thursday, friday
```

By default, `workday` is selected. You may also provide a list of specific weekdays:

```
weekday: ["thursday", "friday"]
```
