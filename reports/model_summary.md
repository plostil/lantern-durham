# Model summary

Real recorded crime from data.police.uk, not sample data. Independent project, not a Durham Constabulary service. Counts are recorded incidents, not risk per person.

**What it does.** Ranks 812 squares, each 250 m wide, by the incidents expected in Durham City next month. It sees only a square, a month and past counts. It knows nothing about people.

**How it was tested.** Gradient-boosted trees were trained on earlier months only and tested on 12 later months, November 2025 to October 2026.

**Result.** **Use the 12-month average.** The machine learning model beat the 12-month average in 5 of 12 test months (5 won, 1 tied, 6 lost). The rule, fixed before testing, needed 7. The average gap was 0.0 percentage points, with a 95% interval of -0.5 to +0.5, so the two are too close to separate.

|  | 12-month average | Machine learning model |
| --- | ---: | ---: |
| Incidents caught in the top 5% of squares | 69.7% | 69.7% |
| Lowest and highest month | 64.2% to 73.9% | 65.2% to 73.3% |
| Expected against recorded, all squares | +0.5% | +2.3% |

The prototype's own JavaScript version of the model, given the same inputs and months, had 7 won, 1 tied, 4 lost (average gap +0.3 points). That would have passed the rule. The official result is the Python model named in the protocol. When small coding differences change the verdict, neither version is clearly better than the average.

**Why it is close.** Crime clusters in the same squares from month to month. The model relies mostly on one input, the last 12 months, which is the benchmark itself.

**Leads worth testing.** The model was ahead for other theft (+1.0 points), burglary (+0.1 points), other crime (+5.3 points). Several types were tested at once, so this needs checking on new months.

**Deprivation.** With the recommended method, the most deprived group holds 18.3% of flagged squares but 8.7% of recorded incidents. About 7.5 of its squares are flagged each month. Of the 41 squares that turned out busiest, 5.5 a month were in this group, and 7 over the whole year. A flag there was right 60% of the time, against 75% elsewhere. So poorer areas are flagged more often than a single month's incidents explain. Expected incidents were 1.07 times the recorded number there, against 1.03 in the least deprived group. This can't show whether recording itself is uneven, and the deprivation index partly uses police-recorded crime.

**Limits**

- Only 36 months of data, so the first test month had 12 months to train on.
- Monthly data with approximate locations: no forecast by day, hour or address.
- Recorded crime depends on what people report and how it is recorded.
- Drugs and weapons offences are left out, because they partly reflect where police search.
- British Transport Police records are not included.
- Not independently reviewed, and not ready for operational use.

**Use it for** prevention: lighting, design and support. **Do not use it** to judge, stop or search anyone.

Full figures: [model_results.md](model_results.md). Rules set in advance: [protocol](../docs/phase2_protocol.md).
