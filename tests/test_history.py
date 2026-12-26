import io
import json
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, HTTPServer

import numpy as np
import pandas as pd
import pytest

from lantern.archive import RemoteFile
from lantern.evaluate import backtest, block_interval
from lantern.history import check_files, judge
from lantern.loader import month_range
from lantern.model import BENCHMARK, CHECKS, MAIN, forecast


def scores(gaps):
    m = month_range("2016-11", "2025-10")[:len(gaps)]
    return pd.concat([pd.DataFrame({"month": m, "method": BENCHMARK, "caught_share": .5}),
                      pd.DataFrame({"month": m, "method": MAIN, "caught_share": .5 + np.array(gaps)})])


def test_rule_needs_both_a_majority_and_a_clear_gap():
    assert judge(scores([.02, .01] * 54))["result"] == "model"
    assert judge(scores([-.02, -.01] * 54))["result"] == "average"
    # many tiny wins, a few large losses: a majority alone is not enough
    many = judge(scores(([.001] * 8 + [-.05]) * 12))
    assert many["wins"] > many["needed"] and many["result"] == "tie"
    # exactly half is not a majority, even with a clear gap
    half = judge(scores([.05, 0] * 54))
    assert half["low"] > 0 and half["wins"] == 54 and half["needed"] == 55 and half["result"] == "tie"


def test_block_interval_is_wider_when_nearby_months_are_alike():
    waves = np.repeat([.01, -.01] * 5, 12)[:108]
    lo, hi = block_interval(waves)
    slo, shi = block_interval(np.random.default_rng(0).permutation(waves))
    assert hi - lo > shi - slo


def test_parallel_and_single_runs_agree():
    counts = np.random.default_rng(0).poisson(.7, (28, 812)).astype(float)
    m = month_range("2020-01", "2022-04")
    one, two = (backtest(counts, m, (BENCHMARK, MAIN), 4, jobs)[0] for jobs in (1, 2))
    pd.testing.assert_frame_equal(one, two)


def test_remote_zip_is_read_in_pieces(monkeypatch):
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    body = io.BytesIO()
    with zipfile.ZipFile(body, "w") as z:
        z.writestr("big.bin", bytes(300_000))
        z.writestr("2020-01/2020-01-durham-street.csv", "wanted")
    data, sent = body.getvalue(), []

    class Handler(BaseHTTPRequestHandler):
        def do_HEAD(self):
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()

        def do_GET(self):
            a, b = map(int, self.headers["Range"][6:].split("-"))
            sent.append(b - a + 1)
            self.send_response(206)
            self.end_headers()
            self.wfile.write(data[a:b + 1])

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        f = io.BufferedReader(RemoteFile(f"http://127.0.0.1:{server.server_port}/a.zip"), 4096)
        assert zipfile.ZipFile(f).read("2020-01/2020-01-durham-street.csv") == b"wanted"
    finally:
        server.shutdown()
    assert sum(sent) < 50_000


def test_changed_old_file_stops_the_run(tmp_path, capsys):
    manifest = tmp_path / "m.json"
    check_files({"2019-05": ("", "x", b"")}, manifest)  # nothing published yet
    manifest.write_text(json.dumps([{"file": "archive/2019-05-durham-street.csv", "sha256": "good"},
                                    {"file": "a.zip!2024-01/2024-01-durham-street.csv", "sha256": "good"}]))
    check_files({"2019-05": ("", "good", b""), "2024-01": ("", "other", b"")}, manifest)
    assert "1 recent files differ" in capsys.readouterr().out
    with pytest.raises(RuntimeError, match="2019-05"):
        check_files({"2019-05": ("", "cut short", b"")}, manifest)


def test_check_model_differs_from_the_main_model():
    m = month_range("2020-01", "2022-02")
    counts = np.random.default_rng(1).poisson(1, (26, 812)).astype(float)
    name = next(iter(CHECKS))
    a = forecast(name, counts, m, 25)
    assert len(np.unique(a)) > 1 and a.shape == (812,)
    assert not np.array_equal(a, forecast(MAIN, counts, m, 25))
