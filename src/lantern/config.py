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

# Months scored against the saved forecasts, kept apart so no earlier result can pick them up.
LIVE = ROOT / "data" / "live"

# Files the app reads. Totals per square and month only, so they are safe to keep in git.
WEB_DATA = ROOT / "web" / "public" / "data"

# Places used to describe squares. Positions are from OpenStreetMap.
PLACES = {
    "Market Place": (-1.5756, 54.7770), "the Cathedral": (-1.5762, 54.7733), "Elvet": (-1.5696, 54.7741),
    "Claypath": (-1.5693, 54.7787), "Crossgate": (-1.5817, 54.7760), "the rail station": (-1.5818, 54.7794),
    "the University Hospital": (-1.5929, 54.7887), "the Arnison Centre": (-1.5807, 54.8070),
    "Newton Hall": (-1.5708, 54.7998), "Framwellgate Moor": (-1.5909, 54.7939), "Pity Me": (-1.5889, 54.8048), "Lanchester Road": (-1.6116, 54.7998),
    "Brasside": (-1.5563, 54.8062), "Aykley Heads": (-1.5877, 54.7894), "Neville's Cross": (-1.5942, 54.7720),
    "Crossgate Moor": (-1.5978, 54.7775), "the University science site": (-1.5738, 54.7670),
    "Houghall": (-1.5683, 54.7577), "Shincliffe": (-1.5503, 54.7606), "High Shincliffe": (-1.5386, 54.7543),
    "Old Durham": (-1.5535, 54.7712), "Gilesgate": (-1.5516, 54.7808), "Gilesgate Moor": (-1.5420, 54.7812),
    "Sherburn Road": (-1.5452, 54.7750), "Dragonville": (-1.5361, 54.7779), "Belmont": (-1.5273, 54.7865),
    "Carrville": (-1.5259, 54.7898), "Sherburn House": (-1.5237, 54.7681), "Langley Moor": (-1.6099, 54.7581),
    "Meadowfield": (-1.6237, 54.7494), "Broompark": (-1.6221, 54.7707), "Browney": (-1.6171, 54.7463),
    "the Viaduct": (-1.5863, 54.7757),
}

# Areas for the seasonal forecasts. Each square joins the area of its nearest place. Fixed in docs/seasonal_protocol.md.
AREAS = {
    "City centre": ("Market Place", "the Cathedral", "Elvet", "Claypath"),
    "Viaduct and Crossgate": ("the Viaduct", "Crossgate", "the rail station"),
    "Neville's Cross and Crossgate Moor": ("Neville's Cross", "Crossgate Moor"),
    "Science site and Shincliffe": ("the University science site", "Houghall", "Shincliffe", "High Shincliffe", "Old Durham"),
    "Gilesgate": ("Gilesgate", "Gilesgate Moor"),
    "Sherburn Road and Dragonville": ("Sherburn Road", "Dragonville", "Sherburn House"),
    "Belmont and Carrville": ("Belmont", "Carrville"),
    "Newton Hall and Pity Me": ("Newton Hall", "Pity Me", "the Arnison Centre", "Brasside"),
    "Framwellgate Moor and Aykley Heads": ("Framwellgate Moor", "Aykley Heads", "the University Hospital", "Lanchester Road"),
    "Langley Moor and Meadowfield": ("Langley Moor", "Meadowfield", "Browney", "Broompark"),
}
