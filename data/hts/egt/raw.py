"""
Loads the raw data of the Île-de-France household travel survey (EGT 2010).

The households, persons and trips are read from the `Menages`, `Personnes` and
`Deplacements` CSV files in the `egt_2010` folder of `data_path`. The weekday files
(`_semaine`) are required; the Saturday (`_samedi`) and Sunday (`_dimanche`) files
are appended when they exist.

Output: a tuple of three DataFrames with the original EGT columns used later:

- households: `RESDEP`, `NQUEST`, `POIDSM`, `NB_VELO`, `NB_VD`, `REVENU`,
  `RESCOMM`, `NB_2RM`, `MNP`;
- persons: `RESDEP`, `NP`, `POIDSP`, `NQUEST`, `SEXE`, `AGE`, `PERMVP`, `ABONTC`,
  `OCCP`, `PERM2RM`, `NBDEPL`, `NONDEPL`, `CS8`, `JDEP`;
- trips: `NQUEST`, `NP`, `ND`, `ORDEP`, `DESTDEP`, `ORH`, `DESTH`, `ORM`, `DESTM`,
  `ORCOMM`, `DESTCOMM`, `DPORTEE`, `MODP_H7`, `DESTMOT_H9`, `ORMOT_H9`.
"""

from tqdm import tqdm
import pandas as pd
import os

MENAGES_COLUMNS = [
    "RESDEP", "NQUEST", "POIDSM", "NB_VELO", "NB_VD", "REVENU", "RESCOMM",
    "NB_2RM", "MNP"
]

PERSONNES_COLUMNS = [
    "RESDEP", "NP", "POIDSP", "NQUEST", "SEXE", "AGE", "PERMVP",
    "ABONTC", "OCCP", "PERM2RM", "NBDEPL", "NONDEPL", "CS8", "JDEP"
]

DEPLACEMENTS_COLUMNS = [
    "NQUEST", "NP", "ND",
    "ORDEP", "DESTDEP", "ORH", "DESTH", "ORM", "DESTM", "ORCOMM", "DESTCOMM",
    "DPORTEE", "MODP_H7", "DESTMOT_H9", "ORMOT_H9"
]

def configure(context):
    context.config("data_path")

def execute(context):
    df_menages = pd.read_csv(
        "%s/egt_2010/Menages_semaine.csv" % context.config("data_path"),
        sep = ",", encoding = "latin1", usecols = MENAGES_COLUMNS
    )

    if os.path.exists("%s/egt_2010/Menages_samedi.csv" % context.config("data_path")):
        df_menages = pd.concat([df_menages, pd.read_csv(
            "%s/egt_2010/Menages_samedi.csv" % context.config("data_path"),
            sep = ",", encoding = "latin1", usecols = MENAGES_COLUMNS
        )])

    if os.path.exists("%s/egt_2010/Menages_dimanche.csv" % context.config("data_path")):
        df_menages = pd.concat([df_menages, pd.read_csv(
            "%s/egt_2010/Menages_dimanche.csv" % context.config("data_path"),
            sep = ",", encoding = "latin1", usecols = MENAGES_COLUMNS
        )])

    df_personnes = pd.read_csv(
        "%s/egt_2010/Personnes_semaine.csv" % context.config("data_path"),
        sep = ",", encoding = "latin1", usecols = PERSONNES_COLUMNS
    )

    if os.path.exists("%s/egt_2010/Personnes_samedi.csv" % context.config("data_path")):
        df_personnes = pd.concat([df_personnes, pd.read_csv(
            "%s/egt_2010/Personnes_samedi.csv" % context.config("data_path"),
            sep = ",", encoding = "latin1", usecols = PERSONNES_COLUMNS
        )])

    if os.path.exists("%s/egt_2010/Personnes_dimanche.csv" % context.config("data_path")):
        df_personnes = pd.concat([df_personnes, pd.read_csv(
            "%s/egt_2010/Personnes_dimanche.csv" % context.config("data_path"),
            sep = ",", encoding = "latin1", usecols = PERSONNES_COLUMNS
        )])

    df_deplacements = pd.read_csv(
        "%s/egt_2010/Deplacements_semaine.csv" % context.config("data_path"),
        sep = ",", encoding = "latin1", usecols = DEPLACEMENTS_COLUMNS
    )

    if os.path.exists("%s/egt_2010/Deplacements_samedi.csv" % context.config("data_path")):
        df_deplacements = pd.concat([df_deplacements, pd.read_csv(
            "%s/egt_2010/Deplacements_samedi.csv" % context.config("data_path"),
            sep = ",", encoding = "latin1", usecols = DEPLACEMENTS_COLUMNS
        )])

    if os.path.exists("%s/egt_2010/Deplacements_dimanche.csv" % context.config("data_path")):
        df_deplacements = pd.concat([df_deplacements, pd.read_csv(
            "%s/egt_2010/Deplacements_dimanche.csv" % context.config("data_path"),
            sep = ",", encoding = "latin1", usecols = DEPLACEMENTS_COLUMNS
        )])

    return df_menages, df_personnes, df_deplacements

def validate(context):
    for name in ("Menages_semaine.csv", "Personnes_semaine.csv", "Deplacements_semaine.csv"):
        if not os.path.exists("{}/egt_2010/{}".format(context.config("data_path"), name)):
            raise RuntimeError(f"File missing from EGT: {name}")

    return [
        os.path.getsize("{}/egt_2010/{}_semaine.csv".format(context.config("data_path"), item))
        for item in ("Menages", "Personnes", "Deplacements")
    ] + [
        os.path.getsize("{}/egt_2010/{}_samedi.csv".format(context.config("data_path"), item))
        for item in ("Menages", "Personnes", "Deplacements")
        if os.path.exists("{}/egt_2010/{}_samedi.csv".format(context.config("data_path"), item))
    ] + [
        os.path.getsize("{}/egt_2010/{}_dimanche.csv".format(context.config("data_path"), item))
        for item in ("Menages", "Personnes", "Deplacements")
        if os.path.exists("{}/egt_2010/{}_dimanche.csv".format(context.config("data_path"), item))
    ]
