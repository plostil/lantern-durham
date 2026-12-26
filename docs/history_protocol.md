# Retest protocol: older data

Written and committed before the older files were downloaded. Only their names and sizes had been seen.

## Why

Phase 2 tested 12 months and found a tie. Twelve months is too few to detect a small difference. This retest uses months that no model here has been scored on.

## Data

Durham Constabulary street-level crime from the data.police.uk archives, November 2014 to October 2025, prepared exactly as in Phase 1. November 2025 to October 2026 are left out, because Phase 2 already scored them.

## Test

- Same eight inputs, model settings, square ranking and tie handling as Phase 2. Nothing is tuned.
- Test months: November 2016 to October 2025, 108 months. Each forecast is trained on all earlier months.
- Main measure: share of incidents in the 41 squares ranked highest.

## Decision rule

The model is better than the 12-month average only if both are true:

1. It wins more than half of the test months. Ties are not wins.
2. The 95% interval for the average monthly gap is entirely above zero. The interval resamples blocks of 12 months in a row, because nearby months are alike.

If the interval is entirely below zero and the model loses more than half of the months, the average is better. Anything else is a tie, and the simpler 12-month average is used.

## Leads from Phase 2

Phase 2 suggested the model may help with other theft, burglary and other crime. Apply the same rule to each, using 98.3% intervals because three are tested. No other crime type can be claimed as a finding.

## Reported for information only

- The other baselines and Poisson regression
- Results by year
- Results without the 12 months after police map points changed. The police refreshed them in 2022, which may move incidents between squares. The month of the change will be found from the coordinates, not from model scores.

## Data problems

Decide how to handle any missing or incomplete month before scoring, and record it below.
