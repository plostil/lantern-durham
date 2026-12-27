# Can machine learning beat the average?

**Not proven yet.** The improved model did better than the 12-month average in 33 of 48 months it had never been scored on, but the gap is small enough that chance can't be ruled out. By the [rules fixed beforehand](../docs/improve_protocol.md) that is a tie, so the site keeps the average.

| Share of incidents in the 41 squares ranked highest | Search months, 72 | Final test, 48 |
|---|---|---|
| Improved model | 66.1% | **68.6%** |
| 12-month average | 65.7% | 68.2% |
| Fading average, the best simple method in the search | 65.9% | 68.1% |

| Final test, November 2022 to October 2026 | Months won, tied, lost | Average gap | 95% interval | Result |
|---|---|---|---|---|
| Against the 12-month average | 33, 1, 14 (25 needed) | +0.39 points | -0.18 to +0.78 | Tie |
| Against the fading average | 30, 4, 14 (25 needed) | +0.52 points | -0.10 to +1.00 | Tie |

Better needed both a majority of months and an interval entirely above zero. The model met the first and narrowly missed the second. The interval method, fixed earlier, gives less weight to the first and last months. A version that corrects this also includes zero.

## What changed

The first model learned from the 812 squares on the map and eight inputs. The improved one is still gradient-boosted trees, but learns from every busy enough square in the county, and has 27 inputs. They include averages that fade over different time spans, each incident type and how much a square varies. All of it comes from published police records.

## Year by year

Worked out after the final test, to describe the result. It changes no decision.

| Months | Won, lost | Average gap |
|---|---|---|
| November 2022 to October 2023 | 11, 0 | +1.24 points |
| November 2023 to October 2024 | 6, 6 | +0.13 |
| November 2024 to October 2025 | 8, 4 | -0.17 |
| November 2025 to October 2026 | 8, 4 | +0.36 |

Most of the lead comes from the first year. The police had moved their map points in July 2022, and a possible reason is that the model adapted faster than a plain 12-month average. Since then the lead has been about 0.1 points.

## Its counts run low for the busiest squares

The score is about picking squares, not about how many incidents each will have. Forecast incidents for every 100 recorded, over the 48 months:

| Squares, by 12-month average | Recorded | Average | Improved model |
|---|---|---|---|
| 20 or more a month | 6,048 | 100 | **82** |
| 5 to 20 | 8,751 | 101 | 97 |
| 1 to 5 | 8,574 | 105 | 103 |
| Under 1 | 3,055 | 86 | 113 |

The model learns in small steps that pull extreme squares towards the rest. This was found after the final test, so the model has not been changed. It is another reason to use the average when the number itself matters.

## Why the gap is small

In the search months, even an average that looked at the 12 months after the forecast as well as the 12 before caught only 66.0%. Most of what any method misses is chance from month to month.

## Everything tried in the search

Average share caught over the 72 search months. The chosen model is within 0.1 points of the best score, measured from the top, and simpler than the blend that got it. These first versions chose their county training squares using later months, a small leak. It was removed before the chosen model was scored again (66.15%) and committed.

| Method | Share |
|---|---|
| Blend: county trees, corrected trees and regression, busier squares | 66.18% |
| Two to six models averaged, nine other blends | 66.01% to 66.13% |
| County trees, busier squares only | 66.12% |
| **County trees, every square (chosen)** | **66.11%** |
| County trees correcting the fading average | 66.08% to 66.10% |
| County Poisson regression | 66.02% to 66.03% |
| Map squares only: trees, corrected trees and regression, few or many inputs | 65.81% to 66.01% |
| Those six, each averaged with the fading average | 65.88% to 66.04% |
| Fading averages, half-lives 3 to 36 months | 65.59% to 65.91% |
| Fading averages with 3% or 10% of nearby squares | 65.71% to 65.85% |
| Plain averages of 6, 18, 24 and all months | 64.87% to 65.66% |
| 12-month average | 65.68% |

Four other tree settings, tried on every second month, all scored below the busier-squares version.

## What would settle it

Months nobody has seen. The model's [forecast for November 2026](improve_forecast_2026-11.csv) was saved before the police published that month, beside the average's. One month proves little, so the fair next step is to save a forecast each month and apply the same rule after a year or more.

Repeat this with `python -m lantern improve search` and `python -m lantern improve final`, about five minutes each. Changing the model and running the final test again would no longer be a fair test.
