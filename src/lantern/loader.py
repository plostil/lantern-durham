"""Read raw police files, record every row that is dropped and why, and build model inputs."""
import hashlib
import io
import re
import zipfile
from pathlib import PurePosixPath

import numpy as np
import pandas as pd

from .config import (CRIME_TYPES, FORCE, KX, KY, LAT0, LON0, N_CELLS, NX, NY, POLICE_LED,
                     RAW, SIDE)

COLUMNS = ["Crime ID", "Month", "Longitude", "Latitude", "LSOA code", "Crime type"]
NAME = re.compile(rf"(\d{{4}}-\d{{2}})-{FORCE}-street\.csv")
MONTH = r"\d{4}-(?:0[1-9]|1[0-2])"


def file_month(path):
    """Month of a police street file for this force, or None for any other file."""
    found = NAME.fullmatch(PurePosixPath(path).name)
    return found[1] if found else None


def raw_files(folder=RAW):
    """Map each month to (path label, checksum, bytes), from zips or loose CSV files."""
    seen = {}
    for path in sorted(folder.rglob("*")):
        if path.suffix.lower() == ".zip":
            with zipfile.ZipFile(path) as z:
                items = [(f"{path.name}!{n}", z.read(n)) for n in z.namelist() if file_month(n)]
        elif file_month(path.name):
            items = [(str(path.relative_to(folder)), path.read_bytes())]
        else:
            continue
        for label, body in items:
            month, digest = file_month(label.split("!")[-1]), hashlib.sha256(body).hexdigest()
            if month in seen:
                if seen[month][1] != digest:
                    raise ValueError(f"{month} appears twice with different contents: "
                                     f"{seen[month][0]} and {label}. Keep only one.")
                continue
            seen[month] = (label, digest, body)
    if not seen:
        raise FileNotFoundError(f"No {FORCE} street files in {folder}")
    return {m: seen[m] for m in sorted(seen)}


def read_raw(files):
    frames = []
    for month, (label, _, body) in files.items():
        df = pd.read_csv(io.BytesIO(body), dtype=str, keep_default_na=False, encoding="utf-8-sig")
        missing = [c for c in COLUMNS if c not in df]
        if missing:
            raise ValueError(f"{label} lacks columns: {', '.join(missing)}")
        wrong = df["Month"].str.fullmatch(MONTH) & df["Month"].ne(month)
        if wrong.any():
            raise ValueError(f"{label} holds {wrong.sum()} rows from another month.")
        df["file_month"] = month
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def cell_of(lon, lat):
    """Square number for each point, or -1 outside the map. Mirrors px() and cell() in the prototype."""
    x = np.floor((np.asarray(lon, float) - LON0) * KX / SIDE)
    y = np.floor((LAT0 - np.asarray(lat, float)) * KY / SIDE)
    ok = (x >= 0) & (y >= 0) & (x < NX) & (y < NY)
    return np.where(ok, np.where(ok, y, 0) * NX + np.where(ok, x, 0), -1).astype(int)


def clean(raw, remove_duplicates=True):
    """Return (clean incidents, status for every raw row). Each row gets exactly one status."""
    lon = pd.to_numeric(raw["Longitude"], errors="coerce")
    lat = pd.to_numeric(raw["Latitude"], errors="coerce")
    cell = cell_of(lon, lat)
    published = [c for c in raw.columns if c != "file_month"]
    has_id = raw["Crime ID"].ne("")

    status = pd.Series("kept", index=raw.index)
    checks = [  # the first failing check wins
        ("bad month", ~raw["Month"].str.fullmatch(MONTH)),
        ("missing crime type", raw["Crime type"].eq("")),
        ("missing location", ~(np.isfinite(lon) & np.isfinite(lat))),
        ("outside the map", pd.Series(cell < 0, index=raw.index)),
        ("identical row with the same crime ID", has_id & raw.duplicated(published)),
    ]
    if not remove_duplicates:  # the prototype keeps them, so the comparison must too
        checks.pop()
    for name, bad in checks:
        status[status.eq("kept") & bad] = name

    keep = status.eq("kept")
    # Crime ID, street name and outcome are deliberately not carried forward.
    out = pd.DataFrame({
        "month": raw["Month"], "longitude": lon, "latitude": lat, "cell": cell,
        "crime_type": raw["Crime type"], "lsoa_code": raw["LSOA code"],
    })[keep].reset_index(drop=True)
    out["in_default_forecast"] = ~out["crime_type"].isin(POLICE_LED)
    return out, status


def month_range(first, last):
    return [str(p) for p in pd.period_range(first, last, freq="M")]


def monthly_counts(incidents, months):
    """Every square, month and crime type, zeros included, ready for Phase 2.

    Pass only months that have a file: a missing month is unknown, not zero crime.
    """
    types = sorted(set(CRIME_TYPES) | set(incidents["crime_type"]))
    index = pd.MultiIndex.from_product([range(N_CELLS), months, types],
                                       names=["cell", "month", "crime_type"])
    counts = (incidents.groupby(["cell", "month", "crime_type"]).size()
              .reindex(index, fill_value=0).rename("incidents").reset_index())
    if counts["incidents"].sum() != len(incidents):
        raise ValueError("Some incidents fall in months that were not listed.")
    counts["in_default_forecast"] = ~counts["crime_type"].isin(POLICE_LED)
    return counts
