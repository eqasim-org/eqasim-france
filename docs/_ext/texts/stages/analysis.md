The `analysis/` folder compares the synthetic population with the data it is built from.
`analysis.reference` computes reference distributions: sociodemographic marginals, activity
chains, commute distances and flows and trip distances per mode from the census, the HTS and
the census commuting flows, and incomes from the EGT, the ENTD and the Filosofi data of the
Île-de-France region, whatever the `hts` option and the study area. `analysis.synthesis`
computes the same distributions on synthetic populations, mostly over several populations
generated with different random seeds, and estimates the sampling error by Monte Carlo
simulation. These results are used by the figures of the `documentation/` folder.

A few stages write their results to `output_path` and can be run directly:
`analysis.synthesis.population` compares the synthetic population with the census and the
HTS, `analysis.grid.comparison_flow_volume` maps the trips on a grid,
`analysis.methods.income.compare_methods` compares the income assignment methods and
`analysis.debug.sc` the socioprofessional classes of the census and of the HTS. See
{doc}`/population/population_analysis` for the first two.
