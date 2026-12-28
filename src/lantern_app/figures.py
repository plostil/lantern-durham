"""Store a set of figures in the database and read it back in exactly the same shape."""
import hashlib
import json

from psycopg.types.json import Jsonb


def checksum(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def check(data):
    """Refuse a set that the tables would accept but the site could not use. Raises ValueError."""
    checksum(data)  # stops at infinity and other values that are not numbers
    expected = data["grid"]["columns"] * data["grid"]["rows"]
    if len(data["squares"]) != expected:
        raise ValueError(f"{len(data['squares'])} squares found, {expected} expected from the grid")
    due = {"all"} | {t["name"] for t in data["types"] if t["forecast"]}
    if set(data["forecasts"]) != due:
        raise ValueError(f"forecasts missing or not expected: {', '.join(sorted(due ^ set(data['forecasts'])))}")
    first, *more = [upcoming(data["version"]["forecastMonth"], i) for i in range(1 + len(data["forecasts"]["all"].get("later", {})))]
    for name, f in data["forecasts"].items():
        if list(f.get("later", {})) != more:
            raise ValueError(f"the later forecasts for {name} do not follow on month by month from {first}")
        if any(len(v) != expected for v in f.get("later", {}).values()):
            raise ValueError(f"a later forecast for {name} does not cover every square")


def upcoming(month, n):
    """The month `n` months after this one."""
    total = int(month[:4]) * 12 + int(month[5:]) - 1 + n
    return f"{total // 12}-{total % 12 + 1:02d}"


def day(month):
    return f"{month}-01"


def outline(grid, cell):
    """Corners of one square as text PostGIS can read."""
    x, y = cell % grid["columns"], cell // grid["columns"]
    west, north = grid["west"] + x * grid["width"], grid["north"] - y * grid["height"]
    east, south = west + grid["width"], north - grid["height"]
    ring = [(west, north), (west, south), (east, south), (east, north), (west, north)]
    return "SRID=4326;POLYGON((" + ",".join(f"{a!r} {b!r}" for a, b in ring) + "))"


def current(conn):
    """(id, checksum) of the figures on show, or None."""
    return conn.execute("select id, checksum from model_versions where is_current").fetchone()


def write_squares(conn, data):
    """Names and outlines are shared by every version, so they follow the figures on show."""
    stored = conn.execute("select count(*) from squares").fetchone()[0]
    if stored not in (0, len(data["squares"])):
        raise ValueError(f"the database holds {stored} squares and the file {len(data['squares'])}. A new grid needs a new database")
    squares = [(c, s["ref"], s["near"], outline(data["grid"], c)) for c, s in enumerate(data["squares"])]
    conn.execute("lock table log_entries in share row exclusive mode")  # new entries wait until the figures are in
    if conn.execute("select exists (select 1 from log_entries)").fetchone()[0]:
        # Log entries point at squares, so a square that moved would carry its entries to another place without a record.
        moved = conn.execute("""select count(*) from squares s join unnest(%s::int[], %s::text[], %s::text[]) n (id, ref, outline) using (id)
                                where s.ref <> n.ref or not st_orderingequals(s.outline, n.outline::geometry)""",
                             ([s[0] for s in squares], [s[1] for s in squares], [s[3] for s in squares])).fetchone()[0]
        if moved:
            raise ValueError(f"{moved} squares have moved or been renamed, and the shared log uses them. A new grid needs a new database")
    with conn.cursor() as cur:
        cur.executemany(
            """insert into squares (id, ref, near, outline) values (%s, %s, %s, %s)
               on conflict (id) do update set ref = excluded.ref, near = excluded.near, outline = excluded.outline
               where (squares.ref, squares.near) is distinct from (excluded.ref, excluded.near)
                  or not st_orderingequals(squares.outline, excluded.outline)""",
            squares)


def write(conn, data):
    """Insert one set of figures and return its version id. The caller owns the transaction."""
    v = data["version"]
    with conn.cursor() as cur:
        version = cur.execute(
            """insert into model_versions (checksum, forecast_month, first_month, last_month, recommended, method, code,
                                           data_checksum, source, grid)
               values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) returning id""",
            (checksum(data), day(v["forecastMonth"]), day(v["firstMonth"]), day(v["lastMonth"]), v["recommended"], v["method"],
             v["code"], v["data"], Jsonb(data["source"]), Jsonb(data["grid"]))).fetchone()[0]
        cur.executemany(
            """insert into crime_types (version_id, position, name, police_led, has_forecast, test_incidents)
               values (%s, %s, %s, %s, %s, %s)""",
            [(version, i, t["name"], t["policeLed"], t["forecast"], t["testIncidents"]) for i, t in enumerate(data["types"])])
        months = [day(m) for m in data["months"]]
        with cur.copy("copy monthly_counts (version_id, crime_type, square_id, month, incidents) from stdin") as copy:
            for name, rows in data["counts"].items():
                for cell, month, k in rows:
                    copy.write_row((version, name, cell, months[month], k))
        with cur.copy("""copy forecasts (version_id, crime_type, square_id, average, model, average_rank, model_rank, level)
                         from stdin""") as copy:
            for name, f in data["forecasts"].items():
                for row in zip(range(len(data["squares"])), f["average"], f["model"], f["averageRank"], f["modelRank"], f["level"],
                               strict=True):
                    copy.write_row((version, None if name == "all" else name, *row))
        with cur.copy("copy later_forecasts (version_id, crime_type, square_id, month, model) from stdin") as copy:
            for name, f in data["forecasts"].items():
                for month, values in f.get("later", {}).items():
                    for cell, v in enumerate(values):
                        copy.write_row((version, None if name == "all" else name, cell, day(month), v))
        cur.executemany("insert into square_sites values (%s, %s, %s, %s)",
                        [(version, c, *s["site"]) for c, s in enumerate(data["squares"]) if "site" in s])
        cur.executemany("insert into places values (%s, %s, %s, st_setsrid(st_makepoint(%s, %s), 4326))",
                        [(version, i, p["name"], *p["at"]) for i, p in enumerate(data["places"])])
        cur.executemany("insert into test_results values (%s, %s, %s)",
                        [(version, k, Jsonb(r)) for k, r in data["tests"].items()])
    return version


def month_range(first, last):
    out, (y, m) = [], (first.year, first.month)
    while (y, m) <= (last.year, last.month):
        out.append(f"{y}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def read(conn, version):
    """One set of figures, in the shape of web/public/data/release.json."""
    q = lambda sql: conn.execute(sql, (version,)).fetchall()
    head = q("""select source, forecast_month, first_month, last_month, recommended, method, code, data_checksum, grid
                from model_versions where id = %s""")[0]
    source, upcoming, first, last, recommended, method, code, data_checksum, grid = head
    months = month_range(first, last)
    index = {m: i for i, m in enumerate(months)}
    text = lambda d: f"{d.year}-{d.month:02d}"
    site = {c: [name, share] for c, name, share in q("select square_id, site, share from square_sites where version_id = %s")}
    types = q("""select name, police_led, has_forecast, test_incidents from crime_types where version_id = %s order by position""")
    counts = {t[0]: [] for t in types}
    for name, cell, month, k in q("""select crime_type, square_id, month, incidents from monthly_counts
                                     where version_id = %s order by square_id, month"""):
        counts[name].append([cell, index[text(month)], k])
    forecasts = {}
    for name, *row in q("""select coalesce(crime_type, 'all'), average, model, average_rank, model_rank, level
                           from forecasts where version_id = %s order by square_id"""):
        f = forecasts.setdefault(name, {k: [] for k in ("average", "model", "averageRank", "modelRank", "level")})
        for key, value in zip(f, row):
            f[key].append(value)
    for name, month, values in q("""select coalesce(crime_type, 'all'), month, array_agg(model order by square_id)
                                    from later_forecasts where version_id = %s group by 1, 2 order by 2"""):
        forecasts[name].setdefault("later", {})[text(month)] = values
    return {
        "source": source,
        "version": {"forecastMonth": text(upcoming), "firstMonth": months[0], "lastMonth": months[-1], "recommended": recommended,
                    "method": method, "code": code, "data": data_checksum},
        "grid": grid,
        "squares": [{"ref": ref, "near": near, **({"site": site[c]} if c in site else {})}
                    for c, ref, near in conn.execute("select id, ref, near from squares order by id")],
        "months": months,
        "types": [{"name": n, "policeLed": led, "forecast": f, "testIncidents": k} for n, led, f, k in types],
        "counts": counts,
        "forecasts": forecasts,
        "places": [{"name": n, "at": [x, y]} for n, x, y in
                   q("select name, st_x(point), st_y(point) from places where version_id = %s order by position")],
        "tests": dict(q("select test, results from test_results where version_id = %s")),
    }
