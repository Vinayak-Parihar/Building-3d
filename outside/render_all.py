"""Final 360 photos of the lobby and all flats, first by day, then by night. About 11 minutes for each of the 50 photos.

  py outside/render_all.py <blender.exe> <folder for the log>
A stopped run goes on where it was: finished photos are listed in final_done.txt in the log folder. Delete that file to start again.
"""
import ctypes
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
blender, logs = sys.argv[1:3]
DONE = os.path.join(logs, "final_done.txt")
ORDER = ("lobby", "103", "102", "101")


def log(s):
    with open(os.path.join(logs, "final_log.txt"), "a", encoding="utf8") as f:
        f.write(time.strftime("%d %b %H:%M  ") + s + "\n")


def clean(p):
    """Takes Blender's notes, which hold folder names of this PC, out of a JPEG."""
    d = open(p, "rb").read()
    out, i = d[:2], 2
    while d[i + 1] != 0xDA:
        n = 2 + int.from_bytes(d[i + 2:i + 4], "big")
        if d[i + 1] != 0xFE and not (0xE1 <= d[i + 1] <= 0xEF and b"Blender" in d[i:i + n]):
            out += d[i:i + n]
        i += n
    with open(p + ".tmp", "wb") as f:
        f.write(out + d[i:])
    os.replace(p + ".tmp", p)


ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)        # the PC must not go to sleep
rooms = json.load(open(os.path.join(ROOT, "web", "rooms.json"), encoding="utf8"))
log(f"START pid {os.getpid()}")
for night in ("", "_night"):
    for flat in ORDER:
        done = set(open(DONE).read().split()) if os.path.exists(DONE) else set()
        todo = [r for r in rooms[flat] if f"{flat}/{r}{night}" not in done]
        if not todo:
            continue
        env = {**os.environ, "NIGHT": "1" if night else ""}
        env.pop("PANO_ROOT", None)
        blend = "lobby.blend" if flat == "lobby" else f"flat_{flat}_actual.blend"
        p = subprocess.Popen([blender, "-b", blend, "--python-exit-code", "1", "--python", "outside/outside.py", "--", "pano", "4096", "12", ",".join(todo)],
                             cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf8", errors="replace",
                             creationflags=0x4000 | 0x08000000)    # below normal priority, no window
        for line in p.stdout:
            if line.startswith("SAVED "):
                r = line.split()[1]
                clean(os.path.join(ROOT, "web", "pano", *([] if flat == "101" else [flat]), r + night + ".jpg"))
                with open(DONE, "a") as f:
                    f.write(f"{flat}/{r}{night}\n")
                log(f"{flat} {line.strip()}{night}")
            elif "Error" in line:
                log(line.strip())
        if p.wait():
            log(f"FAILED {flat}{night} code {p.returncode}")
log("FINISHED")
