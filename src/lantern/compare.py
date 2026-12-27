"""Check the loader against the prototype, using the same raw files."""
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import pandas as pd

from .config import MONTHS, N_CELLS, POLICE_LED, PROTOTYPE, ROOT
from .loader import month_range

SCRIPT = ROOT / "tests" / "prototype_totals.cjs"


def prototype_counts(files):
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Node.js is needed to run the prototype. See docs/running.md.")
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "csv"
        folder.mkdir()
        for month, (_, _, body) in files.items():
            (folder / f"{month}-durham-street.csv").write_bytes(body)
        out = Path(tmp) / "out.json"
        run = subprocess.run([node, str(SCRIPT), str(PROTOTYPE), str(folder), str(out)],
                             cwd=ROOT, capture_output=True, text=True, timeout=600)
        if run.returncode:
            raise RuntimeError(f"The prototype check failed: {run.stderr.strip()}")
        return json.loads(out.read_text())


def compare(incidents, theirs):
    """Compare counts by month and by square. `incidents` must still contain any duplicates."""
    # The prototype keeps only its newest months, so work out here which those should be.
    months = month_range(incidents["month"].min(), incidents["month"].max())[-MONTHS:]
    if list(theirs["all"]["totals"]) != months:
        raise RuntimeError("The prototype did not return the expected months.")
    views = {
        "All types, drugs and weapons left out": (~incidents["crime_type"].isin(POLICE_LED), theirs["default"]),
        "All types": (pd.Series(True, index=incidents.index), theirs["all"]),
    }
    for t in sorted(set(incidents["crime_type"]) | set(theirs["types"])):
        blank = {"totals": dict.fromkeys(months, 0), "cells": [[0] * N_CELLS for _ in months]}
        views[t] = (incidents["crime_type"].eq(t), theirs["types"].get(t, blank))
    rows = []
    for name, (mask, theirs_view) in views.items():
        mine = (incidents[mask].groupby(["month", "cell"]).size().unstack(fill_value=0)
                .reindex(index=months, columns=range(N_CELLS), fill_value=0))
        totals = pd.Series(theirs_view["totals"]).reindex(months)
        cells = pd.DataFrame(theirs_view["cells"], index=months)
        rows.append({
            "view": name,
            "loader": int(mine.to_numpy().sum()),
            "prototype": int(totals.sum()),
            "months_different": int((mine.sum(axis=1) != totals).sum()),
            "squares_different": int((mine.to_numpy() != cells.to_numpy()).sum()),
        })
    return pd.DataFrame(rows), months


def matches(table):
    return bool((table["loader"].eq(table["prototype"]) & table["months_different"].eq(0)
                 & table["squares_different"].eq(0)).all())


