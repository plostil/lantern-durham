# Protocol: scoring the saved forecasts

Written and committed before the police published any month that is scored. On 2 January 2027 the latest month on data.police.uk was October 2026.

## Why

Every earlier test used months that had already happened. The forecasts for November 2026 to April 2027 were saved before police published those months, so they are a fully clean test. These rules stop the scoring from being chosen after the answers are known.

## What is scored

- The forecasts for all types together in [`ahead_forecast_from_2026-10.csv`](../reports/ahead_forecast_from_2026-10.csv): the improved model and the 12-month average, one to six months ahead. Drugs and weapons stay out.
- The corrections and ranges in `reports/ahead.json`, worked out from earlier months.
- The checksums of both files are written in `src/lantern/live.py`. If either file changes, scoring stops.

Single types are not scored. Most have too few incidents in one month. The [seasonal forecasts](seasonal_protocol.md) by area and type were saved separately and are not scored here.

## How

- Each month is scored once, from the first file the police publish for it. The file's checksum is kept with the score. Later corrections by the police do not change it.
- Police files are prepared as in the earlier tests.
- The main measure is unchanged: the share of incidents in the 41 squares ranked highest.
- Also reported: incidents forecast against recorded, and how many counts fell inside the likely range. The aim for the range is 80%.
- If a file has fewer than half the incidents the average expected, it is treated as incomplete. It is not scored until the police replace it. This is the only reason a published month may be left out.
- Every scored month is reported, whoever wins.

## What it can show

Six months cannot settle which method is better. In earlier tests the gap was under half a point, far smaller than the swing from one month to the next. So the results are a tally, with no winner named, and **they cannot change the site's recommendation**. They can show a fault: a model that loses every month, counts that are far out, or ranges that do not hold.
