"""Signing in, the shared log, and the admin pages. Every address checks the user's role here, on the server."""
import contextlib
import datetime
import re
import uuid
from typing import Literal
from zoneinfo import ZoneInfo

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from lantern.config import CRIME_TYPES

from . import accounts

COOKIE = "__Host-lantern"
LONDON = ZoneInfo("Europe/London")
SHOWN = 200
PAGE = 50
USERNAME = r"^[a-z0-9][a-z0-9_-]{2,29}$"
ACCOUNTS_LOCK = 20261102


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class SignIn(Body):
    username: str = Field(max_length=60)
    password: str = Field(max_length=accounts.LONGEST)


class NewPassword(Body):
    current: str = Field(max_length=accounts.LONGEST)
    new: str = Field(max_length=accounts.LONGEST * 2)


class Entry(Body):
    crimeType: Literal[CRIME_TYPES]
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    square: int = Field(ge=0, le=100_000)


class NewEntry(Entry):
    key: str | None = Field(None, pattern=r"^[0-9a-f]{32}$")


class ChangedEntry(Entry):
    version: int = Field(ge=1, le=2**31 - 1)


class NewUser(Body):
    username: str = Field(pattern=USERNAME)
    role: Literal["officer", "admin"]


class Access(Body):
    disabled: bool


class User(BaseModel):
    id: int
    username: str
    role: str
    must_change: bool


