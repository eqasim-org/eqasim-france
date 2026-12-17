The `matsim/` folder turns the synthetic population into a scenario of the agent-based
transport simulation [MATSim](https://matsim.org/) and runs it. `matsim.runtime` builds the
Java tools called by the other stages, eqasim-java and pt2matsim (the eqasim-java jar can
instead be copied from a local build, see `eqasim_path`). `matsim.scenario` writes the
MATSim input files: population, households, facilities and vehicles from the synthetic
population, and the multimodal network and the public transport schedule from the
OpenStreetMap and GTFS data. `matsim.simulation` assembles the complete scenario with
eqasim-java and, before `matsim.output`, runs a short simulation to check it
(`matsim.simulation.run`), unless `run_matsim` is disabled.

The end point is `matsim.output`, which copies the scenario to `output_path`. From there,
`matsim.simulation.full_run` runs the full simulation, and `matsim.simulation.cutter.cut`
extracts a smaller area of the scenario (see {doc}`/simulation/scenario_cutter`). By
default (`cutter.after_full_simulation`), the cut is applied to the plans of the full
simulation, which is therefore run first. The simulation of the cut scenario,
`matsim.simulation.cutter.full_run`, is the input of the pollutant emission stages and of
the noise simulation. See {ref}`simulation_summary` for how to run it.
