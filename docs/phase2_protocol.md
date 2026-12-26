# Phase 2 test protocol

Written and committed before any model was scored on the real data, so the rules could not be chosen to suit the result.

## Question

Does machine learning pick next month's busiest squares better than a simple 12-month average?

## Data

Durham Constabulary records inside the map, November 2023 to October 2026. Drugs and weapons offences are left out.

## Methods

| Method | Role |
|---|---|
| 12-month average | The benchmark to beat |
| Last month; same month last year | Baselines |
| Average of all earlier months | Extra baseline: more history may be all that is needed |
| **Gradient-boosted trees, Poisson loss** | **The main model.** Same eight inputs and settings as the prototype: 70 trees, depth 3, learning rate 0.1, L2 penalty 5, at least 40 rows per leaf |
| Poisson regression on the same inputs | Simpler machine learning, for comparison only |

## Test

- Test months: the latest 12, November 2025 to October 2026.
- For each test month, train again using earlier months only, then forecast that month.
- No settings are tuned on the test months.

## Measures

1. **Main measure:** share of the month's incidents that fall in the 41 squares (5% of 812) a method ranks highest. Where squares tie at the cut-off, use the average result over all ways of breaking the tie.
2. The same share, using the top 5% of active squares only. A square is active if it had an incident in any month before the test month.
3. Expected against recorded incidents, and Poisson deviance.
4. Spread across the 12 months, not only the average.

## Decision rule

Use the main model only if it beats the 12-month average on the main measure in at least 7 of the 12 test months. A tie is not a win. Otherwise use the 12-month average and say so.

The other methods can't be chosen on this test, because picking the best of several on the same months would flatter it. They can only suggest what to test next.

## By crime type

Repeat for each type in the default forecast. Mark a type as having too few incidents if fewer than 100 were recorded across the 12 test months.

## Deprivation

Group squares by the deprivation of their neighbourhood. For each group, compare its share of flagged squares, its share of recorded incidents, and expected against recorded incidents. If poorer groups are over-forecast more than others, say so.

## Correction made after scoring

An independent check found rounding noise in the two "nearby" inputs. Averages that should have been equal differed at around the 16th decimal place, and the trees split on those differences. The code now adds whole numbers and divides once, so equal averages are exactly equal. The model, inputs, settings, test months and decision rule did not change.

| | Before | After |
|---|---|---|
| Months won, tied, lost | 6, 2, 4 | 5, 1, 6 |
| Average gap to the 12-month average | +0.11 points | -0.02 points |
| Decision | Use the 12-month average | Use the 12-month average |

One crime type changed its reading in a way that matters: criminal damage and arson looked like a lead for the model before the correction (9 won, 3 lost) and does not after it (6 won, 6 lost).
