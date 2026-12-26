# Model test results

Real recorded crime from data.police.uk, not sample data. Independent project, not a Durham Constabulary service. Counts are recorded incidents, not risk per person.

## Verdict

**Use the 12-month average.** The machine learning model beat the 12-month average in 5 of 12 test months (5 won, 1 tied, 6 lost). The rule, fixed before testing, needed 7. The average gap was 0.0 percentage points, with a 95% interval of -0.5 to +0.5, so the two are too close to separate.

The prototype's own JavaScript version of the model, given the same inputs and months, had 7 won, 1 tied, 4 lost (average gap +0.3 points). That would have passed the rule. The official result is the Python model named in the protocol. When small coding differences change the verdict, neither version is clearly better than the average.

![Average result by method, and monthly gap between the model and the average](backtest.png)

## Method

Each of the 12 test months was forecast by a model trained on earlier months only. The rules are in [the protocol](../docs/phase2_protocol.md), committed before any model was scored. One numerical correction was made afterwards. It is recorded there with the results before and after, and did not change the verdict.

## Average results

| Method | Share caught | Month-to-month spread (SD) | Lowest | Highest | Active squares only | Poisson deviance |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All earlier months | 69.9% | 2.4 | 65.0% | 74.2% | 48.4% | 0.427 |
| 12-month average | 69.7% | 2.4 | 64.2% | 73.9% | 47.9% | 0.447 |
| Gradient-boosted trees | 69.7% | 2.2 | 65.2% | 73.3% | 47.4% | 0.479 |
| Poisson regression | 69.6% | 2.0 | 65.2% | 73.5% | 48.1% | 0.830 |
| Last month | 66.8% | 2.3 | 62.3% | 69.6% | 46.8% | 1.414 |
| Same month last year | 65.5% | 2.9 | 60.3% | 71.9% | 44.9% | 1.528 |

Share caught: incidents that fell in the 41 squares ranked highest. Picking squares at random would catch about 5%. Picking them with hindsight would catch 76.0%, so no method could do better than that. Lower deviance is better; it depends on how forecasts of exactly zero are treated (here, as 0.001), so the share caught is the fairer guide.

## Month by month

| Month | All earlier months | 12-month average | Gradient-boosted trees | Poisson regression | Last month | Same month last year |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| November 2025 | 67.5% | 68.4% | 69.4% | 68.2% | 65.7% | 65.3% |
| December 2025 | 71.1% | 71.3% | 71.1% | 70.7% | 68.7% | 64.9% |
| January 2026 | 70.9% | 70.6% | 70.9% | 70.4% | 66.2% | 65.1% |
| February 2026 | 70.0% | 70.7% | 70.2% | 70.7% | 66.1% | 66.1% |
| March 2026 | 67.7% | 66.8% | 66.3% | 68.4% | 64.6% | 60.3% |
| April 2026 | 69.2% | 69.4% | 69.4% | 69.2% | 69.5% | 66.8% |
| May 2026 | 65.0% | 64.2% | 65.2% | 65.2% | 62.3% | 61.7% |
| June 2026 | 71.8% | 70.3% | 71.5% | 69.5% | 64.9% | 67.5% |
| July 2026 | 70.1% | 69.4% | 70.3% | 69.4% | 67.5% | 64.5% |
| August 2026 | 74.2% | 73.9% | 73.3% | 73.5% | 69.6% | 71.9% |
| September 2026 | 71.0% | 70.4% | 68.9% | 70.0% | 69.2% | 64.4% |
| October 2026 | 70.8% | 70.7% | 69.5% | 70.3% | 67.6% | 67.0% |

## Expected against recorded

| Method | Expected, all squares | Recorded | Difference | Expected, flagged squares | Recorded there | Difference |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All earlier months | 6,508 | 6,632 | -1.9% | 4,552 | 4,632 | -1.7% |
| 12-month average | 6,666 | 6,632 | +0.5% | 4,672 | 4,617 | +1.2% |
| Gradient-boosted trees | 6,784 | 6,632 | +2.3% | 4,649 | 4,616 | +0.7% |
| Poisson regression | 7,095 | 6,632 | +7.0% | 4,619 | 4,614 | +0.1% |
| Last month | 6,709 | 6,632 | +1.2% | 5,077 | 4,429 | +14.6% |
| Same month last year | 6,362 | 6,632 | -4.1% | 4,817 | 4,339 | +11.0% |

## By crime type

