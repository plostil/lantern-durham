"""What the site needs about the later forecasts, beyond their test. Changes nothing about them, and chooses nothing."""
import json

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from threadpoolctl import threadpool_limits

from . import improved as im
from .ahead import LEADS, OLDER, known, with_season
from .config import REPORTS
from .evaluate import by_group
from .improved_explain import FAIR_MONTHS, STEPS
from .model import BENCHMARK, MAIN
from .phase2 import square_groups
from .ranges import learn, limits


def stages(parts, total, here, base, lead):
    """The forecast for one month as trees are added, before its counts are corrected."""
    seen = range(im.START, base - lead + 1)
    X = np.concatenate([with_season(parts[s], lead) for s in seen])
    y = np.concatenate([total[s + lead - 1, parts[s][0]] for s in seen])
    with threadpool_limits(1):
        after = list(im.model().fit(X, y).staged_predict(with_season(here, lead)))
    return np.array([after[s - 1] for s in STEPS])


def pairs(counts, targets, lead):
    return (np.concatenate([counts[t - lead - 11:t - lead + 1].mean(axis=0) for t in targets]),
            np.concatenate([counts[t] for t in targets]))


def describe(jobs=3):
    months, files = im.load()
    n, squares = len(months), im.map_squares()
    cube = im.county(files, months)
    total, by = cube.sum(axis=2), cube[:, squares].astype(float)
    here = by.sum(axis=2)
    saved = pd.read_csv(REPORTS / f"ahead_forecast_from_{months[-1]}.csv")
    parts = dict(zip(range(im.START, n), Parallel(jobs, prefer="threads")(delayed(known)(cube, t) for t in range(im.START, n))))
    now = known(cube, n, squares)
    grown = Parallel(jobs)(delayed(stages)(parts, total, now, n, h) for h in LEADS[1:])
    names = [str(pd.Period(months[-1], "M") + h) for h in LEADS]
    if any(not np.allclose(g[-1], saved[f"model_{m}"], atol=1e-3) for g, m in zip(grown, names[1:])):
        raise RuntimeError("These forecasts do not match the saved ones.")
    ranges = {}
    for h, m in zip(LEADS[1:], names[1:]):
        ranges[m] = {}
        for i, t in enumerate(("all", *im.TYPES)):
            counts = here if i == 0 else by[:, :, i - 1]
            bands = learn(*pairs(counts, range(n - 12 - OLDER, n - 12), h))
            if bands:
                average, actual = pairs(counts, range(n - 12, n), h)
                low, high = limits(average, bands)
                s = high >= 0
                ranges[m][t] = {"held": int(((actual >= low) & (actual <= high))[s].sum()), "forecasts": int(s.sum()), "bands": bands}
    group, last = square_groups(), range(n - FAIR_MONTHS, n)
    fair = {}
    for h, m in zip(LEADS, names):
        average = np.array([here[t - h - 11:t - h + 1].mean(axis=0) for t in last])
        g = by_group(here[-FAIR_MONTHS:], {BENCHMARK: average, MAIN: average}, group)
        fair[m] = {r["group"][2:]: round(float(1 - r["right"]), 4) for r in g[g["method"].eq(BENCHMARK)].to_dict("records")}
    out = {"steps": STEPS, "growing": {m: np.round(g, 1).tolist() for m, g in zip(names[1:], grown)}, "ranges": ranges, "falseAlarms": fair}
    (REPORTS / "ahead_site.json").write_text(json.dumps(out, separators=(",", ":")) + "\n")
    print({m: f"{r['all']['held'] / r['all']['forecasts']:.3f}" for m, r in ranges.items()}, fair)
    return 0
