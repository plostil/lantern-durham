# Lantern Durham

A machine learning project that forecasts which 250 m squares of Durham City, England, will see the most recorded incidents next month, using official open data.

It forecasts places, never people. This is an independent project, not a Durham Constabulary service.

**Status:** Phase 1 of 5 is finished. The data is loaded, checked and ready for training. The Python model comes in Phase 2, where it must beat a simple 12-month average to be used. See [PLAN.md](PLAN.md).

## Results so far

The [data quality report](reports/data_quality.md) lists every check. It covers missing months, missing locations, duplicates, incidents outside the map, and whether the Python loader agrees with the original prototype.

## Run it

You need Python 3.11 or later, and Node.js for the prototype check.

Set up once. On Windows, use `.venv\Scripts\activate` in place of the second line.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
npm install
npx playwright install chromium
```

Build everything:

```bash
python -m lantern phase1
```

This downloads the latest 36 months if `data/raw/` is empty, builds the clean dataset, loads the same files into the prototype, compares the totals and writes the report. It exits with an error if the totals differ or fewer than 36 months in a row are present. Add `--skip-prototype` to run without Node.js.

To use a browser that is already installed, set `CHROMIUM` to its path.

Run the tests:

```bash
pytest
```

## What it builds

| File | Contents |
|---|---|
| `data/processed/incidents.parquet` | One row per incident inside the map |
| `data/processed/monthly_counts.parquet` | Incidents for every square, month and crime type, including zeros |
| `reports/data_quality.md` | Data quality report |
| `reports/raw_manifest.json` | Checksum of each raw file, with its source and download date if this project fetched it |

Raw and processed data stay out of git. To use more history, put older police zip or CSV files in `data/raw/` and run the command again. The prototype holds 36 months, so older months are loaded but not compared.

## Choices worth knowing

- Drugs and weapons records are kept but flagged, and left out of the default forecast. They partly reflect where police search.
- Crime IDs, street names and outcomes are not carried into the clean data.
- Repeated anti-social behaviour rows are kept. They have no crime ID, so a duplicate can't be told apart from a second incident.
- `prototype/index.html` opens with invented sample data, not real crime figures.

## Data licence

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Source: [data.police.uk](https://data.police.uk/data/).
