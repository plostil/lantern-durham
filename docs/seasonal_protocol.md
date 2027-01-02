# Protocol: what is different this month?

Written and committed before any method below was scored.

## Why

The site recommends the 12-month average, which gives the same figure for every month. It cannot say what is different about the month people are in. This test asks whether a seasonal method forecasts each area better than that average, and whether machine learning does better still.

## What is forecast

Recorded incidents of one type, in one area, in one month, two to six months after the latest published data. Police data arrives about two months late, so one month ahead is over before anyone can read it.

**Areas.** Each of the 812 squares belongs to the area of its nearest named place, as already shown on the site. The areas were drawn by geography, after looking at their sizes but not at any score.

| Area | Places |
|---|---|
| City centre | Market Place, the Cathedral, Elvet, Claypath |
| Viaduct and Crossgate | the Viaduct, Crossgate, the rail station |
| Neville's Cross and Crossgate Moor | Neville's Cross, Crossgate Moor |
| University science site and Shincliffe | the University science site, Houghall, Shincliffe, High Shincliffe |
| Gilesgate | Gilesgate, Gilesgate Moor, Sherburn Road, Old Durham |
| Belmont, Carrville and Dragonville | Belmont, Carrville, Dragonville, Sherburn House |
| Framwellgate Moor and Aykley Heads | Framwellgate Moor, Aykley Heads, the University Hospital, Lanchester Road |
| Newton Hall and Brasside | Newton Hall, Brasside |
| Arnison Centre and Pity Me | the Arnison Centre, Pity Me |
| Langley Moor, Meadowfield and Broompark | Langley Moor, Meadowfield, Browney, Broompark |

The Viaduct is new. OpenStreetMap places it at 54.7757, -1.5863.

**Types.** Eleven: every type except drugs and weapons, which partly reflect where police search, and "Other crime", which is too mixed to give advice on.

## The methods

Every method sees only months published when the forecast is made, in training and as inputs.

1. **Average:** the 12 latest published months.
2. **Simple seasonal:** that average times a ratio for the type and month of the year. The ratio compares past counts in that month of the year with the 12-month averages known the same number of months before. It is pulled towards 1 by adding the same number of incidents to both sides, so a type with few incidents moves little.
3. **Machine learning:** gradient-boosted trees with a Poisson loss. They learn the ratio of the count to the 12-month average, weighted by that average, and the forecast is the average times that ratio. They train on the ten areas and on square tiles covering the rest of the county. Inputs are the type, the month of the year, the number of months ahead, the size of the averages, the recent trend, and past seasonal ratios for the county, the city and the place itself.

An area with no incidents of a type in its latest 12 months gets a forecast of zero from every method.

## Choosing the settings

On November 2016 to October 2022, 72 months, and nothing later. Only these are tried:

- **Simple seasonal:** ratios from the whole county or from the city map only, with 10, 30, 100 or 300 incidents added. Eight versions.
- **Machine learning:** tiles of 1 km or 2 km, each with 60 trees of depth 3, 120 trees of depth 3, or 120 trees of depth 4. Six versions.

One version of each is chosen for all types together, by the lowest total deviance. If a simpler version is within 0.1% of the best, it is chosen: the city and county count as equally simple, more incidents added is simpler, and larger tiles and fewer, shallower trees are simpler. The chosen settings are added below and committed before the final test.

## Final test

- November 2022 to October 2026, 48 months, scored once.
- The measure is the Poisson deviance of the area counts, lower is better. For each type and month it is averaged over the ten areas and the five distances, two to six months ahead.
- For each type, one method is better than another only if it has the lower deviance in more than half of the months, 25 or more, and the interval for the average monthly gap is entirely above zero. The interval resamples blocks of 12 months in a row. It is widened from 95% to 99.5% because eleven types are tested, which gives eleven chances to be lucky.
- Simple seasonal replaces the average for a type only if it is better than the average. Machine learning is used for a type only if it is better than **both** others.
- Everything else keeps the simpler method. The result is published whichever method wins.

## What the site may say

- "Higher than usual" or "lower than usual" only if the forecast is at least 15% above or below the 12-month average, and only for types where a seasonal method or machine learning passed.
- Otherwise "about the same as usual".
- Counts of recorded incidents, never the risk to a person. Areas are not ranked.

## Known limits

- The final months have been used in earlier tests of other methods, so they are not unseen. The clean test is the saved forecast, scored as the police publish each month.
- City-wide monthly averages for the last three years were looked at before these rules were written. Burglary averaged 16 in July and 34 in November, and bicycle theft 1 and 13. Those years are inside the final test, and they are why this was tried.
- The pandemic changed the usual seasons in 2020 and 2021. Those months are kept.
- The police moved their map points in July 2022, which can shift incidents between neighbouring areas.
- Ten areas and eleven types give small counts. A type can have a real season and still fail this test.

## The chosen settings, recorded before the final test

Mean deviance on the 72 search months, lower is better. The 12-month average scored 1.8288.

| Simple seasonal, incidents added | City ratios | County ratios |
|---|---|---|
| 300 | **1.8234** | 1.8638 |
| 100 | 1.8506 | 1.8817 |
| 30 | 1.8995 | 1.8948 |
| 10 | 1.9444 | 1.9014 |

| Machine learning, trees | 2 km tiles | 1 km tiles |
|---|---|---|
| 60, depth 3 | 1.8005 | **1.7978** |
| 120, depth 3 | 1.8039 | 1.8014 |
| 120, depth 4 | 1.8052 | 1.8039 |

Chosen: city ratios with 300 incidents added, and 60 trees of depth 3 on 1 km tiles. No simpler version was within 0.1% of either. The code is in [`src/lantern/seasonal.py`](../src/lantern/seasonal.py).