def router(pool, throttle, address):
    api = APIRouter(prefix="/api")

    # Who is asking

    def anyone(request: Request, response: Response) -> User | None:
        response.headers["Cache-Control"] = "no-store"
        value = request.cookies.get(COOKIE)
        if not value or len(value) > 100:
            return None
        with pool.connection() as conn:
            row = conn.execute("""select u.id, u.username, u.role, u.must_change from sessions s join users u on u.id = s.user_id
                                  where s.token_hash = %s and s.expires_at > now() and not u.disabled""",
                               (accounts.token_hash(value),)).fetchone()
        return row and User(id=row[0], username=row[1], role=row[2], must_change=row[3])

    def signed_in(request: Request, user: User | None = Depends(anyone)) -> User:
        if user is None:
            raise HTTPException(401, "Sign in first.")
        # A page left open says who it was showing, so it cannot act as someone who signed in later in another tab.
        if request.headers.get("lantern-user", user.username) != user.username:
            raise HTTPException(401, "Someone else has signed in on this browser.")
        return user

    def member(user: User = Depends(signed_in)) -> User:
        if user.must_change:
            raise HTTPException(403, "Choose your own password first.")
        return user

    def admin(user: User = Depends(member)) -> User:
        if user.role != "admin":
            raise HTTPException(403, "Only an admin can do this.")
        return user

    @contextlib.contextmanager
    def writing(user=None, lock="for share"):
        """One transaction that may write. Names the user for the change record and stops if the account was just disabled."""
        with pool.connection() as conn:
            conn.read_only = False
            try:
                with conn.transaction():
                    if user:
                        if not conn.execute("select 1 from users where id = %s and not disabled " + lock, (user.id,)).fetchone():
                            raise HTTPException(401, "Sign in first.")
                        conn.execute("select set_config('lantern.actor', %s, true)", (str(user.id),))
                    yield conn
            finally:
                with contextlib.suppress(psycopg.Error):
                    conn.read_only = None

    # Signing in and out

    def show(user):
        return {"user": user and {"username": user.username, "role": user.role, "mustChange": user.must_change}}

    def begin(conn, user_id, stored, response):
        """Start a session, but only if the account is still as it was when the password was checked."""
        # The lock waits for a password change or a disabling in progress, and makes a later one wait to see this session.
        if not conn.execute("select 1 from users where id = %s and password_hash = %s and not disabled for no key update",
                            (user_id, stored)).fetchone():
            return False
        value, digest = accounts.token()
        conn.execute("delete from sessions where user_id = %s and expires_at <= now()", (user_id,))
        conn.execute("insert into sessions (token_hash, user_id, expires_at) values (%s, %s, now() + make_interval(hours => %s))",
                     (digest, user_id, accounts.HOURS))
        response.set_cookie(COOKIE, value, max_age=accounts.HOURS * 3600, secure=True, httponly=True, samesite="lax", path="/")
        return True

    @contextlib.contextmanager
    def counted(name, request):
        """Count one try at a password. A try that failed because of a fault here is not held against anyone."""
        if not throttle.start(name, address(request)):
            raise HTTPException(429, "Too many tries. Wait 15 minutes, then try again.")
        try:
            yield
        except (psycopg.Error, accounts.Busy):
            throttle.forget(name, address(request))
            raise

    @api.get("/me")
    def me(user: User | None = Depends(anyone)):
        return show(user)

    @api.post("/login")
    def login(body: SignIn, request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        name = body.username.strip().lower()
        with counted(name, request):
            row = None
            if re.fullmatch(USERNAME, name):  # exactly the name that was counted, or no one
                with pool.connection() as conn:
                    row = conn.execute("""select id, username, role, must_change, password_hash from users
                                          where username = %s and not disabled""", (name,)).fetchone()
            good = accounts.matches(row and row[4], body.password)
            if good:
                with writing() as conn:
                    good = begin(conn, row[0], row[4], response)
                    old = request.cookies.get(COOKIE)
                    if good and old:
                        conn.execute("delete from sessions where token_hash = %s", (accounts.token_hash(old),))
        if not good:
            raise HTTPException(401, "That username and password do not match an active account.")
        throttle.succeeded(name, address(request))
        return show(User(id=row[0], username=row[1], role=row[2], must_change=row[3]))

    @api.post("/logout")
    def logout(request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        value = request.cookies.get(COOKIE)
        if value:
            with writing() as conn:
                whose = conn.execute("select u.username from sessions s join users u on u.id = s.user_id where s.token_hash = %s",
                                     (accounts.token_hash(value),)).fetchone()
                if whose and request.headers.get("lantern-user", whose[0]) != whose[0]:
                    raise HTTPException(401, "Someone else has signed in on this browser.")
                conn.execute("delete from sessions where token_hash = %s", (accounts.token_hash(value),))
        response.delete_cookie(COOKIE, secure=True, httponly=True, samesite="lax", path="/")
        return show(None)

    @api.post("/password")
    def password(body: NewPassword, request: Request, response: Response, user: User = Depends(signed_in)):
        with counted(user.username, request):
            with pool.connection() as conn:
                stored = conn.execute("select password_hash from users where id = %s", (user.id,)).fetchone()[0]
            right = accounts.matches(stored, body.current)
        if not right:
            raise HTTPException(400, "Your current password is not right.")
        throttle.succeeded(user.username, address(request))
        wrong = accounts.problem(body.new, user.username) or (body.new == body.current and "Choose a different password.")
        if wrong:
            raise HTTPException(400, wrong)
        new = accounts.hash_password(body.new)
        with writing(user, lock="for no key update") as conn:
            if not conn.execute("""update users set password_hash = %s, must_change = false
                                   where id = %s and password_hash = %s returning 1""", (new, user.id, stored)).fetchone():
                raise HTTPException(409, "Your password was changed elsewhere. Sign in again.")
            conn.execute("delete from sessions where user_id = %s", (user.id,))  # signs out every other device
            begin(conn, user.id, new, response)
        return show(user.model_copy(update={"must_change": False}))

    # The shared log

    FIELDS = """select e.id, e.crime_type, e.happened_on, e.square_id, u.username, e.version, e.created_by, e.removed
                from log_entries e join users u on u.id = e.created_by"""

    def entry(row, user):
        return {"id": row[0], "crimeType": row[1], "date": row[2].isoformat(), "square": row[3], "addedBy": row[4],
                "version": row[5], "mine": row[6] == user.id}

    def checked(body, conn):
        try:
            day = datetime.date.fromisoformat(body.date)
        except ValueError:
            raise HTTPException(400, "That date does not exist.") from None
        if not datetime.date(2020, 1, 1) <= day <= datetime.datetime.now(LONDON).date():
            raise HTTPException(400, "Choose a date from 1 January 2020 to today.")
        if not conn.execute("select 1 from squares where id = %s", (body.square,)).fetchone():
            raise HTTPException(400, "There is no such square.")
        return body.crimeType, day, body.square

    def held(conn, number, version, user, may):
        """Lock one entry and check that this user may act on the version they were looking at."""
        row = conn.execute(FIELDS + " where e.id = %s for update of e", (number,)).fetchone()
        if row is None or row[7]:
            raise HTTPException(404, "This entry has already been removed.")
        if not may(row[6] == user.id):
            raise HTTPException(403, "You can change only your own entries.")
        if row[5] != version:
            raise HTTPException(409, {"message": "Someone changed this entry first.", "entry": entry(row, user)})
        return row

    @api.get("/log")
    def entries(user: User = Depends(member)):
        with pool.connection() as conn:
            rows = conn.execute(FIELDS + " where not e.removed order by e.happened_on desc, e.id desc limit %s", (SHOWN,)).fetchall()
            total = conn.execute("select count(*) from log_entries where not removed").fetchone()[0]
        return {"entries": [entry(r, user) for r in rows], "total": total}

    @api.post("/log", status_code=201)
    def add(body: NewEntry, user: User = Depends(member)):
        key = body.key or str(uuid.uuid4())
        with writing(user) as conn:
            conn.execute("""insert into log_entries (crime_type, happened_on, square_id, created_by, request_key)
                            values (%s, %s, %s, %s, %s) on conflict (request_key) do nothing""",
                         (*checked(body, conn), user.id, key))
            # A page that never heard back may send the same request again. It gets the entry already saved.
            row = conn.execute(FIELDS + " where e.request_key = %s", (key,)).fetchone()
            if row[6] != user.id:
                raise HTTPException(409, "That request has been used already.")
            if row[7]:
                raise HTTPException(409, "That entry was added and has since been removed. Press Add entry again to add a new one.")
            return entry(row, user)

    @api.put("/log/{number}")
    def change(number: int, body: ChangedEntry, user: User = Depends(member)):
        with writing(user) as conn:
            held(conn, in_range(number), body.version, user, may=lambda mine: mine)
            conn.execute("""update log_entries set crime_type = %s, happened_on = %s, square_id = %s, version = version + 1
                            where id = %s""", (*checked(body, conn), number))
            return entry(conn.execute(FIELDS + " where e.id = %s", (number,)).fetchone(), user)

    @api.delete("/log/{number}")
    def remove(number: int, version: int, user: User = Depends(member)):
        with writing(user) as conn:
            held(conn, in_range(number), version, user, may=lambda mine: mine or user.role == "admin")
            conn.execute("update log_entries set removed = true, version = version + 1 where id = %s", (number,))
        return {"removed": number}

    # Admin only

    def account(row):
        return {"id": row[0], "username": row[1], "role": row[2], "disabled": row[3], "mustChange": row[4]}

    ACCOUNT = "select id, username, role, disabled, must_change from users"

    @api.get("/admin/users")
    def users(_: User = Depends(admin)):
        with pool.connection() as conn:
            return {"users": [account(r) for r in conn.execute(ACCOUNT + " order by username")]}

    @api.post("/admin/users", status_code=201)
    def create(body: NewUser, user: User = Depends(admin)):
        password = accounts.temporary_password()
        digest = accounts.hash_password(password)
        with writing(user) as conn:
            row = conn.execute("""insert into users (username, role, password_hash) values (%s, %s, %s)
                                  on conflict (username) do nothing returning id, username, role, disabled, must_change""",
                               (body.username, body.role, digest)).fetchone()
            if row is None:
                raise HTTPException(409, "That username is taken.")
        return {"user": account(row), "password": password}

    def other(conn, number, user):
        """Accounts change one at a time, so two admins cannot shut each other out."""
        conn.execute("select pg_advisory_xact_lock(%s)", (ACCOUNTS_LOCK,))
        if not conn.execute("select 1 from users where id = %s and not disabled", (user.id,)).fetchone():
            raise HTTPException(401, "Sign in first.")
        if number == user.id:
            raise HTTPException(400, "You cannot do this to your own account.")
        row = conn.execute(ACCOUNT + " where id = %s for update", (number,)).fetchone()
        if row is None:
            raise HTTPException(404, "There is no such account.")
        return row

    @api.post("/admin/users/{number}/reset")
    def reset(number: int, user: User = Depends(admin)):
        password = accounts.temporary_password()
        digest = accounts.hash_password(password)
        with writing() as conn:
            row = other(conn, in_range(number), user)
            conn.execute("select set_config('lantern.actor', %s, true)", (str(user.id),))
            conn.execute("update users set password_hash = %s, must_change = true where id = %s", (digest, number))
            conn.execute("delete from sessions where user_id = %s", (number,))
        return {"user": account((*row[:4], True)), "password": password}

    @api.put("/admin/users/{number}/access")
    def access(number: int, body: Access, user: User = Depends(admin)):
        with writing() as conn:
            row = other(conn, in_range(number), user)
            if row[3] != body.disabled:
                conn.execute("select set_config('lantern.actor', %s, true)", (str(user.id),))
                conn.execute("update users set disabled = %s where id = %s", (body.disabled, number))
            conn.execute("delete from sessions where user_id = %s", (number,))
        return {"user": account((*row[:3], body.disabled, row[4]))}

    @api.get("/admin/changes")
    def changes(before: int = 2**62, _: User = Depends(admin)):
        with pool.connection() as conn:
            rows = conn.execute("""select id, at, actor, action, subject, subject_id, before, after from change_record
                                   where id < %s order by id desc limit %s""", (min(before, 2**62), PAGE + 1)).fetchall()
        keys = ("id", "at", "actor", "action", "subject", "subjectId", "before", "after")
        return {"changes": [dict(zip(keys, (r[0], r[1].isoformat(), *r[2:]))) for r in rows[:PAGE]], "more": len(rows) > PAGE}

    return api


def in_range(number):
    if not 0 < number < 2**31:
        raise HTTPException(404, "There is nothing with that number.")
    return number


def first_admin(conn, username, password):
    """Create the first admin with a given temporary password. Does nothing once there is any admin."""
    if conn.execute("select 1 from users where role = 'admin'").fetchone():
        return False
    set_admin(conn, username, password)
    return True


def set_admin(conn, username, password=None):
    """Create an admin, or let one back in with a new temporary password. For the command line only."""
    password = password or accounts.temporary_password()
    conn.execute("select set_config('lantern.actor', 'command line', true)")
    row = conn.execute("select id, role from users where username = %s for update", (username,)).fetchone()
    if row and row[1] != "admin":
        raise ValueError(f"{username} is an officer account. Choose another username for the admin.")
    digest = accounts.hash_password(password)
    if row:
        conn.execute("update users set disabled = false where id = %s and disabled", (row[0],))  # apart, so each is recorded
        conn.execute("update users set password_hash = %s, must_change = true where id = %s", (digest, row[0]))
        conn.execute("delete from sessions where user_id = %s", (row[0],))
    else:
        conn.execute("insert into users (username, role, password_hash) values (%s, 'admin', %s)", (username, digest))
    return password
