"""Does the time of year help, by area and type? Follows docs/seasonal_protocol.md."""
import json
from itertools import product

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

from . import improved as im
from .config import AREAS, N_CELLS, PLACES, POLICE_LED, REPORTS
from .evaluate import block_interval, deviance

AVERAGE, SIMPLE, ML = "12-month average", "Simple seasonal", "ML"
LEADS = (2, 3, 4, 5, 6)
LEFT_OUT = (*POLICE_LED, "Other crime")
TYPES = [t for t in im.TYPES if t not in LEFT_OUT]
LEVEL = 100 - 5 / len(TYPES)  # widened because each type is another chance to be lucky
DRAWS = 100_000
NOTABLE = 0.15
FEWEST = 0.25  # incidents a month that a tile and type must average to be used in training
REFIT = 3      # months between trainings
OUT = REPORTS / "seasonal.json"

# Versions compared on the search months, simplest first, so a near tie goes to the earlier one.
SIMPLE_VERSIONS = [{"k": k, "from": place} for k, place in product((300, 100, 30, 10), ("county", "city"))]
ML_VERSIONS = [{"local": local, "trees": trees, "depth": depth, "tile": tile}
               for local, (trees, depth), tile in product((False, True), ((100, 3), (200, 4)), (2, 1))]
NEAR_TIE = 0.1  # percentage points


def check_types(types):
    bad = [t for t in types if t in LEFT_OUT]
    if bad:
        raise ValueError(f"No seasonal forecast is made for {', '.join(bad)}.")
    return list(types)


def area_of_squares():
    """Area number of each map square, from its nearest named place."""
    from .release import nearest  # release reads this module's results, so it is imported only when needed
    area = {place: i for i, places in enumerate(AREAS.values()) for place in places}
    if sorted(p for places in AREAS.values() for p in places) != sorted(PLACES):
        raise ValueError("Each place must be in exactly one area.")
    return np.array([area[nearest(c)] for c in range(N_CELLS)])


def groups(cube, label, n):
    """Months x groups x types, adding up the squares that share a label. Squares labelled -1 are left out."""
    out = np.zeros((len(cube), n, cube.shape[2]))
    keep = label >= 0
    for m in range(len(cube)):
        np.add.at(out[m], label[keep], cube[m, keep])
    return out


