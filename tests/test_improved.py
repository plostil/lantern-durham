"""The improved model must see nothing from the month it forecasts, or later."""
import numpy as np

from lantern import improved as im


def small(months=30):
    cube = np.zeros((months, im.WIDE * im.HIGH, len(im.TYPES)), np.float32)
    squares = im.map_squares()[:60]
    cube[:, squares, 0] = np.random.default_rng(1).poisson(np.linspace(0, 6, 60), (months, 60))
    return cube


def test_later_months_change_nothing():
    a, b = small(), small()
    b[20:] = 50
    assert (im.examples(a, 20)[0] == im.examples(b, 20)[0]).all()
    assert (im.forecasts(a[:21], 20, 20, 1) == im.forecasts(b[:21], 20, 20, 1)).all()


def test_fading_average():
    counts = np.array([[8.0], [0.0], [4.0]])
    assert np.isclose(im.fading(counts, 1)[0], (8 * 0.25 + 4) / 1.75)


def test_inputs_match_their_names_and_the_map():
    cube = small()
    x = im.inputs(cube, im.map_squares())
    assert x.shape == (812, len(im.INPUTS))
    assert np.allclose(x[:, im.INPUTS.index("Last 12 months")], cube[-12:, im.map_squares()].sum(axis=2).mean(axis=0))


def test_the_rule_needs_both_parts():
    base = np.zeros(48)
    assert im.judge(base + 0.01, base)["result"] == "better"
    assert im.judge(np.tile([0.01, -0.01], 24), base)["result"] == "tie"
    assert im.judge(np.r_[np.full(24, 0.02), np.zeros(24)], base)["result"] == "tie"  # 24 wins of 48 is not enough
