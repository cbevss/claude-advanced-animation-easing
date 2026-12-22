#!/usr/bin/env python3
"""Easing curves as engineering: solving, composing, measuring and damping.

Library (standard library only) and command line tool. scripts/easing.mjs is the
JavaScript twin; tests/vectors.json holds the values both must reproduce.

A "curve" maps progress p (time, 0..1) to value v (0 = start pose, 1 = end pose).
Values may leave 0..1 (overshoot, anticipation); progress may not run backwards.

    python easing.py eval --curve "cubic-bezier(0.22, 1, 0.36, 1)" --at 0,0.25,0.5,1
    python easing.py analyse --curve "back.out(1.7)" --duration 0.6 --distance 400
    python easing.py damp --alpha 0.1 --fps 60
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from bisect import bisect_right
from typing import Callable, Sequence

Segment = Sequence[float]  # x0, y0, c1x, c1y, c2x, c2y, x3, y3

CSS_KEYWORDS = {
    "linear": (0.0, 0.0, 1.0, 1.0),
    "ease": (0.25, 0.1, 0.25, 1.0),
    "ease-in": (0.42, 0.0, 1.0, 1.0),
    "ease-out": (0.0, 0.0, 0.58, 1.0),
    "ease-in-out": (0.42, 0.0, 0.58, 1.0),
}


# ---------------------------------------------------------------- cubic Bezier

def _bez(t: float, p1: float, p2: float) -> float:
    """One coordinate of the unit cubic Bezier (P0 = 0, P3 = 1)."""
    u = 1.0 - t
    return 3.0 * u * u * t * p1 + 3.0 * u * t * t * p2 + t * t * t


def _bez_slope(t: float, p1: float, p2: float) -> float:
    u = 1.0 - t
    return 3.0 * u * u * p1 + 6.0 * u * t * (p2 - p1) + 3.0 * t * t * (1.0 - p2)


def solve_t(x: float, x1: float, x2: float) -> float:
    """Parameter t with X(t) = x: Newton-Raphson kept inside a bisection bracket.

    x1 and x2 must lie in 0..1, which makes X(t) non-decreasing and the root unique.
    Newton is replaced by a bisection step whenever it would leave the bracket or the
    slope is (near) zero, so curves such as (1, 0, 0, 1) still converge.
    """
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lo, hi, t = 0.0, 1.0, x
    for _ in range(100):
        error = _bez(t, x1, x2) - x
        if abs(error) < 1e-15:
            break
        if error > 0.0:
            hi = t
        else:
            lo = t
        if hi - lo < 1e-15:
            break
        slope = _bez_slope(t, x1, x2)
        step = t - error / slope if slope > 1e-12 else -1.0
        t = step if lo < step < hi else 0.5 * (lo + hi)
    return t


def cubic_bezier(x1: float, y1: float, x2: float, y2: float) -> Callable[[float], float]:
    """CSS cubic-bezier() as a function, including the specified extrapolation."""
    for name, value in (("x1", x1), ("x2", x2)):
        if not 0.0 <= value <= 1.0:
            raise ValueError(f"cubic-bezier {name} = {value}: x control values must be in 0..1 (y may be anything)")

    def curve(x: float) -> float:
        if x < 0.0:  # tangent at the start (CSS Easing Functions, extrapolation)
            if x1 > 0.0:
                return x * y1 / x1
            if y1 == 0.0 and x2 > 0.0:
                return x * y2 / x2
            return 0.0
        if x > 1.0:
            if x2 < 1.0:
                return 1.0 + (x - 1.0) * (y2 - 1.0) / (x2 - 1.0)
            if y2 == 1.0 and x1 < 1.0:
                return 1.0 + (x - 1.0) * (y1 - 1.0) / (x1 - 1.0)
            return 1.0
        if x in (0.0, 1.0):
            return x
        return _bez(solve_t(x, x1, x2), y1, y2)

    return curve


# ---------------------------------------------------------------- multi-segment

def _cubic(t: float, a: float, b: float, c: float, d: float) -> float:
    u = 1.0 - t
    return u * u * u * a + 3.0 * u * u * t * b + 3.0 * u * t * t * c + t * t * t * d


def check_segments(segments: Sequence[Segment]) -> None:
    if not segments:
        raise ValueError("a curve needs at least one segment")
    for i, s in enumerate(segments):
        x0, _, c1x, _, c2x, _, x3, _ = s
        if not x3 > x0:
            raise ValueError(f"segment {i}: end time {x3} must be after start time {x0}")
        slack = 1e-9
        if not (x0 - slack <= c1x <= x3 + slack and x0 - slack <= c2x <= x3 + slack):
            raise ValueError(f"segment {i}: control times {c1x}, {c2x} must stay inside {x0}..{x3}")
        if i and (abs(s[0] - segments[i - 1][6]) > 1e-9 or abs(s[1] - segments[i - 1][7]) > 1e-9):
            raise ValueError(f"segment {i} does not start where segment {i - 1} ends")


def segments_curve(segments: Sequence[Segment]) -> Callable[[float], float]:
    """Evaluate a chain of cubic Bezier segments, holding the end values outside it."""
    check_segments(segments)
    starts = [s[0] for s in segments]

    def curve(x: float) -> float:
        if x <= segments[0][0]:
            return segments[0][1]
        if x >= segments[-1][6]:
            return segments[-1][7]
        x0, y0, c1x, c1y, c2x, c2y, x3, y3 = segments[bisect_right(starts, x) - 1]
        width = x3 - x0
        t = solve_t((x - x0) / width, min(1.0, max(0.0, (c1x - x0) / width)),
                    min(1.0, max(0.0, (c2x - x0) / width)))
        return _cubic(t, y0, c1y, c2y, y3)

    return curve


def hermite_segment(x0: float, y0: float, m0: float, x3: float, y3: float, m3: float) -> list[float]:
    """Segment from end slopes. Control times sit at thirds, so time is linear in t."""
    third = (x3 - x0) / 3.0
    return [x0, y0, x0 + third, y0 + m0 * third, x3 - third, y3 - m3 * third, x3, y3]


def keyed(knots: Sequence[Sequence[float]]) -> list[list[float]]:
    """Segments from (time, value, slope) keys: velocity is continuous by construction."""
    return [hermite_segment(a[0], a[1], a[2], b[0], b[1], b[2]) for a, b in zip(knots, knots[1:])]


def anticipate_overshoot(anticipation: float = 0.08, overshoot: float = 0.06,
                         wind_up: float = 0.22, arrive: float = 0.68) -> list[list[float]]:
    """Wind back, drive past the target, settle. Fractions of the move and of its time."""
    if not 0.0 < wind_up < arrive < 1.0:
        raise ValueError("need 0 < wind_up < arrive < 1")
    if anticipation < 0.0 or overshoot < 0.0:
        raise ValueError("anticipation and overshoot are fractions of the distance, not negative")
    knots = [(0.0, 0.0, 0.0), (wind_up, -anticipation, 0.0), (arrive, 1.0 + overshoot, 0.0), (1.0, 1.0, 0.0)]
    return keyed(knots)


# ---------------------------------------------------------------- named eases

BACK_DEFAULT = 1.70158


def back_overshoot(s: float) -> float:
    """Peak overshoot (fraction of the distance) of back.out(s)."""
    return 4.0 * s ** 3 / (27.0 * (s + 1.0) ** 2)


def back_for_overshoot(overshoot: float) -> float:
    """The s of back.out(s) that peaks at the requested overshoot fraction."""
    if overshoot <= 0.0:
        return 0.0
    lo, hi = 0.0, 1.0
    while back_overshoot(hi) < overshoot:
        hi *= 2.0
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if back_overshoot(mid) < overshoot else (lo, mid)
    return 0.5 * (lo + hi)


def _bounce_out(p: float) -> float:
    if p < 1 / 2.75:
        return 7.5625 * p * p
    if p < 2 / 2.75:
        p -= 1.5 / 2.75
        return 7.5625 * p * p + 0.75
    if p < 2.5 / 2.75:
        p -= 2.25 / 2.75
        return 7.5625 * p * p + 0.9375
    p -= 2.625 / 2.75
    return 7.5625 * p * p + 0.984375


def named(name: str) -> Callable[[float], float]:
    """GSAP-compatible ease names: power2.out, back.inOut(2), elastic.out(1, 0.3).

    The formulas reproduce GSAP 3.15 (checked by examples/advanced), which is not
    the same as every other library's "expo" or "back.inOut".
    """
    match = re.fullmatch(r"\s*([a-z]+[1-4]?)(?:\.(in|out|inOut))?(?:\(([^)]*)\))?\s*", name)
    if not match:
        raise ValueError(f"unknown ease {name!r}")
    family, mode, args = match.group(1), match.group(2) or "out", match.group(3)
    values = [float(v) for v in args.split(",")] if args else []
    if family == "none":
        return lambda p: min(1.0, max(0.0, p))

    powers = {"power1": 2, "power2": 3, "power3": 4, "power4": 5}
    ease_in: Callable[[float], float] | None = None
    ease_out: Callable[[float], float] | None = None
    if family in powers:
        n = powers[family]
        ease_in = lambda p: p ** n  # noqa: E731
    elif family == "sine":
        ease_in = lambda p: 1.0 if p == 1.0 else 1.0 - math.cos(p * math.pi / 2)  # noqa: E731
    elif family == "expo":
        ease_in = lambda p: 2.0 ** (10 * (p - 1)) * p + p ** 6 * (1 - p)  # noqa: E731
    elif family == "circ":
        ease_in = lambda p: 1.0 - math.sqrt(1.0 - p * p)  # noqa: E731
    elif family == "back":
        s = values[0] if values else BACK_DEFAULT
        ease_out = lambda p: (p - 1) ** 2 * ((s + 1) * (p - 1) + s) + 1 if p else 0.0  # noqa: E731
    elif family == "elastic":
        amplitude = values[0] if values else 1.0
        period = values[1] if len(values) > 1 else (0.45 if mode == "inOut" else 0.3)
        a = amplitude if amplitude >= 1 else 1.0
        per = period / (amplitude if amplitude < 1 else 1.0)
        shift = per / (2 * math.pi) * math.asin(1 / a)
        ease_out = lambda p: 1.0 if p == 1 else a * 2.0 ** (-10 * p) * math.sin((p - shift) * 2 * math.pi / per) + 1  # noqa: E731
    elif family == "bounce":
        ease_out = _bounce_out
    else:
        raise ValueError(f"unknown ease family {family!r}; use power1-4, sine, expo, circ, back, elastic, bounce, none")

    if ease_out is None:
        base_in = ease_in
        ease_out = lambda p: 1.0 - base_in(1.0 - p)  # noqa: E731
    out = ease_out
    if ease_in is None:
        ease_in = lambda p: 1.0 - out(1.0 - p)  # noqa: E731

    if mode == "in":
        chosen = ease_in
    elif mode == "out":
        chosen = out
    else:
        def chosen(p: float) -> float:
            return (1.0 - out(1.0 - p * 2)) / 2 if p < 0.5 else 0.5 + out((p - 0.5) * 2) / 2

    return lambda p: chosen(min(1.0, max(0.0, p)))


# ---------------------------------------------------------------- parsing

_PATH_TOKEN = re.compile(r"[A-Za-z]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def parse_cubic_bezier(text: str) -> tuple[float, float, float, float]:
    text = text.strip()
    if text in CSS_KEYWORDS:
        return CSS_KEYWORDS[text]
    match = re.fullmatch(r"cubic-bezier\(([^)]*)\)", text)
    body = match.group(1) if match else text
    parts = [p for p in re.split(r"[,\s]+", body.strip()) if p]
    if len(parts) != 4:
        raise ValueError(f"expected four numbers, got {text!r}")
    return tuple(float(p) for p in parts)  # type: ignore[return-value]


def parse_path(data: str) -> list[list[float]]:
    """A CustomEase-style SVG path using absolute M, C and L, running from time 0 to 1."""
    tokens = _PATH_TOKEN.findall(data)
    if not tokens or tokens[0] != "M":
        raise ValueError("path must start with an absolute M command")
    if len(tokens) < 3 or tokens[1].isalpha() or tokens[2].isalpha():
        raise ValueError("M needs an x and a y")
    segments: list[list[float]] = []
    command = "M"
    x, y = float(tokens[1]), float(tokens[2])
    i = 3
    while i < len(tokens):
        if tokens[i].isalpha():
            command = tokens[i]
            i += 1
        elif command == "M":
            command = "L"
        if command == "C":
            c = [float(v) for v in tokens[i:i + 6]]
            if len(c) != 6:
                raise ValueError("incomplete C command")
            segments.append([x, y, *c])
            x, y = c[4], c[5]
            i += 6
        elif command == "L":
            if len(tokens) < i + 2:
                raise ValueError("incomplete L command")
            ex, ey = float(tokens[i]), float(tokens[i + 1])
            segments.append([x, y, x + (ex - x) / 3, y + (ey - y) / 3,
                             x + 2 * (ex - x) / 3, y + 2 * (ey - y) / 3, ex, ey])
            x, y = ex, ey
            i += 2
        else:
            raise ValueError(f"unsupported path command {command!r}: use absolute M, C, L")
    check_segments(segments)
    if abs(segments[0][0]) > 1e-9 or abs(segments[-1][6] - 1) > 1e-9:
        raise ValueError("path time must start at x = 0 and end at x = 1")
    return segments


def parse_linear(text: str) -> list[tuple[float, float]]:
    """CSS linear() as (input, output) points, with missing inputs filled in as the spec says."""
    match = re.fullmatch(r"\s*linear\((.*)\)\s*", text, re.S)
    if not match:
        raise ValueError("expected linear(...)")
    points: list[list[float | None]] = []
    largest = -math.inf
    for stop in match.group(1).split(","):
        parts = stop.split()
        numbers = [p for p in parts if not p.endswith("%")]
        inputs = [float(p[:-1]) / 100 for p in parts if p.endswith("%")]
        if len(numbers) != 1 or len(inputs) > 2:
            raise ValueError(f"bad linear() stop {stop.strip()!r}")
        value = float(numbers[0])
        for given in inputs or [None]:
            if given is not None:
                largest = max(largest, given)
                given = largest
            points.append([given, value])
    if len(points) < 2:
        raise ValueError("linear() needs at least two stops")
    if points[0][0] is None:
        points[0][0] = 0.0
        largest = max(largest, 0.0)
    if points[-1][0] is None:
        points[-1][0] = max(1.0, largest)
    i = 1
    while i < len(points):
        if points[i][0] is None:
            j = i
            while points[j][0] is None:
                j += 1
            a, b = points[i - 1][0], points[j][0]
            for k in range(i, j):
                points[k][0] = a + (b - a) * (k - i + 1) / (j - i + 1)
            i = j
        i += 1
    return [(float(a), float(b)) for a, b in points]


def linear_points(points: Sequence[tuple[float, float]]) -> Callable[[float], float]:
    xs = [p[0] for p in points]

    def curve(x: float) -> float:
        i = min(max(bisect_right(xs, x) - 1, 0), len(points) - 2)
        (x0, y0), (x1, y1) = points[i], points[i + 1]
        if x1 == x0:
            return y1 if x >= x1 else y0
        return y0 + (y1 - y0) * (x - x0) / (x1 - x0)

    return curve


def parse_curve(text: str) -> Callable[[float], float]:
    """Accept any of: CSS keyword/cubic-bezier()/linear(), SVG path, ease name."""
    text = text.strip()
    if text in CSS_KEYWORDS or text.startswith("cubic-bezier(") or re.fullmatch(r"[-\d.eE+]+(?:\s*,\s*[-\d.eE+]+){3}", text):
        return cubic_bezier(*parse_cubic_bezier(text))
    if text.startswith("linear("):
        return linear_points(parse_linear(text))
    if text[:1] == "M":
        return segments_curve(parse_path(text))
    return named(text)


# ---------------------------------------------------------------- measuring

def analyse(curve: Callable[[float], float], samples: int = 2000) -> dict:
    """Numbers a reviewer needs: overshoot, undershoot, peak speed, end speeds, jumps.

    Speeds are in "distances per duration": 1.0 is the speed of a linear move.
    """
    h = 1.0 / samples
    values = [curve(i * h) for i in range(samples + 1)]
    speeds = [(values[i + 1] - values[i]) / h for i in range(samples)]
    peak = max(range(samples), key=lambda i: abs(speeds[i]))
    jerks = max(abs(speeds[i + 1] - speeds[i]) for i in range(samples - 1))
    half = next((i for i, v in enumerate(values) if v >= 0.5), samples)
    return {
        "overshoot": round(max(0.0, max(values) - 1.0), 5),
        "undershoot": round(max(0.0, -min(values)), 5),
        "monotonic": all(s >= -1e-9 for s in speeds),
        "peak_speed": round(abs(speeds[peak]), 4),
        "peak_speed_at": round((peak + 0.5) * h, 4),
        "start_speed": round(speeds[0], 4),
        "end_speed": round(speeds[-1], 4),
        "time_to_half": round(half * h, 4),
        "largest_speed_step": round(jerks, 4),
        "end_value": round(values[-1], 6),
    }


# ---------------------------------------------------------------- frame-rate independence

def damp(current: float, target: float, half_life: float, dt: float) -> float:
    """Exponential approach that is identical at any frame rate. half_life and dt in seconds."""
    if half_life <= 0.0:
        return target
    return target + (current - target) * 2.0 ** (-dt / half_life)


def half_life_from_alpha(alpha: float, fps: float) -> float:
    """Half-life equivalent of `x += (target - x) * alpha` executed once per frame at fps."""
    if not 0.0 < alpha < 1.0 or fps <= 0:
        raise ValueError("alpha must be between 0 and 1 and fps positive")
    return -math.log(2.0) / (fps * math.log1p(-alpha))


def alpha_for(half_life: float, dt: float) -> float:
    """The lerp factor to use for a frame lasting dt seconds."""
    return 1.0 - 2.0 ** (-dt / half_life)


# ---------------------------------------------------------------- CLI

def _any_curve(text: str) -> Callable[[float], float]:
    """Command line input: everything parse_curve takes, plus the JSON forms and @file of convert.py."""
    if text.strip()[:1] in ("{", "[", "@"):
        import convert  # imported here because convert.py imports this module

        return convert.read(text).func
    return parse_curve(text)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate and measure easing curves.")
    sub = parser.add_subparsers(dest="command", required=True)
    e = sub.add_parser("eval", help="values of a curve at given progress points")
    e.add_argument("--curve", required=True, help='e.g. "ease-out", "cubic-bezier(.2,0,0,1)", "linear(0, .5, 1)", "M0,0 C...", "back.out(2)", or JSON / @file as in convert.py')
    e.add_argument("--at", help="comma separated progress values")
    e.add_argument("--frames", type=int, help="sample frames 0..N instead of --at")
    a = sub.add_parser("analyse", help="overshoot, peak speed and continuity of a curve")
    a.add_argument("--curve", required=True)
    a.add_argument("--duration", type=float, help="seconds; adds physical speeds")
    a.add_argument("--distance", type=float, help="units moved (px, m, degrees); adds physical speeds")
    a.add_argument("--fps", type=float, default=30.0)
    d = sub.add_parser("damp", help="convert a per-frame lerp factor to a frame-rate independent half-life")
    d.add_argument("--alpha", type=float, help="lerp factor per frame")
    d.add_argument("--half-life", type=float, help="seconds; alternative to --alpha")
    d.add_argument("--fps", type=float, default=60.0, help="frame rate the alpha was tuned at")
    args = parser.parse_args(argv)

    try:
        if args.command == "eval":
            curve = _any_curve(args.curve)
            if args.frames:
                points = [i / args.frames for i in range(args.frames + 1)]
            elif args.at:
                points = [float(v) for v in args.at.split(",")]
            else:
                points = [i / 10 for i in range(11)]
            out = [{"p": round(p, 6), "value": round(curve(p), 6)} for p in points]
        elif args.command == "analyse":
            out = analyse(_any_curve(args.curve))
            if (args.duration is None) != (args.distance is None):
                raise ValueError("physical speeds need both --duration and --distance")
            if args.duration is not None:
                if args.duration <= 0 or args.fps <= 0:
                    raise ValueError("--duration and --fps must be positive")
                scale = args.distance / args.duration
                out["peak_units_per_second"] = round(out["peak_speed"] * scale, 2)
                out["peak_units_per_frame"] = round(out["peak_speed"] * scale / args.fps, 2)
                out["frames"] = round(args.duration * args.fps, 2)
        else:
            if (args.alpha is None) == (args.half_life is None):
                raise ValueError("give exactly one of --alpha or --half-life")
            half = args.half_life if args.half_life is not None else half_life_from_alpha(args.alpha, args.fps)
            out = {
                "half_life_seconds": round(half, 6),
                "decay_rate_per_second": round(math.log(2) / half, 6),
                "alpha_at_fps": {str(f): round(alpha_for(half, 1 / f), 6) for f in (24, 30, 60, 120, 144)},
                "seconds_to_99_percent": round(half * math.log2(100), 4),
            }
    except (ValueError, KeyError, TypeError, OSError) as problem:
        if isinstance(problem, KeyError):
            problem = f"missing field {problem}"
        print(f"error: {problem}", file=sys.stderr)
        return 2
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
