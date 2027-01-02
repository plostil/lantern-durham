"""What is different this month: forecasts for each area, two to six months ahead. Follows docs/seasonal_protocol.md."""
import json

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

from . import improved as im
from .config import AREAS, POLICE_LED, REPORTS
from .evaluate import block_interval, deviance
from .release import area_of_squares

AVERAGE, SIMPLE, ML = "12-month average", "Simple seasonal", "Machine learning"
LEADS = (2, 3, 4, 5, 6)
LEFT_OUT = ("Other crime",)
TYPES = [t for t in im.TYPES if t not in LEFT_OUT]
LEVEL = 100 - 5 / len(TYPES)  # widened because each type is another chance to be lucky
NOTABLE = .15
SIMPLE_VERSIONS = [(scope, extra) for extra in (300, 100, 30, 10) for scope in ("city", "county")]  # simplest first
ML_VERSIONS = [(side, trees, depth) for side in (8, 4) for trees, depth in ((60, 3), (120, 3), (120, 4))]
CLOSE = .001
CHOSEN = ("city", 300), (4, 60, 3)  # (simple version, ML version), set from the search before the final test
INPUTS = ["Type", "Month", "Winter to summer", "Spring to autumn", "Months ahead", "Average, this type", "Average, all types",
          "Recent trend here", "Recent trend, county", "Season, county", "Season, city", "Season here", "In the city"]
OUT = REPORTS / "seasonal.json"


def check_types(types):
    """Refuse types that partly reflect where police search."""
    led = [t for t in types if t in POLICE_LED]
    if led:
        raise ValueError(f"No forecast is made for {', '.join(led)}: the records partly reflect where police search.")
    return list(types)


def places(cube, side, types=TYPES):
    """Months x places x types. The ten areas come first, then square tiles of `side` squares over the rest of the county."""
    wanted = [im.TYPES.index(t) for t in check_types(types)]
    y, x = np.divmod(np.arange(im.WIDE * im.HIGH), im.WIDE)
    place = len(AREAS) + y // side * (im.WIDE // side + 1) + x // side
    place[im.map_squares()] = area_of_squares()
    some = np.flatnonzero(cube.any(axis=(0, 2)))
    out = np.zeros((len(cube), place.max() + 1, len(wanted)))
    for i, k in enumerate(wanted):
        for t in range(len(cube)):
            out[t, :, i] = np.bincount(place[some], cube[t, some, k], out.shape[1])
    keep = out.any(axis=(0, 2))
    keep[:len(AREAS)] = True
    return out[:, keep]


def average(counts, t, lead):
    """The 12 latest months published when month t is forecast `lead` months ahead."""
    base = t - lead + 1
    if base < 12:
        raise ValueError("Fewer than 12 earlier months.")
    return counts[base - 12:base].mean(axis=0)


