# Lantern Durham

A machine learning project that forecasts which 250 m squares of Durham City, England, will see the most recorded incidents next month, using official open data.

It forecasts places, never people. This is an independent project, not a Durham Constabulary service.

**How it was made:** I vibe coded this. I had an original implementation, and Claude, an AI assistant, made it better.

**Status:** Phases 1 to 3 and 5 of 5 are finished, with an extra test on nine years of older data. Phase 3, the app, is online at <https://lantern-durham.onrender.com>: a street map with the forecast, a database and server behind it, and logins with a shared log of invented entries. Two people signed in on different devices have seen the same test entry. The site has also been tried with VoiceOver, the iPhone's screen reader. Phase 4, walking routes, is optional and has not been started. See [PLAN.md](PLAN.md).

## Results so far

**The machine learning model did not clearly beat a simple average, so the project recommends the average.** Gradient-boosted trees beat the 12-month average in 5 of 12 test months. The rule, [fixed before any model was scored](docs/phase2_protocol.md), needed 7.

A second test on [108 older months](reports/history_results.md), also with [rules fixed in advance](docs/history_protocol.md), gave the same answer: a tie. The trees did beat the 12-month average for burglary (+3.4 points) and, narrowly, for other theft (+0.8). That gain disappears without the inputs that describe neighbouring squares. A plain average of all earlier months scored slightly higher still, within the margin of error, so the test does not show that machine learning is needed.

**A planned attempt to do better came close.** An improved model, trained on the whole county, beat the 12-month average in 33 of 48 months it had not been scored on, by 0.4 points on average. The margin of error just includes zero, so under [rules fixed beforehand](docs/improve_protocol.md) it counts as a tie. [Full results](reports/improve_results.md), with a forecast for November 2026 saved before the police published that month.

![Yearly results for the model and the 12-month average, and the gap for each crime type tested](reports/history.png)

![Average result by method, and monthly gap between the model and the average](reports/backtest.png)

- [Model summary](reports/model_summary.md): one page, with limits
- [Model test results](reports/model_results.md): every month, crime type and check, including deprivation
- [Retest on older data](reports/history_results.md): 108 more months
- [Data quality report](reports/data_quality.md): missing data, duplicates, and agreement with the original prototype

## See the map

You need Node.js 22 or later. The figures and streets are already in the repository, so no download or Python is needed.

```bash
cd web
npm ci
npm run dev
```

Open the address it prints. The site shows:

- the forecast on a street map, by incident type. A switch shows either the 12-month average, which is recommended, or the machine learning model. For all types together that is the improved model. Single types use the first version, because the new one has only been tested on all types
- a likely range for each busier square, checked on months that played no part in setting it
- a search for streets, areas and squares
- how the model learns, one square's forecast as trees are added, and which inputs it relies on
- recorded counts by crime type and month
- details for each square, and a table with the same figures for keyboard and screen reader users
- the test results against simpler methods, with false alarms and misses by neighbourhood

It loads nothing from other sites, so it works offline once installed.

### Take it anywhere in one file

```bash
cd web
npm run offline
```

This writes `web/dist-offline/lantern-durham-offline.html`, about 6 MB. Open it in a browser on any computer, with no server and no internet. It has the map, forecasts, results and explanations, but no logins or shared log. A test opens it with the network switched off.

## Run it with the database

The map above reads a saved file. This runs the same site from a PostgreSQL database, which logins and the shared log need.

