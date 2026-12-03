The `noise/` folder computes the road traffic noise of a cut scenario with
[NoiseModelling](https://noisemodelling.readthedocs.io/), through the command line tool
[matsim-noisemodelling](https://github.com/Symexpo/matsim-noisemodelling). It starts from the
simulation of the cut scenario, `matsim.simulation.cutter.full_run`. `noise.runtime` builds
the tool, and `noise.simulation` prepares its inputs, the buildings of the cutter area from
OpenStreetMap and the detailed geometry of the network links, before running it.

The detailed geometry of the links is only exported when `export_detailed_network` is
enabled, which `noise.simulation.detailed_network` requires: it fails otherwise.

The end point is `noise.simulation.run`; the `noise` options set what is computed. See
{doc}`/noise/noisemodelling` for how to run it.
