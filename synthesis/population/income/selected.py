"""
Selects the household income stage according to `income_assignation_method`:
`synthesis.population.income.uniform` (`uniform`) or
`synthesis.population.income.bhepop2` (`bhepop2`).

Output: the output of the selected stage, a DataFrame with one row per
household, with columns `household_id`, `household_income` (monthly household
income) and `consumption_units`.
"""

def configure(context):
    method = context.config("income_assignation_method", "uniform")

    if method == "uniform":
        context.stage("synthesis.population.income.uniform", alias = "income")
    elif method == "bhepop2":
        context.stage("synthesis.population.income.bhepop2", alias = "income")
    else:
        raise RuntimeError("Unknown income assignation method : %s" % method)

def execute(context):
    return context.stage("income")

