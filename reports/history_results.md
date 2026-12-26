# Retest on older data

Real recorded crime from data.police.uk, not sample data. Independent project, not a Durham Constabulary service. Counts are recorded incidents, not risk per person.

## Verdict

**The model and the 12-month average tie again, so use the average.** Over 108 months, November 2016 to October 2025, the model had 52 won, 6 tied, 50 lost. It needed 55 wins and an interval entirely above zero. The average gap was -0.08 percentage points, with a 95% interval of -0.24 to +0.10.

No machine learning model here had been scored on these months before. The [rules](../docs/history_protocol.md) were committed before the older files were downloaded, and nothing was tuned. The last 24 test months were already on hand from Phase 1 and were used for training in Phase 2, but not scored.

![Yearly results for the model and the 12-month average, and the gap for each crime type tested](history.png)

## Leads from Phase 2

| Crime type | Test incidents | 12-month average | Model | Won, tied, lost | Gap | 98.3% interval | Result under the rule |
| --- | ---: | ---: | ---: | --- | ---: | --- | --- |
| Other theft | 3,866 | 63.2% | 64.0% | 62, 11, 35 | +0.8 | +0.1 to +1.4 | Model better |
| Burglary | 2,514 | 44.7% | 48.1% | 66, 5, 37 | +3.4 | +1.9 to +5.8 | Model better |
| Other crime | 1,435 | 67.2% | 68.8% | 51, 23, 34 | +1.7 | +0.7 to +2.8 | Tie |

The model beat the 12-month average for other theft and burglary.

### Where does the gain come from?

| Crime type | Model's gap to the 12-month average | Same, without nearby squares | 98.3% interval |
| --- | ---: | ---: | --- |
| Other theft | +0.8 | -0.2 | -0.7 to +0.4 |
| Burglary | +3.4 | 0.0 | -0.9 to +0.9 |
| Other crime | +1.7 | -0.1 | -0.7 to +0.5 |

Two of the model's eight inputs describe neighbouring squares. The second column removes them. The gain disappears, so it depends on what happens nearby, which the 12-month average ignores.

### Is machine learning needed for it?

| Crime type | Average of all earlier months | Model | Model's gap | 98.3% interval |
| --- | ---: | ---: | ---: | --- |
| Other theft | 64.7% | 64.0% | -0.7 | -3.1 to +2.5 |
| Burglary | 49.0% | 48.1% | -0.9 | -2.5 to +2.2 |
| Other crime | 70.6% | 68.8% | -1.7 | -3.5 to +0.3 |

**Not shown.** A plain average of all earlier months scored slightly higher for other theft and burglary, within the margin of error. It gets there differently, by using a longer record of each square.

For all crime types together the longer average is the weaker one: the model led it by +1.2 points (+0.3 to +2.2). So no single simple method is best everywhere.

Both of these checks were added after the leads were scored, so they explain the result but are not part of the rules.

## All methods

| Method | Share caught | Month-to-month spread (SD) | Lowest | Highest | Active squares only | Expected against recorded |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 12-month average | 66.4% | 4.1 | 54.2% | 76.8% | 43.0% | -1.9% |
| Gradient-boosted trees | 66.3% | 4.0 | 54.7% | 77.0% | 42.8% | +2.6% |
| Poisson regression | 66.1% | 4.1 | 52.2% | 76.6% | 42.9% | +1.5% |
| All earlier months | 65.1% | 3.9 | 53.5% | 75.3% | 42.3% | -13.3% |
| Last month | 62.7% | 4.1 | 52.3% | 74.2% | 41.3% | -0.4% |
| Same month last year | 60.9% | 4.6 | 49.6% | 72.6% | 39.6% | -3.2% |

## By year

| Year | Months | 12-month average | Model | Gap | Months won |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2016 | 2 | 66.5% | 65.1% | -1.5 | 0 |
| 2017 | 12 | 68.4% | 68.4% | 0.0 | 4 |
| 2018 | 12 | 67.8% | 67.8% | -0.1 | 6 |
| 2019 | 12 | 67.8% | 67.7% | -0.1 | 6 |
| 2020 | 12 | 63.5% | 63.6% | +0.1 | 6 |
| 2021 | 12 | 62.7% | 62.6% | -0.1 | 7 |
| 2022 | 12 | 63.3% | 63.4% | +0.2 | 6 |
| 2023 | 12 | 65.2% | 65.4% | +0.2 | 7 |
| 2024 | 12 | 70.6% | 70.0% | -0.5 | 4 |
| 2025 | 10 | 68.3% | 68.1% | -0.2 | 6 |

## Without the map point change

The police moved their map points in July 2022. Leaving out July 2022 to June 2023, the model had 48 won, 4 tied, 44 lost over 96 months, with an average gap of -0.11 points (-0.28 to +0.10): tie.

## Limits

- Based on 65,682 incidents over 132 months. Drugs and weapons offences are left out.
- 2020 and 2021 include COVID-19 restrictions.
- More rows had no published location between 2014 and 2016 than later. They can't be mapped.
- Recorded crime depends on what people report and how it is recorded.

Police data: data.police.uk archives, under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). Checksums are in `history_manifest.json`.
