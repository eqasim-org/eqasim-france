"""
Collects the statistical matching counts of several synthetic populations generated
with different random seeds, to measure the matching rate.

For each of the `acquisition_sample_size` populations, it reads the `matched_counts`
information of `synthesis.population.matched`.

Output: a dict that maps each number of attributes `k` (from 0 to the number of
matching attributes) to a NumPy array with, for each population, the number of persons
matched on at least `k` attributes.
"""

import analysis.bootstrapping as bs
import analysis.statistics as stats
import analysis.marginals as marginals

def configure(context):
    acquisition_sample_size = context.config("acquisition_sample_size")
    random_seeds = (np.arange(acquisition_sample_size) * 1000 + 1000).astype(int)

    for index, random_seed in enumerate(random_seeds):
        context.stage("synthesis.population.matched", {
            "random_seed": int(random_seed),
            "sampling_rate": context.config("sampling_rate")
        }, alias = "seed_%d" % index)

def execute(context):
    acquisition_sample_size = context.config("acquisition_sample_size")

    aggregated = {}

    for index in range(acquisition_sample_size):
        info = context.get_info("seed_%d" % index, "matched_counts")

        for key, value in info.items():
            if not key in aggregated:
                aggregated[key] = []

            aggregated[key].append(value)

    aggregated = { k: np.array(v) for k, v in aggregated.items() }

    return aggregated
