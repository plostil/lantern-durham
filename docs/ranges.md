# Forecast ranges

The app shows a range beside the 12-month average, to say how far a real month tends to fall from it. The method is short enough to state in full.

1. Take the 108 older test months, November 2016 to October 2025. For every square and month, pair the average of the 12 months before with the count that followed.
2. Group the pairs by the size of the average: 1 to 2 incidents a month, 2 to 4, 4 to 8, 8 to 16, and 16 or more. Groups with fewer than 100 pairs are not used, and no range is given below 1 a month.
3. In each group, divide each miss by the square root of the average, then take the 10th and 90th percentiles. That gives a range meant to hold 8 months in 10.
4. Check the ranges on November 2025 to October 2026, which played no part in setting them. The results are in [`reports/ranges.json`](../reports/ranges.json), for all types together and for each type. The site quotes the figure for all types together. Some single types had few months to check and did worse.

`python -m lantern ranges` repeats this.

## Limits

- The ranges describe recorded counts, not the risk to a person.
- They come from many squares pooled by size. One square can be steadier or less steady than others its size.
- The groups and the 8-in-10 aim were chosen after looking at the check once, so the check is a fair guide but not a blind test.
- They assume the future is about as changeable as the past.
