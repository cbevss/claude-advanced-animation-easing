#!/usr/bin/env python3
"""Regenerate tests/vectors.json from references that do not use this repository's code.

Beziers: scipy.optimize.brentq on the Bernstein form. Springs: the matrix exponential
of the state-space system. Named eases: GSAP itself, evaluated in Node.

    python tests/generate_vectors.py --gsap-dir examples/advanced/node_modules/gsap

Needs numpy, scipy, Node and an installed GSAP. The tests only read vectors.json.
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
from pathlib import Path

import numpy as np
from scipy.linalg import expm
from scipy.optimize import brentq

BEZIERS = [[0.25, 0.1, 0.25, 1], [0.42, 0, 1, 1], [0, 0, 0.58, 1], [0.42, 0, 0.58, 1], [0.2, 0, 0, 1],
           [0.05, 0.7, 0.1, 1], [0.34, 1.56, 0.64, 1], [0.36, 0, 0.66, -0.56], [1, 0, 0, 1], [0, 1, 1, 0]]
AT = [0.001, 0.1, 0.25, 0.4999, 0.5, 0.75, 0.9, 0.999]
# stiffness, damping, mass, velocity
SPRINGS = [[100, 10, 1, 0], [170, 18, 1, 0], [100, 20, 1, 0], [100, 40, 1, 0], [210, 20, 1.5, 4],
           [100, 10, 1, -3], [100, 20, 1, 14], [100, 35, 1, 30], [900, 6, 0.4, 0], [60, 2 * math.sqrt(60), 1, -2]]
TIMES = [0.02, 0.1, 0.25, 0.5, 1.0]
EASES = ["power1.in", "power1.out", "power2.inOut", "power3.out", "power4.in", "sine.in", "sine.inOut", "expo.in",
         "expo.out", "expo.inOut", "circ.out", "back.in", "back.out(2.5)", "back.inOut", "elastic.out",
         "elastic.in(1.2,0.4)", "elastic.inOut", "bounce.out", "bounce.in", "bounce.inOut"]


def bez(t, a, b):
    return 3 * (1 - t) ** 2 * t * a + 3 * (1 - t) * t * t * b + t ** 3


def bezier_value(p, x):
    t = brentq(lambda t: bez(t, p[0], p[2]) - x, 0, 1, xtol=1e-15, rtol=1e-15, maxiter=200)
    return bez(t, p[1], p[3])


def state(k, c, m, v, t):
    a = np.array([[0.0, 1.0], [-k / m, -c / m]])
    return expm(a * t) @ np.array([-1.0, v])


def settle(k, c, m, v, tolerance):
    step = expm(np.array([[0.0, 1.0], [-k / m, -c / m]]) * 1e-4)
    y, last = np.array([-1.0, v]), 0
    for i in range(1, 200000):
        y = step @ y
        if abs(y[0]) >= tolerance:
            last = i
    return brentq(lambda t: abs(state(k, c, m, v, t)[0]) - tolerance, last * 1e-4, (last + 1) * 1e-4, xtol=1e-13)


def gsap_values(gsap_dir: Path):
    script = ("const g=require(process.argv[1]).gsap;const names=" + json.dumps(EASES) + ",at=" + json.dumps(AT)
              + ";console.log(JSON.stringify(names.map(n=>at.map(p=>g.parseEase(n)(p)))))")
    done = subprocess.run(["node", "-e", script, str(gsap_dir.resolve() / "dist" / "gsap.js")],
                          capture_output=True, text=True, check=True)
    return dict(zip(EASES, json.loads(done.stdout)))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--gsap-dir", type=Path, required=True)
    args = parser.parse_args()
    data = {
        "at": AT,
        "times": TIMES,
        "bezier": [{"points": p, "values": [bezier_value(p, x) for x in AT]} for p in BEZIERS],
        "spring": [{"stiffness": k, "damping": c, "mass": m, "velocity": v,
                    "position": [1 + float(state(k, c, m, v, t)[0]) for t in TIMES],
                    "speed": [float(state(k, c, m, v, t)[1]) for t in TIMES],
                    "settle": {str(tol): settle(k, c, m, v, tol) for tol in (0.02, 0.001)}}
                   for k, c, m, v in SPRINGS],
        "named": gsap_values(args.gsap_dir),
    }
    out = Path(__file__).with_name("vectors.json")
    out.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {out.name}")


if __name__ == "__main__":
    main()
