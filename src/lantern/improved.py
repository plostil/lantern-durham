"""A better model: gradient-boosted trees trained on the whole force area. Follows docs/improve_protocol.md."""
import json

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

from .config import (CRIME_TYPES, HISTORY, HISTORY_FIRST, KX, KY, LAT0, LON0, NX, NY, POLICE_LED, REPORTS, SIDE)
from .evaluate import block_interval, flagged, slots
from .loader import month_range, raw_files, read_raw

NAME, SIMPLE = "Trees trained on the whole county", "Fading average"
AVERAGE = "12-month average"
LAST = "2026-10"
SEARCH, FINAL = ("2016-11", "2022-10"), ("2022-11", "2026-10")
TYPES = [t for t in CRIME_TYPES if t not in POLICE_LED]
HALF_LIVES = (1.5, 3, 6, 9, 18, 36)
FEWEST = 12   # a square outside the map is used for training once it has this many earlier incidents
START = 12    # months of history before the first training example
# The county in the same 250 m squares as the map, which sits inside it.
WEST, NORTH, WIDE, HIGH = 260, 140, 460, 420
INPUTS = [f"Fading average, half-life {h:g} months" for h in HALF_LIVES] + [
    "Last month", "Last 12 months", "All earlier months", "Nearby, half-life 3", "Nearby, half-life 9", "Nearby, half-life 36",
    *TYPES, "This time of year", "Ups and downs", "Months since the last incident"]


def county(files, months):
    """Months x squares x types for the whole county, and the position of each map square in it."""
    raw = read_raw(files)
    published = [c for c in raw.columns if c != "file_month"]
    lon, lat = (pd.to_numeric(raw[c], errors="coerce") for c in ("Longitude", "Latitude"))
    x = np.floor((lon - LON0) * KX / SIDE) + WEST
    y = np.floor((LAT0 - lat) * KY / SIDE) + NORTH
    keep = (raw["Crime type"].isin(TYPES) & x.between(0, WIDE - 1) & y.between(0, HIGH - 1)
            & ~(raw["Crime ID"].ne("") & raw.duplicated(published)))
    m = raw["file_month"].map({v: i for i, v in enumerate(months)})[keep].to_numpy(int)
    t = raw["Crime type"].map({v: i for i, v in enumerate(TYPES)})[keep].to_numpy(int)
    c = (y * WIDE + x)[keep].to_numpy(int)
    cube = np.zeros((len(months), WIDE * HIGH, len(TYPES)), np.float32)
    np.add.at(cube, (m, c, t), 1)
    return cube


def map_squares():
    return ((np.arange(NY)[:, None] + NORTH) * WIDE + np.arange(NX) + WEST).ravel()


def nearby(v):
    g = np.pad(v.reshape(HIGH, WIDE), 1)
    return (sum(np.roll(g, (j, i), (0, 1)) for j in (-1, 0, 1) for i in (-1, 0, 1) if i or j)[1:-1, 1:-1] / 8).ravel()


def fading(counts, half_life):
    """Average of all months, each counting half as much as one `half_life` months later."""
    w = 0.5 ** (np.arange(len(counts))[::-1] / half_life)
    return np.tensordot(w, counts, 1) / w.sum()


def inputs(cube, keep):
    """Inputs for the month after the last one in `cube`, for the squares in `keep`. Sees nothing later."""
    total = cube.sum(axis=2, dtype=float)
    n, mine = len(total), total[:, keep]
    fade = {h: fading(total, h) for h in HALF_LIVES}
    same = np.arange(n) % 12 == n % 12
    w = 0.5 ** (np.arange(n)[::-1] / 12)
    middle = np.tensordot(w, mine, 1) / w.sum()
    some = mine > 0
    return np.column_stack(
        [fade[h][keep] for h in HALF_LIVES] + [mine[-1], mine[-12:].mean(axis=0), mine.mean(axis=0)]
        + [nearby(fade[h])[keep] for h in (3, 9, 36)] + [*fading(cube[:, keep], 12).T]
        + [(mine[same].sum(axis=0) + 3 * mine.mean(axis=0)) / (same.sum() + 3),
           np.tensordot(w, (mine - middle) ** 2, 1) / w.sum(),
           np.where(some.any(axis=0), some[::-1].argmax(axis=0), n)]).round(8).astype(np.float32)


