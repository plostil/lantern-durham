# Running Lantern Durham

How to run the site, the database and the forecast yourself. The [README](../README.md) has the overview.

## See the map

You need Node.js 22 or later. The figures and streets are already in the repository, so no download or Python is needed.

```bash
cd web
npm ci
npm run dev
```

Open the address it prints. The site shows:

- the forecast on a street map, by incident type. A switch shows either the 12-month average, which is recommended, or the machine learning model. For all types together that is the improved model. Single types use the first version, because the new one has only been tested on all types
- a choice of month, from November 2026 to April 2027, opening on the month it is now
- a likely range for each busier square, checked on months that played no part in setting it
- a search for streets, areas and squares, and a button that finds the square you are in. Your position never leaves your device
- My area: what is usually recorded in one of 10 areas, and one prevention tip. The choice is kept in the reader's own browser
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

[docs/hosting.md](hosting.md) explains how to run the site on Render and Neon, including backups and taking it down. `python -m lantern_app` does everything a host needs at start: it sets up the database, loads the figures, makes the first admin and serves the site.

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

`ranges` uses those months to work out how far real counts fall from the average. [docs/ranges.md](ranges.md) has the method.

`python -m lantern improve search` and `improve final` repeat the test of the improved model on the search months and the final months, about five minutes each. `improve ahead` saved its forecast for the next month, and will not overwrite it. `improve explain` works out the figures on the Machine learning page.

`improve further` repeats the test from two to six months ahead and saves those forecasts once, in about seven minutes. `improve describe` then works out the extra figures the site shows, in about a minute.

`seasonal search` and `seasonal final` test whether the time of year helps, by area and type, and `seasonal save` stores those forecasts once. They take about five minutes in all. `final` and `save` refuse to run twice.

`python -m lantern score` scores the forecasts saved for November 2026 to April 2027, each once, when the police publish that month. Run it about once a month: police publish roughly two months late. It changes `reports/live_results.md` and `reports/live_scores.json`, which should be committed, and nothing on the site. The [rules](live_protocol.md) were fixed before any of those months was published.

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
| `reports/seasonal.json`, `reports/seasonal_results.md` | The test of the time of year: settings, scores, verdicts and limits |
| `reports/live_results.md`, `reports/live_scores.json` | Scores for the saved forecasts, as police publish each month |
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
