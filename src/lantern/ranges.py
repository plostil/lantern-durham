"""How far recorded counts have fallen from the 12-month average, following docs/ranges.md."""
import json

import numpy as np

from .config import REPORTS

BANDS = [1, 2, 4, 8, 16]  # lower edges, in incidents a month
SHARE = 0.8
FEWEST = 100


def pairs(counts, start):
    """The 12-month average and the count that followed, for every square in each month from `start`."""
    return (np.array([counts[t - 12:t].mean(axis=0) for t in range(start, len(counts))]).ravel(), counts[start:].ravel())


def band_of(average):
    return np.searchsorted(BANDS, average, side="right") - 1  # -1 below the first band


def learn(average, actual):
    """Per band, the low and high miss, in units of the square root of the average, that hold the middle 80% of months.

    Kept at full precision: the edge is often exactly a whole-number count, and rounding would push that count out.
    """
    band, tail, out = band_of(average), (1 - SHARE) / 2, []
    for i, edge in enumerate(BANDS):
        s = band == i
        if s.sum() < FEWEST:
            continue
        miss = (actual[s] - average[s]) / np.sqrt(average[s])
        low, high = np.quantile(miss, [tail, 1 - tail])
        out.append({"from": edge, "low": float(low), "high": float(high), "examples": int(s.sum())})
    return out


def limits(average, bands):
    """Whole-number range for each average, or -1 where there is no band to go by."""
    average = np.round(np.asarray(average, float) * 12) / 12  # undo any rounding of a 12-month average
    low, high = np.full(len(average), -1), np.full(len(average), -1)
    band = band_of(average)
    for b in bands:
        s = band == BANDS.index(b["from"])
        root = np.sqrt(average[s])
        low[s] = np.maximum(0, np.ceil(average[s] + b["low"] * root - 1e-9))
        high[s] = np.floor(average[s] + b["high"] * root + 1e-9)
    return low, high


def ranges():
    from . import history, phase2
    old_months, old, _, _ = history.load()
    months, counts, cube = phase2.load()
    start = len(months) - phase2.TEST_MONTHS
    if old_months[-1] >= months[start]:
        raise ValueError("The months used to set the ranges overlap the months used to check them.")
    types, check = {}, {}
    for t in ("all", *sorted(cube)):
        before = history.grid(old if t == "all" else old[old["crime_type"].eq(t)], old_months)
        bands = learn(*pairs(before, len(old_months) - history.TEST))
        if not bands:
            continue
        types[t] = bands
        average, actual = pairs(counts if t == "all" else cube[t], start)
        low, high = limits(average, bands)
        s = high >= 0
        check[t] = {"held": int(((actual >= low) & (actual <= high))[s].sum()), "forecasts": int(s.sum())}
    out = {"share": SHARE, "from": old_months[-history.TEST], "to": old_months[-1],
           "check": {"from": months[start], "to": months[-1], **check["all"], "types": check}, "types": types}
    (REPORTS / "ranges.json").write_text(json.dumps(out, indent=2) + "\n")
    held, total = check["all"].values()
    print(f"The ranges held {held} of {total} later counts ({held / total:.1%}); {SHARE:.0%} was the aim.")
    return 0
