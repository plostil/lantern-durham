"""These need PostgreSQL with PostGIS. Set LANTERN_TEST_DATABASE_URL to a login that may create databases."""
import copy
import json
import os
import re
import socket
import threading
import time
import uuid

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo

from lantern import config
from lantern_app import figures
from lantern_app.database import MIGRATIONS, LoadError, load, main, migrate
from lantern_app.server import create_app, serve

ADMIN = os.environ.get("LANTERN_TEST_DATABASE_URL")
if not ADMIN:
    if os.environ.get("CI"):
        raise RuntimeError("LANTERN_TEST_DATABASE_URL must be set in CI, or the database tests would be skipped.")
    pytest.skip("Set LANTERN_TEST_DATABASE_URL to run the database tests", allow_module_level=True)

DATA = json.loads((config.WEB_DATA / "release.json").read_text(encoding="utf-8"))
TABLES = ["squares", "model_versions", "crime_types", "monthly_counts", "forecasts", "square_sites", "places", "test_results"]


@pytest.fixture
def data():
    return copy.deepcopy(DATA)


@pytest.fixture
def dsn():
    """A new, empty database for each test, removed afterwards."""
    name = f"lantern_test_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(ADMIN, autocommit=True) as admin:
        admin.execute(sql.SQL("create database {}").format(sql.Identifier(name)))
        try:
            yield make_conninfo(ADMIN, dbname=name)
        finally:
            admin.execute(sql.SQL("drop database {} with (force)").format(sql.Identifier(name)))


def rows(dsn):
    """Every row of every table, to show that nothing changed."""
    with psycopg.connect(dsn) as conn:
        return {t: sorted(map(repr, conn.execute(sql.SQL("select * from {}").format(sql.Identifier(t))))) for t in TABLES}


def later(data):
    """A second, different set of figures."""
    data["version"]["data"] = "0" * 64
    data["forecasts"]["all"]["model"][0] = 9.5
    return data


def test_the_api_returns_the_saved_file(dsn, data):
    assert load(data, dsn) == "loaded"
    with TestClient(create_app(dsn)) as client:
        assert client.get("/api/release").json() == DATA


def test_loading_twice_changes_nothing(dsn, data):
    load(data, dsn)
    before = rows(dsn)
    assert load(data, dsn) == "unchanged"
    assert rows(dsn) == before


def drop_a_square(d): d["forecasts"]["all"]["model"].pop()
def forecast_drugs(d): d["forecasts"]["Drugs"] = d["forecasts"]["all"]
def hide_that_drugs_are_police_led(d): next(t for t in d["types"] if t["name"] == "Drugs").update(policeLed=False)
def negative_count(d): d["counts"]["Burglary"][0][2] = -1
def unknown_square(d): d["counts"]["Burglary"][0][0] = 812
def unknown_type(d): d["counts"]["Loitering"] = [[0, 0, 1]]
def counted_twice(d): d["counts"]["Burglary"].append(d["counts"]["Burglary"][0])
def missing_part(d): del d["tests"]
def extra_part(d): d["notes"] = "Not stored anywhere, so reading back would lose it"
def infinite(d): d["forecasts"]["all"]["average"][0] = float("inf")
def missing_forecast(d): del d["forecasts"]["Burglary"]
def wrong_kind(d): d["counts"] = []
def one_square_more(d):
    d["squares"].append({"ref": "Z99", "near": "nowhere"})
    for f in d["forecasts"].values():
        for v in f.values():
            v.append(0 if v is f["level"] else 1)
def a_larger_grid(d):
    d["grid"]["rows"] += 1
    for i in range(28):
        one_square_more(d)
        d["squares"][-1]["ref"] = f"Z{99 + i}"
def wrong_month(d): d["version"]["forecastMonth"] = d["version"]["lastMonth"]


@pytest.mark.parametrize("spoil", [drop_a_square, forecast_drugs, hide_that_drugs_are_police_led, negative_count, unknown_square,
                                   unknown_type, counted_twice, missing_part, extra_part, wrong_month,
                                   infinite, missing_forecast, wrong_kind, one_square_more, a_larger_grid])
def test_a_failed_load_leaves_the_old_figures(dsn, data, spoil):
    load(DATA, dsn)
    before = rows(dsn)
    later(data)
    spoil(data)
    with pytest.raises(LoadError):
        load(data, dsn)
    assert rows(dsn) == before


