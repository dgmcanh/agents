# /// script
# requires-python = ">=3.14"
# dependencies = ["pillow"]
# ///
"""Drives frames.py over synthetic frame folders: a plain move, a jump cut, a pause inside the motion, an overshoot and a bounce, and the contact sheet."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).parent


def folder(name: str, rest: int, xs: list[int], times: list[int], rest_at: int = -300) -> Path:
    d = Path(tempfile.mkdtemp(prefix=f"frames-{name}-"))
    frames = []
    for i, (x, t) in enumerate(zip([rest] + xs, [rest_at] + times)):
        im = Image.new("L", (300, 150), 255)
        ImageDraw.Draw(im).rectangle((x, 25, x + 100, 125), fill=0)
        file = f"{i:03d}.png"
        im.save(d / file)
        frames.append({"file": file, "ms": t})
    (d / "frames.json").write_text(json.dumps({"url": name, "trigger": "synthetic", "settle": 500, "frames": frames}))
    return d


def read(d: Path) -> str:
    return (
        subprocess.run(["uv", "run", str(HERE / "frames.py"), str(d)], capture_output=True, text=True).stdout
        + subprocess.run(["uv", "run", str(HERE / "frames.py"), str(d)], capture_output=True, text=True).stderr
    )


fail = 0


def check(name: str, out: str, want: list[str], never: list[str] = ()) -> None:
    global fail
    missing = [w for w in want if w not in out]
    wrong = [n for n in never if n in out]
    if missing or wrong:
        fail = 1
        print(f"FAIL {name}: missing {missing} wrong {wrong}\n{out}")
    else:
        print(f"ok   {name}")


t8 = [16, 32, 48, 64, 80, 96, 112, 128]
check(
    "plain move",
    read(folder("plain", 10, [18, 26, 34, 42, 50, 50, 50, 50], t8)),
    ["starts changing at +16ms", "settles at +80ms"],
    ["still for", "moves back", "jump cut"],
)
check(
    "jump cut",
    read(folder("jump", 10, [50, 50, 50], [11, 27, 43])),
    ["starts changing at +11ms and settles at +11ms", "jump cut"],
    ["still for", "moves back"],
)
check(
    "pause then jump",
    read(folder("pause", 10, [18, 18, 42, 50, 50, 50], [16, 32, 182, 198, 214, 230])),
    ["still for 150ms between +32 and +182ms"],
    ["moves back"],
)
check(
    "overshoot",
    read(folder("overshoot", 20, [46, 56, 53, 50, 50, 50, 50], [16, 32, 48, 64, 80, 96, 112])),
    ["moves back toward where it started at +48ms"],
    ["still for"],
)
check(
    "bounce back",
    read(folder("bounce", 10, [30, 50, 50, 40, 40, 40], [16, 32, 48, 64, 80, 96])),
    ["moves back toward where it started at +64ms"],
)
check(
    "small dip under a mover is still reported",
    read(folder("dip", 10, [30, 50, 49, 49, 49], [16, 32, 48, 64, 80])),
    ["moves back toward where it started at +48ms"],
)
check("nothing moved", read(folder("still", 10, [10, 10], [16, 32])), ["nothing moved"])
sheet = folder("sheet", 10, [18, 26, 34, 42, 50, 50, 50, 50], t8)
out = read(sheet)
with Image.open(sheet / "contact.png") as im:
    size = im.size
w, h = (int(v) for v in out.split("reading ")[1].split("px")[0].split("×"))
check(
    "contact sheet: 9 frames in rows of 6, each under a label",
    out + f" size={size}",
    ["contact sheet:", f"size=({6 * (w + 6)}, {2 * (h + 14)})"],
)
big = Path(tempfile.mkdtemp(prefix="frames-big-"))
many = []
for i in range(120):
    Image.new("L", (400, 300), 255 if i == 0 else 0).save(big / f"{i:03d}.png")
    many.append({"file": f"{i:03d}.png", "ms": -300 if i == 0 else i * 16})
(big / "frames.json").write_text(json.dumps({"url": "big", "trigger": "synthetic", "settle": 500, "frames": many}))
read(big)
with Image.open(big / "contact.png") as im:
    long_edge = max(im.size)
check(
    "contact sheet of many frames stays under 2576px",
    f"long edge {long_edge}",
    [] if long_edge <= 2576 else ["<= 2576"],
)
sys.exit(fail)
