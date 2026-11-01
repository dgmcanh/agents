# /// script
# requires-python = ">=3.14"
# dependencies = ["pillow"]
# ///
"""Reads the frames frames.mjs captured and prints the motion curve: when the picture starts and stops changing,
whether it moves back after settling (an overshoot), and any still gap inside the motion (a pause, then a jump).
Writes contact.png beside the frames: every cropped frame in a grid under its +ms, for the screenshot read."""

import json
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit("usage: frames.py <dir> [x,y,w,h crop] [still threshold, default 0.5]")
    d = Path(sys.argv[1])
    crop = tuple(int(v) for v in sys.argv[2].split(",")) if len(sys.argv) > 2 else None
    still = float(sys.argv[3]) if len(sys.argv) > 3 else 0.5
    meta = json.loads((d / "frames.json").read_text())
    crop = crop or (tuple(meta["crop"]) if meta.get("crop") else None)
    # the screencast paints only on a change, so the last frame before the trigger is the rest picture
    before = [f for f in meta["frames"] if f["ms"] < 0]
    frames = before[-1:] + [f for f in meta["frames"] if f["ms"] >= 0]
    if len(frames) < 2:
        sys.exit("no frame after the trigger: nothing moved, or the screencast caught nothing")
    images = [Image.open(d / f["file"]).convert("L") for f in frames]
    if not crop:
        # the union of what differs from the last frame, so an overshoot past the end state stays in the box
        boxes = [
            b
            for im in images[:-1]
            if (b := ImageChops.difference(im, images[-1]).point(lambda v: 255 if v > 8 else 0).getbbox())
        ]
        if not boxes:
            sys.exit(f"{len(frames)} frames and every one is the last picture: nothing moved")
        box = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
        crop = (box[0], box[1], box[2] - box[0], box[3] - box[1])
    x, y, w, h = crop
    images = [im.crop((x, y, x + w, y + h)) for im in images]
    print(f"reading {w}×{h}px at {x},{y}")
    sheet(d, frames, crop)
    # distance from the rest picture, mean over the crop, 0 to 255
    away = [mean(ImageChops.difference(im, images[0])) for im in images]
    steps = [mean(ImageChops.difference(a, b)) for a, b in zip(images, images[1:])]
    moving = [i for i, s in enumerate(steps) if s > still]
    if not moving:
        print(f"{len(frames)} frames, nothing changed more than {still} after the trigger")
        return
    first, last = frames[moving[0] + 1]["ms"], frames[moving[-1] + 1]["ms"]
    print(
        f"{len(frames)} frames; the picture starts changing at +{first}ms and settles at +{last}ms ({last - first}ms of motion)"
    )
    if last == first:
        print("  the whole change lands in one frame: a jump cut")
    # a pause is a run with no change inside the motion, whether no frame came or other paints kept them coming
    pauses, start = [], None
    for i in range(max(moving[0], 1), moving[-1] + 1):
        if i < moving[-1] and frames[i + 1]["ms"] - frames[i]["ms"] > 100:
            pauses.append((frames[i]["ms"], frames[i + 1]["ms"]))
        if steps[i] <= still:
            start = i if start is None else start
        else:
            if start is not None and frames[i]["ms"] - frames[start]["ms"] > 100:
                pauses.append((frames[start]["ms"], frames[i]["ms"]))
            start = None
    for a, b in sorted(set(pauses)):
        print(f"  still for {b - a}ms between +{a} and +{b}ms: a pause inside the motion reads as a jump")
    for i in range(moving[0] + 2, len(away)):
        if away[i] < away[i - 1] - still:
            print(
                f"  moves back toward where it started at +{frames[i]['ms']}ms (distance from rest {away[i - 1]:.1f} to {away[i]:.1f}): an overshoot or a bounce"
            )
            break
    rows = ", ".join(f"+{f['ms']}:{s:.1f}" for f, s in zip(frames[1:], steps) if s > still)
    print(f"  change per frame (ms:mean diff): {rows}")


def sheet(d: Path, frames: list[dict], crop: tuple[int, int, int, int]) -> None:
    x, y, w, h = crop
    label, gap = 14, 6
    cols = min(6, len(frames))
    rows = -(-len(frames) // cols)
    scale = min(1, (2576 - cols * gap) / (cols * w), (2576 - rows * label) / (rows * h))
    tw, th = max(1, int(w * scale)), max(1, int(h * scale))
    out = Image.new("RGB", (cols * (tw + gap), rows * (th + label)), "#ccc")
    draw = ImageDraw.Draw(out)
    for i, f in enumerate(frames):
        cx, cy = i % cols * (tw + gap), i // cols * (th + label)
        with Image.open(d / f["file"]) as im:
            out.paste(im.convert("RGB").crop((x, y, x + w, y + h)).resize((tw, th)), (cx, cy + label))
        draw.text((cx + 2, cy + 1), "rest" if f["ms"] < 0 else f"+{f['ms']}ms", fill="black")
    out.save(d / "contact.png")
    print(f"contact sheet: {d / 'contact.png'}")


def mean(im: Image.Image) -> float:
    h = im.histogram()
    n = sum(h)
    return sum(i * c for i, c in enumerate(h)) / n if n else 0.0


main()
