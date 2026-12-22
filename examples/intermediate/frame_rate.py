#!/usr/bin/env python3
"""A cursor chasing a target and a live spring, at four frame rates: what drifts and what does not.

    python frame_rate.py                 print the table
    python frame_rate.py --plot out/frame_rate.png
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import easing  # noqa: E402
import spring  # noqa: E402

RATES = (24, 30, 60, 144)
ALPHA = 0.15  # tuned by eye at 60 fps


def lerp_per_frame(fps: float, seconds: float) -> list[float]:
    x, out = 0.0, [0.0]
    for _ in range(round(seconds * fps)):
        x += (1.0 - x) * ALPHA
        out.append(x)
    return out


def lerp_half_life(fps: float, seconds: float) -> list[float]:
    half = easing.half_life_from_alpha(ALPHA, 60)
    x, out = 0.0, [0.0]
    for _ in range(round(seconds * fps)):
        x = easing.damp(x, 1.0, half, 1.0 / fps)
        out.append(x)
    return out


def euler_spring(fps: float, seconds: float, k: float, c: float) -> list[float]:
    """Semi-implicit Euler with one step per frame, the usual hand-written loop."""
    x, v, out = 0.0, 0.0, [0.0]
    for _ in range(round(seconds * fps)):
        v += (k * (1.0 - x) - c * v) / fps
        x += v / fps
        out.append(x)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--plot", type=Path, help="write a PNG (needs matplotlib)")
    args = parser.parse_args()

    print(f"Position after 0.25 s, lerp factor {ALPHA} per frame versus the same feel as a half-life")
    print("fps   per-frame   half-life")
    for fps in RATES:
        naive = lerp_per_frame(fps, 0.25)[-1]
        fixed = lerp_half_life(fps, 0.25)[-1]
        print(f"{fps:<5} {naive:9.4f}   {fixed:9.4f}")

    stiff = spring.Spring(400, 28)
    print("\nLargest error against the exact spring (stiffness 400, damping 28) over 0.8 s")
    print("fps   Euler     exact step")
    for fps in RATES:
        euler = euler_spring(fps, 0.8, 400, 28)
        truth = [stiff.value(i / fps) for i in range(len(euler))]
        x, v, exact = 0.0, 0.0, [0.0]
        for _ in range(len(euler) - 1):
            x, v = stiff.step(x, v, 1.0, 1.0 / fps)
            exact.append(x)
        print(f"{fps:<5} {max(abs(a - b) for a, b in zip(euler, truth)):.4f}    "
              f"{max(abs(a - b) for a, b in zip(exact, truth)):.1e}")

    if args.plot:
        import matplotlib

        matplotlib.use("Agg")
        from matplotlib import pyplot as plt

        plt.style.use("dark_background")
        figure, axes = plt.subplots(1, 3, figsize=(8, 3), dpi=120, sharey=True)
        figure.patch.set_facecolor("#0f131b")
        panels = (("lerp per frame", lambda f: lerp_per_frame(f, 0.6)),
                  ("half-life damping", lambda f: lerp_half_life(f, 0.6)),
                  ("Euler spring", lambda f: euler_spring(f, 0.6, 400, 28)))
        for axis, (title, run) in zip(axes, panels):
            for fps, colour in zip(RATES, ("#F06292", "#FFB74D", "#4FC3F7", "#81C784")):
                values = run(fps)
                axis.plot([i / fps for i in range(len(values))], values, color=colour, linewidth=1.4,
                          label=f"{fps} fps")
            axis.set_facecolor("#0f131b")
            axis.set_title(title, fontsize=10)
            axis.set_xlabel("seconds", fontsize=8)
            axis.grid(color="#ffffff", alpha=0.1)
        axes[0].legend(fontsize=7, framealpha=0.2)
        figure.tight_layout()
        args.plot.parent.mkdir(parents=True, exist_ok=True)
        figure.savefig(args.plot, facecolor="#0f131b")


if __name__ == "__main__":
    main()
