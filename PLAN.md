# Lantern Durham: build plan

## Goal

A web app to present to Durham Constabulary (England). It maps recorded crime, forecasts which 250 m squares will see the most incidents, up to six months past the latest police data, and suggests prevention steps for those places.

**Confirm first:** this plan assumes Durham, England. For Durham, North Carolina, the data source, map area, crime types, legal checks and emergency numbers all change.

## Where things stand

`index.html` is a working prototype in one file with no server.

| Part | Now | Limit |
|---|---|---|
| Data | Invented sample, or data.police.uk files loaded by hand | Never tested on a real download |
| Map | 28 x 29 grid of 250 m squares over 2013 ward outlines | No streets; landmark positions approximate |
| Model | Gradient-boosted trees, Poisson loss, written in JavaScript | About 1 point better than a 12-month average on sample data |
| Incident log | Saved in one browser | Not shared, no login |
| Safeguards | Places only; drugs and weapons left out by default | Not independently reviewed |

## Rules that must not change

1. Forecast places, never people. No names, ethnicity, age, income or home addresses in the data or model.
2. Leave drugs and weapons offences out of the default forecast. Those records partly reflect where police search.
3. Always show the model beside the 12-month average. If the model does not win, use the average and say so.
4. Label sample data as sample data on every screen that shows it.
5. Label busy squares by their counts ("highest counts"), and never "avoid" or "dangerous". This was "extra care" until December 2026, which read as a personal warning.
6. Show counts as counts. Do not call them risk per person without footfall or population data.
7. Do not use Durham Constabulary's name or crest as if the app were theirs.
8. Do not put real victim, suspect or witness details in the prototype.

## Suggested tools

- **Data and model:** Python, pandas, scikit-learn
- **Server:** FastAPI
- **Database:** PostgreSQL with PostGIS
- **Website:** TypeScript, React, MapLibre with OpenStreetMap data
- **Tests:** pytest and Playwright

Phases 1 and 2 need only Python. Add the rest when Phase 3 starts.

## Phase 1: real data

- [ ] Start a git repository and keep `index.html` in `prototype/`
- [ ] Download 36 months of Durham Constabulary street-level crime from https://data.police.uk/data/
- [ ] Keep the raw files unchanged and out of git
- [ ] Write a loader for month, longitude, latitude and crime type
- [ ] Report missing locations, duplicates, missing months and incidents outside the map
- [ ] Load the same files into the prototype and compare its totals with the loader's

**Done when:** one command builds a clean dataset, and both totals match.

Two limits to design around: the open data gives the month but not the day or time, and locations are moved to nearby map points for privacy. The app cannot forecast by hour or pinpoint an address from this data.

## Phase 2: is the model worth using?

- [ ] Build the baselines first: last month, 12-month average, same month last year
- [ ] Rebuild the model in Python with the prototype's inputs
- [ ] Test month by month over at least 12 months, training only on earlier months
- [ ] Measure the share of incidents caught in the top 5% of squares, and expected against actual counts
- [ ] Report the spread across months, not only the average
- [ ] Repeat by crime type, and mark types with too few incidents
- [ ] Compare flagged squares with area deprivation data, to see whether poorer areas are flagged more than their recorded incidents explain
- [ ] Write a one-page model summary with its limits

**Decision point:** if the model does not beat the 12-month average in most test months, use the average. The mapping and prevention parts still stand, and an honest result is a stronger pitch.

## Phase 3: a proper app

- [x] Server and database for incidents, forecasts and model versions
- [x] Street map with the forecast squares on top
- [x] Filters for crime type and month, plus a detail panel for each square
- [x] Shared incident log using invented entries only
- [x] Logins with separate public, officer and admin views
- [x] Record of who added, changed or removed each entry
- [x] Works on phones, with a keyboard and with a screen reader

**Done when:** two people can log in on different devices and see the same test incident.

## Phase 4: safer walking routes (optional)

Start only if Phase 2 gives useful results.

- [ ] Use OpenStreetMap walking paths
- [ ] Offer the shortest route beside one through fewer flagged squares, with the extra minutes
- [ ] Never promise that a route is safe
- [ ] Check that routes do not steer people away from whole neighbourhoods

## Phase 5: ready to present

- [x] Demo on real open data, with a saved copy that works offline
- [x] Five-minute walkthrough: problem, map, forecast, test results, safeguards
- [x] Short answers on bias, privacy, cost, and why not just use a hotspot map
- [x] Draft data protection and equality impact assessments for the force's specialists to review
- [x] A small, specific request, such as a feedback meeting with the analysis team

Expect to be asked about HART, Durham Constabulary's earlier custody risk tool, which was criticised over bias and its use of postcodes. The difference to explain: HART assessed individuals; this app looks only at places.

## Not in scope

Live police systems, facial recognition, scoring individuals, automatic patrol orders, and any use of real case records.

## First message for Claude Code

> Read PLAN.md and look through index.html. Do Phase 1 only. Before writing code, tell me what you will create and ask me anything you need. Follow "Rules that must not change" throughout. When finished, show me the data quality report and stop.
