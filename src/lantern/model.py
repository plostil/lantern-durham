"""Forecast methods: simple baselines and machine learning, all using earlier months only."""
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import PoissonRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from .config import NX, NY

LOOKBACK = 12
FEATURES = ["Last month", "Last 3 months", "Last 12 months", "Nearby, 3 months", "Nearby, 12 months",
            "Same month last year", "Time of year", "City-wide level"]


def neighbour_mean(total, months):
    """Monthly mean of the up to eight squares around each square, from whole-number totals.

    Adding whole numbers and dividing once keeps equal averages exactly equal. Averaging decimals
    leaves differences around 1e-16, and the trees will split on them.
    """
    g = np.pad(total.reshape(NY, NX), 1)
    ones = np.pad(np.ones((NY, NX)), 1)
    shifts = [(j, i) for j in (-1, 0, 1) for i in (-1, 0, 1) if i or j]
    add = lambda a: sum(np.roll(a, s, (0, 1)) for s in shifts)[1:-1, 1:-1]
    return (add(g) / (add(ones) * months)).ravel()


def features(counts, months, t):
    """Inputs for month index t. Same eight as feats() in the prototype; reads counts[:t] only."""
    if t < LOOKBACK:
        raise ValueError(f"Month index {t} has fewer than {LOOKBACK} earlier months.")
    s3, s12 = counts[t - 3:t].sum(axis=0), counts[t - 12:t].sum(axis=0)
    season = np.cos((int(months[t][5:]) % 12 - 6) / 6 * np.pi)
    n = counts.shape[1]
    return np.column_stack([counts[t - 1], s3 / 3, s12 / 12, neighbour_mean(s3, 3), neighbour_mean(s12, 12),
                            counts[t - 12], np.full(n, season), np.full(n, s3.sum() / 3)])


def boosted_trees():
    return HistGradientBoostingRegressor(
        loss="poisson", max_iter=70, max_depth=3, learning_rate=0.1, l2_regularization=5,
        min_samples_leaf=40, max_leaf_nodes=None, early_stopping=False, random_state=0)


def trees_without_nearby():
    """The main model with its two neighbouring-square inputs removed, to see what they add."""
    keep = [i for i, f in enumerate(FEATURES) if not f.startswith("Nearby")]
    return make_pipeline(FunctionTransformer(lambda x: x[:, keep]), boosted_trees())


def poisson_regression():
    logs = FunctionTransformer(lambda x: np.column_stack([np.log1p(x[:, :6]), x[:, 6], np.log1p(x[:, 7])]))
    return make_pipeline(logs, StandardScaler(), PoissonRegressor(alpha=1e-3, max_iter=1000))


BENCHMARK, MAIN = "12-month average", "Gradient-boosted trees"
BASELINES = {
    BENCHMARK: lambda c, t: c[t - 12:t].mean(axis=0),
    "Last month": lambda c, t: c[t - 1],
    "Same month last year": lambda c, t: c[t - 12],
    "All earlier months": lambda c, t: c[:t].mean(axis=0),
}
LEARNERS = {MAIN: boosted_trees, "Poisson regression": poisson_regression}
CHECKS = {"Trees without nearby squares": trees_without_nearby}


def fit(make, counts, months, t):
    """Train on every month before t that has a full 12-month look-back."""
    if t <= LOOKBACK:
        raise ValueError("No earlier months to train on.")
    X = np.vstack([features(counts, months, s) for s in range(LOOKBACK, t)])
    return make().fit(X, counts[LOOKBACK:t].ravel())


def forecast(name, counts, months, t):
    """Expected incidents per square in month index t. `months` must include month t; `counts` need not."""
    if name in BASELINES:
        return np.asarray(BASELINES[name](counts, t), float)
    return fit({**LEARNERS, **CHECKS}[name], counts, months, t).predict(features(counts, months, t))
