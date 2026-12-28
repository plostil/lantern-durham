"""Forecast two to six months ahead, so the site can show the month people are in. Follows docs/ahead_protocol.md."""
import json

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from threadpoolctl import threadpool_limits

from . import improved as im
from .config import N_CELLS, PROCESSED, REPORTS
from .evaluate import MIN_INCIDENTS, flagged, slots
from .model import BENCHMARK, LEARNERS, LOOKBACK, MAIN, features
from .ranges import SHARE, learn, limits

LEADS = (1, 2, 3, 4, 5, 6)  # one month ahead is repeated only to check that it gives the published test
SEASON = im.INPUTS.index("This time of year")
SIZES = [0, .1, .25, .5, 1, 2, 4, 8, 16, np.inf]  # groups of past forecasts, in incidents a month
SET_ON = 24  # test months used to set the correction before it is checked on the rest
TYPE_MONTHS = 12
OLDER = 108


def season(cube, keep, lead):
    """The input for the time of year, for the month `lead` months after the last one in `cube`."""
    mine = cube[:, keep].sum(axis=2, dtype=float)
    n = len(mine)
    same = np.arange(n) % 12 == (n + lead - 1) % 12
    return ((mine[same].sum(axis=0) + 3 * mine.mean(axis=0)) / (same.sum() + 3)).round(8).astype(np.float32)


def known(cube, t, squares=None):
    """Inputs from the months before index t, with the time of year for each distance kept apart."""
    if squares is None:
        enough = cube[:t].sum(axis=(0, 2)) >= im.FEWEST
        enough[im.map_squares()] = True
        squares = np.flatnonzero(enough)
    return squares, im.inputs(cube[:t], squares), {h: season(cube[:t], squares, h) for h in LEADS}


def with_season(part, lead):
    X = part[1].copy()
    X[:, SEASON] = part[2][lead]
    return X


def predict(parts, total, here, base, lead):
    """Forecast month index base + lead - 1 from the months before `base`. No later month is used, in training or as an input."""
    seen = range(im.START, base - lead + 1)  # the count that followed must itself have been published
    X = np.concatenate([with_season(parts[s], lead) for s in seen])
    y = np.concatenate([total[s + lead - 1, parts[s][0]] for s in seen])
    with threadpool_limits(1):
        return im.model().fit(X, y).predict(with_season(here, lead))


def correction(forecast, actual):
    """Points (size of forecast, scale) that bring past forecasts to what was recorded. See correct()."""
    points = []
    for low, high in zip(SIZES, SIZES[1:]):
        s = (forecast >= low) & (forecast < high)
        if actual[s].sum() >= 100:
            points.append([float(forecast[s].mean()), float(actual[s].sum() / forecast[s].sum())])
    return points


def correct(forecast, points):
    """Scale each forecast smoothly by its size. Refuses a correction that would change the order of the squares."""
    size, scale = np.array(points).T
    use = lambda v: v * np.exp(np.interp(np.log(np.maximum(v, 1e-9)), np.log(size), np.log(scale)))
    if (np.diff(use(np.geomspace(1e-3, 500, 5000))) <= 0).any():
        raise ValueError("The correction would change the order of the squares.")
    return use(np.asarray(forecast, float))


def share(forecast, actual):
    return float((flagged(np.round(forecast, 10), slots(len(actual))) * actual).sum() / actual.sum())


def per_hundred(actual, average, ours):
    """Forecast incidents for each one recorded, in squares grouped by how busy they had been."""
    out = []
    for low, high in ((20, np.inf), (5, 20), (1, 5), (0, 1)):
        s = (average >= low) & (average < high)
        out.append({"from": low, "average": round(float(average[s].sum() / actual[s].sum()), 4),
                    **{k: round(float(v[s].sum() / actual[s].sum()), 4) for k, v in ours.items()}})
    return out


def type_forecast(counts, months, base, lead):
    """The first version of the model, `lead` months ahead. `months` must reach the month being forecast."""
    def x(t):
        X = features(counts, months, t)
        X[:, 6] = np.cos((int(months[t + lead - 1][5:]) % 12 - 6) / 6 * np.pi)
        return X
    seen = range(LOOKBACK, base - lead + 1)
    X, y = np.vstack([x(s) for s in seen]), np.concatenate([counts[s + lead - 1] for s in seen])
    with threadpool_limits(1):
        return LEARNERS[MAIN]().fit(X, y).predict(x(base))


def range_test(here, lead):
    """Ranges for one distance, set on the older months and checked on the latest 12."""
    pair = lambda targets: (np.concatenate([here[t - lead - 11:t - lead + 1].mean(axis=0) for t in targets]),
                            np.concatenate([here[t] for t in targets]))
    n = len(here)
    bands = learn(*pair(range(n - 12 - OLDER, n - 12)))
    average, actual = pair(range(n - 12, n))
    low, high = limits(average, bands)
    s = high >= 0
    return bands, int(((actual >= low) & (actual <= high))[s].sum()), int(s.sum())


