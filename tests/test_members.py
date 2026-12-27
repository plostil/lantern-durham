"""Signing in, the shared log and the change record. These need LANTERN_TEST_DATABASE_URL; see conftest.py."""
import datetime
import re
import shutil
import threading
import time

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.conninfo import conninfo_to_dict, make_conninfo

from lantern import config
from lantern_app import accounts, backup, database, figures
from lantern_app.database import LoadError, load, migrate
from lantern_app.members import COOKIE, set_admin
from lantern_app.server import address_from, create_app

SITE = "https://testserver"
OWN = "seven quiet river stones"
ENTRY = {"crimeType": "Burglary", "date": "2026-11-02", "square": 459}


class Person(TestClient):
    """A browser: keeps its own cookie and sends the headers a browser would."""

    def __init__(self, app):
        super().__init__(app, base_url=SITE, headers={"Origin": SITE})

    def sign_in(self, name, password=OWN):
        return self.post("/api/login", json={"username": name, "password": password})


@pytest.fixture
def app(dsn, data):
    load(data, dsn)
    with psycopg.connect(dsn) as conn:
        first = set_admin(conn, "boss")
    app = create_app(dsn)
    with TestClient(app):
        app.state.first = first
        yield app


@pytest.fixture
def people(app):
    """Visitor, two officers and an admin, all past their first sign-in."""
    boss = Person(app)
    assert boss.sign_in("boss", app.state.first).json()["user"]["mustChange"]
    assert boss.post("/api/password", json={"current": app.state.first, "new": OWN}).status_code == 200
    out = {"visitor": Person(app), "admin": boss}
    for name in ("sam", "kit"):
        made = boss.post("/api/admin/users", json={"username": name, "role": "officer"}).json()
        out[name] = Person(app)
        assert out[name].sign_in(name, made["password"]).status_code == 200
        assert out[name].post("/api/password", json={"current": made["password"], "new": OWN}).status_code == 200
    return out


def together(dsn, hold, *work):
    """Hold a row until every request is waiting for it, so that they are certain to overlap. Returns their results."""
    out = []
    threads = [threading.Thread(target=lambda w=w: out.append(w())) for w in work]
    with psycopg.connect(dsn) as conn, psycopg.connect(dsn, autocommit=True) as watch:
        conn.execute(hold)
        for i, t in enumerate(threads, 1):
            t.start()
            until = time.monotonic() + 4
            while watch.execute("select count(*) from pg_stat_activity where datname = current_database() and wait_event_type = 'Lock'").fetchone()[0] < i:
                assert time.monotonic() < until, "the request did not wait for the row"
                time.sleep(0.02)
    [t.join() for t in threads]
    return out


def number(people, name):
    return next(u["id"] for u in people["admin"].get("/api/admin/users").json()["users"] if u["username"] == name)


# Who may open what. A new address must be added here, or the first test fails.
ACCESS = {
    ("GET", "/api/health"): "vso", ("GET", "/api/release"): "vso", ("GET", "/api/squares"): "vso",
    ("GET", "/api/forecasts/{crime_type}"): "vso", ("GET", "/api/me"): "vso", ("POST", "/api/login"): "vso", ("POST", "/api/logout"): "vso",
    ("POST", "/api/password"): "so", ("GET", "/api/log"): "so", ("POST", "/api/log"): "so", ("PUT", "/api/log/{number}"): "so",
    ("DELETE", "/api/log/{number}"): "so",
    ("GET", "/api/admin/users"): "o", ("POST", "/api/admin/users"): "o", ("POST", "/api/admin/users/{number}/reset"): "o",
    ("PUT", "/api/admin/users/{number}/access"): "o", ("GET", "/api/admin/changes"): "o",
}
BODIES = {
    "/api/login": {"username": "nobody", "password": "wrong"}, "/api/password": {"current": "wrong", "new": OWN + "s"},
    "/api/log": ENTRY, "/api/log/{number}": ENTRY | {"version": 1}, "/api/admin/users": {"username": "new-one", "role": "officer"},
    "/api/admin/users/{number}/access": {"disabled": False},
}


