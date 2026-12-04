"""
Reads the HTS located at `mobisurvstd.path` (relative to `data_path`) and
standardizes it with the MobiSurvStd library, which supports several French survey
formats.

The survey is standardized without its spatial data, and an error is raised if
MobiSurvStd cannot import it.

Output: the `SurveyData` object returned by `mobisurvstd.standardize`, which holds
the standardized tables as Polars DataFrames (among them `households`, `persons`
and `trips`) and the survey `metadata`.
"""

import os

import mobisurvstd


def configure(context):
    context.config("data_path")
    context.config("mobisurvstd.path")

def survey_path(context):
    return os.path.join(context.config("data_path"), context.config("mobisurvstd.path"))


def execute(context):
    std_survey = mobisurvstd.standardize(
        source=survey_path(context), output_directory=None, skip_spatial=True
    )
    if std_survey is None:
        raise RuntimeError("The HTS survey could not be imported by MobiSurvStd")
    return std_survey


def validate(context):
    path = survey_path(context)
    assert os.path.isfile(path) or os.path.isdir(path), f"Cannot read HTS survey from `{path}`"
