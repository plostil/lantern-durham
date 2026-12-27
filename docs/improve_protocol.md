# Protocol: can machine learning beat the average?

Written and committed before any new model was scored.

## Why

Two tests found the trees and the 12-month average level. This is a planned attempt to build a better model, using real police and map data only. Trying many models and reporting the luckiest would prove nothing, so the search and the final test use different months.

## Data

Durham Constabulary street-level crime, November 2014 to October 2026, prepared as in Phase 1. Drugs and weapons offences stay out of the target, and out of the inputs. New inputs may come from the same police files or from OpenStreetMap. No personal, population or deprivation data is used as an input, and no data is invented.

## Search

- Months for the search: November 2016 to October 2022, 72 months. Any number of models may be compared here.
- Each forecast uses earlier months only.
- One model is chosen, by its average share of incidents in the 41 squares ranked highest. If two are within 0.1 points, the simpler one is chosen.
- Every idea tried is listed in the report, including those that failed.

## Final test

- Months for the final test: November 2022 to October 2026, 48 months. No new model is scored on them until one is chosen and committed. It is then scored once.
- The new model is better than the 12-month average only if it wins more than half of the months, 25 or more, and the 95% interval for the average monthly gap is entirely above zero. The interval resamples blocks of 12 months in a row.
- The same rule is applied against the best simple average found in the search, such as one with a longer or fading memory. Beating only the 12-month average would show that a better average helps, not that machine learning does, and will be reported that way.
- Anything else is a tie, and the site keeps the average.

## Known limit

Earlier models and averages have already been scored on the final months, and those results are published. New models have not, but the months are not completely unseen. The only fully clean test is on months the police have not published yet, starting with November 2026.
