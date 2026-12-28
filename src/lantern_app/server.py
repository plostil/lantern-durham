"""The website's server: the built site, the published figures, and the members' area in members.py."""
import ipaddress
import json
import logging
import os
import threading
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

import psycopg
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg_pool import ConnectionPool, PoolTimeout

from lantern.config import ROOT

from . import figures
from .accounts import Busy, Throttle
from .database import LoadError, url
from .members import router

SITE = ROOT / "web" / "dist"
log = logging.getLogger("lantern")
READ = ["GET", "HEAD"]
HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "frame-ancestors 'none'",
    "Strict-Transport-Security": "max-age=31536000",  # browsers ignore this on http://localhost
    "Permissions-Policy": "geolocation=(self), camera=(), microphone=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
}


def as_reader(conn):
    """Every web connection drops to the website's role, and reads only unless a request asks to write."""
    conn.execute("set role lantern_app")
    conn.execute("set default_transaction_read_only = on")
    conn.execute("set statement_timeout = '5s'")
    conn.commit()


SQUARES = """
    select json_build_object('type', 'FeatureCollection', 'features', coalesce(json_agg(json_build_object(
             'type', 'Feature', 'id', id, 'properties', json_build_object('ref', ref, 'near', near),
             'geometry', st_asgeojson(outline, 7)::json) order by id), '[]'))::text from squares"""


class Store:
    """The current figures, kept in memory and read again only when the version changes."""

    def __init__(self, pool):
        self.pool, self.lock, self.held = pool, threading.Lock(), None

    def get(self):
        with self.pool.connection() as conn:
            conn.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
            try:
                now = figures.current(conn)
                if now is None:
                    raise HTTPException(503, "No figures have been loaded yet.")
                with self.lock:
                    if self.held is None or self.held["checksum"] != now[1]:
                        data = figures.read(conn, now[0])
                        body = json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode()
                        # Kept too, so that asking for the outlines over and over cannot tie up the database.
                        squares = conn.execute(SQUARES).fetchone()[0]
                        self.held = {"checksum": now[1], "data": data, "body": body, "squares": squares}
                    return self.held
            finally:
                conn.rollback()
                conn.isolation_level = None


