"""
Runs the full MATSim simulation of the scenario copied to the output folder.

eqasim-java's `RunSimulation` runs `<output_prefix>config.xml` from
`output_path`, with experienced plans written. The run is skipped if
`simulation_output/output_events.xml.gz` already exists in `output_path`,
unless `force_full_rerun` is enabled.

Output: nothing is returned. MATSim writes its results to the folder
`simulation_output` of `output_path` (including `output_events.xml.gz` and
`output_plans.xml.gz`).
"""

import os
import matsim.runtime.eqasim as eqasim
from synpp import ConfigurationContext, ExecuteContext


def configure(context: ConfigurationContext):
    context.config("output_path")
    context.config("output_prefix", "ile_de_france_")
    context.config("force_full_rerun", False)

    eqasim.configure(context)
    context.stage("matsim.runtime.eqasim")

    context.stage("matsim.output")


def execute(context: ExecuteContext):
    config_path = "%s/%sconfig.xml" % (
        context.config("output_path"),
        context.config("output_prefix"),
    )

    force_full_rerun = context.config("force_full_rerun")
    if (
        os.path.exists("%s/simulation_output/output_events.xml.gz" % context.config("output_path"))
        and force_full_rerun is False
    ):
        return

    eqasim.run(
        context,
        "org.eqasim.ile_de_france.RunSimulation",
        [
            "--config-path",
            config_path,
            "--config:planCalcScore.writeExperiencedPlans",
            "true",
        ],
        cwd=context.config("output_path"),
    )

    assert os.path.exists(
        "%s/simulation_output/output_events.xml.gz" % context.config("output_path")
    )
