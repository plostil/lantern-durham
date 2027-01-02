# What is different this month?

**Mostly nothing that could be proven. Simple seasonal averages passed for none of the 11 incident types. Machine learning (ML) passed for two, shoplifting and theft from the person, but its gain there seems to come from each area's recent history, not the time of year.**

The [rules](../docs/seasonal_protocol.md) were committed before any method was scored, and the final months were scored once: November 2022 to October 2026, 10 areas, two to six months ahead.

## Final test

"Error cut" is the fall in Poisson deviance against the 12-month average. Higher is better and a minus means worse. 25 of 48 months were needed, and an interval entirely above zero.

| Type | Recorded | Simple seasonal: error cut | Months won | ML: error cut | Months won | ML: 99.55% interval for the gap | Use |
|---|---|---|---|---|---|---|---|
| Anti-social behaviour | 4,308 | +7.6% | 30 | +9.6% | 37 | -0.083 to +0.502 | 12-month average |
| Bicycle theft | 278 | +1.5% | 32 | +2.0% | 31 | -0.025 to +0.086 | 12-month average |
| Burglary | 1,131 | -0.4% | 23 | +3.3% | 34 | -0.138 to +0.240 | 12-month average |
| Criminal damage and arson | 2,150 | -0.2% | 26 | +1.5% | 31 | -0.026 to +0.101 | 12-month average |
| Other theft | 1,520 | -0.1% | 22 | -0.5% | 22 | -0.040 to +0.043 | 12-month average |
| Public order | 2,396 | +0.9% | 28 | +2.6% | 31 | -0.158 to +0.180 | 12-month average |
| Robbery | 144 | +0.1% | 24 | -0.5% | 26 | -0.040 to +0.034 | 12-month average |
| Shoplifting | 4,150 | -0.5% | 19 | +2.8% | 29 | +0.058 to +0.188 | **ML** |
| Theft from the person | 150 | -0.0% | 27 | +2.4% | 37 | +0.006 to +0.041 | **ML** |
| Vehicle crime | 645 | -0.7% | 25 | +4.0% | 30 | -0.026 to +0.177 | 12-month average |
| Violence and sexual offences | 8,849 | +0.5% | 24 | -0.4% | 25 | -0.059 to +0.010 | 12-month average |

ML also had to beat simple seasonal, and did for the same two types only.

## How to read it

- **ML's two wins are small:** about 3% and 2% less error.
- **They don't look seasonal.** With an area's history held fixed, changing only the calendar month moves ML's forecast by about 5% either side of its yearly level for shoplifting, and 11% for theft from the person. On the search months, the same ML without an area's own history did worse than the 12-month average for both. Even where the site could say "higher" or "lower", it could not say "because it is January".
- **Theft from the person is rare:** 150 incidents in four years across 10 areas. A "lower" label there can mean 0.06 a month in place of 0.08.
- **Anti-social behaviour came closest to a season.** ML cut its error by 10% and won 37 of 48 months, and simple seasonal cut it by 8%, with a fall in winter and a rise in summer. The widened intervals still include zero, so neither passes. It is the best candidate for the clean test below.
- **Not passing is not proof of no season.** Counts per area are small, and the widened interval is strict.

## Would the labels have been right?

Forecasts in the final months that would have been called "higher" or "lower than usual". Each month is counted once for each of the five distances. This decides nothing.

| Type | Label | Labels | 12-month average | Recorded |
|---|---|---|---|---|
| Shoplifting | higher | 341 | 1,503 | 1,944 |
| Shoplifting | lower | 121 | 370 | 386 |
| Theft from the person | higher | 184 | 46 | 60 |
| Theft from the person | lower | 666 | 271 | 170 |

"Lower" was wrong for shoplifting: slightly more was recorded than usual.

## Settings

Chosen on November 2016 to October 2022. The figure is the error cut averaged over the 11 types.

| Method | Version | Error cut |
|---|---|---|
| Simple seasonal | k of 300, county | -0.05% |
| Simple seasonal | k of 300, city (chosen) | +0.49% |
| Simple seasonal | k of 100, county | -0.28% |
| Simple seasonal | k of 100, city | +0.09% |
| Simple seasonal | k of 30, county | -0.50% |
| Simple seasonal | k of 30, city | -0.75% |
| Simple seasonal | k of 10, county | -0.64% |
| Simple seasonal | k of 10, city | -1.62% |
| ML | 100 trees of depth 3, 2 km tiles, without local inputs | -0.43% |
| ML | 100 trees of depth 3, 1 km tiles, without local inputs | -0.27% |
| ML | 200 trees of depth 4, 2 km tiles, without local inputs | -1.25% |
| ML | 200 trees of depth 4, 1 km tiles, without local inputs | -1.53% |
| ML | 100 trees of depth 3, 2 km tiles, with local inputs | +1.29% |
| ML | 100 trees of depth 3, 1 km tiles, with local inputs (chosen) | +1.58% |
| ML | 200 trees of depth 4, 2 km tiles, with local inputs | +1.03% |
| ML | 200 trees of depth 4, 1 km tiles, with local inputs | +1.43% |

## What was saved

[`seasonal_forecast_from_2026-10.csv`](seasonal_forecast_from_2026-10.csv) holds all three methods' forecasts for December 2026 to April 2027, saved before the police published those months. The command that made it will not overwrite it. That is the clean test, because the final months here had been used in earlier tests, and some seasonal figures had been seen before the rules were written.

Repeat this with `python -m lantern seasonal search`, `final` and `save`, about five minutes in all, in a copy of the project with `seasonal.json` and the saved forecast removed.
