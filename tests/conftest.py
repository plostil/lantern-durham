"""Shared by the tests that need PostgreSQL with PostGIS. LANTERN_TEST_DATABASE_URL is a login that may create databases."""
import copy
import json
import os
import uuid

import pytest

from lantern import config

ADMIN = os.environ.get("LANTERN_TEST_DATABASE_URL")
if not ADMIN and os.environ.get("CI"):
    raise RuntimeError("LANTERN_TEST_DATABASE_URL must be set in CI, or the database tests would be skipped.")
DATA = json.loads((config.WEB_DATA / "release.json").read_text(encoding="utf-8"))


@pytest.fixture
def data():
    return copy.deepcopy(DATA)


@pytest.fixture
def dsn():
    """A new, empty database for each test, removed afterwards."""
    if not ADMIN:
        pytest.skip("Set LANTERN_TEST_DATABASE_URL to run the database tests")
    import psycopg
    from psycopg import sql
    from psycopg.conninfo import make_conninfo

    name = f"lantern_test_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(ADMIN, autocommit=True) as admin:
        admin.execute(sql.SQL("create database {}").format(sql.Identifier(name)))
        try:
            yield make_conninfo(ADMIN, dbname=name)
        finally:
            admin.execute(sql.SQL("drop database {} with (force)").format(sql.Identifier(name)))