You need [Docker](https://docs.docker.com/get-docker/), or your own PostgreSQL 15 or later with PostGIS. Set up Python first, as described in [Run the pipeline](#run-the-pipeline). Then, from the project folder:

```bash
docker compose up -d --wait
export DATABASE_URL=postgresql://lantern:lantern@localhost:5432/lantern
python -m lantern load
(cd web && npm ci && npm run build)
python -m lantern serve
```

On Windows PowerShell, use `$env:DATABASE_URL = "postgresql://lantern:lantern@localhost:5432/lantern"` for the second line, and run the commands in brackets one at a time inside `web`.

Open <http://localhost:8000>. To stop, press Ctrl+C and run `docker compose down`. The database keeps its contents.

`load` creates the tables if needed, stores the figures and reads them back. If anything differs from the file, or any figure breaks a rule, nothing changes and the previous figures stay on show. Loading the same figures again does nothing.

| Address | Returns |
|---|---|
| `/api/release` | Everything the site shows |
| `/api/forecasts/Burglary` | Both forecasts for one crime type, or `all`. Drugs, weapons and types with too few incidents are refused, with the reason |
| `/api/squares` | Square outlines as GeoJSON |
| `/api/health` | Whether the server is up. It does not check the database |

The database holds counts per square, month and type, not individual police records. The website's database role can read the figures but not change them, and the tables refuse a forecast for drugs or weapons.

### Logins and the shared log

Anyone can see the map without an account. The shared log shows two people working from the same list, using **invented entries only**. With the database running, make the first admin:

```bash
python -m lantern admin demo-admin
```

It prints a temporary password once. Sign in at <http://localhost:8000/#sign-in>, choose your own password, then make officer accounts under Accounts. Run the same command again to let an admin back in after a lost password. On your own computer, use Chrome, Edge or Firefox. Safari may refuse the sign-in cookie until the site has an HTTPS address.

| Who | Can do |
|---|---|
| Public | See the map, forecast, table and test results |
| Officer (demo) | Also see the shared log, add entries, and change or remove their own |
| Admin | Also remove any entry, manage accounts and read the change record |

- An entry is a crime type, a date and a square. There is no box for notes, so names and personal details have nowhere to go. Usernames should be made up too.
- Entries are kept apart from the police figures and never affect a count, forecast or test result. A test checks this.
- The database records who added, changed or removed each entry, with the old and new values. The website's role cannot edit or delete that record. Whoever owns the database still could, by first switching off its protection.
- If two people change the same entry, the second is shown the first change and nothing is overwritten.
- Passwords are stored as Argon2id hashes. Signing in lasts up to 12 hours, and five failed tries mean a 15-minute wait. Failed tries are counted in the server's memory, so run one server process.
- The server checks the role on every request, whatever the page shows.

### Put it online

[docs/hosting.md](docs/hosting.md) explains how to run the site on Render and Neon, including backups and taking it down. `python -m lantern_app` does everything a host needs at start: it sets up the database, loads the figures, makes the first admin and serves the site.

## Run the pipeline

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
python -m lantern ranges
```

`phase1` downloads the latest 36 months if `data/raw/` is empty, builds the clean dataset, loads the same files into the prototype, compares the totals and writes the report. It exits with an error if the totals differ or fewer than 36 months in a row are present. Add `--skip-prototype` to run without Node.js.

`phase2` trains and tests the models, checks the results against deprivation data, and writes the reports. It downloads the official deprivation file the first time.

`history` fetches Durham's files back to November 2014 from the police archives and repeats the test on 108 older months. It downloads about 35 MB.

`ranges` uses those months to work out how far real counts fall from the average. [docs/ranges.md](docs/ranges.md) has the method.

`python -m lantern improve search` and `improve final` repeat the test of the improved model on the search months and the final months, about five minutes each. `improve ahead` saved its forecast for the next month, and will not overwrite it. `improve explain` works out the figures on the Machine learning page.

Update the site's figures after `phase2`, `history` and `ranges`:

```bash
python -m lantern release
```

`python -m lantern streets` fetches the street map again. Its OpenStreetMap data comes from a fixed Overture Maps release, set in `src/lantern/streets.py`.

To use a browser that is already installed, set `CHROMIUM` to its path.

Run the tests:

```bash
pytest
```

The database tests are skipped unless `LANTERN_TEST_DATABASE_URL` is set. Each one makes its own temporary database and removes it, so the login must be allowed to create databases. With the Docker database running:

```bash
export LANTERN_TEST_DATABASE_URL=postgresql://lantern:lantern@localhost:5432/lantern
pytest
```

Test the site, including accessibility checks and a check that it asks nothing of other sites:

```bash
cd web
npx playwright install chromium
npm run build
npm test
```

With `DATABASE_URL` set, the site tests run twice, against the saved file and against the server, and the login tests run too. Those leave test accounts and entries behind, so use a spare database. GitHub runs the tests at each push, except the one that compares the site's figures with the pipeline's output, which needs the police files.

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
| `reports/ranges.json` | How far real months fell from the average, and the check on later months |
| `reports/improve_results.md` | The improved model: search, final test and limits |
| `web/public/data/release.json` | Figures the site shows: totals per square, month and type, both forecasts and the test results |
| `web/public/data/streets.json` | Streets, paths, water and green space from OpenStreetMap |
| `reports/raw_manifest.json` | Checksum of each raw file, with its source and download date if this project fetched it |

Raw police files and individual records stay out of git. The site's totals per square and month are included. The retest keeps its files in `data/history/`, so the first two commands still describe the latest 36 months.

## Choices worth knowing

- Drugs and weapons records are kept but flagged, and left out of the default forecast. They partly reflect where police search.
- Crime IDs, street names and outcomes are not carried into the clean data.
- Repeated anti-social behaviour rows are kept. They have no crime ID, so a duplicate can't be told apart from a second incident.
- Each crime type gets a forecast only if it had at least 100 incidents in the 12 test months. Robbery, bicycle theft and theft from the person did not.
- Where most of a square's incidents sit on a map point for a prison, hospital or police station, the site says so. They may not have happened on the street.
- `prototype/index.html` opens with invented sample data, not real crime figures.

## Before anyone relies on it

[docs/present](docs/present) holds drafts of a [data protection impact assessment](docs/present/dpia-draft.md) and an [equality impact assessment](docs/present/equality-draft.md). They are starting points for specialists. Nobody has approved them. `python docs/present/build.py` makes the Word copies.

## Code licence

The code and documents are under the [MIT licence](LICENSE): anyone can use, change and share them if they keep the copyright notice. It does not cover the data, which has its own terms below.

## Data licence

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Sources: [data.police.uk](https://data.police.uk/data/) and the [English Indices of Deprivation 2025](https://www.gov.uk/government/statistics/english-indices-of-deprivation-2025).

Streets and places: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/), supplied by the [Overture Maps Foundation](https://overturemaps.org/). `web/public/data/streets.json` is a database made from that data, so it stays under the Open Database License.

Ward outlines in `prototype/index.html`: contains National Statistics and Ordnance Survey data © Crown copyright and database right 2013.
