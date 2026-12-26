"""Build the app's street map from OpenStreetMap data in a pinned Overture Maps release."""
import concurrent.futures
import json
import re
import urllib.request

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
import shapely

from .archive import RemoteFile
from .config import KX, KY, LAT0, LON0, NX, NY, SIDE, WEB_DATA

BUCKET = "https://overturemaps-us-west-2.s3.us-west-2.amazonaws.com"
RELEASE = "2026-12-16.0"
WEST, NORTH = LON0, LAT0
EAST, SOUTH = LON0 + NX * SIDE / KX, LAT0 - NY * SIDE / KY
# As far as the map can be moved. CrimeMap.tsx sets the same limits.
BOX = (WEST - 0.03, SOUTH - 0.02, EAST + 0.03, NORTH + 0.02)

MAJOR = {"motorway", "trunk", "primary"}
MIDDLE = {"secondary", "tertiary"}
MINOR = {"residential", "unclassified", "living_street", "pedestrian", "service"}
PATHS = {"footway", "path", "steps", "cycleway", "bridleway", "track"}
GREEN = {"wood", "forest", "park", "nature_reserve", "recreation_ground", "golf_course", "cemetery", "allotments"}


def kind(theme, subtype, cls):
    """What to draw a feature as, or None to leave it out."""
    if theme == "segment":
        if subtype == "rail":
            return "rail" if cls == "standard_gauge" else None  # other classes include lifted track
        for name, group in (("major", MAJOR), ("middle", MIDDLE), ("minor", MINOR), ("path", PATHS)):
            if cls in group:
                return name
    if theme == "water" and subtype in ("river", "water", "pond", "stream"):
        return "stream" if subtype == "stream" else "water"
    if theme in ("land", "land_use") and cls in GREEN:
        return "green"
    return None


def clip(wkb, box=BOX):
    """Cut a shape to the map, drop detail under about two metres and return GeoJSON, or None."""
    shape = shapely.make_valid(shapely.from_wkb(wkb))
    shape = shapely.simplify(shapely.intersection(shape, shapely.box(*box)), 0.00002)
    if shape.is_empty or shape.geom_type in ("Point", "MultiPoint"):
        return None
    return json.loads(shapely.to_geojson(shapely.set_precision(shape, 0.00001)))


def _open(key):
    return pq.ParquetFile(pa.PythonFile(RemoteFile(f"{BUCKET}/{key}"), "r"))


def _groups(key):
    """Sections of one file whose bounding box touches the map, from the file's index alone."""
    meta = _open(key).metadata
    column = {meta.row_group(0).column(i).path_in_schema: i for i in range(meta.num_columns)}
    stat = lambda g, c: meta.row_group(g).column(column[f"bbox.{c}"]).statistics
    return [(key, g) for g in range(meta.num_row_groups)
            if stat(g, "xmin").min <= BOX[2] and stat(g, "xmax").max >= BOX[0]
            and stat(g, "ymin").min <= BOX[3] and stat(g, "ymax").max >= BOX[1]]


def _rows(key, group):
    t = _open(key).read_row_group(group, columns=["id", "geometry", "bbox", "subtype", "class", "names", "sources"])
    b = t["bbox"].combine_chunks()
    keep = pc.and_(pc.and_(pc.less_equal(b.field("xmin"), BOX[2]), pc.greater_equal(b.field("xmax"), BOX[0])),
                   pc.and_(pc.less_equal(b.field("ymin"), BOX[3]), pc.greater_equal(b.field("ymax"), BOX[1])))
    return t.filter(keep).drop_columns("bbox").to_pylist()


def read(theme, path):
    listing = urllib.request.urlopen(f"{BUCKET}/?list-type=2&prefix=release/{RELEASE}/{path}/", timeout=60)
    keys = re.findall(r"<Key>([^<]+\.parquet)</Key>", listing.read().decode())
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        groups = [g for found in pool.map(_groups, keys) for g in found]
        return [(theme, row) for rows in pool.map(lambda g: _rows(*g), groups) for row in rows]


def features(rows):
    out = []
    for theme, r in rows:
        k = kind(theme, r["subtype"], r["class"])
        if k is None or {s["dataset"] for s in r["sources"]} != {"OpenStreetMap"}:
            continue
        shape = clip(r["geometry"])
        if shape is None or (k in ("green",) and "Polygon" not in shape["type"] and shape["type"] != "GeometryCollection"):
            continue
        name = (r["names"] or {}).get("primary")
        properties = {"k": k, **({"n": name} if name and k in ("major", "middle", "minor", "water") else {})}
        out.append((r["id"], {"type": "Feature", "properties": properties, "geometry": shape}))
    return [f for _, f in sorted(out, key=lambda x: x[0])]


def streets(dest=None):
    dest = dest or WEB_DATA / "streets.json"
    rows = []
    for theme, path in (("segment", "theme=transportation/type=segment"), ("water", "theme=base/type=water"),
                        ("land", "theme=base/type=land"), ("land_use", "theme=base/type=land_use")):
        print(f"Reading {theme}...")
        rows += read(theme, path)
    data = {"type": "FeatureCollection",
            "source": {"release": RELEASE, "from": "Overture Maps Foundation, OpenStreetMap data only",
                       "licence": "Open Database License (ODbL) 1.0", "url": "https://www.openstreetmap.org/copyright"},
            "features": features(rows)}
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(data['features']):,} map features, {dest.stat().st_size / 1e6:.1f} MB: {dest}")
    return 0
