#!/usr/bin/env python3
"""Plot curves: value and speed against time, plus optionally a motion preview GIF.

    python plot_curves.py --curve "Standard=cubic-bezier(0.2,0,0,1)" --curve "Pop=back.out(1.7)" \\
        --out curves.png
    python plot_curves.py --curve "Linear=linear" --curve "Out=power3.out" --duration 1.0 \\
        --gif motion.gif --out curves.png

Each --curve is label=description, using anything convert.py reads. Needs
matplotlib for the PNG and Pillow for the GIF.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))
import convert  # noqa: E402

COLOURS = ("#4FC3F7", "#FFB74D", "#81C784", "#F06292", "#BA68C8", "#E0E0E0")
BACKGROUND = "#0f131b"


def plot(curves: list, out: Path, *, title: str | None = None, samples: int = 600) -> None:
    try:
        import matplotlib

        matplotlib.use("Agg")
        from matplotlib import pyplot as plt
    except ImportError as problem:
        raise SystemExit("error: matplotlib is required for plots: python -m pip install matplotlib") from problem
    plt.style.use("dark_background")
    figure, (top, bottom) = plt.subplots(2, 1, figsize=(8, 6.4), dpi=120, sharex=True,
                                         gridspec_kw={"height_ratios": [3, 2]})
    figure.patch.set_facecolor(BACKGROUND)
    xs = [i / samples for i in range(samples + 1)]
    for index, (label, curve) in enumerate(curves):
        ys = [curve.func(x) for x in xs]
        speed = [(ys[min(i + 1, samples)] - ys[max(i - 1, 0)]) * samples / (min(i + 1, samples) - max(i - 1, 0))
                 for i in range(samples + 1)]
        colour = COLOURS[index % len(COLOURS)]
        top.plot(xs, ys, color=colour, linewidth=2, label=label)
        bottom.plot(xs, speed, color=colour, linewidth=1.5)
    for axis, name in ((top, "value (0 start, 1 end)"), (bottom, "speed (1 = linear)")):
        axis.set_facecolor(BACKGROUND)
        axis.set_ylabel(name, fontsize=9)
        axis.grid(color="#ffffff", alpha=0.1)
    top.axhline(1, color="#ffffff", alpha=0.35, linewidth=1, linestyle="--")
    top.legend(fontsize=8, loc="lower right", framealpha=0.2)
    bottom.set_xlabel("progress (fraction of duration)", fontsize=9)
    if title:
        top.set_title(title, fontsize=11)
    figure.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(out, facecolor=BACKGROUND)
    plt.close(figure)


def gif(curves: list, out: Path, *, duration: float = 1.0, fps: int = 25, hold: float = 0.6,
        width: int = 480) -> None:
    """One dot per curve travelling the same distance in the same time."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError as problem:
        raise SystemExit("error: Pillow is required for GIFs: python -m pip install pillow") from problem
    row, label_width = 38, 130
    height = row * len(curves) + 16
    left, right = label_width, width - 56  # room for overshoot
    font = ImageFont.load_default(size=13)
    total = round((duration + hold) * fps)
    frames = []
    for n in range(total):
        p = min(1.0, n / (duration * fps))
        image = Image.new("RGB", (width, height), BACKGROUND)
        draw = ImageDraw.Draw(image)
        for index, (label, curve) in enumerate(curves):
            y = 8 + row * index + row // 2
            draw.text((10, y - 8), label, fill="#c9d1d9", font=font)
            draw.line([(left, y), (right, y)], fill="#2a3242", width=2)
            for mark in (left, right):
                draw.line([(mark, y - 7), (mark, y + 7)], fill="#56637a", width=1)
            x = left + (right - left) * curve.func(p)
            draw.ellipse([x - 9, y - 9, x + 9, y + 9], fill=COLOURS[index % len(COLOURS)])
        frames.append(image)
    palette = frames[0].quantize(colors=64)
    frames = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    out.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=round(1000 / fps), loop=0, optimize=True)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--curve", action="append", required=True, help="label=curve description; repeatable")
    parser.add_argument("--out", type=Path, help="PNG path")
    parser.add_argument("--gif", type=Path, help="animated GIF path")
    parser.add_argument("--duration", type=float, default=1.0, help="seconds, GIF only")
    parser.add_argument("--fps", type=int, default=25, help="GIF frame rate")
    parser.add_argument("--title")
    args = parser.parse_args(argv)
    if not (args.out or args.gif):
        parser.error("give --out, --gif or both")
    if args.duration <= 0 or args.fps <= 0:
        parser.error("--duration and --fps must be positive")
    curves = []
    for item in args.curve:
        label, sep, description = item.partition("=")
        if not sep:
            parser.error(f"--curve needs label=description, got {item!r}")
        try:
            curves.append((label, convert.read(description)))
        except (ValueError, KeyError, OSError) as problem:
            parser.error(f"{label}: {problem}")
    if args.out:
        plot(curves, args.out, title=args.title)
    if args.gif:
        gif(curves, args.gif, duration=args.duration, fps=args.fps)
    return 0


if __name__ == "__main__":
    sys.exit(main())