def tiles(km):
    side = km * 4
    y, x = np.divmod(np.arange(im.WIDE * im.HIGH), im.WIDE)
    wide = -(-im.WIDE // side)
    return y // side * wide + x // side, wide * -(-im.HIGH // side)


def centred(counts):
    """Average of the 12 months centred on each month, half weight on the two end months. NaN where a month is missing."""
    out = np.full(counts.shape, np.nan)
    for s in range(6, len(counts) - 6):
        out[s] = (counts[s - 5:s + 6].sum(axis=0) + (counts[s - 6] + counts[s + 6]) / 2) / 12
    return out


def season_ratio(counts, middle, base, target, k):
    """Shrunken ratio for the target's month of the year. `middle` for month s needs month s + 6, so s stops at base - 7."""
    same = [s for s in range(6, base - 6) if s % 12 == target % 12]
    return (counts[same].sum(axis=0) + k) / (middle[same].sum(axis=0) + k)


def average(counts, base):
    return counts[base - 12:base].mean(axis=0)


def rows(units, county, base, lead, types):
    """Inputs for every unit and type, from months before `base`, and the 12-month average of each."""
    (counts, middle), (whole, whole_middle) = units, county
    target, mean = base + lead - 1, average(counts, base)
    n, t = mean.shape
    before = average(counts, base - 12) if base >= 24 else mean
    full = lambda v: np.broadcast_to(v, (n, t))
    X = np.stack([full(np.arange(t)), full(target % 12), full(lead), np.log(np.maximum(mean, 1e-3)),
                  full(season_ratio(whole, whole_middle, base, target, 30)),
                  season_ratio(counts, middle, base, target, 10),
                  (counts[base - 3:base].sum(axis=0) + 3) / (3 * mean + 3),
                  (12 * mean + 3) / (12 * before + 3)], axis=-1)
    return X.reshape(n * t, -1).astype(np.float32), mean.ravel()


SHARED, LOCAL = 5, 8  # the first five inputs are shared by every place, the last three are local


def examples(units, county, last, types):
    """Training rows for every target month before index `last`, each tagged with the month it describes."""
    X, y, w, when = [], [], [], []
    for target in range(13, last):
        for lead in LEADS:
            base = target - lead + 1
            if base < 12:
                continue
            x, mean = rows(units, county, base, lead, types)
            keep = mean >= FEWEST
            X.append(x[keep]); w.append(mean[keep])
            y.append(units[0][target].ravel()[keep] / mean[keep])
            when.append(np.full(keep.sum(), target, np.int16))
    return tuple(np.concatenate(v) for v in (X, y, w, when))


def learn_and_predict(train, here, base, version):
    """Train on target months before `base`, then forecast the ratio for each set of inputs in `here`."""
    X, y, w, when = train
    use, columns = when < base, slice(0, LOCAL if version["local"] else SHARED)
    model = HistGradientBoostingRegressor(
        loss="poisson", learning_rate=0.05, max_iter=version["trees"], max_depth=version["depth"], min_samples_leaf=200,
        l2_regularization=20, categorical_features=[0, 1], early_stopping=False, random_state=0)
    with threadpool_limits(1):
        model.fit(X[use, columns], y[use], sample_weight=w[use])
        return [model.predict(x[:, columns]) for x in here]


class Data:
    """Counts up to one last month, added up by area, by tile and for the whole county."""

    def __init__(self, cube, types=TYPES):
        self.types = check_types(types)
        cube = cube[:, :, [im.TYPES.index(t) for t in self.types]]
        label = np.full(im.WIDE * im.HIGH, -1)
        label[im.map_squares()] = area_of_squares()
        self.cube, self.n = cube, len(cube)
        both = lambda v: (v, centred(v))
        self.areas = both(groups(cube, label, len(AREAS)))
        self.county = both(cube.sum(axis=1, dtype=float))
        self.city = both(self.areas[0].sum(axis=1))

    def tiles(self, km):
        v = groups(self.cube, *tiles(km))
        v = v[:, v.sum(axis=(0, 2)) > 0]
        return v, centred(v)


def pairs(targets):
    return [(t, h) for t in targets for h in LEADS]


def average_forecast(d, targets):
    """Targets x leads x areas x types, as are all forecasts here."""
    return np.array([[average(d.areas[0], t - h + 1) for h in LEADS] for t in targets])


def simple_forecast(d, targets, version):
    source = d.county if version["from"] == "county" else d.city
    return np.array([[average(d.areas[0], t - h + 1) * season_ratio(*source, t - h + 1, t, version["k"]) for h in LEADS] for t in targets])


def ml_forecasts(d, targets, versions, jobs=4):
    """One forecast per version. Trained again every REFIT months, always on months before the earliest base it serves."""
    bases = sorted({t - h + 1 for t, h in pairs(targets)})
    fits = bases[::REFIT]
    serves = {f: [(t, h) for t, h in pairs(targets) if f <= t - h + 1 < f + REFIT] for f in fits}
    inputs = {(t, h): rows(d.areas, d.county, t - h + 1, h, d.types) for t, h in pairs(targets)}
    train = {km: examples(d.tiles(km), d.county, fits[-1], d.types) for km in sorted({v["tile"] for v in versions})}
    todo = [(i, f) for i in range(len(versions)) for f in fits]
    done = Parallel(jobs)(delayed(learn_and_predict)(train[versions[i]["tile"]], [inputs[p][0] for p in serves[f]], f, versions[i])
                          for i, f in todo)
    out = np.zeros((len(versions), len(targets), len(LEADS), *d.areas[0].shape[1:]))
    for (i, f), ratios in zip(todo, done):
        for (t, h), r in zip(serves[f], ratios):
            out[i, t - targets[0], LEADS.index(h)] = (r * inputs[t, h][1]).reshape(out.shape[3:])
    return out


def monthly_deviance(forecast, actual):
    """Months x types, pooled over areas and distances."""
    return np.array([[deviance(np.broadcast_to(a[:, k], f[..., k].shape), f[..., k]) for k in range(a.shape[1])] for f, a in zip(forecast, actual)])


def judge(simpler, new):
    """The rule: the new method wins more than half of the months, and its widened interval is above zero."""
    gap = (simpler - new).round(12)
    low, high = block_interval(gap, LEVEL, draws=DRAWS)
    wins, losses, needed = int((gap > 0).sum()), int((gap < 0).sum()), len(gap) // 2 + 1
    return {"wins": wins, "ties": len(gap) - wins - losses, "losses": losses, "needed": needed, "gap": round(float(gap.mean()), 6),
            "low": round(float(low), 6), "high": round(float(high), 6), "passed": bool(wins >= needed and low > 0)}


def choose(simple_over_average, ml_over_average, ml_over_simple):
    """The method to use for one type. ML must beat both of the others."""
    if ml_over_average["passed"] and ml_over_simple["passed"]:
        return ML
    return SIMPLE if simple_over_average["passed"] else AVERAGE


def wording(forecast, usual, method):
    """What the site may say. Only a type whose seasonal method passed can differ from usual."""
    if method == AVERAGE or usual <= 0:
        return "same"
    change = round(forecast / usual - 1, 9)
    return "higher" if change >= NOTABLE else "lower" if change <= -NOTABLE else "same"


def pick(scores):
    """Index of the best version, or the simplest within a near tie. Versions are listed simplest first."""
    return next(i for i, s in enumerate(scores) if s >= max(scores) - NEAR_TIE)


def load(last):
    months, files = im.load()
    months = months[:months.index(last) + 1]  # later months are never read
    return months, Data(im.county({m: files[m] for m in months}, months))


def put(**parts):
    saved = json.loads(OUT.read_text()) if OUT.exists() else {}
    OUT.write_text(json.dumps({**saved, **parts}, indent=1) + "\n")


def search():
    months, d = load(im.SEARCH[1])
    targets = range(months.index(im.SEARCH[0]), len(months))
    actual = d.areas[0][targets.start:]
    usual = monthly_deviance(average_forecast(d, targets), actual).mean(axis=0)
    cut = lambda f: 100 * (1 - monthly_deviance(f, actual).mean(axis=0) / usual)
    table = lambda versions, found: [{**v, "cut": round(float(c.mean()), 4), "types": dict(zip(d.types, c.round(3).tolist()))}
                                     for v, c in zip(versions, found)]
    simple = table(SIMPLE_VERSIONS, [cut(simple_forecast(d, targets, v)) for v in SIMPLE_VERSIONS])
    ml = table(ML_VERSIONS, [cut(f) for f in ml_forecasts(d, targets, ML_VERSIONS)])
    chosen = {SIMPLE: SIMPLE_VERSIONS[pick([v["cut"] for v in simple])], ML: ML_VERSIONS[pick([v["cut"] for v in ml])]}
    put(search={"from": months[targets.start], "to": months[-1], "simple": simple, "ml": ml, "chosen": chosen})
    for v in simple + ml:
        print({k: x for k, x in v.items() if k != "types"})
    print("Chosen:", chosen)
    return 0


def chosen():
    """The versions picked on the search months. They must be committed before the final test."""
    return json.loads(OUT.read_text())["search"]["chosen"]


def labels(d, forecast, usual, actual, methods):
    """For forecasts the site would have labelled, what was then recorded as a share of the 12-month average."""
    out = {}
    for k, t in enumerate(d.types):
        found = {"higher": [0, 0.0, 0.0], "lower": [0, 0.0, 0.0]}
        for i, j, a in np.ndindex(forecast.shape[:3]):
            word = wording(forecast[i, j, a, k], usual[i, j, a, k], methods[t])
            if word != "same":
                f = found[word]
                f[0], f[1], f[2] = f[0] + 1, f[1] + usual[i, j, a, k], f[2] + actual[i, a, k]
        out[t] = {w: {"labels": n, "usual": round(float(u), 2), "recorded": float(r)} for w, (n, u, r) in found.items()}
    return out


def final():
    if OUT.exists() and "final" in json.loads(OUT.read_text()):
        raise RuntimeError("The final test has been run. Scoring it again would let a lucky result be picked.")
    version = chosen()
    months, d = load(im.FINAL[1])
    targets = range(months.index(im.FINAL[0]), len(months))
    actual = d.areas[0][targets.start:]
    f = {AVERAGE: average_forecast(d, targets), SIMPLE: simple_forecast(d, targets, version[SIMPLE]),
         ML: ml_forecasts(d, targets, [version[ML]])[0]}
    score = {m: monthly_deviance(v, actual) for m, v in f.items()}
    types = {}
    for k, t in enumerate(d.types):
        s = {m: v[:, k] for m, v in score.items()}
        tests = (judge(s[AVERAGE], s[SIMPLE]), judge(s[AVERAGE], s[ML]), judge(s[SIMPLE], s[ML]))
        types[t] = {"recorded": int(actual[..., k].sum()), "deviance": {m: round(float(v.mean()), 6) for m, v in s.items()},
                    "simpleOverAverage": tests[0], "mlOverAverage": tests[1], "mlOverSimple": tests[2], "use": choose(*tests),
                    "monthly": {m: v.round(6).tolist() for m, v in s.items()}}
    use = {t: v["use"] for t, v in types.items()}
    best = np.stack([f[use[t]][..., k] for k, t in enumerate(d.types)], axis=-1)
    put(final={"from": months[targets.start], "to": months[-1], "level": round(LEVEL, 4), "months": len(targets), "types": types,
               "labels": labels(d, best, f[AVERAGE], actual, use)})
    for t, v in types.items():
        print(f"{t:30}", v["recorded"], v["deviance"], "| use:", v["use"])
        for key in ("simpleOverAverage", "mlOverAverage", "mlOverSimple"):
            print("    ", key, v[key])
    return 0


def save():
    """Forecast two to six months past the latest published month, once, so it can be scored later."""
    path = REPORTS / f"seasonal_forecast_from_{im.LAST}.csv"
    if path.exists():
        raise RuntimeError(f"{path.name} is already fixed. A forecast that can be rewritten proves nothing.")
    saved, version = json.loads(OUT.read_text()), chosen()
    use = {t: v["use"] for t, v in saved["final"]["types"].items()}
    months, d = load(im.LAST)
    n, usual = d.n, average(d.areas[0], d.n)
    here = {h: rows(d.areas, d.county, n, h, d.types) for h in LEADS}
    ratios = learn_and_predict(examples(d.tiles(version[ML]["tile"]), d.county, n, d.types), [here[h][0] for h in LEADS], n, version[ML])
    source = d.county if version[SIMPLE]["from"] == "county" else d.city
    season = lambda target: season_ratio(*source, n, target, version[SIMPLE]["k"])
    out = []
    for h, ratio in zip(LEADS, ratios):
        by = {AVERAGE: usual, SIMPLE: usual * season(n + h - 1), ML: usual * ratio.reshape(usual.shape)}
        for a, area in enumerate(AREAS):
            for k, t in enumerate(d.types):
                out.append({"month": str(pd.Period(months[-1], "M") + h), "area": area, "type": t, "average": round(by[AVERAGE][a, k], 4),
                            "seasonal": round(by[SIMPLE][a, k], 4), "ml": round(by[ML][a, k], 4), "use": use[t],
                            "wording": wording(by[use[t]][a, k], usual[a, k], use[t])})
    pd.DataFrame(out).to_csv(path, index=False)
    calendar = {int(str(pd.Period(months[0], "M") + i)[5:]): season(i).round(4).tolist() for i in range(12)}
    put(saved={"file": path.name, "lastMonth": months[-1],
               "pattern": {t: [calendar[m][k] for m in range(1, 13)] for k, t in enumerate(d.types)}})
    print(f"{path.name}: {len(out)} forecasts saved.")
    return 0
