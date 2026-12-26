"""Month-by-month testing, following docs/phase2_protocol.md."""
import numpy as np
import pandas as pd
from joblib import Parallel, delayed

from .model import BASELINES, BENCHMARK, FEATURES, LEARNERS, LOOKBACK, MAIN, features, fit, forecast

TEST_MONTHS = 12
SHARE = 0.05
MIN_INCIDENTS = 100


def slots(n):
    return max(1, round(n * SHARE))


def flagged(score, k):
    """Weight of each square in the top k. Squares tied at the cut-off share the remaining places."""
    score = np.asarray(score, float)
    cut = np.sort(score)[::-1][k - 1]
    above, tied = score > cut, score == cut
    return above + tied * (k - above.sum()) / tied.sum()


def deviance(actual, expected):
    """Mean Poisson deviance; lower is better. Zero forecasts are floored so baselines can be scored."""
    mu = np.maximum(expected, 1e-3)
    log = np.where(actual > 0, actual * np.log(np.maximum(actual, 1e-9) / mu), 0)
    return float(2 * np.mean(log - (actual - mu)))


def score(actual, expected, active):
    total, k, ka = actual.sum(), slots(len(actual)), slots(active.sum())
    w = flagged(expected, k)
    return {
        "recorded": total, "expected": expected.sum(),
        "caught": (w * actual).sum(),
        "caught_active": (flagged(expected[active], ka) * actual[active]).sum() if active.any() else 0.0,
        "best_possible": np.sort(actual)[::-1][:k].sum(),
        "flagged_recorded": (w * actual).sum(), "flagged_expected": (w * expected).sum(),
        "deviance": deviance(actual, expected),
    }


def _month(counts, months, t, names):
    """Forecast and score month t. Every method is handed the earlier months only."""
    active = counts[:t].sum(axis=0) > 0
    p = {name: forecast(name, counts[:t], months, t) for name in names}
    return p, [{"method": n, "month": months[t], **score(counts[t], v, active)} for n, v in p.items()]


def backtest(counts, months, names=(*BASELINES, *LEARNERS), test=TEST_MONTHS, jobs=1):
    """Forecast each of the last `test` months from earlier months. Returns (scores, forecasts)."""
    done = Parallel(n_jobs=jobs)(delayed(_month)(counts, months, t, names)
                                 for t in range(len(months) - test, len(months)))
    df = pd.DataFrame([row for _, rows in done for row in rows])
    for c in ("caught", "caught_active", "best_possible"):
        df[f"{c}_share"] = df[c] / df["recorded"].where(df["recorded"] > 0)
    return df, {n: np.array([p[n] for p, _ in done]) for n in names}


def wide(scores, column="caught_share"):
    return scores.pivot(index="month", columns="method", values=column)


