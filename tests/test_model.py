import json
import re
import shutil
import subprocess

import numpy as np
import pandas as pd
import pytest

from lantern import config, model
from lantern.download import download_deprivation
from lantern.evaluate import backtest, by_group, by_type, decide, deviance, flagged, gap_interval, slots
from lantern.loader import month_range
from lantern.model import BENCHMARK, FEATURES, MAIN, features, forecast

MONTHS = month_range("2021-11", "2024-10")


@pytest.fixture(scope="module")
def counts():
    """Invented counts: a few steady hotspots in a mostly empty grid."""
    rng = np.random.default_rng(3)
    rate = np.where(rng.random(config.N_CELLS) < .3, rng.gamma(.6, 3, config.N_CELLS), 0)
    return rng.poisson(rate, (36, config.N_CELLS)).astype(float)


def test_features_match_the_prototype(counts, tmp_path):
    if not shutil.which("node"):
        pytest.skip("Node.js not installed")
    path = tmp_path / "in.json"
    path.write_text(json.dumps({"nx": config.NX, "ny": config.NY, "first": 11, "counts": counts.tolist(),
                                "months": [12, 20, 35], "fit": False}))
    run = subprocess.run(["node", str(config.ROOT / "tests/prototype_model.cjs"), str(config.PROTOTYPE), str(path)],
                         capture_output=True, text=True, check=True)
    for r in json.loads(run.stdout):
        theirs = np.array(r["features"]).reshape(-1, len(FEATURES))
        assert np.allclose(theirs, features(counts, MONTHS, r["t"]), atol=1e-3)


def test_settings_match_the_prototype():
    html = config.PROTOTYPE.read_text(encoding="utf-8")
    assert re.search(r"lam=5,lr=\.1;", html) and "d===3" in html and "r<70" in html and "c<40" in html
    p = model.boosted_trees().get_params()
    assert (p["l2_regularization"], p["learning_rate"], p["max_depth"], p["max_iter"], p["min_samples_leaf"]) == (
        5, .1, 3, 70, 40)


@pytest.mark.parametrize("name", [*model.BASELINES, *model.LEARNERS])
def test_no_method_can_see_the_test_month_or_later(name, counts):
    changed = counts.copy()
    changed[24:] = 999
    assert np.array_equal(forecast(name, counts, MONTHS, 24), forecast(name, changed, MONTHS, 24))


def test_backtest_hands_over_earlier_months_only(counts, monkeypatch):
    seen = []
    monkeypatch.setitem(model.BASELINES, BENCHMARK, lambda c, t: seen.append((len(c), t)) or c[-12:].mean(axis=0))
    backtest(counts, MONTHS, (BENCHMARK,), test=12)
    assert seen == [(t, t) for t in range(24, 36)]


def test_flagged_shares_ties():
    assert flagged([5, 3, 3, 3, 0], 2).tolist() == [1, 1 / 3, 1 / 3, 1 / 3, 0]
    assert flagged([5, 4, 3], 2).tolist() == [1, 1, 0]
    assert flagged(np.zeros(812), slots(812)).sum() == pytest.approx(41)


def test_equal_neighbour_averages_are_exactly_equal(counts):
    X = features(counts, MONTHS, 30)
    for column in range(6):
        assert len(np.unique(X[:, column])) == len(np.unique(X[:, column].round(9)))


def test_types_with_nothing_to_learn_from_are_marked(counts):
    late = np.zeros_like(counts)
    late[24:, 0] = 50
    cube = {"none": np.zeros_like(counts), "late": late, "usual": counts}
    df = by_type(cube, MONTHS, list(cube)).set_index("type")
    assert df["enough"].to_dict() == {"none": False, "late": False, "usual": True}
    assert np.isnan(df.loc["late", "model"])


def test_altered_deprivation_file_is_refused(tmp_path):
    path = tmp_path / "x.csv"
    path.write_text("changed")
    with pytest.raises(RuntimeError, match="differs"):
        download_deprivation(path)


def test_deviance():
    assert deviance(np.array([2., 1.]), np.array([2., 1.])) == pytest.approx(0)
    assert deviance(np.array([1.]), np.array([2.])) == pytest.approx(2 * (np.log(.5) + 1))


def scores(model_share, benchmark_share):
    m = month_range("2024-01", f"2024-{len(model_share):02d}")
    return pd.concat([pd.DataFrame({"month": m, "method": k, "caught_share": v})
                      for k, v in ((MAIN, model_share), (BENCHMARK, benchmark_share))])


def test_decision_rule_needs_seven_outright_wins():
    b = [.5] * 12
    assert decide(scores([.6] * 7 + [.1] * 5, b))["use"] == MAIN
    six = decide(scores([.6] * 6 + [.5] * 6, b))
    assert (six["use"], six["wins"], six["ties"], six["needed"]) == (BENCHMARK, 6, 6, 7)


def test_gap_interval_brackets_the_mean():
    lo, hi = gap_interval([.01, -.01, .02, 0, .01, -.02])
    assert lo < 0.01 / 6 < hi


def test_groups():
    actual = np.tile([10., 5, 1, 0], (2, 1))
    same = {BENCHMARK: actual, MAIN: actual[:, ::-1]}
    g = by_group(actual, same, np.array(["1 a", "2 b", "2 b", ""], dtype=object)).set_index(["method", "group"])
    assert g.loc[(BENCHMARK, "1 a"), ["flagged", "ratio", "right"]].tolist() == [1, 1, 1]
    assert g.loc[(BENCHMARK, "1 a"), "recorded"] == pytest.approx(10 / 16)
