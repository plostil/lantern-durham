# Lantern Durham

A map that forecasts which parts of Durham City, England, will have the most recorded incidents next month, using open police data.

**[Open the live site](https://lantern-durham.onrender.com)** (the first visit can take a minute to load)

It forecasts places, never people. This is an independent project, not a Durham Constabulary service.

**How it was made:** I vibe coded this. I had an original implementation, and Claude, an AI assistant, made it better.

## What it does

- Splits the city into 250 m squares and forecasts next month's incidents in each
- Shows the forecast on a street map or in a table, by type of incident
- Compares a machine learning model with a simple 12-month average
- Has a demo login with a shared log, for invented entries only

## Does the machine learning work?

**Not clearly better than a simple average, so the site recommends the average.** The best model won in 33 of 48 test months, but by only 0.4 points on average, which is within the margin of error. The rules for each test were [written before scoring](docs/improve_protocol.md).

![Yearly results for the model and the 12-month average, and the gap for each crime type tested](reports/history.png)

Read more: [one-page summary](reports/model_summary.md), [first test](reports/model_results.md), [108 older months](reports/history_results.md), [improved model](reports/improve_results.md), [data quality](reports/data_quality.md).

## Run it

You need Node.js 22 or later.

```bash
cd web
npm ci
npm run dev
```

[docs/running.md](docs/running.md) covers the database, logins, forecast pipeline and tests. [docs/hosting.md](docs/hosting.md) covers putting it online.

**Built with:** Python, FastAPI, PostgreSQL/PostGIS, React, MapLibre and Docker.

## Limits

- It uses recorded incidents. Many are never reported, and busy places record more.
- Drugs and weapons are left out of the forecast, because those records partly reflect where police search.
- The [data protection](docs/present/dpia-draft.md) and [equality](docs/present/equality-draft.md) assessments are drafts that nobody has approved.

## Licences

**Code:** the code and documents are under the [MIT licence](LICENSE): anyone can use, change and share them if they keep the copyright notice. It does not cover the data, which has its own terms below.

**Data:** contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Sources: [data.police.uk](https://data.police.uk/data/) and the [English Indices of Deprivation 2025](https://www.gov.uk/government/statistics/english-indices-of-deprivation-2025).

Streets and places: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), available under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/), supplied by the [Overture Maps Foundation](https://overturemaps.org/). `web/public/data/streets.json` is a database made from that data, so it stays under the Open Database License.

Ward outlines in `prototype/index.html`: contains National Statistics and Ordnance Survey data © Crown copyright and database right 2013.