def test_a_new_version_replaces_the_old_one_and_can_be_undone(dsn, data):
    load(DATA, dsn)
    new = later(data)
    new["squares"][0]["near"] = "a renamed place"
    with TestClient(create_app(dsn)) as client:
        first = client.get("/api/release")
        assert load(new, dsn) == "loaded"
        second = client.get("/api/release", headers={"If-None-Match": first.headers["etag"]})
        assert second.status_code == 200 and second.json() == new
        assert load(DATA, dsn) == "switched back"
        assert client.get("/api/release").json() == DATA
    with psycopg.connect(dsn) as conn:
        assert conn.execute("select count(*), count(*) filter (where is_current) from model_versions").fetchone() == (2, 1)


def test_an_unchanged_release_is_not_sent_again(dsn):
    load(DATA, dsn)
    with TestClient(create_app(dsn)) as client:
        tag = client.get("/api/release").headers["etag"]
        again = client.get("/api/release", headers={"If-None-Match": tag})
        assert again.status_code == 304 and not again.content


def test_forecasts_by_type(dsn):
    load(DATA, dsn)
    with TestClient(create_app(dsn)) as client:
        for name, f in DATA["forecasts"].items():
            got = client.get(f"/api/forecasts/{name}").json()
            assert {k: got[k] for k in f} == f and got["recommended"] == "average"
        for name, words in {"Drugs": "police search", "Possession of weapons": "police search", "Robbery": "too few", "Nonsense": "no such"}.items():
            r = client.get(f"/api/forecasts/{name}")
            assert r.status_code == 404 and words in r.json()["detail"]