def decide(scores, model=MAIN, benchmark=BENCHMARK):
    """Apply the rule fixed in the protocol: win more than half of the test months, ties not counted."""
    w = wide(scores)
    d = (w[model] - w[benchmark]).round(12).dropna()
    wins, losses = int((d > 0).sum()), int((d < 0).sum())
    return {"wins": wins, "ties": len(d) - wins - losses, "losses": losses, "months": len(w),
            "needed": len(w) // 2 + 1, "mean_gap": d.mean(), "min_gap": d.min(), "max_gap": d.max(),
            "gaps": d, "use": model if wins >= len(w) // 2 + 1 else benchmark}


def summary(scores):
    g = scores.groupby("method", sort=False)
    out = pd.DataFrame({
        "mean": g["caught_share"].mean(), "sd": g["caught_share"].std(), "low": g["caught_share"].min(),
        "high": g["caught_share"].max(), "active": g["caught_active_share"].mean(),
        "deviance": g["deviance"].mean(), "expected": g["expected"].sum(), "recorded": g["recorded"].sum(),
        "flagged_expected": g["flagged_expected"].sum(), "flagged_recorded": g["flagged_recorded"].sum()})
    return out.sort_values("mean", ascending=False)


def gap_interval(gaps, draws=10_000):
    """95% interval for the mean monthly gap, resampling whole months."""
    g = np.asarray(gaps, float)
    means = np.random.default_rng(0).choice(g, (draws, len(g))).mean(axis=1)
    return tuple(np.percentile(means, [2.5, 97.5]))


def block_interval(gaps, level=95, block=12, draws=10_000):
    """Interval for the mean monthly gap, resampling runs of 12 months because nearby months are alike."""
    g = np.asarray(gaps, float)
    starts = np.random.default_rng(0).integers(0, len(g) - block + 1, (draws, -(-len(g) // block)))
    picks = (starts[:, :, None] + np.arange(block)).reshape(draws, -1)[:, :len(g)]
    edge = (100 - level) / 2
    return tuple(np.percentile(g[picks].mean(axis=1), [edge, 100 - edge]))


def by_type(cube, months, types, test=TEST_MONTHS):
    """Repeat the test for each crime type. `cube` maps type to a month x square array."""
    rows = []
    start = len(months) - test
    for t in types:
        if not cube[t][LOOKBACK:start].any():  # nothing to learn from before the first test month
            rows.append({"type": t, "incidents": int(cube[t][start:].sum()), "benchmark": np.nan, "model": np.nan,
                         "wins": 0, "ties": 0, "losses": 0, "use": BENCHMARK, "tested": False})
            continue
        s, _ = backtest(cube[t], months, (BENCHMARK, MAIN), test)
        w, d = wide(s).mean(), decide(s)
        rows.append({"type": t, "incidents": int(s.loc[s["method"] == MAIN, "recorded"].sum()),
                     "benchmark": w[BENCHMARK], "model": w[MAIN], **{k: d[k] for k in ("wins", "ties", "losses", "use")}, "tested": True})
    df = pd.DataFrame(rows).sort_values("incidents", ascending=False)
    df["enough"] = (df["incidents"] >= MIN_INCIDENTS) & df.pop("tested")
    return df


def importance(counts, months, test=TEST_MONTHS, repeats=10):
    """Drop in the main measure when one input is shuffled between squares, averaged over test months."""
    rng, drops = np.random.default_rng(0), np.zeros(len(FEATURES))
    k = slots(counts.shape[1])
    for t in range(len(months) - test, len(months)):
        model, X = fit(LEARNERS[MAIN], counts[:t], months, t), features(counts[:t], months, t)
        caught = lambda x: (flagged(model.predict(x), k) * counts[t]).sum() / counts[t].sum()
        full = caught(X)
        for f in range(len(FEATURES)):
            for _ in range(repeats):
                Z = X.copy()
                Z[:, f] = rng.permutation(Z[:, f])
                drops[f] += (full - caught(Z)) / (test * repeats)
    return pd.Series(drops, index=FEATURES).sort_values(ascending=False)


def by_group(actual, forecasts, group):
    """Per group of squares: flags against incidents, and against the squares that turned out busiest."""
    rows = []
    k = slots(actual.shape[1])
    busiest = np.array([flagged(v, k) for v in actual])
    over_year = flagged(actual.sum(axis=0), k)
    for name in (BENCHMARK, MAIN):
        p = forecasts[name]
        w = np.array([flagged(v, k) for v in p])
        for g in sorted(set(group[group != ""])):
            m = group == g
            rows.append({"method": name, "group": g, "squares": int(m.sum()),
                         "flagged": w[:, m].sum() / w.sum(), "recorded": actual[:, m].sum() / actual.sum(),
                         "ratio": p[:, m].sum() / actual[:, m].sum(),
                         "per_month": w[:, m].sum() / len(w), "busiest_month": busiest[:, m].sum() / len(w),
                         "busiest_year": over_year[m].sum(),
                         "right": (w * busiest)[:, m].sum() / w[:, m].sum() if w[:, m].any() else np.nan})
    return pd.DataFrame(rows)
