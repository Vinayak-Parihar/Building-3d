"""Download the free CC0 models and textures used by interior.py from polyhaven.com.

Run: python fetch_assets.py      (files already present with the right checksum are kept)
"""
import hashlib
import json
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "assets")
HEAD = {"User-Agent": "blender-interior-script/1.0"}
MODELS = """modern_arm_chair_01 coffee_table_round_01 modern_wooden_cabinet side_table_01
potted_plant_01 potted_plant_02 potted_plant_04 standing_picture_frame_01
ceiling_fan ceramic_vase_01 outdoor_table_chair_set_01 pot_enamel_01 jug_01""".split()
TEXTURES = "laminate_floor_02 rough_linen dark_wood".split()
HDRI = "kloofendal_48d_partly_cloudy_puresky"


def get(url):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEAD), timeout=40) as r:
                return r.read()
        except OSError:
            if attempt == 3:
                raise


def listing(name):
    return json.loads(get(f"https://api.polyhaven.com/files/{name}"))


def jobs():
    names = MODELS + TEXTURES + [HDRI]
    with ThreadPoolExecutor(8) as ex:
        info = dict(zip(names, ex.map(listing, names)))
    for n in MODELS:
        f = info[n]["blend"]["1k"]["blend"]
        yield f"{n}/{n}.blend", f
        for rel, inc in f.get("include", {}).items():
            yield f"{n}/{rel}", inc
    for n in TEXTURES:
        for kind, short in (("Diffuse", "diff"), ("Rough", "rough")):
            yield f"textures/{n}_{short}.jpg", info[n][kind]["1k"]["jpg"]
    yield "sky.hdr", info[HDRI]["hdri"]["2k"]["hdr"]


def save(job):
    rel, f = job
    path = os.path.normpath(os.path.join(OUT, rel))
    if not path.startswith(OUT + os.sep):
        raise ValueError(f"unsafe path {rel}")
    if os.path.exists(path):
        with open(path, "rb") as fh:
            if hashlib.md5(fh.read()).hexdigest() == f["md5"]:
                return 0
    data = get(f["url"])
    if hashlib.md5(data).hexdigest() != f["md5"]:
        raise ValueError(f"checksum mismatch: {rel}")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(data)
    return len(data)


if __name__ == "__main__":
    todo = list(jobs())
    with ThreadPoolExecutor(8) as ex:
        total = sum(ex.map(save, todo))
    print(f"{len(todo)} files ready, {total / 1e6:.1f} MB downloaded")
    sys.exit(0)