def test_square_outlines_match_the_grid(dsn):
    load(DATA, dsn)
    with TestClient(create_app(dsn)) as client:
        shapes = client.get("/api/squares").json()["features"]
    assert len(shapes) == config.N_CELLS
    g = DATA["grid"]
    for c in (0, 27, 28, 811):
        xs, ys = zip(*shapes[c]["geometry"]["coordinates"][0])
        assert shapes[c]["id"] == c and shapes[c]["properties"]["ref"] == DATA["squares"][c]["ref"]
        assert min(xs) == pytest.approx(g["west"] + c % 28 * g["width"], abs=1e-6)
        assert max(ys) == pytest.approx(g["north"] - c // 28 * g["height"], abs=1e-6)
    with psycopg.connect(dsn) as conn:  # about 250 m by 250 m on the ground
        low, high = conn.execute("select min(st_area(outline::geography)), max(st_area(outline::geography)) from squares").fetchone()
    assert 62_000 < low <= high < 63_500


def test_the_website_can_read_but_not_change(dsn):
    load(DATA, dsn)
    app = create_app(dsn)
    with TestClient(app) as client:
        assert client.get("/api/release").status_code == 200
        pool = next(c.cell_contents for r in app.routes if getattr(r, "path", "") == "/api/squares"
                    for c in r.endpoint.__closure__ if hasattr(c.cell_contents, "connection"))
        for table in TABLES:
            for change in ("delete from {}", "truncate {}"):
                with pytest.raises(psycopg.Error), pool.connection() as conn:
                    conn.execute(sql.SQL(change).format(sql.Identifier(table)))
        for method in ("post", "put", "patch", "delete"):
            assert getattr(client, method)("/api/release").status_code == 405
    with psycopg.connect(dsn) as conn:
        assert conn.execute("""select count(*) from information_schema.role_table_grants
                               where grantee = 'lantern_app' and privilege_type <> 'SELECT'""").fetchone()[0] == 0


def test_an_ordinary_owner_login_is_enough(dsn):
    """Hosted databases do not hand out a superuser. The owner needs only to create roles."""
    login = f"lantern_owner_{uuid.uuid4().hex[:8]}"
    name = psycopg.conninfo.conninfo_to_dict(dsn)["dbname"]
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute("create extension postgis")
        had = admin.execute("select 1 from pg_roles where rolname = 'lantern_app'").fetchone()
        admin.execute(sql.SQL("create role {} login createrole password 'test-only'").format(sql.Identifier(login)))
        if had:
            admin.execute(sql.SQL("grant lantern_app to {} with admin option").format(sql.Identifier(login)))
        admin.execute(sql.SQL("alter database {} owner to {}").format(sql.Identifier(name), sql.Identifier(login)))
    owner = make_conninfo(dsn, user=login, password="test-only")
    try:
        assert load(DATA, owner) == "loaded"
        with TestClient(create_app(owner)) as client:
            assert client.get("/api/release").json() == DATA
    finally:
        with psycopg.connect(dsn, autocommit=True) as admin:
            admin.execute(sql.SQL("reassign owned by {} to current_user").format(sql.Identifier(login)))
            admin.execute(sql.SQL("drop owned by {} cascade").format(sql.Identifier(login)))
            admin.execute(sql.SQL("drop role {}").format(sql.Identifier(login)))


def test_problems_are_reported_without_details(dsn):
    with TestClient(create_app(make_conninfo(dsn, port=1, password="secret-word")), raise_server_exceptions=False) as client:
        assert client.get("/api/health").json() == {"status": "ok"}  # works with no database
    with psycopg.connect(dsn) as conn:
        migrate(conn)
    with TestClient(create_app(dsn)) as client:
        empty = client.get("/api/release")
        assert empty.status_code == 503 and "No figures" in empty.json()["detail"]
        with psycopg.connect(dsn) as conn:
            conn.execute("drop table model_versions cascade")
        broken = client.get("/api/release")
        assert broken.status_code == 503 and not re.search("model_versions|relation", broken.text)
        assert client.get("/api/nothing-here").status_code == 404


class Gate:
    """Passes connections to the database, and can be shut to act as an outage."""

    def __init__(self, dsn):
        info = psycopg.conninfo.conninfo_to_dict(dsn)
        self.target = (info.get("host", "localhost"), int(info.get("port", 5432)))
        self.open, self.live = True, []
        self.door = socket.create_server(("127.0.0.1", 0))
        self.dsn = make_conninfo(dsn, host="127.0.0.1", port=self.door.getsockname()[1])
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        while True:
            try:
                a, _ = self.door.accept()
            except OSError:
                return
            if not self.open:
                a.close()
                continue
            b = socket.create_connection(self.target)
            self.live += [a, b]
            for x, y in ((a, b), (b, a)):
                threading.Thread(target=self.copy, args=(x, y), daemon=True).start()

    @staticmethod
    def copy(x, y):
        try:
            while chunk := x.recv(65536):
                y.sendall(chunk)
        except OSError:
            pass

    def shut(self):
        self.open = False
        for s in self.live:
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            s.close()
        self.live = []


def test_the_site_recovers_soon_after_an_outage(dsn):
    load(DATA, dsn)
    gate = Gate(dsn)
    try:
        with TestClient(create_app(gate.dsn)) as client:
            assert client.get("/api/release").status_code == 200
            gate.shut()
            assert client.get("/api/release").status_code == 503
            until = time.monotonic() + 8
            while time.monotonic() < until:
                client.get("/api/release")
            gate.open = True
            start = time.monotonic()
            while client.get("/api/release").status_code != 200:
                assert time.monotonic() - start < 10
            assert time.monotonic() - start < 6
    finally:
        gate.door.close()


def test_a_stuck_database_does_not_stop_the_health_check(dsn):
    load(DATA, dsn)
    with TestClient(create_app(dsn)) as client, psycopg.connect(dsn) as blocker:
        blocker.execute("lock table model_versions in access exclusive mode")
        codes = []
        waiting = [threading.Thread(target=lambda: codes.append(client.get("/api/release").status_code)) for _ in range(60)]
        for t in waiting:
            t.start()
        time.sleep(1)
        start = time.monotonic()
        assert client.get("/api/health").status_code == 200
        assert time.monotonic() - start < 2
        for t in waiting:
            t.join(30)
        assert codes == [503] * 60  # each gave up; none hangs


def test_monitors_may_ask_for_headers_only(dsn):
    load(DATA, dsn)
    with TestClient(create_app(dsn)) as client:
        for path in ("health", "release", "squares", "forecasts/all"):
            r = client.head(f"/api/{path}")
            assert r.status_code == 200 and not r.content


@pytest.mark.parametrize("password", ["se%cretWord", "se@cretWord"])
def test_a_mistyped_address_does_not_reveal_the_password(monkeypatch, capsys, password):
    monkeypatch.setenv("DATABASE_URL", f"postgresql://someone:{password}@localhost/x")
    assert main() == 1 and serve() == 1
    out = "".join(capsys.readouterr())
    assert "not a valid address" in out and "cretWord" not in out


def test_pages_carry_safety_headers(dsn):
    with TestClient(create_app(dsn)) as client:
        h = client.get("/api/health").headers
    assert h["x-content-type-options"] == "nosniff" and "frame-ancestors 'none'" in h["content-security-policy"]


def test_a_database_file_must_not_change_after_it_has_run(dsn, tmp_path):
    (tmp_path / "001_a.sql").write_text("create table a (x int)")
    with psycopg.connect(dsn) as conn:
        migrate(conn, tmp_path)
        migrate(conn, tmp_path)
        (tmp_path / "001_a.sql").write_text("create table a (x text)")
        with pytest.raises(LoadError, match="has changed"):
            migrate(conn, tmp_path)
    assert list(MIGRATIONS.glob("*.sql"))


def test_the_command_explains_what_went_wrong(monkeypatch, capsys):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert main() == 1
    assert "Set DATABASE_URL" in capsys.readouterr().out
