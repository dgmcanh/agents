# /// script
# requires-python = ">=3.14"
# dependencies = ["pillow"]
# ///
"""Drives frames.py over synthetic frame folders: a plain move, a jump cut, a pause inside the motion, an overshoot and a bounce, and the contact sheet."""

import json
import shutil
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


def shapes(name: str, steps: list[tuple[float, float, float, float]], times: list[int]) -> Path:
    """Each step is (leaving opacity, leaving scale, arriving opacity, arriving scale), centred on one spot."""
    d = Path(tempfile.mkdtemp(prefix=f"frames-{name}-"))
    frames = []
    for i, ((ao, as_, bo, bs), t) in enumerate(zip(steps, [-300] + times)):
        im = Image.new("L", (200, 200), 255)
        draw = ImageDraw.Draw(im)
        if ao:
            r = 40 * as_
            draw.rectangle((100 - r, 100 - r, 100 + r, 100 + r), outline=round(255 - 200 * ao), width=6)
        if bo:
            r = 40 * bs
            draw.ellipse((100 - r, 100 - r, 100 + r, 100 + r), fill=round(255 - 200 * bo))
        im.save(d / f"{i:03d}.png")
        frames.append({"file": f"{i:03d}.png", "ms": t})
    (d / "frames.json").write_text(json.dumps({"url": name, "trigger": "synthetic", "settle": 500, "frames": frames}))
    return d


check(
    "a toggle's two icons cross-fading on one centre are no bounce",
    read(Path(shutil.copytree(HERE / "fixtures" / "crossfade", Path(tempfile.mkdtemp()) / "crossfade"))),
    ["a cross-fade, not a bounce"],
    ["moves back"],
)
check(
    "a shape that grows past its end size and shrinks back is an overshoot",
    read(
        shapes(
            "grow",
            [(0, 1, 1, 0.5), (0, 1, 1, 0.8), (0, 1, 1, 1.15), (0, 1, 1, 1.05), (0, 1, 1, 1), (0, 1, 1, 1)],
            [16, 32, 48, 64, 80],
        )
    ),
    ["moves back toward where it started"],
)
check("nothing moved", read(folder("still", 10, [10, 10], [16, 32])), ["nothing moved"])
# one faint line of text fading in, read in a crop many times its size, as a pane's status line is
fade = Path(tempfile.mkdtemp(prefix="frames-fade-"))
fades = []
for i, (shade, t) in enumerate(zip([255, 230, 205, 180, 160, 150, 150], [-300, 16, 32, 48, 64, 80, 96])):
    im = Image.new("L", (560, 600), 255)
    ImageDraw.Draw(im).rectangle((32, 240, 528, 252), fill=shade)
    im.save(fade / f"{i:03d}.png")
    fades.append({"file": f"{i:03d}.png", "ms": t})
(fade / "frames.json").write_text(
    json.dumps({"url": "fade", "trigger": "synthetic", "settle": 500, "crop": [0, 0, 560, 600], "frames": fades})
)
check("a faint line fading in inside a large crop", read(fade), ["starts changing at +16ms"], ["nothing changed"])


def drawn(name: str, size: tuple[int, int], times: list[int], paint) -> Path:
    """A frame per time, each painted by paint(draw, index), read in the whole picture as a set crop."""
    d = Path(tempfile.mkdtemp(prefix=f"frames-{name}-"))
    frames = []
    for i, t in enumerate([-300] + times):
        im = Image.new("L", size, 255)
        paint(ImageDraw.Draw(im), i)
        im.save(d / f"{i:03d}.png")
        frames.append({"file": f"{i:03d}.png", "ms": t})
    meta = {"url": name, "trigger": "synthetic", "settle": 500, "crop": [0, 0, *size], "frames": frames}
    (d / "frames.json").write_text(json.dumps(meta))
    return d


def tint_and_icon(dr: ImageDraw.ImageDraw, i: int) -> None:
    # a wide area tinting one level a frame, never past 8, beside a small icon that turns black at once
    dr.rectangle((0, 0, 199, 149), fill=255 - i)
    if i:
        dr.rectangle((250, 70, 259, 79), fill=0)


check(
    "a faint wide tint beside a small sharp change reads to its end",
    read(drawn("tint", (300, 150), [16, 32, 48, 64, 80, 96, 112], tint_and_icon)),
    ["settles at +112ms"],
    ["jump cut"],
)


def line_and_marks(dr: ImageDraw.ImageDraw, i: int) -> None:
    # the faint line fading in, and two marks in opposite corners that turn black after it settles
    dr.rectangle((32, 240, 528, 252), fill=[255, 230, 205, 180, 160, 150, 150, 150][i])
    if i == 7:
        dr.rectangle((0, 0, 2, 2), fill=0)
        dr.rectangle((557, 597, 559, 599), fill=0)


check(
    "a faint line fading in reads beside marks far apart that change later",
    read(drawn("marks", (560, 600), [16, 32, 48, 64, 80, 96, 128], line_and_marks)),
    ["starts changing at +16ms"],
    ["nothing changed"],
)


def mark_fade_trace(dr: ImageDraw.ImageDraw, i: int) -> None:
    # a small mark, then the faint line fading, then ten pixels a level off: a trace, no motion
    if i >= 1:
        dr.rectangle((0, 0, 2, 2), fill=0)
    if i >= 2:
        dr.rectangle((32, 240, 528, 252), fill=[230, 205, 205, 205][i - 2])
    if i == 4:
        dr.rectangle((540, 560, 549, 560), fill=254)


check(
    "a trace of change after a faint fade settles with the fade",
    read(drawn("trace", (560, 600), [16, 32, 48, 64], mark_fade_trace)),
    ["settles at +48ms"],
    ["nothing changed"],
)


def cursor(dr: ImageDraw.ImageDraw, i: int, at: list[int]) -> None:
    # a text cursor in a focused input, shown or hidden by how many of its blink frames have passed
    if sum(i >= k for k in at) % 2 == 0:
        dr.rectangle((380, 20, 380, 35), fill=0)


check(
    "a small jump cut beside a blinking cursor is a jump cut",
    read(
        drawn(
            "icon-cursor",
            (400, 300),
            [16, 530, 1060, 1500],
            lambda dr, i: (dr.rectangle((100, 100, 119, 119), fill=0 if i else 255), cursor(dr, i, [2, 3, 4])),
        )
    ),
    ["jump cut"],
    ["still for"],
)
check(
    "a pause inside a small move beside a blinking cursor is a pause",
    read(
        drawn(
            "pause-cursor",
            (400, 300),
            [16, 66, 116, 166, 182, 198, 214],
            lambda dr, i: (
                dr.rectangle((x := [10, 18, 18, 18, 18, 42, 50, 50][i], 100, x + 29, 129), fill=0),
                cursor(dr, i, [2, 3, 4]),
            ),
        )
    ),
    ["still for 150ms between +16 and +166ms"],
)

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
