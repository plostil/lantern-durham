"""Set up the database and load the published figures into it."""
import getpass
import hashlib
import json
import os

import psycopg
from psycopg.conninfo import conninfo_to_dict

from lantern.config import ROOT, WEB_DATA

from . import figures
from .accounts import LONGEST, SHORTEST

MIGRATIONS = ROOT / "db"
LOCK = 20261101  # any fixed number: stops two loads running at once


class LoadError(Exception):
    """The figures were refused. Whatever was on show before is still there."""


def url():
    value = os.environ.get("DATABASE_URL")
    if not value:
        raise LoadError("Set DATABASE_URL to the database's address. docs/running.md shows how.")
    try:
        host = conninfo_to_dict(value).get("host", "")
        good = "@" not in host
    except psycopg.Error:
        good, host = False, ""
    if not good:  # the usual message would repeat part of the password
        raise LoadError("DATABASE_URL is not a valid address. Characters such as % and @ in a password must be written as %25 and %40.")
    if "-pooler." in host:  # a shared connection would forget that it had dropped to the website's role
        raise LoadError("DATABASE_URL is a pooled address. Use the direct one, which has no -pooler in it.")
    return value


def ask_url():
    """Ask for the address if none is set. It is not shown, saved in the terminal's history, or left set afterwards."""
    if not os.environ.get("DATABASE_URL"):
        os.environ["DATABASE_URL"] = getpass.getpass("Database address (it will not be shown as you paste it): ").strip()


def migrate(conn, folder=MIGRATIONS):
    """Run each numbered SQL file once, in order. A file that has run must not change afterwards."""
    conn.execute("""create table if not exists schema_migrations (
                      name text primary key, checksum text not null, applied_at timestamptz not null default now())""")
    done = dict(conn.execute("select name, checksum from schema_migrations").fetchall())
    for path in sorted(folder.glob("*.sql")):
        body = path.read_text(encoding="utf-8")
        digest = hashlib.sha256(body.encode()).hexdigest()
        if path.name in done:
            if done[path.name] != digest:
                raise LoadError(f"{path.name} has changed since it was applied. Add a new numbered file instead.")
            continue
        conn.execute(body)
        conn.execute("insert into schema_migrations (name, checksum) values (%s, %s)", (path.name, digest))


def load(data, dsn=None):
    """Put one set of figures on show. Everything happens in one transaction, so it all works or nothing changes.

    Returns "loaded", "switched back" for a set that was loaded before, or "unchanged".
    """
    dsn = dsn or url()
    try:
        figures.check(data)
        with psycopg.connect(dsn) as conn:
            conn.execute("select pg_advisory_xact_lock(%s)", (LOCK,))
            migrate(conn)
            digest = figures.checksum(data)
            now = figures.current(conn)
            if now and now[1] == digest:
                return "unchanged"
            known = conn.execute("select id from model_versions where checksum = %s", (digest,)).fetchone()
            figures.write_squares(conn, data)
            version = known[0] if known else figures.write(conn, data)
            if figures.read(conn, version) != data:
                raise LoadError("The figures read back from the database differ from the file, so they were not loaded.")
            conn.execute("update model_versions set is_current = false where is_current")
            conn.execute("update model_versions set is_current = true where id = %s", (version,))
            return "switched back" if known else "loaded"
    except psycopg.OperationalError as e:
        raise LoadError(f"The database could not be reached: {e}") from e
    except (psycopg.Error, AttributeError, KeyError, IndexError, TypeError, ValueError) as e:
        raise LoadError(f"The figures were refused: {type(e).__name__}: {e}") from e


def admin(username):
    """`lantern admin NAME`: make the first admin account, or let an admin back in."""
    from .members import set_admin

    try:
        with psycopg.connect(url()) as conn:
            conn.execute("select pg_advisory_xact_lock(%s)", (LOCK,))
            if not conn.execute("select to_regclass('public.users')").fetchone()[0]:
                migrate(conn)  # only when new, so that a password reset never changes the tables of a live site
            password = set_admin(conn, username)
    except (LoadError, ValueError) as e:
        print(e)
        return 1
    except psycopg.errors.CheckViolation:
        print("Use 3 to 30 lower-case letters, numbers, hyphens or underscores for the username.")
        return 1
    except psycopg.Error as e:
        print(f"No account was made. {e}")
        return 1
    print(f"Admin account: {username}\nTemporary password: {password}\nIt is shown only once. You will choose your own when you sign in.")
    return 0


def first_admin():
    """Make the first admin from the host's settings, for hosts with no command line. The password never reaches the log."""
    from .members import first_admin

    password = os.environ.get("LANTERN_FIRST_ADMIN_PASSWORD")
    if not password:
        return
    username = os.environ.get("LANTERN_FIRST_ADMIN", "demo-admin")
    if not SHORTEST <= len(password) <= LONGEST:
        raise LoadError(f"LANTERN_FIRST_ADMIN_PASSWORD must have {SHORTEST} to {LONGEST} characters.")
    try:
        with psycopg.connect(url()) as conn:
            conn.execute("select pg_advisory_xact_lock(%s)", (LOCK,))
            made = first_admin(conn, username, password)
    except (psycopg.Error, ValueError) as e:
        raise LoadError(f"The first admin account was not made: {type(e).__name__}") from e
    if made:
        print(f"Made the first admin account, {username}. Its password is in the host's settings and must be changed at first sign-in.")


def main(path=None):
    path = path or WEB_DATA / "release.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        result = load(data)
    except (LoadError, OSError, json.JSONDecodeError) as e:
        print(f"Not loaded. {e}")
        return 1
    print(f"Forecast for {data['version']['forecastMonth']}: {result}. Version {figures.checksum(data)[:8]}.")
    return 0
