"""
Reads the GTFS public transport schedules, cuts them to the study area and merges
them into a single feed.

Every `.zip` file of `gtfs_path` is read as a feed. Only the stops of the stations
located inside the municipalities of the study area are kept, with the stop times,
transfers, pathways, trips and frequencies that refer to them; trips left with fewer
than two stop times are removed. The feeds are then merged, renaming the
identifiers that collide.

Output: the file name `gtfs.zip`, the merged GTFS feed written in the stage cache
directory.
"""

import data.gtfs.utils as gtfs
import os, pathlib

def configure(context):
    context.config("data_path")
    context.config("gtfs_path", "gtfs_idf")

    context.stage("data.spatial.municipalities")

def execute(context):
    input_files = get_input_files("{}/{}".format(context.config("data_path"), context.config("gtfs_path")))
    
    # Prepare bounding area
    df_area = context.stage("data.spatial.municipalities")

    # Load and cut feeds
    feeds = []
    for path in input_files:
        feed = gtfs.read_feed(path)
        feed = gtfs.cut_feed(feed, df_area)
        feeds.append(feed)

    # Merge feeds
    merged_feed = gtfs.merge_feeds(feeds) if len(feeds) > 1 else feeds[0]

    # Write feed (not as a ZIP, but as files, for pt2matsim)
    gtfs.write_feed(merged_feed, "{}/gtfs.zip".format(context.path()))

    return "gtfs.zip"

def get_input_files(base_path):
    gtfs_paths = [
        str(child)
        for child in pathlib.Path(base_path).glob("*")
        if child.suffix.lower() == ".zip"
    ]

    if len(gtfs_paths) == 0:
        raise RuntimeError("Did not find any GTFS data (.zip) in {}".format(base_path))
    
    return gtfs_paths

def validate(context):
    input_files = get_input_files("{}/{}".format(context.config("data_path"), context.config("gtfs_path")))
    total_size = 0

    for path in input_files:
        total_size += os.path.getsize(path)

    return total_size