def past(counts, t, lead):
    """Totals in earlier years' same month, and of the averages known `lead` months before each. Published months only."""
    same = range(t - 12 * ((t - lead - 11) // 12), t - lead + 1, 12) if t >= lead + 23 else ()
    nothing = np.zeros(counts.shape[1:])
    return sum((counts[s] for s in same), nothing), sum((average(counts, s, lead) for s in same), nothing)


def ratio(happened, expected, extra):
    return (happened + extra) / (expected + extra)


def simple(counts, t, lead, version):
    scope, extra = version
    happened, expected = (v[:len(AREAS) if scope == "city" else None].sum(axis=0) for v in past(counts, t, lead))
    return average(counts, t, lead)[:len(AREAS)] * ratio(happened, expected, extra)


def inputs(counts, t, lead):
    """(inputs, averages) for every place and type. Sees only the months before t - lead + 1."""
    base, usual = t - lead + 1, average(counts, t, lead)
    recent, (happened, expected) = counts[base - 3:base].sum(axis=0), past(counts, t, lead)
    n, angle = len(AREAS), 2 * np.pi * ((t + 10) % 12) / 12  # month index 0 is November
    everywhere = lambda v: np.broadcast_to(v, usual.shape)
    X = np.stack([everywhere(v) for v in (
        np.arange(usual.shape[1]), (t + 10) % 12, np.cos(angle), np.sin(angle), lead,
        np.log1p(usual), np.log1p(usual.sum(axis=1, keepdims=True)),
        ratio(recent, 3 * usual, 3), ratio(recent.sum(axis=0), 3 * usual.sum(axis=0), 30),
        ratio(happened.sum(axis=0), expected.sum(axis=0), 30), ratio(happened[:n].sum(axis=0), expected[:n].sum(axis=0), 30),
        ratio(happened, expected, 10), (np.arange(len(usual)) < n)[:, None])], axis=-1)
    return X.round(6).astype(np.float32), usual


def examples(counts):
    """Every past forecast that could be learned from, in order of the month forecast, and where each month starts."""
    X, y, w, starts = [], [], [], [0]
    for t in range(len(counts)):
        size = 0
        for lead in LEADS:
            if t - lead + 1 >= 12:
                x, usual = inputs(counts, t, lead)
                some = usual > 0
                X.append(x[some])
                y.append(counts[t][some] / usual[some])
                w.append(usual[some])
                size += int(some.sum())
        starts.append(starts[-1] + size)
    return np.concatenate(X), np.concatenate(y), np.concatenate(w), starts


def learn(X, y, w, trees, depth, threads=1):
    with threadpool_limits(threads):
        return HistGradientBoostingRegressor(
            loss="poisson", max_iter=trees, max_depth=depth, learning_rate=.05, min_samples_leaf=200, l2_regularization=20,
            categorical_features=[0], early_stopping=False, random_state=0).fit(X, y, sample_weight=w)


def _from(counts, made, base, targets, trees, depth):
    X, y, w, starts = made
    end = starts[base]  # only months before `base` had been published
    model = learn(X[:end], y[:end], w[:end], trees, depth)
    out = {}
    for lead, t in targets:
        x, usual = inputs(counts[:base], t, lead)
        here = usual[:len(AREAS)]
        out[lead, t] = here * model.predict(x[:len(AREAS)].reshape(-1, len(INPUTS))).reshape(here.shape)
    return out


def machine(counts, wanted, trees, depth, jobs=4):
    """Forecasts for each (lead, month index) in `wanted`. One model is trained for each month a forecast is made in."""
    made, bases = examples(counts), {}
    for lead, t in wanted:
        bases.setdefault(t - lead + 1, []).append((lead, t))
    done = Parallel(jobs)(delayed(_from)(counts, made, b, v, trees, depth) for b, v in sorted(bases.items(), reverse=True))
    return {k: v for d in done for k, v in d.items()}


def scores(forecast, counts, tests):
    """Types x months: the mean Poisson deviance over areas and distances."""
    n = len(AREAS)
    return np.array([[deviance(np.tile(counts[t, :n, k], len(LEADS)), np.concatenate([forecast[h, t][:, k] for h in LEADS]))
                      for t in tests] for k in range(counts.shape[2])])


def pick(versions, totals):
    """The simplest version, listed first, whose total is within 0.1% of the lowest."""
    return next(v for v, total in zip(versions, totals) if total <= min(totals) * (1 + CLOSE))


def judge(ours, other, level=LEVEL):
    """Lower deviance in more than half of the months, and an interval for the gap above zero. A positive gap favours `ours`."""
    gap = (np.asarray(other, float) - np.asarray(ours, float)).round(12)
    low, high = block_interval(gap, level)
    wins, losses, needed = int((gap > 0).sum()), int((gap < 0).sum()), len(gap) // 2 + 1
    return {"wins": wins, "ties": len(gap) - wins - losses, "losses": losses, "months": len(gap), "needed": needed,
            "gap": round(float(gap.mean()), 6), "low": round(low, 6), "high": round(high, 6), "better": bool(wins >= needed and low > 0)}


def choose(simple_average, ml_average, ml_simple):
    """The method for a type. Machine learning must beat both others."""
    if ml_average["better"] and ml_simple["better"]:
        return ML
    return SIMPLE if simple_average["better"] else AVERAGE


def wording(forecast, usual, method):
    """What the site may say about one figure."""
    if method == AVERAGE or usual <= 0:
        return "same"
    change = round(forecast / usual - 1, 9)
    return "higher" if change >= NOTABLE else "lower" if change <= -NOTABLE else "same"


def _load(last=None):
    months, files = im.load()
    months = months[:months.index(last) + 1] if last else months
    return months, im.county({m: files[m] for m in months}, months)  # later months are never read


def _write(part):
    now = json.loads(OUT.read_text()) if OUT.exists() else {}
    OUT.write_text(json.dumps({**now, **part}, indent=1) + "\n")


def search():
    """Compare every version in the protocol on the search months, and name the two it chooses."""
    months, cube = _load(im.SEARCH[1])
    tests = range(months.index(im.SEARCH[0]), len(months))
    wanted = [(h, t) for t in tests for h in LEADS]
    by_side = {side: places(cube, side) for side in sorted({v[0] for v in ML_VERSIONS})}
    counts = by_side[8]
    total = lambda f: round(float(scores(f, counts, tests).mean()), 6)
    plain = total({(h, t): average(counts, t, h)[:len(AREAS)] for h, t in wanted})
    simples = [total({(h, t): simple(counts, t, h, v) for h, t in wanted}) for v in SIMPLE_VERSIONS]
    print(plain, dict(zip(SIMPLE_VERSIONS, simples)), flush=True)
    learned = []
    for side, trees, depth in ML_VERSIONS:
        learned.append(total(machine(by_side[side], wanted, trees, depth)))
        print((side, trees, depth), learned[-1], flush=True)
    row = lambda versions, totals: [{"version": list(v), "deviance": d} for v, d in zip(versions, totals)]
    chosen = pick(SIMPLE_VERSIONS, simples), pick(ML_VERSIONS, learned)
    _write({"search": {"from": months[tests[0]], "to": months[-1], "average": plain, "simple": row(SIMPLE_VERSIONS, simples),
                       "ml": row(ML_VERSIONS, learned), "chosen": [list(v) for v in chosen]}})
    print("Chosen:", chosen)
    return 0


def _settings():
    found = json.loads(OUT.read_text()) if OUT.exists() else {}
    if CHOSEN is None or [list(v) for v in CHOSEN] != found.get("search", {}).get("chosen"):
        raise RuntimeError("Set CHOSEN to what `python -m lantern seasonal search` chose, and commit it, first.")
    return CHOSEN, found


def _all(counts, wanted, tiles, simple_version, trees, depth):
    """Every method's forecast. The areas are the same rows in `counts` whatever the size of the tiles."""
    return {AVERAGE: {(h, t): average(counts, t, h)[:len(AREAS)] for h, t in wanted},
            SIMPLE: {(h, t): simple(counts, t, h, simple_version) for h, t in wanted},
            ML: machine(tiles, wanted, trees, depth)}


def final():
    """Score the chosen versions on the final months. Runs once."""
    (simple_version, (side, trees, depth)), found = _settings()
    if "final" in found:
        raise RuntimeError("The final test has been run. Running it again after a change would not be a fair test.")
    months, cube = _load()
    tests = range(months.index(im.FINAL[0]), months.index(im.FINAL[1]) + 1)
    counts = places(cube, side)
    forecast = _all(counts, [(h, t) for t in tests for h in LEADS], counts, simple_version, trees, depth)
    by = {m: scores(f, counts, tests) for m, f in forecast.items()}
    types = []
    for k, name in enumerate(TYPES):
        a, b, c = (by[m][k] for m in (AVERAGE, SIMPLE, ML))
        against = {"simpleAverage": judge(b, a), "mlAverage": judge(c, a), "mlSimple": judge(c, b)}
        types.append({"type": name, "method": choose(*against.values()), "deviance": {m: round(float(by[m][k].mean()), 6) for m in by},
                      **against, "recorded": int(counts[tests, :len(AREAS), k].sum()),
                      "expected": {m: round(float(sum(f[h, t][:, k].sum() for t in tests for h in LEADS)) / len(LEADS), 1) for m, f in forecast.items()},
                      "monthly": {m: by[m][k].round(6).tolist() for m in by}})
    overall = {m: v.mean(axis=0) for m, v in by.items()}
    _write({"final": {"from": im.FINAL[0], "to": im.FINAL[1], "level": round(LEVEL, 2), "leads": list(LEADS), "types": types,
                      "together": {"deviance": {m: round(float(v.mean()), 6) for m, v in overall.items()},  # described, decides nothing
                                   "simpleAverage": judge(overall[SIMPLE], overall[AVERAGE], 95), "mlAverage": judge(overall[ML], overall[AVERAGE], 95),
                                   "mlSimple": judge(overall[ML], overall[SIMPLE], 95)}}})
    for t in types:
        print(f"{t['type']:30}{t['method']:20}", t["deviance"], *(f"{v['wins']}-{v['losses']} {v['low']:+.4f} {v['high']:+.4f}" for v in (t["simpleAverage"], t["mlAverage"], t["mlSimple"])))
    print(json.dumps(json.loads(OUT.read_text())["final"]["together"]))
    return 0


def save():
    """Save forecasts for the months the police have not published, so they can be scored later on unseen data."""
    (simple_version, (side, trees, depth)), found = _settings()
    if "final" not in found:
        raise RuntimeError("Run `python -m lantern seasonal final` first.")
    path = REPORTS / f"seasonal_forecast_from_{im.LAST}.csv"
    if path.exists():
        raise RuntimeError(f"{path.name} is already fixed. A forecast that can be rewritten proves nothing.")
    months, cube = _load()
    counts, method = places(cube, side), {t["type"]: t["method"] for t in found["final"]["types"]}
    wanted = [(h, len(months) + h - 1) for h in LEADS]
    forecast = _all(counts, wanted, counts, simple_version, trees, depth)
    rows = [{"month": str(pd.Period(months[-1], "M") + h), "area": area, "type": name,
             **{column: round(float(forecast[m][h, t][a, k]), 4) for column, m in (("average", AVERAGE), ("simple_seasonal", SIMPLE), ("machine_learning", ML))},
             "method": method[name], "wording": wording(forecast[method[name]][h, t][a, k], forecast[AVERAGE][h, t][a, k], method[name])}
            for h, t in wanted for a, area in enumerate(AREAS) for k, name in enumerate(TYPES)]
    with path.open("x", newline="", encoding="utf-8") as f:
        pd.DataFrame(rows).to_csv(f, index=False)
    print(f"{path.name}: {len(rows)} forecasts saved.")
    return 0
