"""Retest on older months, following docs/history_protocol.md."""
import json

import numpy as np
import pandas as pd

from . import history_report
from .archive import download_history
from .config import HISTORY, HISTORY_FIRST, HISTORY_LAST, N_CELLS, POLICE_LED, REPORTS
from .evaluate import backtest, block_interval, decide, summary, wide
from .loader import clean, month_range, raw_files, read_raw
from .model import BENCHMARK, MAIN

TEST = 108
LEADS = {"Other theft": 98.3, "Burglary": 98.3, "Other crime": 98.3}
LONG = "All earlier months"
POINTS_CHANGED = ("2022-07", "2023-06")


def load():
    absent = download_history()
    if absent:
        raise RuntimeError(f"The archives have no file for {', '.join(absent)}.")
    months = month_range(HISTORY_FIRST, HISTORY_LAST)
    files = {m: f for m, f in raw_files(HISTORY).items() if m in months}
    try:
        files |= {m: f for m, f in raw_files().items() if m in months}  # the Phase 1 files where they overlap
    except FileNotFoundError:
        pass
    raw = read_raw(files)
    incidents, status = clean(raw)
    return months, incidents[~incidents["crime_type"].isin(POLICE_LED)], status, files


def grid(incidents, months):
    return (incidents.groupby(["month", "cell"]).size().unstack(fill_value=0)
            .reindex(index=months, columns=range(N_CELLS), fill_value=0).to_numpy(float))


def judge(scores, level=95):
    """Apply the retest rule: a majority of months, and an interval that excludes zero."""
    d = decide(scores)
    lo, hi = block_interval(d["gaps"], level)
    if d["wins"] >= d["needed"] and lo > 0:
        result = "model"
    elif d["losses"] >= d["needed"] and hi < 0:
        result = "average"
    else:
        result = "tie"
    return {**d, "low": lo, "high": hi, "level": level, "result": result}


def history():
    months, incidents, status, files = load()
    print(f"{len(incidents):,} incidents over {len(months)} months. Testing on {TEST} months...")
    counts = grid(incidents, months)
    scores, _ = backtest(counts, months, test=TEST, jobs=-1)
    skip = month_range(*POINTS_CHANGED)
    w = wide(scores)
    r = {
        "months": months, "incidents": len(incidents), "status": status.value_counts().to_dict(),
        "scores": scores, "summary": summary(scores), "verdict": judge(scores),
        "without_change": judge(scores[~scores["month"].isin(skip)]),
        "years": pd.DataFrame({"average": w[BENCHMARK], "model": w[MAIN], "gap": w[MAIN] - w[BENCHMARK],
                               "won": (w[MAIN] - w[BENCHMARK]).round(12) > 0,
                               "months": 1}).groupby(w.index.str[:4]).agg(
            {"average": "mean", "model": "mean", "gap": "mean", "won": "sum", "months": "sum"}),
        "leads": {},
    }
    for t, level in LEADS.items():
        s, _ = backtest(grid(incidents[incidents["crime_type"].eq(t)], months), months, (BENCHMARK, LONG, MAIN), TEST, -1)
        w = wide(s)
        long_gap = (w[MAIN] - w[LONG]).dropna()
        r["leads"][t] = {**judge(s, level), **w.mean().to_dict(),
                         "long_gap": long_gap.mean(), "long_interval": block_interval(long_gap, level),
                         "incidents": int(s.loc[s["method"].eq(MAIN), "recorded"].sum())}
    REPORTS.mkdir(exist_ok=True)
    scores.round(6).to_csv(REPORTS / "history_backtest.csv", index=False)
    (REPORTS / "history_manifest.json").write_text(json.dumps(
        [{"file": label, "sha256": digest} for label, digest, _ in files.values()], indent=2) + "\n")
    history_report.chart(r, REPORTS / "history.png")
    (REPORTS / "history_results.md").write_text(history_report.results(r), encoding="utf-8")
    v = r["verdict"]
    print(f"{MAIN} won {v['wins']} of {v['months']} months; {v['needed']} were needed. Result: {v['result']}.")
    return 0