| Crime type | Test incidents | 12-month average | Model | Won | Tied | Lost | Reading |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Violence and sexual offences | 2,172 | 69.3% | 69.3% | 6 | 2 | 4 | Use the average |
| Anti-social behaviour | 1,192 | 65.0% | 65.0% | 6 | 0 | 6 | Use the average |
| Shoplifting | 1,132 | 99.2% | 99.2% | 1 | 7 | 4 | Too close to call |
| Public order | 575 | 72.4% | 71.4% | 6 | 1 | 5 | Use the average |
| Criminal damage and arson | 476 | 55.3% | 55.1% | 6 | 0 | 6 | Use the average |
| Other theft | 378 | 63.4% | 64.4% | 8 | 0 | 4 | Model ahead |
| Burglary | 235 | 41.1% | 41.2% | 7 | 1 | 4 | Model ahead |
| Other crime | 192 | 59.2% | 64.5% | 8 | 0 | 4 | Model ahead |
| Vehicle crime | 151 | 31.7% | 28.4% | 6 | 1 | 5 | Use the average |
| Robbery | 61 | 73.9% | 77.3% | 4 | 4 | 4 | Too few incidents |
| Bicycle theft | 40 | 51.3% | 67.5% | 5 | 2 | 3 | Too few incidents |
| Theft from the person | 28 | 52.1% | 56.5% | 2 | 3 | 6 | Too few incidents |

Months with no incidents of a type are left out, so some rows add up to fewer than 12. Types with fewer than 100 test incidents are marked as too few. "Model ahead" means it won at least 7 months and had the higher average; "too close to call" means those two disagree. With 9 types tested at once, some will look good by chance, so these are leads to test on new months, not proof.

## What the model relies on

| Input | Points lost when shuffled |
| --- | ---: |
| Last 12 months | 57.5 |
| Last 3 months | 2.0 |
| Same month last year | 0.1 |
| Last month | 0.1 |
| Nearby, 12 months | 0.1 |
| Time of year | 0.0 |
| City-wide level | 0.0 |
| Nearby, 3 months | -0.1 |

Each input was shuffled between squares in the test months. Time of year and city-wide level are the same for every square, so they can change the expected totals but this test can't detect that.

## Deprivation

| Neighbourhood group | Method | Active squares | Share of flagged squares | Share of incidents | Expected / recorded |
| --- | --- | ---: | ---: | ---: | ---: |
| Most deprived 30% | 12-month average | 18 | 18.3% | 8.7% | 1.07 |
| Most deprived 30% | Gradient-boosted trees | 18 | 17.5% | 8.7% | 0.99 |
| Middle 40% | 12-month average | 71 | 37.6% | 47.1% | 0.97 |
| Middle 40% | Gradient-boosted trees | 71 | 38.3% | 47.1% | 0.94 |
| Least deprived 30% | 12-month average | 167 | 44.1% | 44.2% | 1.03 |
| Least deprived 30% | Gradient-boosted trees | 167 | 44.2% | 44.2% | 1.11 |

| Neighbourhood group | Method | Squares flagged a month | Among the busiest 41 that month | Among the busiest 41 over the year | Flags that were right |
| --- | --- | ---: | ---: | ---: | ---: |
| Most deprived 30% | 12-month average | 7.5 | 5.5 | 7.0 | 60% |
| Most deprived 30% | Gradient-boosted trees | 7.2 | 5.5 | 7.0 | 59% |
| Middle 40% | 12-month average | 15.4 | 16.8 | 18.0 | 74% |
| Middle 40% | Gradient-boosted trees | 15.7 | 16.8 | 18.0 | 74% |
| Least deprived 30% | 12-month average | 18.1 | 18.7 | 16.0 | 75% |
| Least deprived 30% | Gradient-boosted trees | 18.1 | 18.7 | 16.0 | 75% |

The second table was added after seeing the first, because one very busy square and one moderately busy square each count as one flag. It is not part of the protocol.

Groups use national deciles from the English Indices of Deprivation 2025. Each square takes the neighbourhood of most of its incidents. An expected / recorded figure above 1 means the group was over-forecast.

With the recommended method, the most deprived group holds 18.3% of flagged squares but 8.7% of recorded incidents. About 7.5 of its squares are flagged each month. Of the 41 squares that turned out busiest, 5.5 a month were in this group, and 7 over the whole year. A flag there was right 60% of the time, against 75% elsewhere. So poorer areas are flagged more often than a single month's incidents explain. Expected incidents were 1.07 times the recorded number there, against 1.03 in the least deprived group. This can't show whether recording itself is uneven, and the deprivation index partly uses police-recorded crime.

Police data: data.police.uk. Deprivation data: Ministry of Housing, Communities and Local Government. Both contain public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
