"""Describe the improved model for the site. Changes nothing about it, and chooses nothing."""
import json

import numpy as np
from joblib import Parallel, delayed
from threadpoolctl import threadpool_limits

from .config import REPORTS
from .evaluate import by_group, flagged, slots
from .improved import FEWEST, FINAL, INPUTS, NAME, START, TYPES, county, examples, inputs, load, map_squares, model
from .model import BENCHMARK, MAIN
from .phase2 import square_groups

STEPS = [1, 2, 5, 10, 20, 40, 80, 120]
REPEATS = 10
FAIR_MONTHS = 12
_own = [i for i, n in enumerate(INPUTS) if n not in TYPES and not n.startswith("Nearby")]
# Many inputs overlap, so scrambling one alone says little. They are scrambled together, as groups.
SETS = {
    "This square: past counts, all types together": _own,
    "This square: past counts by incident type": [INPUTS.index(t) for t in TYPES],
    "This square: past counts, both of the above": sorted(_own + [INPUTS.index(t) for t in TYPES]),
    "Neighbouring squares": [i for i, n in enumerate(INPUTS) if n.startswith("Nearby")],
}


def train(prepared, t):
    X, y = (np.concatenate(v) for v in zip(*(prepared[s] for s in range(START, t))))
    return model().fit(X, y), len(y)


def caught(forecast, actual):
    return float((flagged(np.round(forecast, 10), slots(len(actual))) * actual).sum() / actual.sum())


def month(prepared, here, actual, t):
    """The forecast for month t, and how far its score falls when each set of inputs is shuffled between squares."""
    rng = np.random.default_rng(t)
    with threadpool_limits(1):
        m, _ = train(prepared, t)
        full = m.predict(here)
        drops = {}
        for name, columns in SETS.items():
            falls = []
            for _ in range(REPEATS):
                Z = here.copy()
                Z[:, columns] = here[rng.permutation(len(here))][:, columns]
                falls.append(caught(full, actual) - caught(m.predict(Z), actual))
            drops[name] = float(np.mean(falls))
    return full, caught(full, actual), drops


BUSY = [20, 5, 1, 0]  # incidents a month, by the 12-month average


def counts_check(actual, average, ours):
    """Forecast incidents for every 100 recorded, for squares grouped by how busy they had been."""
    band = np.select([average >= b for b in BUSY], BUSY)
    return [{"from": b, "forecasts": int((band == b).sum()), "recorded": int(actual[band == b].sum()),
             "average": round(float(average[band == b].sum() / actual[band == b].sum()), 4),
             "model": round(float(ours[band == b].sum() / actual[band == b].sum()), 4)} for b in BUSY]


def growing(prepared, here, t):
    with threadpool_limits(1):
        m, n = train(prepared, t)
        after = list(m.staged_predict(here))
    if len(after) != STEPS[-1]:
        raise ValueError(f"The model has {len(after)} trees, so STEPS needs changing.")
    return {"steps": STEPS, "forecast": [[round(float(v), 2) for v in after[s - 1]] for s in STEPS]}, n


def explain(jobs=3):
    months, files = load()
    cube, squares, n = county(files, months), map_squares(), len(months)
    total = cube[:, squares].sum(axis=2, dtype=float)
    first, last = (months.index(m) for m in FINAL)
    prepared = dict(zip(range(START, n), Parallel(jobs, prefer="threads")(delayed(examples)(cube, t) for t in range(START, n))))
    here = {t: inputs(cube[:t], squares) for t in range(first, n + 1)}
    done = Parallel(jobs)(delayed(month)({s: prepared[s] for s in range(START, t)}, here[t], total[t], t) for t in range(first, last + 1))
    published = json.loads((REPORTS / "improve_final.json").read_text())
    if not np.allclose([d[1] for d in done], published["monthly"][NAME], atol=1e-6):
        raise RuntimeError("These forecasts do not match reports/improve_final.json.")
    grown, rows = growing(prepared, here[n], n)
    group, recent = square_groups(), slice(last + 1 - FAIR_MONTHS, last + 1)
    averages = np.array([total[t - 12:t].mean(axis=0) for t in range(first, last + 1)])
    average = averages[-FAIR_MONTHS:]
    fair = by_group(total[recent], {BENCHMARK: average, MAIN: np.array([d[0] for d in done[-FAIR_MONTHS:]])}, group)
    out = {"trees": STEPS[-1], "months": n - START, "examples": rows, "firstMonth": months[0],
           "squares": int((cube.sum(axis=(0, 2)) >= FEWEST).sum()),
           "inputs": [{"name": name, "drop": round(float(np.mean([d[2][name] for d in done])), 6)} for name in SETS],
           "groups": [{"group": g["group"][2:], "per_month": round(float(g["per_month"]), 6), "busiest_month": round(float(g["busiest_month"]), 6),
                       "right": round(float(g["right"]), 6)} for g in fair[fair["method"].eq(MAIN)].to_dict("records")],
           "counts": counts_check(total[first:last + 1], averages, np.array([d[0] for d in done])),
           "growing": grown}
    (REPORTS / "improve_learning.json").write_text(json.dumps(out, separators=(",", ":")) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k != "growing"}, indent=1))
    print([f[435] for f in grown["forecast"]])
    return 0

