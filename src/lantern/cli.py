"""Command line: `python -m lantern phase1` does everything."""
import argparse
import json
import sys

from . import report
from .compare import compare, matches, prototype_counts
from .config import MONTHS, PROCESSED, RAW, REPORTS
from .download import download
from .loader import clean, monthly_counts, raw_files, read_raw


def origin(label, source):
    if source and label.split("!")[0] == source["file"]:
        return {"source": source["source"], "downloaded": source["downloaded"]}
    return {"source": "added by hand"}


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
    monthly_counts(incidents, list(files)).to_parquet(PROCESSED / "monthly_counts.parquet", index=False)

    note = RAW / "source.json"
    source = json.loads(note.read_text()) if note.exists() else {}
    (REPORTS / "raw_manifest.json").write_text(json.dumps([
        {"file": label, "sha256": digest, **origin(label, source)}
        for label, digest, _ in files.values()], indent=2) + "\n")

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
    complete = len(files) >= MONTHS and len(files) == len(report.month_range(min(files), max(files)))
    if not complete:
        print(f"Warning: the data is incomplete. {len(files)} months found, {MONTHS} in a row needed.")
    if skip_prototype:
        return 0 if complete else 1
    good = result is not None and matches(result)
    print(f"Loader and prototype totals match for the {len(compared)} months compared." if good else f"Totals not confirmed. {error or 'They differ.'}")
    return 0 if good and complete else 1


def main():
    p = argparse.ArgumentParser(prog="lantern")
    sub = p.add_subparsers(dest="command", required=True)
    one = sub.add_parser("phase1", help="download, clean, compare with the prototype and report")
    one.add_argument("--skip-prototype", action="store_true", help="do not run the browser comparison")
    sub.add_parser("phase2", help="test the model against the baselines and report")
    sub.add_parser("history", help="retest the model on 108 older months and report")
    sub.add_parser("streets", help="fetch the app's street map")
    sub.add_parser("release", help="write the figures the app shows")
    sub.add_parser("load", help="put the figures in the database")
    boss = sub.add_parser("admin", help="make an admin account, or let an admin back in")
    boss.add_argument("username")
    sub.add_parser("serve", help="run the website with its database")
    a = p.parse_args()
    if a.command == "phase2":
        from .phase2 import phase2
        sys.exit(phase2())
    if a.command == "streets":
        from .streets import streets
        sys.exit(streets())
    if a.command == "release":
        from .release import release
        sys.exit(release())
    if a.command == "load":
        from lantern_app.database import main as load
        sys.exit(load())
    if a.command == "admin":
        from lantern_app.database import admin
        sys.exit(admin(a.username))
    if a.command == "serve":
        from lantern_app.server import serve
        sys.exit(serve())
    if a.command == "history":
        from .history import history
        sys.exit(history())
    sys.exit(phase1(a.skip_prototype))
