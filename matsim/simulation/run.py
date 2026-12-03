"""
Runs a short MATSim simulation of the prepared scenario, to check that it works.

eqasim-java's `RunSimulation` runs the configuration of
`matsim.simulation.prepare` up to iteration 1, writing events and plans at
every iteration.

Output: nothing is returned. The simulation results are written to the folder
`simulation_output` of the stage cache directory (including
`output_events.xml.zst`).
"""

import shutil
import os.path

import matsim.runtime.eqasim as eqasim

def configure(context):
    context.stage("matsim.simulation.prepare")

    eqasim.configure(context)
    context.stage("matsim.runtime.eqasim")

def execute(context):
    config_path = "%s/%s" % (
        context.path("matsim.simulation.prepare"),
        context.stage("matsim.simulation.prepare")
    )

    # Run routing
    eqasim.run(context, "org.eqasim.ile_de_france.RunSimulation", [
        "--config-path", config_path,
        "--config:controler.lastIteration", str(1),
        "--config:controler.writeEventsInterval", str(1),
        "--config:controler.writePlansInterval", str(1),
    ])
    assert os.path.exists("%s/simulation_output/output_events.xml.zst" % context.path())
