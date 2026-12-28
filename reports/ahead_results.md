# Forecasting two to six months ahead

**The model beats the 12-month average three to five months ahead, by a small margin, and ties at two and six.** The [rules fixed beforehand](../docs/ahead_protocol.md) change the site's recommendation only if the model is better at every distance from two to six, so the site still recommends the average.

Police publish each month about two months late. These forecasts let the site show the month people are living in.

| Months ahead | Forecast on the site | Average | Model | Won, tied, lost | Average gap, points | 95% interval | Result |
|---|---|---|---|---|---|---|---|
| 1 | November 2026 | 68.2% | 68.6% | 33, 1, 14 | +0.39 | -0.18 to +0.78 | Tie |
| 2 | December 2026 | 68.0% | 68.0% | 22, 4, 22 | -0.04 | -0.34 to +0.18 | Tie |
| 3 | January 2027 | 67.8% | 68.0% | 28, 6, 14 | +0.25 | +0.09 to +0.43 | **Better** |
| 4 | February 2027 | 67.5% | 67.9% | 32, 4, 12 | +0.39 | +0.23 to +0.52 | **Better** |
| 5 | March 2027 | 67.3% | 67.7% | 33, 2, 13 | +0.41 | +0.19 to +0.60 | **Better** |
| 6 | April 2027 | 67.3% | 67.4% | 26, 3, 19 | +0.09 | -0.15 to +0.21 | Tie |

Shares are of incidents in the 41 squares ranked highest, over November 2022 to October 2026. One month ahead repeats the [published test](improve_results.md) and gives the same scores.

The gaps are under half a point. Five distances were tested, which gives five chances to be lucky, and neighbouring distances share most of their data, so three wins in a row are weaker evidence than they look. These months had also been scored before at one month ahead.

## Counts in the busiest squares

Forecast incidents for every 100 recorded, in squares that had averaged 20 or more a month. The correction was set on the first 24 test months and checked here on the last 24.

| Months ahead | Average | Model | Model, corrected |
|---|---|---|---|
| 1 | 102 | 81 | 95 |
| 2 | 101 | 78 | 91 |
| 3 | 101 | 76 | 92 |
| 4 | 100 | 75 | 92 |
| 5 | 99 | 75 | 95 |
| 6 | 99 | 75 | 94 |

The correction helps at every distance, so it is used. Corrected counts still run a little low. It never changes the order of the squares, so it changes no score.

## Ranges

Share of the latest 12 months' counts that fell inside the likely range. The aim is 80%.

| Months ahead | Held |
|---|---|
| 1 | 83% |
| 2 | 83% |
| 3 | 83% |
| 4 | 84% |
| 5 | 85% |
| 6 | 85% |

## False alarms by neighbourhood

Squares the average highlighted that were not among the 41 busiest, over the latest 12 months.

| Months ahead | Most deprived 30% | Least deprived 30% |
|---|---|---|
| 1 | 40% | 25% |
| 2 | 41% | 26% |
| 3 | 43% | 27% |
| 4 | 42% | 28% |
| 5 | 39% | 28% |
| 6 | 37% | 28% |

## Single incident types

Months won and lost out of 12 by the first version of the model. No type wins consistently, and 12 months is too few to prove a lead.

| Type | 2 ahead | 3 ahead | 4 ahead | 5 ahead | 6 ahead |
|---|---|---|---|---|---|
| Anti-social behaviour | 2, 10 | 2, 9 | 4, 8 | 2, 10 | 2, 10 |
| Burglary | 6, 4 | 9, 2 | 7, 4 | 5, 6 | 6, 5 |
| Criminal damage and arson | 4, 8 | 6, 6 | 4, 7 | 5, 7 | 3, 8 |
| Other crime | 8, 3 | 8, 3 | 6, 5 | 7, 4 | 5, 6 |
| Other theft | 6, 6 | 3, 9 | 3, 8 | 9, 3 | 4, 8 |
| Public order | 5, 7 | 5, 6 | 3, 9 | 2, 10 | 2, 10 |
| Shoplifting | 1, 6 | 0, 7 | 0, 7 | 1, 6 | 0, 8 |
| Vehicle crime | 5, 6 | 6, 5 | 6, 5 | 8, 4 | 3, 9 |
| Violence and sexual offences | 3, 8 | 2, 7 | 5, 5 | 5, 7 | 3, 8 |

## What was saved

[`ahead_forecast_from_2026-10.csv`](ahead_forecast_from_2026-10.csv) holds the forecasts for November 2026 to April 2027, before correction, saved before the police published those months. The command that made it will not overwrite it.

Repeat this with `python -m lantern improve further`, about seven minutes, after removing that file from a copy of the project. `improve describe` works out the extra figures the site shows.
