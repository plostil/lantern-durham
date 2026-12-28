# Protocol: forecasting more than one month ahead

Written and committed before any forecast further ahead than one month was scored.

## Why

Police publish each month about two months late. Data to October 2026 gives a one-month forecast for November, which is over by the time anyone reads it. To show the month people are living in, the forecast has to reach further ahead.

## What is forecast

From the same data, the months two to six ahead: December 2026 to April 2027. The one-month forecast for November 2026 stays as it was saved.

## The methods

- **Average:** the 12 latest published months, the same figure for every month ahead.
- **Model, all types together:** the improved model of [improve_protocol.md](improve_protocol.md), with the same settings, inputs and training squares. One model is trained for each distance, on pairs of what was known in a month and the count that many months later. The one input that describes the time of year is moved to the month being forecast. Nothing is tuned.
- **Model, single types:** the first version of the model, extended the same way.

## Test

- All types together: November 2022 to October 2026, 48 months, at each distance. A forecast for a month uses only data published by then, so at six months ahead it stops six months before.
- Single types: the latest 12 months, as in Phase 2.
- The measure is the share of incidents in the 41 squares ranked highest, as before.
- At each distance the model is better than the average only if it wins 25 or more of 48 months and the 95% interval for the average gap is entirely above zero.
- The site has one recommendation for all months. It changes to the model only if the model is better, by that rule, at every distance from two to six months. Five distances give five chances to be lucky, so one good result among them is not enough.

## Correcting the model's counts

The model's counts run low for the busiest squares, which was found after its final test. A correction is worked out from its past forecasts: they are grouped by size, and each group is scaled to what was then recorded, smoothly between groups. It must keep every square in the same order, so it changes no ranking and no test score. It is set on the first 24 test months and checked on the last 24, then set again on all 48 for the figures on the site. If the check shows it does not bring the busiest squares closer to 100 forecast for every 100 recorded, it is not used.

## Ranges

Set for each distance by the method in [ranges.md](ranges.md), on the 108 older months, and checked on the latest 12.

## Known limits

These 48 months have been scored before at one month ahead, by this model and others. They are new at two to six months ahead, but not unseen. The clean test is the saved forecast, scored as the police publish each month.
