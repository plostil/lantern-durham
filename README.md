# Lantern Durham

A map that forecasts which parts of Durham City, England, will have the most recorded incidents, this month and in the months ahead, using open police data.

**[Open the live site](https://lantern-durham.onrender.com)** (the first visit can take a minute to load)

It forecasts places, never people. This is an independent project, not a Durham Constabulary service.

**How it was made:** I vibe coded this. I had an original implementation, and Claude, an AI assistant, made it better.

## What it does

- Splits the city into 250 m squares and forecasts the incidents in each, up to six months past the latest police data
- Shows the forecast on a street map or in a table, by type of incident
- **My area:** choose your part of the city to see what is usually recorded there, with one prevention tip
- Compares a machine learning model with a simple 12-month average
- Has a demo login with a shared log, for invented entries only

## Does the machine learning work?

**Sometimes, by a little, so the site still recommends a simple average.** One month ahead, the best model won in 33 of 48 test months, but by only 0.4 points on average, which is within the margin of error. Three to five months ahead it did beat the average, by 0.2 to 0.4 points. At two and six it tied. The rules for each test were written before scoring ([one month](docs/improve_protocol.md), [further ahead](docs/ahead_protocol.md)).

**Does the time of year matter?** Not in a way the test could prove. Across 10 areas and 11 incident types, a simple seasonal average passed for none. Machine learning passed for two, with 2 to 3% less error, but the gain did not look seasonal. So My area shows the same figures every month ([rules](docs/seasonal_protocol.md), [results](reports/seasonal_results.md)).

The cleanest test is still to come: the map's forecasts for November 2026 to April 2027 were saved before police published those months. They are [scored here](reports/live_results.md) as each month comes out, under [rules fixed beforehand](docs/live_protocol.md).

![Yearly results for the model and the 12-month average, and the gap for each crime type tested](reports/history.png)

Read more: [one-page summary](reports/model_summary.md), [first test](reports/model_results.md), [108 older months](reports/history_results.md), [improved model](reports/improve_results.md), [further ahead](reports/ahead_results.md), [data quality](reports/data_quality.md).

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