def test_every_address_is_listed(app):
    found = {(m.upper(), p) for p, methods in app.openapi()["paths"].items() for m in methods if m != "head"}
    assert found == set(ACCESS)


def test_every_address_checks_the_role(people):
    entry = people["sam"].post("/api/log", json=ENTRY).json()
    kit = number(people, "kit")
    for (method, path), allowed in ACCESS.items():
        real = path.replace("{number}", str(kit if "users" in path else entry["id"])).replace("{crime_type}", "all")
        real += "?version=1" if method == "DELETE" else ""
        for letter, who in (("v", "visitor"), ("s", "sam"), ("o", "admin")):
            if method == "DELETE" and letter in allowed or path == "/api/logout" or path.endswith("/reset") and letter == "o":
                continue  # these would end the test's own set-up; they are tested below
            code = people[who].request(method, real, json=BODIES.get(path) if method in ("POST", "PUT") else None).status_code
            if letter in allowed:
                assert code not in (404, 422) and (code != 401 or path == "/api/login"), (who, method, path, code)
                assert code != 403 or (who == "admin" and path == "/api/log/{number}"), (who, method, path, code)
            else:
                assert code == (401 if letter == "v" else 403), (who, method, path, code)


def test_two_people_see_the_same_entry_and_the_record_names_who_added_it(people):
    added = people["sam"].post("/api/log", json=ENTRY)
    assert added.status_code == 201
    seen = people["kit"].get("/api/log").json()
    assert seen["total"] == 1 and seen["entries"][0] == added.json() | {"mine": False}
    assert seen["entries"][0]["addedBy"] == "sam"
    top = people["admin"].get("/api/admin/changes").json()["changes"][0]
    assert (top["actor"], top["action"], top["subject"]) == ("sam", "added", "entry")
    assert top["before"] is None and top["after"] == {"crimeType": "Burglary", "date": "2026-11-02", "square": "L17"}


def test_officers_change_only_their_own_entries_and_admins_may_remove_any(people):
    e = people["sam"].post("/api/log", json=ENTRY).json()
    new = ENTRY | {"crimeType": "Robbery", "version": 1}
    for who in ("kit", "admin"):
        assert people[who].put(f"/api/log/{e['id']}", json=new).status_code == 403
    assert people["kit"].delete(f"/api/log/{e['id']}?version=1").status_code == 403
    assert people["sam"].put(f"/api/log/{e['id']}", json=new).json()["version"] == 2
    assert people["admin"].delete(f"/api/log/{e['id']}?version=2").status_code == 200
    assert people["kit"].get("/api/log").json() == {"entries": [], "total": 0}
    assert people["sam"].put(f"/api/log/{e['id']}", json=new | {"version": 3}).status_code == 404
    record = people["admin"].get("/api/admin/changes").json()["changes"][:3]
    assert [(c["actor"], c["action"]) for c in record] == [("boss", "removed"), ("sam", "changed"), ("sam", "added")]
    assert record[0]["before"]["crimeType"] == "Robbery" and record[0]["after"] is None
    assert record[1]["before"]["crimeType"] == "Burglary"


def test_a_change_to_an_old_version_is_refused_with_the_present_one(people):
    e = people["sam"].post("/api/log", json=ENTRY).json()
    url = f"/api/log/{e['id']}"
    people["sam"].put(url, json=ENTRY | {"crimeType": "Robbery", "version": 1})
    late = people["sam"].put(url, json=ENTRY | {"crimeType": "Shoplifting", "version": 1})
    assert late.status_code == 409 and late.json()["detail"]["entry"]["crimeType"] == "Robbery"
    assert people["admin"].delete(url + "?version=1").status_code == 409


def test_two_changes_at_the_same_moment_cannot_both_be_saved(people, dsn):
    e = people["sam"].post("/api/log", json=ENTRY).json()
    save = lambda: people["sam"].put(f"/api/log/{e['id']}", json=ENTRY | {"version": 1}).status_code
    assert sorted(together(dsn, f"select 1 from log_entries where id = {e['id']} for update", save, save)) == [200, 409]


