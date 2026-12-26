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
