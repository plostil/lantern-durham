"""Retest on older months, following docs/history_protocol.md."""
import json

import numpy as np
import pandas as pd

from . import history_report
from .archive import download_history
from .config import HISTORY, HISTORY_FIRST, HISTORY_LAST, N_CELLS, POLICE_LED, REPORTS
from .evaluate import backtest, block_interval, decide, summary, wide
from .loader import clean, file_month, month_range, raw_files, read_raw
from .model import BENCHMARK, CHECKS, MAIN

TEST = 108
LEADS = {"Other theft": 98.3, "Burglary": 98.3, "Other crime": 98.3}
LONG = "All earlier months"
NO_NEARBY = next(iter(CHECKS))
PHASE1_FIRST = "2023-11"
POINTS_CHANGED = ("2022-07", "2023-06")


def check_files(files, manifest):
    """Stop if a file differs from the one behind the published results."""
    if not manifest.exists():
        return
    known = {file_month(d["file"].split("!")[-1]): d["sha256"] for d in json.loads(manifest.read_text())}
    changed = [m for m, (_, digest, _) in files.items() if known.get(m, digest) != digest]
    # The police add outcomes to recent files, so the archive copies of these months differ harmlessly.
    recent = [m for m in changed if m >= PHASE1_FIRST]
    if len(recent) < len(changed):
        raise RuntimeError(f"Files changed or damaged: {', '.join(m for m in changed if m not in recent)}. "
                           "Delete them from data/history/ and run this again.")
    if recent:
        print(f"Note: {len(recent)} recent files differ from those behind the published results.")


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
    check_files(files, REPORTS / "history_manifest.json")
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


def against(w, a, b, level, key):
    gap = (w[a] - w[b]).dropna()
    return {f"{key}_gap": gap.mean(), f"{key}_interval": block_interval(gap, level)}


def history():
    months, incidents, status, files = load()
    print(f"{len(incidents):,} incidents over {len(months)} months. Testing on {TEST} months...")
    counts = grid(incidents, months)
    scores, _ = backtest(counts, months, test=TEST, jobs=-1)
    skip = month_range(*POINTS_CHANGED)
    w = wide(scores)
    r = {
        "months": months, "incidents": len(incidents), "status": status.value_counts().to_dict(),
        "scores": scores, "summary": summary(scores), "verdict": {**judge(scores), **against(w, MAIN, LONG, 95, "long")},
        "without_change": judge(scores[~scores["month"].isin(skip)]),
        "years": pd.DataFrame({"average": w[BENCHMARK], "model": w[MAIN], "gap": w[MAIN] - w[BENCHMARK],
                               "won": (w[MAIN] - w[BENCHMARK]).round(12) > 0,
                               "months": 1}).groupby(w.index.str[:4]).agg(
            {"average": "mean", "model": "mean", "gap": "mean", "won": "sum", "months": "sum"}),
        "leads": {},
    }
    for t, level in LEADS.items():
        s, _ = backtest(grid(incidents[incidents["crime_type"].eq(t)], months), months, (BENCHMARK, LONG, MAIN, NO_NEARBY), TEST, -1)
        w = wide(s)
        r["leads"][t] = {**judge(s, level), **w.mean().to_dict(),
                         **against(w, MAIN, LONG, level, "long"), **against(w, NO_NEARBY, BENCHMARK, level, "plain"),
                         "incidents": int(s.loc[s["method"].eq(MAIN), "recorded"].sum())}
    REPORTS.mkdir(exist_ok=True)
    scores.round(6).to_csv(REPORTS / "history_backtest.csv", index=False)
    (REPORTS / "history_manifest.json").write_text(json.dumps(
        [{"file": label, "sha256": digest} for label, digest, _ in files.values()], indent=2) + "\n")
    pick = lambda v: {k: (round(float(v[k]), 6) if k in ("mean_gap", "low", "high") else v[k])
                      for k in ("wins", "ties", "losses", "months", "needed", "result", "mean_gap", "low", "high")}
    (REPORTS / "history_summary.json").write_text(json.dumps({
        "from": months[-TEST], "to": months[-1], "verdict": pick(r["verdict"]),
        "share": {m: round(float(v), 6) for m, v in r["summary"]["mean"].items()},
        "leads": {t: {**pick(v), "average": round(float(v[BENCHMARK]), 6), "model": round(float(v[MAIN]), 6),
                      "longAverage": round(float(v[LONG]), 6)} for t, v in r["leads"].items()},
    }, indent=2) + "\n")
    history_report.chart(r, REPORTS / "history.png")
    (REPORTS / "history_results.md").write_text(history_report.results(r), encoding="utf-8")
    v = r["verdict"]
    print(f"{MAIN} won {v['wins']} of {v['months']} months; {v['needed']} were needed. Result: {v['result']}.")
    return 0
