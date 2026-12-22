#!/usr/bin/env python3
"""One authored curve per beat of a product reveal, exported for every runtime.

Writes out/cases.json: for each case the Python reference samples and the exact
strings convert.py emits, which the parity scripts then execute unchanged.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
import convert  # noqa: E402

CASES = {
    "card_enter": "cubic-bezier(0.22, 1, 0.36, 1)",
    "badge_pop": "back.out(1.7)",
    "product_drop": '{"type": "spring", "stiffness": 170, "damping": 18}',
    "cta_anticipate": '{"type": "anticipate"}',
    "coin_bounce": "bounce.out",
}
FPS = 60.0
DURATION = 1.0
SAMPLES = 241  # every quarter frame


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=HERE / "out" / "cases.json")
    args = parser.parse_args()
    at = [i / (SAMPLES - 1) for i in range(SAMPLES)]
    cases = []
    for name, source in CASES.items():
        curve = convert.read(source, DURATION)
        curve.duration = DURATION  # springs are retimed to the beat for this comparison
        exports = convert.convert(curve, duration=DURATION, fps=FPS)
        cases.append({"name": name, "source": source, "reference": [curve.func(p) for p in at],
                      "exports": exports})
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"fps": FPS, "duration": DURATION, "at": at, "cases": cases}),
                        encoding="utf-8", newline="\n")
    print(f"wrote {len(cases)} cases to {args.out.name}")


if __name__ == "__main__":
    main()
