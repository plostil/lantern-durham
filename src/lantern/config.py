"""Shared settings. The grid must stay identical to prototype/index.html."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
PROTOTYPE = ROOT / "prototype" / "index.html"

FORCE = "durham"
MONTHS = 36

# Grid: 28 columns x 29 rows of 250 m squares. Prototype units are 10 m.
NX, NY, SIDE = 28, 29, 25
LON0, LAT0 = -1.625, 54.812
KX, KY = 6420, 11132
N_CELLS = NX * NY

# These records partly reflect where police search, so the default forecast omits them.
POLICE_LED = ("Drugs", "Possession of weapons")

CRIME_TYPES = (
    "Anti-social behaviour",
    "Bicycle theft",
    "Burglary",
    "Criminal damage and arson",
    "Drugs",
    "Other crime",
    "Other theft",
    "Possession of weapons",
    "Public order",
    "Robbery",
    "Shoplifting",
    "Theft from the person",
    "Vehicle crime",
    "Violence and sexual offences",
)

# Months Durham resubmitted, from https://data.police.uk/changelog/ (read 26 December 2026).
RESUBMITTED = ("2024-03", "2025-04", "2025-05", "2026-02")

# English Indices of Deprivation 2025, File 7, from
# https://www.gov.uk/government/statistics/english-indices-of-deprivation-2025
DEPRIVATION = RAW / "deprivation" / "iod2025_file7.csv"
DEPRIVATION_URL = ("https://assets.publishing.service.gov.uk/media/691ded56d140bbbaa59a2a7d/"
                   "File_7_IoD2025_All_Ranks_Scores_Deciles_Population_Denominators.csv")
DEPRIVATION_SHA256 = "b1b716aa2e476449f987b9de3e08255b4794eabfd270626de5de18b2f5eff3ef"

# Older months, kept apart so Phases 1 and 2 still describe the latest 36.
HISTORY = ROOT / "data" / "history"
HISTORY_FIRST, HISTORY_LAST = "2014-11", "2025-10"
# Each archive holds about 36 months. Later archives come first, because they carry corrections.
ARCHIVES = ("2026-09", "2023-10", "2020-10", "2017-10")