def test_entries_never_touch_the_figures(app, people, dsn):
    before = people["visitor"].get("/api/release").content
    for t in config.CRIME_TYPES:
        assert people["sam"].post("/api/log", json=ENTRY | {"crimeType": t}).status_code == 201
    with TestClient(create_app(dsn)) as fresh:
        assert fresh.get("/api/release").content == before == people["visitor"].get("/api/release").content
    with psycopg.connect(dsn) as conn:
        version = figures.current(conn)
        assert figures.checksum(figures.read(conn, version[0])) == version[1]


@pytest.mark.parametrize("change", [
    {"crimeType": "Loitering"}, {"date": "2026-02-30"}, {"date": "2019-12-31"}, {"date": "tomorrow"}, {"square": 812}, {"square": -1},
    {"date": (datetime.date.today() + datetime.timedelta(days=2)).isoformat()}, {"note": "a real name"}, {"square": "459"}])
def test_an_entry_has_three_checked_fields_and_no_others(people, change):
    assert people["sam"].post("/api/log", json=ENTRY | change).status_code in (400, 422)
    assert people["sam"].get("/api/log").json()["total"] == 0


def test_the_app_cannot_alter_the_change_record(app, people):
    people["sam"].post("/api/log", json=ENTRY)

    def attempt(*statements):
        with app.state.pool.connection() as conn:
            conn.read_only = False
            try:
                for s in statements:
                    conn.execute(s)
            finally:
                conn.rollback()
                conn.read_only = None
    for bad in ("update change_record set actor = 'kit'", "delete from change_record", "truncate change_record", "delete from log_entries",
                "insert into change_record (actor, action, subject, subject_id) values ('kit', 'added', 'entry', 1)",
                "update log_entries set created_by = 1", "alter table log_entries disable trigger all", "delete from users",
                "drop trigger record_entry on log_entries", "set session_replication_role = replica", "update users set role = 'admin'",
                "update users set username = 'other' where id = 2",
                "select current_actor()"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            attempt("select set_config('lantern.actor', '1', true)", bad)
    # Nothing can be saved without naming who did it, or in the command line's name.
    with pytest.raises(psycopg.Error, match="No user was named"):
        attempt("update log_entries set removed = true")
    with pytest.raises(psycopg.Error, match="cannot act as"):
        attempt("select set_config('lantern.actor', 'command line', true)", "update log_entries set removed = true")


def test_even_the_owner_is_stopped_from_editing_history(people, dsn):
    for bad in ("update change_record set actor = 'kit'", "delete from change_record", "truncate change_record, log_entries, users cascade"):
        with psycopg.connect(dsn) as conn, pytest.raises(psycopg.Error, match="cannot be changed"):
            conn.execute(bad)


def test_the_record_holds_no_passwords_and_pages_back(app, people):
    for _ in range(60):
        people["sam"].post("/api/log", json=ENTRY)
    first = people["admin"].get("/api/admin/changes").json()
    rest = people["admin"].get(f"/api/admin/changes?before={first['changes'][-1]['id']}").json()
    everything = first["changes"] + rest["changes"]
    ids = [c["id"] for c in everything]
    assert first["more"] and not rest["more"] and ids == sorted(set(ids), reverse=True)
    actions = [c["action"] for c in everything if c["subject"] == "account"][::-1]
    assert actions == ["created account", "changed password"] + ["created account", "changed password"] * 2
    assert everything[-1]["actor"] == "command line"
    assert {(c["actor"], c["after"]["username"]) for c in everything if c["action"] == "changed password"} == {(n, n) for n in ("boss", "sam", "kit")}
    assert "argon2" not in str(everything) and OWN not in str(everything)


def test_disabling_or_resetting_an_account_ends_its_access_at_once(people):
    sam, admin, kit = people["sam"], people["admin"], number(people, "kit")
    who = number(people, "sam")
    assert admin.put(f"/api/admin/users/{who}/access", json={"disabled": True}).status_code == 200
    assert sam.get("/api/log").status_code == 401 and sam.sign_in("sam").status_code == 401
    admin.put(f"/api/admin/users/{who}/access", json={"disabled": False})
    assert sam.get("/api/log").status_code == 401  # the old session stays dead
    assert sam.sign_in("sam").status_code == 200
    new = admin.post(f"/api/admin/users/{kit}/reset").json()["password"]
    assert people["kit"].get("/api/log").status_code == 401 and people["kit"].sign_in("kit").status_code == 401
    assert people["kit"].sign_in("kit", new).json()["user"]["mustChange"]
    record = admin.get("/api/admin/changes").json()["changes"][:3]
    assert [(c["actor"], c["action"], c["after"]["username"]) for c in record] == [
        ("boss", "reset password", "kit"), ("boss", "enabled account", "sam"), ("boss", "disabled account", "sam")]


def test_a_temporary_password_must_be_replaced_first(app, people):
    made = people["admin"].post("/api/admin/users", json={"username": "new-one", "role": "admin"}).json()
    new = Person(app)
    new.sign_in("new-one", made["password"])
    for path in ("/api/log", "/api/admin/users", "/api/admin/changes"):
        assert new.get(path).status_code == 403
    change = lambda p: new.post("/api/password", json={"current": made["password"], "new": p})
    for weak in ("short", "eleven char", "aaaaaaaaaaaaaaaaaaa", "my new-one password", made["password"]):
        assert change(weak).status_code == 400
    assert change(OWN).status_code == 200 and new.get("/api/admin/users").status_code == 200


def test_admins_cannot_lock_everyone_out(app, people):
    me = number(people, "boss")
    assert people["admin"].put(f"/api/admin/users/{me}/access", json={"disabled": True}).status_code == 400
    assert people["admin"].post(f"/api/admin/users/{me}/reset").status_code == 400
    made = people["admin"].post("/api/admin/users", json={"username": "second", "role": "admin"}).json()
    second = Person(app)
    second.sign_in("second", made["password"])
    second.post("/api/password", json={"current": made["password"], "new": OWN})
    both = [(people["admin"], made["user"]["id"]), (second, me)]
    race = [threading.Thread(target=lambda p, n: p.put(f"/api/admin/users/{n}/access", json={"disabled": True}), args=b) for b in both]
    [t.start() for t in race], [t.join() for t in race]
    assert sum(p.get("/api/admin/users").status_code == 200 for p, _ in both) == 1


def test_changing_a_password_signs_out_other_devices(app, people):
    phone = Person(app)
    phone.sign_in("sam")
    assert people["sam"].post("/api/password", json={"current": OWN, "new": OWN + " more"}).status_code == 200
    assert phone.get("/api/log").status_code == 401 and people["sam"].get("/api/log").status_code == 200


def test_sessions_are_new_each_time_expire_and_end_on_sign_out(app, people, dsn):
    sam = people["sam"]
    old = sam.cookies[COOKIE]
    reply = sam.sign_in("sam")
    flags = reply.headers["set-cookie"].lower()
    assert all(f in flags for f in ("secure", "httponly", "samesite=lax", "path=/")) and "domain" not in flags
    assert sam.cookies[COOKIE] != old
    thief = Person(app)
    thief.cookies.set(COOKIE, old)
    assert thief.get("/api/log").status_code == 401
    kept = sam.cookies[COOKIE]
    with psycopg.connect(dsn) as conn:
        assert kept.encode() not in b"".join(r[0] for r in conn.execute("select token_hash from sessions"))
    assert sam.post("/api/logout").status_code == 200
    thief.cookies.set(COOKIE, kept)
    assert thief.get("/api/log").status_code == 401
    sam.sign_in("sam")
    with psycopg.connect(dsn) as conn:
        conn.execute("update sessions set expires_at = now() - interval '1 second'")
    assert sam.get("/api/log").status_code == 401


def test_other_sites_cannot_make_changes(people):
    sam = people["sam"]
    for headers in ({"Origin": "https://elsewhere.example"}, {"Origin": "http://["}, {"Origin": "null"}, {"Origin": ""}, {"Origin": SITE, "Sec-Fetch-Site": "cross-site"},
                    {"Origin": "https://testserver.elsewhere.example"}):
        for method, path in (("POST", "/api/log"), ("POST", "/api/logout"), ("POST", "/api/login"), ("DELETE", "/api/log/1?version=1")):
            assert sam.request(method, path, headers=headers).status_code == 403
    assert sam.post("/api/log", content=b"{" + b" " * 5000 + b"}").status_code == 413
    assert sam.get("/api/log").status_code == 200


def test_repeated_guesses_are_slowed_and_names_are_not_revealed(app, people):
    guesser = Person(app)
    real = [guesser.sign_in("sam", f"wrong guess {i}") for i in range(6)]
    made_up = [guesser.sign_in("no-such-user", f"wrong guess {i}") for i in range(6)]
    assert [r.status_code for r in real] == [r.status_code for r in made_up] == [401] * 5 + [429]
    assert [r.json() for r in real] == [r.json() for r in made_up]
    assert guesser.sign_in("sam").status_code == 429  # even the right password waits


def test_the_wait_ends_and_other_addresses_are_not_shut_out():
    now = [0.0]
    t = accounts.Throttle(clock=lambda: now[0])
    assert [t.start("sam", "a") for _ in range(6)] == [True] * 5 + [False]
    assert t.start("sam", "b") and t.start("kit", "a")
    now[0] = 16 * 60
    assert t.start("sam", "a")
    t = accounts.Throttle(clock=lambda: now[0])
    assert sum(t.start("sam", str(i)) for i in range(80)) == t.NAME
    for i in range(12_000):
        t.start(str(i), str(i))
    assert len(t.seen) <= t.MOST


def test_guesses_spread_over_many_usernames_are_slowed_too():
    t = accounts.Throttle(clock=lambda: 0.0)
    assert [t.start("sam", "a") for _ in range(6)] == [True] * 5 + [False]
    assert sum(t.start(str(i), "a") for i in range(12_000)) == t.ADDRESS - 5
    assert not t.start("sam", "a") and t.start("sam", "b")


def test_mistakes_never_repeat_what_was_typed(people):
    for body in ({"username": "sam", "password": "s3cret" * 40}, {"username": 5, "password": "s3cret"}, {"password": "s3cret"}, ["s3cret"],
                 {"username": "sam", "password": "x", "s3cret": 1}):
        r = people["visitor"].post("/api/login", json=body)
        assert r.status_code == 422 and "s3cret" not in r.text
    assert people["visitor"].post("/api/login", json={"username": "a\0b", "password": "x"}).status_code == 401


def test_private_replies_are_not_stored_by_browsers(people):
    for path in ("/api/me", "/api/log", "/api/admin/users", "/api/admin/changes"):
        assert people["admin"].get(path).headers["cache-control"] == "no-store"
    assert people["visitor"].get("/api/log").headers["cache-control"] in ("no-store", "no-cache")


def test_the_command_line_lets_an_admin_back_in_but_does_not_promote(app, people, dsn):
    with psycopg.connect(dsn) as conn:
        migrate(conn)
        new = set_admin(conn, "boss")
    assert re.fullmatch(r"(\w{5}-){3}\w{5}", new)
    assert people["admin"].get("/api/admin/users").status_code == 401
    assert people["admin"].sign_in("boss", new).status_code == 200
    with psycopg.connect(dsn) as conn:
        conn.execute("select set_config('lantern.actor', 'command line', true)")
        conn.execute("update users set disabled = true where username = 'boss'")
        set_admin(conn, "boss")
        assert [r[0] for r in conn.execute("select action from change_record order by id desc limit 2")] == ["reset password", "enabled account"]
    with psycopg.connect(dsn) as conn, pytest.raises(ValueError, match="officer"):
        set_admin(conn, "sam")


@pytest.mark.parametrize("spelling", ["s\0am", "sam\0", " SAM ", "\tsam", "sam\n"])
def test_no_spelling_of_a_username_avoids_the_wait(app, people, spelling):
    guesser = Person(app)
    codes = [guesser.sign_in("sam" if i < 5 else spelling, f"wrong guess {i}").status_code for i in range(6)]
    assert codes[:5] == [401] * 5
    assert guesser.sign_in(spelling).status_code in (401, 429)  # never signed in, even with the right password


def test_guesses_at_the_current_password_are_slowed_too(people):
    guess = lambda i: people["sam"].post("/api/password", json={"current": f"wrong {i}", "new": OWN + " more"}).status_code
    assert [guess(i) for i in range(6)] == [400] * 5 + [429]


def test_a_fault_here_does_not_count_as_a_wrong_password(app, people, monkeypatch):
    def fail(*_):
        raise accounts.Busy
    with monkeypatch.context() as m:
        m.setattr(accounts, "matches", fail)
        assert [people["visitor"].sign_in("sam").status_code for _ in range(7)] == [503] * 7
    assert people["visitor"].sign_in("sam").status_code == 200


def test_an_old_password_cannot_outlive_a_change_made_at_the_same_moment(app, people, dsn):
    late = Person(app)
    unfinished_change = """select set_config('lantern.actor', 'command line', true);
                           update users set password_hash = 'another' where username = 'sam'"""
    assert together(dsn, unfinished_change, lambda: late.sign_in("sam").status_code) == [401]
    assert late.get("/api/log").status_code == 401


def test_two_password_changes_at_once_do_not_jam(app, people, dsn):
    phone = Person(app)
    phone.sign_in("sam")
    change = lambda who, new: lambda: who.post("/api/password", json={"current": OWN, "new": new}).status_code
    codes = together(dsn, "select 1 from users where username = 'sam' for update", change(people["sam"], OWN + " a"), change(phone, OWN + " b"))
    assert sorted(codes) == [200, 409]


def test_a_page_showing_one_person_cannot_act_as_another(people):
    sam = people["sam"]
    assert sam.post("/api/log", json=ENTRY, headers={"Lantern-User": "boss"}).status_code == 401
    assert sam.get("/api/log", headers={"Lantern-User": "sam"}).json()["total"] == 0
    assert sam.post("/api/logout", headers={"Lantern-User": "boss"}).status_code == 401 and sam.get("/api/log").status_code == 200
    assert sam.post("/api/logout", headers={"Lantern-User": "sam"}).status_code == 200


def test_a_repeated_request_adds_one_entry(people):
    body = ENTRY | {"key": "0b9f1f6e2c554c579d0e3f1f5a1c7a10"}
    first, again = (people["sam"].post("/api/log", json=body) for _ in range(2))
    assert first.json() == again.json() and people["sam"].get("/api/log").json()["total"] == 1
    assert people["kit"].post("/api/log", json=body).status_code == 409
    assert people["sam"].post("/api/log", json=ENTRY | {"key": "a name"}).status_code == 422
    people["sam"].delete(f"/api/log/{first.json()['id']}?version=1")
    assert people["sam"].post("/api/log", json=body).status_code == 409  # not "added", as it is not in the log


def test_squares_cannot_move_under_the_log(people, data, dsn):
    data["grid"]["west"] += 0.02
    people["sam"].post("/api/log", json=ENTRY)
    with pytest.raises(LoadError, match="moved"):
        load(data, dsn)


def test_visitors_behind_a_proxy_are_told_apart_only_by_the_header_the_host_sets():
    class Request:
        client = type("Client", (), {"host": "10.0.0.1"})

        def __init__(self, **headers):
            self.headers = headers
    read = address_from("true-client-ip")
    assert read(Request(**{"true-client-ip": "203.0.113.9", "x-forwarded-for": "1.2.3.4"})) == "203.0.113.9"
    assert read(Request(**{"true-client-ip": "2001:db8::1"})) == read(Request(**{"true-client-ip": "2001:db8::2"})) != "10.0.0.1"
    assert read(Request(**{"true-client-ip": "::ffff:203.0.113.9"})) == "203.0.113.9"
    assert read(Request(**{"true-client-ip": "made up"})) == read(Request()) == "10.0.0.1"
    assert address_from()(Request(**{"true-client-ip": "203.0.113.9"})) == "10.0.0.1"


def test_the_header_reaches_the_count(dsn, data):
    load(data, dsn)
    app = create_app(dsn, ip_header="True-Client-IP")
    with TestClient(app):
        guess = lambda ip: Person(app).post("/api/login", json={"username": "sam", "password": "x"}, headers={"True-Client-IP": ip}).status_code
        assert [guess("203.0.113.9") for _ in range(6)] == [401] * 5 + [429]
        assert guess("203.0.113.10") == 401


def test_the_host_makes_the_first_admin_once(dsn, data, monkeypatch, capsys):
    load(data, dsn)
    given = "Zm9vYmFyYmF6cXV4+/MTIz="
    monkeypatch.setenv("DATABASE_URL", dsn)
    monkeypatch.setenv("LANTERN_FIRST_ADMIN_PASSWORD", given)
    database.first_admin()
    app = create_app(dsn)
    with TestClient(app):
        boss = Person(app)
        assert boss.sign_in("demo-admin", given).json()["user"] == {"username": "demo-admin", "role": "admin", "mustChange": True}
        assert boss.post("/api/password", json={"current": given, "new": OWN}).status_code == 200
        monkeypatch.setenv("LANTERN_FIRST_ADMIN", "another")
        database.first_admin()  # as at every later start
        assert boss.get("/api/log").status_code == 200 and Person(app).sign_in("demo-admin", given).status_code == 401
        assert Person(app).sign_in("another", given).status_code == 401
    assert given not in capsys.readouterr().out
    monkeypatch.setenv("LANTERN_FIRST_ADMIN_PASSWORD", "short")
    with pytest.raises(LoadError, match="12 to 128"):
        database.first_admin()


def test_a_pooled_address_is_refused(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://a:secret@ep-made-up-pooler.eu-central-1.aws.neon.tech/x?sslmode=require")
    with pytest.raises(LoadError, match="direct") as e:
        database.url()
    assert "secret" not in str(e.value)


@pytest.mark.skipif(not shutil.which("pg_dump"), reason="needs PostgreSQL's own tools")
def test_a_backup_brings_everything_back_with_its_protection(people, dsn, tmp_path, monkeypatch):
    people["sam"].post("/api/log", json=ENTRY)
    monkeypatch.setenv("DATABASE_URL", dsn)
    file = backup.backup(tmp_path, local=True)
    with pytest.raises(LoadError, match="already in use"):
        backup.restore(file, local=True)
    name = conninfo_to_dict(dsn)["dbname"] + "_back"
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute(f"create database {name}")
        try:
            new = make_conninfo(dsn, dbname=name)
            monkeypatch.setenv("DATABASE_URL", new)
            assert backup.restore(file, local=True) == (3, 1, 7)
            app = create_app(new)
            with TestClient(app):
                sam = Person(app)
                assert sam.sign_in("sam").status_code == 200 and sam.get("/api/log").json()["entries"][0]["addedBy"] == "sam"
            with psycopg.connect(new) as back, pytest.raises(psycopg.errors.InsufficientPrivilege):
                back.execute("set role lantern_app")
                back.execute("delete from change_record")
        finally:
            conn.execute(f"drop database {name} with (force)")
    # A copy that fails leaves the good one alone and nothing half made.
    monkeypatch.setenv("DATABASE_URL", make_conninfo(dsn, dbname="no_such_database"))
    with pytest.raises(LoadError):
        backup.backup(tmp_path, local=True)
    assert list(tmp_path.iterdir()) == [file] and file.stat().st_size > 1000


def test_letting_an_admin_in_leaves_a_live_sites_tables_alone(app, dsn, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", dsn)
    monkeypatch.setattr(database, "migrate", lambda *_: pytest.fail("it changed the tables"))
    assert database.admin("boss") == 0


def test_twelve_characters_is_long_enough_and_eleven_is_not():
    assert accounts.problem("eleven char", "kit") and accounts.problem("twelve chars", "kit") is None