def refusal(request):
    """Why a request that changes something is not accepted, or None."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return None
    # Browsers name the page a change came from. Only this site's own pages may make one.
    origin, host = request.headers.get("origin", ""), request.headers.get("host", "")
    try:
        source = urlsplit(origin).netloc.lower()
    except ValueError:
        source = None
    if not host or source != host.lower() or request.headers.get("sec-fetch-site", "same-origin") != "same-origin":
        return 403, "This request did not come from this site."
    size = request.headers.get("content-length", "0")
    if "transfer-encoding" in request.headers or not size.isdecimal() or int(size) > 4000:
        return 413, "That is too much to send."
    return None


def address_from(header=None):
    """How to tell visitors apart when slowing down guesses. Behind a host's proxy every connection comes from the proxy,
    so name the header that the host itself sets. Never name one that a visitor can fill in."""
    def address(request):
        value = request.headers.get(header, "") if header else ""
        try:
            ip = ipaddress.ip_address(value.strip())
        except ValueError:
            return request.client.host if request.client else ""
        if ip.version == 6:
            if ip.ipv4_mapped:
                return str(ip.ipv4_mapped)
            return str(ipaddress.ip_network((ip, 64), strict=False))  # one home or phone usually has a whole /64
        return str(ip)
    return address


def create_app(dsn, site=SITE, ip_header=None):
    pool = ConnectionPool(dsn, min_size=0, max_size=4, max_idle=60, timeout=5, reconnect_timeout=2, configure=as_reader, open=False,
                          check=ConnectionPool.check_connection, kwargs={"connect_timeout": 5})
    store = Store(pool)

    @asynccontextmanager
    async def lifespan(_):
        pool.open()
        yield
        pool.close()

    app = FastAPI(title="Lantern Durham", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url="/api/openapi.json")
    app.add_middleware(GZipMiddleware, minimum_size=1000)
    app.state.pool, app.state.throttle = pool, Throttle()

    @app.middleware("http")
    async def headers(request, call_next):
        refused = refusal(request)
        response = JSONResponse({"detail": refused[1]}, refused[0]) if refused else await call_next(request)
        for name, value in HEADERS.items():
            response.headers.setdefault(name, value)
        if request.url.path.startswith("/assets/") and response.status_code == 200:
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"  # file names change with content
        else:
            response.headers.setdefault("Cache-Control", "no-cache")
        return response

    @app.exception_handler(PoolTimeout)
    @app.exception_handler(psycopg.Error)
    async def database_down(_, error):
        log.error("Database error: %s", error)
        # The reason stays in the log. It can name the server and its accounts.
        return JSONResponse({"detail": "The figures are not available just now."}, 503)

    def reply(request, held, body):
        tag = f'W/"{held["checksum"][:16]}"'
        seen = [t.strip() for t in request.headers.get("if-none-match", "").split(",")]
        if tag in seen or "*" in seen:
            return Response(status_code=304, headers={"ETag": tag})
        return Response(body, media_type="application/json", headers={"ETag": tag})

    # The next route and the front page need no database. Being async, they still answer when every thread is waiting for one.
    @app.api_route("/api/health", methods=READ)
    async def health():
        """Says the server is up. It leaves the database alone so a sleeping one can stay asleep."""
        return {"status": "ok"}

    @app.api_route("/api/release", methods=READ)
    def release(request: Request):
        """Everything the site shows, in the shape of the saved file."""
        held = store.get()
        return reply(request, held, held["body"])

    @app.api_route("/api/forecasts/{crime_type}", methods=READ)
    def forecast(crime_type: str, request: Request):
        """Both forecasts for one crime type, or for "all"."""
        held = store.get()
        data = held["data"]
        found = data["forecasts"].get(crime_type)
        if found is None:
            kind = next((t for t in data["types"] if t["name"] == crime_type), None)
            raise HTTPException(404, "There is no such crime type." if kind is None else
                                "Not forecast. These records partly reflect where police search." if kind["policeLed"] else
                                "Not forecast. There are too few incidents.")
        body = {"crimeType": crime_type, "month": data["version"]["forecastMonth"],
                "recommended": data["version"]["recommended"], **found}
        return reply(request, held, json.dumps(body, separators=(",", ":")))

    @app.api_route("/api/squares", methods=READ)
    def squares():
        """Square outlines as GeoJSON, for use in mapping software."""
        return Response(store.get()["squares"], media_type="application/geo+json")

    @app.exception_handler(RequestValidationError)
    async def not_understood(_, error):
        # The usual reply repeats what was sent, which could be a password.
        fields = ", ".join(sorted({str(e["loc"][-1]) for e in error.errors() if len(e["loc"]) > 1 and e["type"] != "extra_forbidden"}))
        return JSONResponse({"detail": f"Check these and try again: {fields}." if fields else "That request was not understood."}, 422)

    @app.exception_handler(Busy)
    async def busy(_, __):
        return JSONResponse({"detail": "The site is busy. Try again in a moment."}, 503)

    app.include_router(router(pool, app.state.throttle, address_from(ip_header)))

    @app.api_route("/api/{path:path}", methods=READ, include_in_schema=False)
    def missing(path: str):
        raise HTTPException(404, "There is nothing at this address.")

    if (site / "index.html").exists():
        # One built site serves both uses. This tag tells it to read from here and not from the saved file.
        page = (site / "index.html").read_text(encoding="utf-8").replace("<head>", '<head><meta name="lantern-api" content="/api">', 1)

        @app.api_route("/", methods=READ, include_in_schema=False, response_class=HTMLResponse)
        @app.api_route("/index.html", methods=READ, include_in_schema=False, response_class=HTMLResponse)
        async def index():
            return page

        app.mount("/", StaticFiles(directory=site))
    else:
        log.warning("The site has not been built, so only the API is available. Run `npm run build` in web/.")
    return app


def serve():
    import uvicorn

    try:
        dsn = url()
    except LoadError as e:
        print(e)
        return 1
    logging.basicConfig(level=logging.INFO)
    # No access log: it would keep visitors' addresses for no purpose.
    uvicorn.run(create_app(dsn, ip_header=os.environ.get("LANTERN_IP_HEADER")), host=os.environ.get("HOST", "127.0.0.1"),
                port=int(os.environ.get("PORT", 8000)), access_log=False, proxy_headers=False, server_header=False)
    return 0
