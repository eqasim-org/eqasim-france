The `synthesis/` folder generates the synthetic population. In `synthesis.population`,
households and persons are sampled from the census, after an optional reweighting to the
population projection of another year, and given a household income. Each person aged at
least `matching_minimum_age` is then matched with a person of the household travel survey
(HTS), whose trips and activities they take over (the younger ones have no trips and stay
at home), and every activity is located: the home in the IRIS of the household, work and
education according to the census commuting flows and the HTS commute distances, and
secondary activities according to the HTS trip distances. `synthesis.locations` provides
the candidate locations of these activities (for the homes, BD TOPO buildings, at their
BAN addresses or their centroid, or Filosofi tiles; for work, SIRENE establishments; for
education, BPE facilities or an external file; for secondary activities, BPE facilities),
and `synthesis.vehicles` the vehicles of the population.

The main end point is `synthesis.output`, which writes the population to `output_path`.
Other stages of the folder write intermediate results there, such as the population before
its enrichment with the HTS (`synthesis.population.output`) or the candidate locations
(`synthesis.locations.output.home` and the other stages of `synthesis.locations.output`).
See {ref}`population_summary` for how to run it.
