"""Makes web/map.json, the small map behind the location button: real roads, water and parks around the building,
and the driving path from some well-known places. Data: OpenStreetMap (ODbL, credit is shown on the map).   py location_map.py"""
import json
import math
import os
import re
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
LAT, LON = 20.022583, 73.82575                       # the building: 20°01'21.3"N 73°49'32.7"E
BOX = (19.993, 73.802, 20.046, 73.860)               # south, west, north, east
PLACES = [("Hotel Jatra", 20.024596, 73.842797, "up"), ("Bali Mandir", 20.019373, 73.830832, "right"),
          ("Amrutdham", 20.016560, 73.825310, "left"), ("K.K. Wagh College", 20.013266, 73.821544, "down")]      # last: where the name stands beside the pin
MY = 110700
MX = 111320 * math.cos(math.radians(LAT))


def xy(lat, lon):                                    # metres from the building: x east, y south
    return (lon - LON) * MX, (LAT - lat) * MY


def get(url, data=None):
    q = urllib.request.Request(url, data, {"User-Agent": "map-build/1.0"})
    with urllib.request.urlopen(q, timeout=90) as r:
        return json.load(r)


def thin(p, tol):                                    # leaves out points that lie on a nearly straight line
    if len(p) < 3:
        return p
    (ax, ay), (bx, by) = p[0], p[-1]
    n = math.hypot(bx - ax, by - ay)
    d = [abs((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / n if n > 1 else math.hypot(x - ax, y - ay) for x, y in p[1:-1]]
    m = max(range(len(d)), key=d.__getitem__)
    return [p[0], p[-1]] if d[m] < tol else thin(p[:m + 2], tol)[:-1] + thin(p[m + 1:], tol)


def draw(p, tol=4, close=False):                     # SVG path in whole metres, each point relative to the one before
    q = [(round(x), round(y)) for x, y in thin(p, tol)]
    s = "M%d %dl" % q[0] + " ".join("%d %d" % (b[0] - a[0], b[1] - a[1]) for a, b in zip(q, q[1:]))
    return s.replace(" -", "-") + ("z" if close else "")


def inside(g):                                       # the parts of a line that lie on the map
    out = [[]]
    for c in g:
        if c and BOX[0] < c["lat"] < BOX[2] and BOX[1] < c["lon"] < BOX[3]:
            out[-1].append(xy(c["lat"], c["lon"]))
        elif out[-1]:
            out.append([])
    return [p for p in out if len(p) > 1]


def rings(parts):                                    # joins the pieces of an outline end to end
    parts, out = [p[:] for p in parts if len(p) > 1], []
    while parts:
        r = parts.pop()
        while r[0] != r[-1]:
            k = next((i for i, p in enumerate(parts) if r[-1] in (p[0], p[-1])), None)
            if k is None:
                break
            p = parts.pop(k)
            r += (p if p[0] == r[-1] else p[::-1])[1:]
        out.append(r)
    return out


query = f"""[out:json][timeout:80][bbox:{",".join(map(str, BOX))}];
(way[highway~"^(motorway|trunk|primary|secondary|tertiary|unclassified|residential)(_link)?$"];
way[waterway~"^(river|canal)$"];way[natural=water];relation[natural=water];way[leisure=park];);out geom;"""
layers = {k: [] for k in ("park", "water", "river", "canal", "small", "mid", "main")}
for e in get("https://overpass-api.de/api/interpreter", urllib.parse.urlencode({"data": query}).encode())["elements"]:
    t = e["tags"]
    area = "water" if t.get("natural") == "water" else "park" if t.get("leisure") == "park" else None
    if area:
        geoms = [e["geometry"]] if e["type"] == "way" else [m["geometry"] for m in e["members"] if m["type"] == "way" and m["role"] != "inner"]
        for r in rings([[xy(c["lat"], c["lon"]) for c in g if c] for g in geoms]):
            layers[area].append(draw(r, close=True))
        continue
    kind = t.get("waterway") or ("small" if re.match("unclass|resid", t["highway"]) else "mid" if re.match("tert|second", t["highway"]) else "main")
    layers[kind] += [draw(p) for p in inside(e["geometry"])]

places = []
for name, lat, lon, side in PLACES:
    r = get(f"https://router.project-osrm.org/route/v1/driving/{lon},{lat};{LON},{LAT}?overview=full&geometries=geojson")["routes"][0]
    x, y = xy(lat, lon)
    path = [(x, y)] + [xy(b, a) for a, b in r["geometry"]["coordinates"]] + [(0, 0)]
    places.append({"name": name, "x": round(x), "y": round(y), "side": side, "km": round(r["distance"] / 1000, 1), "path": draw(path, 2)})
    print(name, places[-1]["km"], "km")
w, n = xy(BOX[2], BOX[1])
e, s = xy(BOX[0], BOX[3])
data = {"box": [round(v) for v in (w, n, e, s)], "to": [LAT, LON], "layers": {k: "".join(v) for k, v in layers.items()}, "places": places}
with open(os.path.join(HERE, "web", "map.json"), "w", encoding="utf8", newline="\n") as f:
    json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
print({k: len(v) for k, v in data["layers"].items()}, data["box"])
