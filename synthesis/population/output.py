"""
Writes the census-based synthetic population (before the enrichment with the
travel survey) to a Parquet file.

Output files, written to `output_path` with the `output_prefix` prefix:

- `population.parquet`: the persons of `synthesis.population.sampled`, one row
  per person, with their census attributes and the columns `person_id`,
  `household_id`, `census_person_id` and `census_household_id`.
"""

def configure(context):
    context.stage("synthesis.population.sampled")

    context.config("output_path")
    context.config("output_prefix", "ile_de_france_")

def execute(context):
    output_path = context.config("output_path")
    output_prefix = context.config("output_prefix")
    
    df_census = context.stage("synthesis.population.sampled")
    df_census.to_parquet("%s/%spopulation.parquet" % (output_path, output_prefix))
