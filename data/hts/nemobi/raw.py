"""
Reads the HTS located at `nemobi.path` (relative to `data_path`) and
standardizes it with the Nemobi library, which supports several French survey
formats.

The survey is standardized without its spatial data, and an error is raised if
Nemobi cannot import it.

Output: the `SurveyData` object returned by `nemobi.standardize`, which holds
the standardized tables as Polars DataFrames (among them `households`, `persons`
and `trips`) and the survey `metadata`.
"""

import os

import nemobi


def configure(context):
    context.config("data_path")
    context.config("nemobi.path", None)
    context.config("mobisurvstd.path", None)  # legacy alias for nemobi.path


def survey_path(context):
    # Read path from `nemobi.path`, or `mobisurvstd.path` if the former is not defined.
    path = context.config("nemobi.path") or context.config("mobisurvstd.path")
    if path is None:
        raise RuntimeError(
            "Config option 'nemobi.path' (or 'mobisurvstd.path') is required "
            "when hts is nemobi/mobisurvstd`"
        )
    return os.path.join(context.config("data_path"), path)


def execute(context):
    std_survey = nemobi.standardize(
        source=survey_path(context), output_directory=None, skip_spatial=True
    )
    if std_survey is None:
        raise RuntimeError("The HTS survey could not be imported by Nemobi")
    return std_survey


def validate(context):
    path = survey_path(context)
    assert os.path.isfile(path) or os.path.isdir(path), f"Cannot read HTS survey from `{path}`"
