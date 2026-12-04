"""
Runs the MATSim simulation of the cut scenario.

eqasim-java's `RunSimulation` runs `<cutter.name>_config.xml` in the folder
`<cutter.name>` of `output_path`, with experienced plans written.

Output: nothing is returned. MATSim writes its results to the folder
`simulation_output` of the cut scenario folder (including
`output_events.xml.gz`).
"""

import os
import matsim.runtime.eqasim as eqasim
from synpp import ConfigurationContext, ExecuteContext


def configure(context: ConfigurationContext):
    context.config("output_path")

    context.config("cutter.name", "cutter")

    eqasim.configure(context)
    context.stage("matsim.runtime.eqasim")

    context.stage("matsim.simulation.cutter.cut")

def execute(context: ExecuteContext):

    cutter_name = context.config("cutter.name")

    config_path = "%s/%s/%s_config.xml" % (
        context.config("output_path"),
        cutter_name,
        cutter_name
    )

    eqasim.run(
        context,
        "org.eqasim.ile_de_france.RunSimulation",
        [
            "--config-path",
            config_path,
            "--config:planCalcScore.writeExperiencedPlans",
            "true",
        ],
        cwd="%s/%s" % (context.config("output_path"), cutter_name),
    )

    assert os.path.exists(
        "%s/%s/simulation_output/output_events.xml.gz" % (context.config("output_path"), cutter_name)
    )