def model():
    return HistGradientBoostingRegressor(loss="poisson", max_iter=120, learning_rate=0.05, max_depth=4, min_samples_leaf=200,
                                         l2_regularization=20, early_stopping=False, random_state=0)


def examples(cube, t):
    """(inputs, counts that followed) for month t, using squares chosen from earlier months only."""
    enough = cube[:t].sum(axis=(0, 2)) >= FEWEST
    enough[map_squares()] = True
    keep = np.flatnonzero(enough)
    return inputs(cube[:t], keep), (cube[t, keep].sum(axis=1) if t < len(cube) else None)


def predict(prepared, here, t):
    X, y = (np.concatenate(v) for v in zip(*(prepared[s] for s in range(START, t))))
    with threadpool_limits(1):
        return model().fit(X, y).predict(here)


def forecasts(cube, first, last, jobs=3):
    """Forecast month indices first to last. Each model is trained on months before the one it forecasts."""
    squares = map_squares()
    prepared = dict(zip(range(START, last), Parallel(jobs, prefer="threads")(delayed(examples)(cube, t) for t in range(START, last))))
    test = range(first, last + 1)
    here = {t: inputs(cube[:t], squares) for t in test}
    return np.array(Parallel(jobs)(delayed(predict)({s: prepared[s] for s in range(START, t)}, here[t], t) for t in test))


def judge(ours, other):
    """The rule: more than half of the months won, and a 95% interval for the gap that is above zero."""
    gap = (ours - other).round(12)
    low, high = block_interval(gap)
    wins, losses, needed = int((gap > 0).sum()), int((gap < 0).sum()), len(gap) // 2 + 1
    result = "better" if wins >= needed and low > 0 else "worse" if losses >= needed and high < 0 else "tie"
    return {"wins": wins, "ties": len(gap) - wins - losses, "losses": losses, "months": len(gap), "needed": needed,
            "gap": round(float(gap.mean()), 6), "low": round(low, 6), "high": round(high, 6), "result": result}


def load():
    months = month_range(HISTORY_FIRST, LAST)
    files = {m: f for m, f in (raw_files(HISTORY) | raw_files()).items() if m in months}
    if sorted(files) != months:
        raise RuntimeError("Some months are missing. Run `python -m lantern history` first.")
    return months, files


def improve(period="search"):
    months, files = load()
    first, last = (months.index(m) for m in (SEARCH if period == "search" else FINAL))
    months = months[:last + 1]
    cube = county({m: files[m] for m in months}, months)  # later months are never read
    p = {NAME: forecasts(cube, first, last)}
    here = cube[:, map_squares()].sum(axis=2, dtype=float)
    p[SIMPLE] = np.array([fading(here[:t], 9) for t in range(first, last + 1)])
    p[AVERAGE] = np.array([here[t - 12:t].mean(axis=0) for t in range(first, last + 1)])
    k, actual = slots(here.shape[1]), here[first:last + 1]
    caught = {n: np.array([(flagged(np.round(v, 10), k) * a).sum() / a.sum() for v, a in zip(f, actual)]) for n, f in p.items()}
    out = {"from": months[first], "to": months[last], "share": {n: round(float(v.mean()), 6) for n, v in caught.items()},
           "against": {n: judge(caught[NAME], caught[n]) for n in (AVERAGE, SIMPLE)},
           "simple": judge(caught[SIMPLE], caught[AVERAGE]),
           "expected": {n: round(float(f.sum()), 1) for n, f in p.items()}, "recorded": float(actual.sum()),
           "monthly": {n: [round(float(x), 6) for x in v] for n, v in caught.items()}}
    (REPORTS / f"improve_{period}.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k != "monthly"}, indent=1))
    return 0


def ahead():
    """Forecast the first month the police have not published, so it can be scored later on unseen data."""
    months, files = load()
    month = str(pd.Period(LAST, "M") + 1)
    cube = county(files, months)
    here = cube[:, map_squares()].sum(axis=2, dtype=float)
    ours = forecasts(cube, len(months), len(months))[0]
    out = pd.DataFrame({"square": range(NX * NY), "model": ours.round(4), "average": here[-12:].mean(axis=0).round(4)})
    path = REPORTS / f"improve_forecast_{month}.csv"
    if path.exists():
        raise RuntimeError(f"{path.name} is already fixed. A forecast that can be rewritten proves nothing.")
    out.to_csv(path, index=False)
    print(f"{path.name}: model {ours.sum():.0f}, average {out['average'].sum():.0f} incidents expected.")
    return 0
