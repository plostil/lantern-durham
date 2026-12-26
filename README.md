# Lantern Durham

A machine learning project that forecasts which 250 m squares of Durham City, England, will see the most recorded incidents next month, using official open data.

It forecasts places, never people. This is an independent project, not a Durham Constabulary service.

**Status:** Phases 1 and 2 of 5 are finished, with an extra test on nine years of older data. See [PLAN.md](PLAN.md).

## Results so far

**The machine learning model did not clearly beat a simple average, so the project recommends the average.** Gradient-boosted trees beat the 12-month average in 5 of 12 test months. The rule, [fixed before any model was scored](docs/phase2_protocol.md), needed 7.

A second test on [108 older months](reports/history_results.md), also with [rules fixed in advance](docs/history_protocol.md), gave the same answer: a tie. The trees did beat the 12-month average for burglary (+3.4 points) and, narrowly, for other theft (+0.8). That gain disappears without the inputs that describe neighbouring squares. A plain average of all earlier months scored slightly higher still, within the margin of error, so the test does not show that machine learning is needed.

![Yearly results for the model and the 12-month average, and the gap for each crime type tested](reports/history.png)

![Average result by method, and monthly gap between the model and the average](reports/backtest.png)

- [Model summary](reports/model_summary.md): one page, with limits
- [Model test results](reports/model_results.md): every month, crime type and check, including deprivation
- [Retest on older data](reports/history_results.md): 108 more months
- [Data quality report](reports/data_quality.md): missing data, duplicates, and agreement with the original prototype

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
python -m lantern phase2
python -m lantern history
```

`phase1` downloads the latest 36 months if `data/raw/` is empty, builds the clean dataset, loads the same files into the prototype, compares the totals and writes the report. It exits with an error if the totals differ or fewer than 36 months in a row are present. Add `--skip-prototype` to run without Node.js.

`phase2` trains and tests the models, checks the results against deprivation data, and writes the reports. It downloads the official deprivation file the first time.

`history` fetches Durham's files back to November 2014 from the police archives and repeats the test on 108 older months. It downloads about 35 MB.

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
| `data/processed/forecast.parquet` | Next month's forecast for every square, from both methods, with the recommended one marked |
| `reports/model_summary.md`, `reports/model_results.md` | Model reports |
| `reports/backtest.csv` | Scores for every method and test month |
| `reports/history_results.md`, `reports/history_backtest.csv` | Retest report and scores |
| `reports/raw_manifest.json` | Checksum of each raw file, with its source and download date if this project fetched it |

Raw and processed data stay out of git. The retest keeps its files in `data/history/`, so the first two commands still describe the latest 36 months.

## Choices worth knowing

- Drugs and weapons records are kept but flagged, and left out of the default forecast. They partly reflect where police search.
- Crime IDs, street names and outcomes are not carried into the clean data.
- Repeated anti-social behaviour rows are kept. They have no crime ID, so a duplicate can't be told apart from a second incident.
- `prototype/index.html` opens with invented sample data, not real crime figures.

## Data licence

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Sources: [data.police.uk](https://data.police.uk/data/) and the [English Indices of Deprivation 2025](https://www.gov.uk/government/statistics/english-indices-of-deprivation-2025).
