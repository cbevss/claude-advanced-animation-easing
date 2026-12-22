#!/usr/bin/env python3
"""Merge out/node.json, out/chrome.json and out/blender.json into one table and chart."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chart", type=Path, help="write a PNG chart of the errors (needs matplotlib)")
    parser.add_argument("--limit", type=float, default=0.0015, help="fail above this error, fraction of the move")
    args = parser.parse_args()
    load = lambda name: json.loads((HERE / "out" / name).read_text(encoding="utf-8"))  # noqa: E731
    node, chrome, blender = load("node.json"), load("chrome.json"), load("blender.json")
    names = list(node["curves"])
    runtimes = {
        "Chrome CSS": {n: chrome["curves"][n] for n in names},
        "GSAP CustomEase": {n: node["curves"][n]["gsap_custom_ease"] for n in names},
        "Motion keyframes": {n: node["curves"][n]["motion_keyframes"] for n in names},
        "Remotion interpolate": {n: node["curves"][n]["remotion_interpolate"] for n in names},
        "Blender F-curve": {n: blender["curves"][n] for n in names},
    }
    print("| Curve | " + " | ".join(runtimes) + " |")
    print("| --- |" + " --- |" * len(runtimes))
    for name in names:
        print(f"| {name} | " + " | ".join(f"{runtimes[r][name]:.5f}" for r in runtimes) + " |")
    if args.chart:
        import matplotlib

        matplotlib.use("Agg")
        from matplotlib import pyplot as plt

        plt.style.use("dark_background")
        figure, axis = plt.subplots(figsize=(8, 4.2), dpi=120)
        figure.patch.set_facecolor("#0f131b")
        axis.set_facecolor("#0f131b")
        colours = ("#4FC3F7", "#FFB74D", "#81C784", "#F06292", "#BA68C8")
        width = 0.16
        for k, (runtime, errors) in enumerate(runtimes.items()):
            axis.bar([i + (k - 2) * width for i in range(len(names))], [max(errors[n], 1e-7) for n in names],
                     width, label=runtime, color=colours[k])
        axis.axhline(0.001, color="#ffffff", linestyle="--", linewidth=1, alpha=0.6)
        axis.text(-0.45, 0.00115, "0.001 = 1 px in a 1000 px move", fontsize=8)
        axis.set_yscale("log")
        axis.set_ylim(1e-7, 0.05)
        axis.set_xticks(range(len(names)), names, fontsize=8)
        axis.set_ylabel("largest error, fraction of the move", fontsize=8)
        axis.legend(fontsize=7, ncol=3, loc="upper left", framealpha=0.2)
        figure.tight_layout()
        args.chart.parent.mkdir(parents=True, exist_ok=True)
        figure.savefig(args.chart, facecolor="#0f131b")
    over = [(r, n, e) for r, errors in runtimes.items() for n, e in errors.items() if e > args.limit]
    if over:
        raise SystemExit("over the limit: " + ", ".join(f"{r} {n} {e:.5f}" for r, n, e in over))


if __name__ == "__main__":
    main()
