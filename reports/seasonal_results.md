# Can we say what is different this month?

**Mostly not.** Forecasting each area two to six months ahead, the simple seasonal method beat the 12-month average for none of the eleven types. Machine learning passed for one, theft from the person, which is too rare in Durham to be much use: 150 recorded in 48 months. By the [rules fixed beforehand](../docs/seasonal_protocol.md), the other ten types keep the average.

## Final test, November 2022 to October 2026

Scored once. Deviance measures how far forecasts were from the recorded counts, and lower is better. "Clear" means the method won 25 or more of 48 months and its interval was above zero.

| Type | Recorded | Average | Simple seasonal | Machine learning | Simple against average: won, lost | ML against average: won, lost | ML against simple: won, lost | Method kept |
|---|---|---|---|---|---|---|---|---|
| Anti-social behaviour | 4,308 | 2.779 | 2.586 | 2.616 | 27, 21 | 33, 15 | 27, 21 | 12-month average |
| Bicycle theft | 278 | 1.355 | 1.338 | 1.348 | 30, 18 | 31, 17 | 25, 23 | 12-month average |
| Burglary | 1,131 | 2.399 | 2.411 | 2.372 | 19, 29 | 34, 14 | 37, 11 (clear) | 12-month average |
| Criminal damage and arson | 2,150 | 1.492 | 1.504 | 1.485 | 23, 25 | 26, 22 | 31, 17 | 12-month average |
| Other theft | 1,520 | 1.248 | 1.258 | 1.250 | 19, 29 | 27, 21 | 29, 19 | 12-month average |
| Public order | 2,396 | 1.824 | 1.864 | 1.823 | 24, 24 | 30, 18 | 29, 19 | 12-month average |
| Robbery | 144 | 0.868 | 0.866 | 0.873 | 24, 24 | 23, 25 | 22, 26 | 12-month average |
| Shoplifting | 4,150 | 3.047 | 3.054 | 2.947 | 24, 24 | 29, 19 | 33, 15 | 12-month average |
| Theft from the person | 150 | 0.818 | 0.819 | 0.807 | 23, 25 | 28, 20 (clear) | 30, 18 (clear) | Machine learning |
| Vehicle crime | 645 | 1.629 | 1.646 | 1.604 | 20, 28 | 36, 12 (clear) | 33, 15 | 12-month average |
| Violence and sexual offences | 8,849 | 1.808 | 1.906 | 1.825 | 21, 27 | 22, 26 | 30, 18 | 12-month average |

Vehicle crime came closest to passing. Machine learning clearly beat the average, but its lead over the simple seasonal method was not clear, and the rules ask for both.

## All types together

This describes the result and decides nothing. The intervals are the usual 95%.

| | Months won, lost | Average gap | 95% interval |
|---|---|---|---|
| Machine learning against the average | 36, 12 | +0.029 | +0.005 to +0.044 |
| Machine learning against simple seasonal | 28, 20 | +0.027 | -0.004 to +0.068 |
| Simple seasonal against the average | 24, 24 | +0.001 | -0.032 to +0.019 |

Across all types, machine learning was ahead of the average by about 1.6%. It also sees the recent trend, so this lead is not proof that it has learned the seasons.

## What this does not show

It does not show that Durham has no seasons. The counts per area are small, and the interval was widened for eleven types, so a real but modest season can fail. The simple method was also held back by its settings: one amount of caution was chosen for all types together, and the search chose the most cautious one offered. That leaves rare types, such as bicycle theft, almost no room to move. Changing this now and scoring the same months again would not be a fair test.

## What was saved

[`seasonal_forecast_from_2026-10.csv`](seasonal_forecast_from_2026-10.csv) holds all three methods' forecasts for December 2026 to April 2027, saved before the police published those months. The command will not overwrite it. Under the rules, 543 of its 550 figures read "about the same as usual". The other seven say "lower", all for theft from the person in areas that average under half an incident a month.

The search is listed in the [rules](../docs/seasonal_protocol.md), and every monthly score is in [`seasonal.json`](seasonal.json). `python -m lantern seasonal search`, `final` and `save` made these files.
