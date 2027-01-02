# Protocol: what is different this month?

Written and committed before any method below was scored.

## Why

The site recommends the 12-month average, which gives the same figure for every month ahead. It can't say that burglary tends to rise in winter. This test asks whether the time of year helps for each incident type, and whether machine learning (ML) adds anything to a simple seasonal average.

## What is forecast

Recorded incidents per month, for each area and type, two to six months after the latest published month. Police data arrives about two months late, so nearer forecasts would be over before anyone read them.

**Types, 11:** anti-social behaviour, bicycle theft, burglary, criminal damage and arson, other theft, public order, robbery, shoplifting, theft from the person, vehicle crime, violence and sexual offences. Drugs and weapons are left out because they partly reflect where police search. "Other crime" is left out because no advice fits it.

**Areas, 10:** each 250 m square joins the area of the named place nearest to its centre.

| Area | Places |
|---|---|
| City centre | Market Place, the Cathedral, Elvet, Claypath |
| Viaduct and Crossgate | the Viaduct, Crossgate, the rail station |
| Neville's Cross and Crossgate Moor | Neville's Cross, Crossgate Moor |
| Science site and Shincliffe | the University science site, Houghall, Shincliffe, High Shincliffe, Old Durham |
| Gilesgate | Gilesgate, Gilesgate Moor |
| Sherburn Road and Dragonville | Sherburn Road, Dragonville, Sherburn House |
| Belmont and Carrville | Belmont, Carrville |
| Newton Hall and Pity Me | Newton Hall, Pity Me, the Arnison Centre, Brasside |
| Framwellgate Moor and Aykley Heads | Framwellgate Moor, Aykley Heads, the University Hospital, Lanchester Road |
| Langley Moor and Meadowfield | Langley Moor, Meadowfield, Browney, Broompark |

The Viaduct is a new place, at -1.5863, 54.7757, from OpenStreetMap node 8211258790.

## The methods, simplest first

1. **12-month average** of the area and type, from the latest 12 published months.
2. **Simple seasonal:** that average times a ratio for the type and the month of the year. The ratio is (C + k) / (A + k). C is every earlier count of that type in that month of the year, and A is the sum of the averages of the 12 months centred on each of those months, with half weight on the two end months. Only centred averages already complete when the forecast is made are used. A larger k pulls the ratio harder towards 1, which means no season.
3. **ML:** gradient-boosted trees with a Poisson loss, trained on square tiles across the whole county. They learn the ratio of the count to the 12-month average, weighted by that average, and the forecast is the learned ratio times the area's own average. One model covers all types and distances. Inputs: type, month of the year, months ahead, the size of the average, the type's county seasonal ratio (k of 30), and three local inputs: the place's own seasonal ratio (k of 10), its latest three months against its 12-month average, and that average against the 12 months before. Training uses tiles and types averaging at least 0.25 incidents a month. The model is trained again every third month.

Every method sees only months published when the forecast would have been made. This covers training, ratios and inputs.

## Choosing the settings

On November 2016 to October 2022, 72 months. Nothing is scored on later months until the settings are chosen and committed.

- Simple seasonal: ratios from the whole county or the city map only; k of 10, 30, 100 or 300 incidents. Eight versions.
- ML: tiles of 1 km or 2 km; 100 trees of depth 3 or 200 of depth 4; with or without the three local inputs. Eight versions. Other settings are fixed at a learning rate of 0.05, at least 200 examples in a leaf and L2 of 20.

The measure for choosing is the cut in Poisson deviance against the 12-month average, in percent, averaged over the 11 types with equal weight. The best version is chosen. If others are within 0.1 percentage points of it, the simplest of them is used: for the seasonal average, the larger k, then the county; for ML, without local inputs, then fewer trees, then larger tiles. All 16 results are published.

## Final test

On November 2022 to October 2026, 48 months, scored once.

- **Measure:** mean Poisson deviance of the area counts, for each type and month, pooled over the 10 areas and the five distances. Lower is better. Forecasts are floored at 0.001.
- **Rule, for each type:** a method replaces a simpler one only if it wins more than half of the months, 25 or more, and the interval for the average monthly gap is entirely above zero. The interval resamples blocks of 12 months in a row, 100,000 times.
- **Eleven types give 11 chances to be lucky,** so the interval is widened from 95% to 99.55% (100 - 5/11).
- ML is used for a type only if it beats **both** other methods. Otherwise simple seasonal is used if it beats the 12-month average. Otherwise the 12-month average stays.

The result is published as it is, including if ML does not win.

## Wording on the site

A type is called "higher than usual" or "lower than usual" only if a seasonal method passed for that type and its forecast is at least 15% from the 12-month average. Everything else is "about the same as usual". "Usual" means the 12-month average. How often these labels pointed the right way in the final months is reported, but decides nothing.

## Known limits

- The final months are not unseen. Other methods were scored on them in earlier tests, and those results are published.
- Before these rules were written, monthly city averages for the latest three years had been looked at. Burglary ran at 16 in July and 34 in November, and bicycle theft between 1 and 13. That prompted this test, and those years are inside the final months, so a pass for those two types is weaker evidence than it looks.
- The areas were drawn after looking at total incidents by place and type over the search months, so that none is nearly empty. No monthly pattern or forecast was looked at.
- The search months include the 2020 and 2021 lockdowns, which distort the seasons learned from them.
- Student numbers change between term and holidays. These are counts, not anyone's personal risk.
- The five distances share the same months and are not separate evidence, so they are pooled.
- The clean test is the forecast for December 2026 to April 2027, saved before the police publish those months.
