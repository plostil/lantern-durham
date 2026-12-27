"""Copy the live database to a file, and put a copy back into a new, empty database.

Runs PostgreSQL's own tools through Docker, so their version matches wherever this is run.
"""
import datetime
import os
import subprocess
from pathlib import Path

import psycopg

from .database import LoadError, url

DOCKER = ["docker", "run", "--rm", "-i", "-e", "DATABASE_URL", "postgres:17"]
# PostGIS's own table and comments belong to the host's administrator, who puts them there with the extension.
DUMP = 'pg_dump --no-owner --no-comments --exclude-table-data=spatial_ref_sys --format=custom "$DATABASE_URL"'
RESTORE = 'pg_restore --no-owner --single-transaction --exit-on-error --dbname "$DATABASE_URL"'


def run(command, local, dsn, **files):
    try:
        done = subprocess.run([*([] if local else DOCKER), "sh", "-c", command], env=os.environ | {"DATABASE_URL": dsn}, **files)
    except FileNotFoundError:
        raise LoadError("Docker was not found. Install it from https://docs.docker.com/get-docker/ and start it.") from None
    if done.returncode:
        raise LoadError("PostgreSQL's tool stopped with the message above. If it mentions Docker, check that Docker is running.")
    return done


def backup(folder=".", local=False):
    """Returns the new file. A copy that fails or cannot be read back leaves nothing behind, and never replaces an older one."""
    dsn = url()
    out = Path(folder) / f"lantern-{datetime.datetime.now():%Y-%m-%d-%H%M%S}.dump"
    part = out.with_suffix(".part")
    try:
        with part.open("xb") as f:
            run(DUMP, local, dsn, stdout=f)
        with part.open("rb") as f:
            listing = run("pg_restore --list", local, dsn, stdin=f, stdout=subprocess.PIPE).stdout.decode()
        if "TABLE DATA public change_record" not in listing:
            raise LoadError("The copy does not hold the change record, so it was thrown away. Is this the right database?")
        part.rename(out)
    finally:
        part.unlink(missing_ok=True)
    return out


def restore(file, local=False):
    """Put a copy into an empty database. Returns how many accounts, entries and recorded changes it now holds."""
    dsn = url()
    if not Path(file).is_file():
        raise LoadError(f"There is no file called {file}.")
    try:
        with psycopg.connect(dsn) as conn:
            if conn.execute("select to_regclass('public.schema_migrations')").fetchone()[0]:
                raise LoadError("This database is already in use. Restore into a new, empty one, so nothing is overwritten.")
            # Roles are not part of a copy, and the tables' permissions refer to this one.
            if not conn.execute("select 1 from pg_roles where rolname = 'lantern_app'").fetchone():
                conn.execute("create role lantern_app nologin")
            conn.execute("grant lantern_app to current_user")
        with open(file, "rb") as f:
            run(RESTORE, local, dsn, stdin=f)
        with psycopg.connect(dsn) as conn:
            return conn.execute("""select (select count(*) from users), (select count(*) from log_entries where not removed),
                                          (select count(*) from change_record)""").fetchone()
    except psycopg.Error as e:
        raise LoadError(f"Not restored. {e}") from e
