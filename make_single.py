"""Packs web/ into one file, building_demo.html, that opens with a double-click, and zips it.   py make_single.py"""
import base64
import json
import os
import re
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "web")


def read(p):
    with open(os.path.join(WEB, p), "rb") as f:
        return f.read()


def uri(data, mime):
    return f"data:{mime};base64," + base64.b64encode(data).decode()


def swap(s, old, new):
    assert s.count(old) == 1, f"expected once: {old[:60]}"
    return s.replace(old, new)


# modules cannot import each other by path from one file, so each gets a name in the import map
LIBS = {"three": "three.module.min.js", "gltf": "loaders/GLTFLoader.js", "orbit": "controls/OrbitControls.js",
        "bufgeo": "utils/BufferGeometryUtils.js"}
mods = {}
for name, p in LIBS.items():
    src = read("lib/" + p).decode().replace("'../utils/BufferGeometryUtils.js'", "'bufgeo'")
    assert not re.search(r"from\s*['\"]\.", src), f"{p} still imports by path"
    mods[name] = uri(src.encode(), "text/javascript")
app = read("app.js").decode()
app = swap(app, "./lib/loaders/GLTFLoader.js", "gltf")
app = swap(app, "./lib/controls/OrbitControls.js", "orbit")

rooms = json.loads(read("rooms.json"))
files = {"building.glb": uri(read("building.glb"), "model/gltf-binary"),
         "vehicles.glb": uri(read("vehicles.glb"), "model/gltf-binary"),
         "map.json": uri(read("map.json"), "application/json"),
         "rooms.json": uri(read("rooms.json"), "application/json")}
for flat in rooms:
    if flat[0] != "_":
        for r in rooms[flat]:
            p = f"pano/{r}.jpg" if flat == "101" else f"pano/{flat}/{r}.jpg"
            for q in (p, p.replace(".jpg", "_night.jpg")):
                files[q] = uri(read(q), "image/jpeg")

h = read("index.html").decode()
h = swap(h, '<link rel="stylesheet" href="style.css">', "<style>\n" + read("style.css").decode() + "</style>")
h = re.sub(r'<script type="importmap">.*?</script>', lambda _: '<script type="importmap">' + json.dumps({"imports": mods}) + "</script>", h)
h = re.sub(r'<script>\s*if \(location.protocol.*?</script>', lambda _: "<script>window.FILES = " + json.dumps(files) + "</script>", h, flags=re.S)
h = swap(h, '<script type="module" src="app.js"></script>', '<script type="module">\n' + app + "</script>")
h = swap(h, "<head>", "<head>\n<!-- three.js is used under the MIT licence:\n" + read("lib/LICENSE").decode() + "-->")
assert "window.FILES" in h and "start_demo" not in h
out = os.path.join(HERE, "building_demo.html")
with open(out + ".part", "w", encoding="utf8", newline="\n") as f:
    f.write(h)
os.replace(out + ".part", out)
print(f"SAVED {out} {os.path.getsize(out) / 1e6:.1f} MB")
z = os.path.join(HERE, "building_demo.zip")
with zipfile.ZipFile(z + ".part", "w", zipfile.ZIP_DEFLATED) as f:
    f.write(out, "building_demo.html")
with zipfile.ZipFile(z + ".part") as f:
    assert f.testzip() is None
os.replace(z + ".part", z)
print(f"SAVED {z} {os.path.getsize(z) / 1e6:.1f} MB")
