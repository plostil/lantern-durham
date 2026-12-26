"""Fetch Durham street-level crime from data.police.uk through its own download form."""
import hashlib
import http.cookiejar
import json
import re
import time
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timezone

from .config import DEPRIVATION, DEPRIVATION_SHA256, DEPRIVATION_URL, FORCE, MONTHS, RAW
from .loader import file_month, month_range

SITE = "https://data.police.uk"


def latest_months(dates, n=MONTHS):
    """First and last month of the newest n months offered by the site."""
    months = sorted(d["date"] for d in dates)[-n:]
    if len(months) < n:
        raise RuntimeError(f"The site offers {len(months)} months; {n} are needed.")
    return months[0], months[-1]


def absent_months(path, first, last):
    with zipfile.ZipFile(path) as z:
        held = {file_month(n) for n in z.namelist()}
    return [m for m in month_range(first, last) if m not in held]


def download(dest=RAW):
    jar = http.cookiejar.CookieJar()
    web = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))

    def get(url, data=None):
        req = urllib.request.Request(url, data=data, headers={"Referer": f"{SITE}/data/"})
        return web.open(req, timeout=60)

    first, last = latest_months(json.load(get(f"{SITE}/api/crimes-street-dates")))
    page = get(f"{SITE}/data/").read().decode()
    token = re.search(r"name='csrfmiddlewaretoken' value='([^']+)'", page)
    if not token:
        raise RuntimeError("The download form has changed. Download the zip by hand into data/raw/.")
    form = {
        "csrfmiddlewaretoken": token[1],
        "date_from": first,
        "date_to": last,
        "forces": FORCE,
        "include_crime": "on",
    }
    done = get(f"{SITE}/data/", urllib.parse.urlencode(form).encode())
    job = re.search(r"/data/fetch/([0-9a-f-]+)/", done.url)
    if not job:
        raise RuntimeError("The site did not accept the download request.")

    for _ in range(150):
        state = json.load(get(f"{SITE}/data/progress/{job[1]}/"))
        if state["status"] == "ready":
            break
        if state["status"] == "error":
            raise RuntimeError("The site could not generate the file.")
        time.sleep(2)
    else:
        raise RuntimeError("The site took too long to generate the file.")

    dest.mkdir(parents=True, exist_ok=True)
    out = dest / f"{FORCE}-street_{first}_to_{last}.zip"
    part = out.with_suffix(".part")
    part.write_bytes(get(state["url"]).read())
    absent = absent_months(part, first, last)
    if absent:
        print(f"Warning: the police download has no file for {', '.join(absent)}.")
    part.replace(out)
    (dest / "source.json").write_text(json.dumps({
        "file": out.name,
        "source": f"{SITE}/data/",
        "downloaded": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    }, indent=2) + "\n")
    return out


def download_deprivation(dest=DEPRIVATION, url=DEPRIVATION_URL):
    """Fetch the official deprivation file if needed, and refuse any copy whose contents have changed."""
    if dest.exists():
        body = dest.read_bytes()
    else:
        with urllib.request.urlopen(url, timeout=60) as r:
            body = r.read()
    if hashlib.sha256(body).hexdigest() != DEPRIVATION_SHA256:
        raise RuntimeError("The deprivation file differs from the one this project was checked with.")
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(body)
    return dest
