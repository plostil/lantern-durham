"""Command line: `python -m lantern phase1` does everything."""
import argparse
import json
import sys

from . import report
from .compare import compare, matches, prototype_counts
from .config import PROCESSED, RAW, REPORTS
from .download import download
from .loader import clean, month_range, monthly_counts, raw_files, read_raw


def phase1(skip_prototype=False):
    try:
        files = raw_files()
        print(f"Using the {len(files)} months already in {RAW}")
    except FileNotFoundError:
        print("Downloading from data.police.uk...")
        download()
        files = raw_files()

    raw = read_raw(files)
    incidents, status = clean(raw)
    PROCESSED.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(exist_ok=True)
    incidents.to_parquet(PROCESSED / "incidents.parquet", index=False)
    months = month_range(min(files), max(files))
    monthly_counts(incidents, months).to_parquet(PROCESSED / "monthly_counts.parquet", index=False)

    note = RAW / "source.json"
    source = json.loads(note.read_text()) if note.exists() else {}
    (REPORTS / "raw_manifest.json").write_text(json.dumps({**source, "sha256": {
        label: digest for label, digest, _ in files.values()}}, indent=2) + "\n")

    result = compared = error = None
    if skip_prototype:
        error = "Skipped with --skip-prototype."
    else:
        print("Loading the same files into the prototype...")
        try:
            before, _ = clean(raw, remove_duplicates=False)
            result, compared = compare(before, prototype_counts(files))
        except RuntimeError as e:
            error = str(e)
    out = REPORTS / "data_quality.md"
    out.write_text(report.render(report.quality(raw, incidents, status, files), source,
                                 result, compared, error), encoding="utf-8")
    print(f"{len(incidents):,} clean incidents. Report: {out}")
    if skip_prototype:
        return 0
    good = result is not None and matches(result)
    print("Loader and prototype totals match." if good else f"Totals not confirmed. {error or 'They differ.'}")
    return 0 if good else 1


def main():
    p = argparse.ArgumentParser(prog="lantern")
    sub = p.add_subparsers(dest="command", required=True)
    one = sub.add_parser("phase1", help="download, clean, compare with the prototype and report")
    one.add_argument("--skip-prototype", action="store_true", help="do not run the browser comparison")
    a = p.parse_args()
    sys.exit(phase1(a.skip_prototype))