def single_types(jobs):
    """The first version of the model for each type the site forecasts, on the latest 12 months at each distance."""
    from .phase2 import load as recent
    short, _, by = recent()
    longer = [*short, *(str(pd.Period(short[-1], "M") + h) for h in LEADS)]
    types, begin = {}, len(short) - TYPE_MONTHS
    todo = [(k, h, t) for k in sorted(by) if by[k][begin:].sum() >= MIN_INCIDENTS
            for h in LEADS[1:] for t in range(begin, len(short))]
    done = Parallel(jobs)(delayed(type_forecast)(by[k][:t - h + 1], longer, t - h + 1, h) for k, h, t in todo)
    for (k, h, t), f in zip(todo, done):
        y = by[k][t]
        types.setdefault(k, {}).setdefault(h, []).append(
            (share(f, y), share(by[k][t - h - 11:t - h + 1].mean(axis=0), y)) if y.sum() else (np.nan, np.nan))
    return {k: [{"lead": h, "model": round(float(np.nanmean([m for m, _ in v])), 6), "average": round(float(np.nanmean([a for _, a in v])), 6),
                   "wins": int(sum(m > a + 1e-12 for m, a in v)), "losses": int(sum(m < a - 1e-12 for m, a in v))} for h, v in d.items()]
              for k, d in types.items()}


def ahead(jobs=4):
    single = single_types(jobs)
    months, files = im.load()
    n, squares = len(months), im.map_squares()
    cube = im.county(files, months)
    total, here = cube.sum(axis=2), cube[:, squares].sum(axis=2, dtype=float)
    upcoming = [str(pd.Period(months[-1], "M") + h) for h in LEADS]
    path = REPORTS / f"ahead_forecast_from_{months[-1]}.csv"
    if path.exists():
        raise RuntimeError(f"{path.name} is already fixed. A forecast that can be rewritten proves nothing.")
    first, last = (months.index(m) for m in im.FINAL)
    parts = dict(zip(range(im.START, n), Parallel(jobs, prefer="threads")(delayed(known)(cube, t) for t in range(im.START, n))))
    bases = range(first - max(LEADS) + 1, n + 1)
    at = {b: known(cube, b, squares) for b in bases}
    work = [(h, t) for h in LEADS for t in [*range(first, last + 1), n + h - 1]]
    found = Parallel(jobs)(delayed(predict)(parts, total, at[t - h + 1], t - h + 1, h) for h, t in work)
    np.save(PROCESSED / "ahead_forecasts.npy", np.array(found))  # not published, but slow to make again
    found = dict(zip(work, found))

    actual, tests, saved = here[first:last + 1], [], {"square": range(N_CELLS)}
    published = json.loads((REPORTS / "improve_final.json").read_text())["monthly"]
    for h in LEADS:
        ours = np.array([found[h, t] for t in range(first, last + 1)])
        average = np.array([here[t - h - 11:t - h + 1].mean(axis=0) for t in range(first, last + 1)])
        a, b = (np.array([share(f, y) for f, y in zip(v, actual)]) for v in (average, ours))
        if h == 1 and not (np.allclose(b, published[im.NAME], atol=1e-6) and np.allclose(a, published[im.AVERAGE], atol=1e-6)):
            raise RuntimeError("One month ahead does not give the published test, so something has changed.")
        early = correction(ours[:SET_ON].ravel(), actual[:SET_ON].ravel())
        late = ours[SET_ON:]
        check = per_hundred(actual[SET_ON:], average[SET_ON:], {"model": late, "corrected": correct(late, early)})
        points = correction(ours.ravel(), actual.ravel())
        bands, held, given = range_test(here, h)
        tests.append({"lead": h, "month": upcoming[h - 1], "average": round(a.mean(), 6), "model": round(b.mean(), 6),
                      "verdict": im.judge(b, a), "counts": check, "correction": points,
                      "ranges": {"held": held, "forecasts": given, "bands": bands},
                      "monthly": {"average": a.round(6).tolist(), "model": b.round(6).tolist()}})
        saved[f"model_{upcoming[h - 1]}"] = np.round(found[h, n + h - 1], 4)
    saved["average"] = here[-12:].mean(axis=0).round(4)

    out = {"from": im.FINAL[0], "to": im.FINAL[1], "share": SHARE, "tests": tests, "types": single}
    (REPORTS / "ahead.json").write_text(json.dumps(out, indent=1) + "\n")
    pd.DataFrame(saved).to_csv(path, index=False)
    for t in tests:
        v = t["verdict"]
        print(t["month"], f"average {t['average']:.4f} model {t['model']:.4f}", v["wins"], v["ties"], v["losses"],
              f"{v['low']:+.4f} {v['high']:+.4f} {v['result']}", f"ranges {t['ranges']['held'] / t['ranges']['forecasts']:.3f}",
              [(c["from"], c["average"], c["model"], c["corrected"]) for c in t["counts"]])
    return 0
