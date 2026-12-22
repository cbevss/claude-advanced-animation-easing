#!/usr/bin/env python3
"""Translate one motion curve between CSS, GSAP, Motion, Remotion and Blender.

Read a curve in any of those forms, write it in all of them, and state the error
of every form that is an approximation.

    python convert.py --from "cubic-bezier(0.22, 1, 0.36, 1)" --duration 0.6
    python convert.py --from "back.out(1.7)" --duration 0.5 --values 0,400 --fps 30
    python convert.py --from '{"type":"spring","stiffness":170,"damping":18}'
    python convert.py --from @curve.json --to css,blender
    python convert.py --tokens templates/motion-tokens.json --out-dir out/tokens

--from takes: a CSS keyword, cubic-bezier() or linear(); a GSAP ease name or
CustomEase path; a JSON object (spring, Motion transition, Remotion spring
config, Blender keyframes, segments); or @file holding any of these.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Callable, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))
import easing  # noqa: E402
import spring as springs  # noqa: E402

TARGETS = ("css", "gsap", "motion", "remotion", "blender")


class Curve:
    """A normalised curve plus whatever exact description of it is known."""

    def __init__(self, func: Callable[[float], float], *, segments=None, bezier=None, spring=None,
                 duration=None, knots: Sequence[float] = (), tail: float = 0.0, note: str | None = None):
        self.func, self.segments, self.bezier, self.spring = func, segments, bezier, spring
        self.duration, self.knots, self.tail, self.note = duration, tuple(knots), tail, note


def spring_curve(spring: springs.Spring, tolerance: float = 0.001, duration: float | None = None) -> Curve:
    """A spring as a 0..1 curve: progress 1 is the settle time and lands exactly on 1."""
    settle = duration if duration else spring.settle_time(tolerance)
    if math.isinf(settle) or settle <= 0:
        raise ValueError("this spring has no finite settle time; raise damping")
    knots = [t / settle for t in spring.stationary_times(12) if t < settle]
    residual = 1.0 - spring.value(settle)  # at most the tolerance when settle is the settle time

    def func(p: float) -> float:
        if p <= 0.0:
            return 0.0
        if p >= 1.0:
            return 1.0
        return spring.value(p * settle) + residual * p ** 3  # land on 1 without a jump

    return Curve(func, spring=spring, duration=settle, knots=knots, tail=abs(residual))


def bezier_curve(points: Sequence[float], duration: float | None = None) -> Curve:
    x1, y1, x2, y2 = (float(v) for v in points)
    return Curve(easing.cubic_bezier(x1, y1, x2, y2), bezier=(x1, y1, x2, y2),
                 segments=[[0.0, 0.0, x1, y1, x2, y2, 1.0, 1.0]], duration=duration)


def segment_curve(segments, duration: float | None = None) -> Curve:
    segments = [list(map(float, s)) for s in segments]
    func = easing.segments_curve(segments)
    bezier = None
    if len(segments) == 1:
        s = segments[0]
        if [s[0], s[1], s[6], s[7]] == [0.0, 0.0, 1.0, 1.0]:
            bezier = (s[2], s[3], s[4], s[5])
    return Curve(func, segments=segments, bezier=bezier, duration=duration, knots=[s[0] for s in segments[1:]])


def motion_spring(options: dict) -> springs.Spring:
    """Physics of a Motion 14/15 spring transition, resolved the way the library resolves it."""
    velocity = float(options.get("velocity", 0.0))
    physics = [k for k in ("stiffness", "damping", "mass") if k in options]
    bounce = options.get("bounce")
    # visualDuration on its own is not enough: motion-dom 15.0.3 then uses the default physics
    if physics or ("duration" not in options and bounce is None):
        return springs.Spring(options.get("stiffness", 100), options.get("damping", 10), options.get("mass", 1), velocity)
    if bounce is None:
        bounce = 0.0 if options.get("visualDuration") else 0.3
    bounce = float(bounce)
    zeta = 1 / max(1 + bounce, 0.05) if bounce < 0 else max(1 - bounce, 0.05)
    unit = springs.Spring(1.0, 2 * zeta, 1.0)
    if options.get("visualDuration"):
        vd = float(options["visualDuration"])
        omega = 2 * math.pi / (1.2 * vd)
        if zeta > 1:  # Motion rescales so the curve is as far along as the critical one
            x = 2 * math.pi / 1.2
            remaining = (1 + x) * math.exp(-x)
            omega *= unit.settle_time(remaining) / x
        stiffness = omega ** 2
        return springs.Spring(stiffness, 2 * zeta * omega, 1.0, velocity)
    duration = min(10.0, max(0.01, float(options.get("duration", 0.8))))
    if zeta < 1:  # envelope reaches 0.001 at `duration`
        omega = math.log(zeta / (0.001 * math.sqrt(1 - zeta ** 2))) / (zeta * duration)
    else:  # remaining distance is 0.001 at `duration`
        omega = unit.settle_time(0.001) / duration
    return springs.Spring(omega ** 2, 2 * zeta * omega, 1.0)  # duration springs start from rest


def read_blender(data: dict) -> Curve:
    """Keyframes as written by this tool, or as exported by scripts/blender_curves.py --dump."""
    keys = sorted(data["keyframes"], key=lambda k: k["frame"])
    if len(keys) < 2:
        raise ValueError("need at least two keyframes")
    f0, f1 = keys[0]["frame"], keys[-1]["frame"]
    v0, v1 = keys[0]["value"], keys[-1]["value"]
    if "values" in data:
        v0, v1 = data["values"]
    if v1 == v0:
        raise ValueError('first and last values are equal; pass "values": [from, to] to normalise')
    nx = lambda f: (f - f0) / (f1 - f0)  # noqa: E731
    ny = lambda v: (v - v0) / (v1 - v0)  # noqa: E731
    segments = []
    for a, b in zip(keys, keys[1:]):
        mode = a.get("interpolation", "BEZIER")
        p0, p3 = (a["frame"], a["value"]), (b["frame"], b["value"])
        if mode == "LINEAR":
            c1 = (p0[0] + (p3[0] - p0[0]) / 3, p0[1] + (p3[1] - p0[1]) / 3)
            c2 = (p3[0] - (p3[0] - p0[0]) / 3, p3[1] - (p3[1] - p0[1]) / 3)
        elif mode == "BEZIER":
            if "handle_right" not in a or "handle_left" not in b:
                raise ValueError(f"BEZIER keys at frames {a['frame']} and {b['frame']} need handle_right and "
                                 "handle_left; export them with blender_curves.py dump")
            c1, c2 = correct_handles(p0, a["handle_right"], b["handle_left"], p3)
        else:
            raise ValueError(f"interpolation {mode!r} has no Bezier form here; bake it in Blender first")
        segments.append([nx(p0[0]), ny(p0[1]), nx(c1[0]), ny(c1[1]), nx(c2[0]), ny(c2[1]), nx(p3[0]), ny(p3[1])])
    fps = data.get("fps")
    return segment_curve(segments, (f1 - f0) / fps if fps else None)


def correct_handles(p0, c1, c2, p3):
    """What Blender does before evaluating: shorten a handle that is longer than the key span."""
    span = p3[0] - p0[0]

    def clamp(anchor, control):
        length = abs(control[0] - anchor[0])
        if length <= span:
            return (control[0], control[1])
        factor = span / length
        return (anchor[0] + factor * (control[0] - anchor[0]), anchor[1] + factor * (control[1] - anchor[1]))

    c1, c2 = clamp(p0, c1), clamp(p3, c2)
    if min(c1[0], c2[0]) < p0[0] - 1e-6 or max(c1[0], c2[0]) > p3[0] + 1e-6:
        raise ValueError("a Blender handle points outside its segment in time; fix the handle first")
    return c1, c2


def exact_segments(name: str) -> list[list[float]] | None:
    """power1, power2 and back are cubics (two in the inOut form), so they need no fitting."""
    match = re.fullmatch(r"\s*(power1|power2|back)(?:\.(in|out|inOut))?(?:\(([^)]*)\))?\s*", name)
    if not match:
        return None
    family, mode = match.group(1), match.group(2) or "out"
    if family == "back":
        steep = 3.0 + (float(match.group(3).split(",")[0]) if match.group(3) else easing.BACK_DEFAULT)
    else:
        steep = 2.0 if family == "power1" else 3.0
    if mode == "in":
        return easing.keyed([(0.0, 0.0, 0.0), (1.0, 1.0, steep)])
    if mode == "out":
        return easing.keyed([(0.0, 0.0, steep), (1.0, 1.0, 0.0)])
    return easing.keyed([(0.0, 0.0, 0.0), (0.5, 0.5, steep), (1.0, 1.0, 0.0)])


def read(source: str, duration: float | None = None, tolerance: float = 0.001, move: float = 1.0) -> Curve:
    """Any curve description as a Curve. `move` is the signed distance: Motion states a
    spring's velocity in property units per second, this library in distances per second."""
    text = source.strip()
    if text.startswith("@"):
        text = Path(text[1:]).read_text(encoding="utf-8").strip()
    if not text.startswith(("{", "[")):
        if text.startswith(("cubic-bezier(",)) or text in easing.CSS_KEYWORDS:
            return bezier_curve(easing.parse_cubic_bezier(text), duration)
        if text.startswith("linear("):
            points = easing.parse_linear(text)
            return Curve(easing.linear_points(points), duration=duration, knots=[x for x, _ in points[1:-1]])
        if text.startswith("M"):
            return segment_curve(easing.parse_path(text), duration)
        parts = text.split(",")
        if len(parts) == 4 and "(" not in text:
            return bezier_curve(parts, duration)
        func = easing.named(text)
        segments = exact_segments(text)
        if segments:
            curve = segment_curve(segments, duration)
            curve.func = func
            return curve
        knots = [1 / 2.75, 2 / 2.75, 2.5 / 2.75] if text.startswith("bounce") else []
        if text.startswith("bounce.in") and not text.startswith("bounce.inOut"):
            knots = [1 - k for k in reversed(knots)]
        return Curve(func, duration=duration, knots=knots)

    data = json.loads(text)
    if isinstance(data, list):
        return bezier_curve(data, duration)
    if "keyframes" in data:
        return read_blender(data)
    if "segments" in data:
        return segment_curve(data["segments"], data.get("duration", duration))
    if isinstance(data.get("ease"), list) and len(data["ease"]) == 4:
        return bezier_curve(data["ease"], data.get("duration", duration))
    kind = data.get("type")
    if kind == "spring":  # Motion transition shape
        if data.get("velocity"):
            if not move:
                raise ValueError("a spring with velocity needs a non-zero distance in --values")
            data["velocity"] = data["velocity"] / move
        curve = spring_curve(motion_spring(data), tolerance)
        if "duration" in data and not any(k in data for k in ("stiffness", "damping", "mass", "visualDuration")):
            curve = spring_curve(motion_spring(data), tolerance, data["duration"])
        return curve
    if kind == "perceptual":  # Apple / SwiftUI
        return spring_curve(springs.from_perceptual(data["duration"], data.get("bounce", 0.0)), tolerance)
    if kind == "design":
        return spring_curve(springs.from_settle(data["settle"], data.get("overshoot", 0.0), tolerance), tolerance)
    if kind == "anticipate":
        options = {k: v for k, v in data.items() if k in ("anticipation", "overshoot", "wind_up", "arrive")}
        return segment_curve(easing.anticipate_overshoot(**options), data.get("duration", duration))
    if "config" in data or "damping" in data or "stiffness" in data:  # Remotion spring()
        config = data.get("config", data)
        s = springs.Spring(config.get("stiffness", 100), config.get("damping", 10), config.get("mass", 1))
        note = None
        if s.zeta > 1:
            # Remotion 4 evaluates overdamped configs with the critically damped formula
            s = springs.Spring(s.stiffness, s.critical_damping, s.mass)
            note = "Remotion renders this overdamped config as critically damped; converted what Remotion draws"
        curve = spring_curve(s, tolerance)
        curve.note = note
        if config.get("overshootClamping"):
            inner = curve.func
            curve.func = lambda p: min(1.0, inner(p))
            arrival = s.arrival_time()
            if arrival and arrival < curve.duration:
                curve.knots = tuple(sorted({*curve.knots, arrival / curve.duration}))
            curve.spring = None
        return curve
    raise ValueError("could not recognise this curve description")


# ---------------------------------------------------------------- fitting

def fit_segments(curve: Curve, tolerance: float = 0.001, max_depth: int = 14) -> list[list[float]]:
    """Cubic segments within `tolerance` (value units) of the curve, velocity continuous at smooth joints."""
    if curve.segments:
        return curve.segments
    f = curve.func
    knots = sorted({0.0, 1.0, *(k for k in curve.knots if 1e-4 < k < 1 - 1e-4)})
    result: list[list[float]] = []

    def split(a: float, b: float, depth: int) -> None:
        h = min(1e-6, (b - a) / 100)
        fa, fb = f(a), f(b)
        ma = (-3 * fa + 4 * f(a + h) - f(a + 2 * h)) / (2 * h)
        mb = (3 * fb - 4 * f(b - h) + f(b - 2 * h)) / (2 * h)
        # an infinite slope (circ) would throw the handle far outside the move
        limit = 6 * max(abs(fb - fa), abs(f(0.5 * (a + b)) - fa), tolerance) / (b - a)
        ma, mb = max(-limit, min(limit, ma)), max(-limit, min(limit, mb))
        segment = easing.hermite_segment(a, fa, ma, b, fb, mb)
        worst = 0.0
        for i in range(1, 24):
            t = i / 24
            got = easing._cubic(t, segment[1], segment[3], segment[5], segment[7])
            worst = max(worst, abs(got - f(a + (b - a) * t)))
        if worst > tolerance and depth < max_depth:
            mid = 0.5 * (a + b)
            split(a, mid, depth + 1)
            split(mid, b, depth + 1)
        else:
            result.append(segment)

    for a, b in zip(knots, knots[1:]):
        split(a, b, 0)
    return result


def fit_linear(curve: Curve, tolerance: float = 0.002, samples: int = 2000) -> list[tuple[float, float]]:
    """Few-stop polyline for CSS linear(): from each stop, the longest chord within `tolerance`.

    Every sample passed narrows the range of slopes a chord may have, so one pass per stop is enough.
    """
    xs = sorted({i / samples for i in range(samples + 1)} | set(curve.knots))
    ys = [curve.func(x) for x in xs]
    keep, a = [0], 0
    while a < len(xs) - 1:
        lowest, highest, best = -math.inf, math.inf, a + 1
        for i in range(a + 1, len(xs)):
            width = xs[i] - xs[a]
            if lowest <= (ys[i] - ys[a]) / width <= highest:
                best = i
            lowest = max(lowest, (ys[i] - tolerance - ys[a]) / width)
            highest = min(highest, (ys[i] + tolerance - ys[a]) / width)
            if lowest > highest:
                break
        keep.append(best)
        a = best
    return [(xs[i], ys[i]) for i in keep]


def fit_bezier(curve: Curve, samples: int = 60) -> tuple[tuple[float, float, float, float], float]:
    """Closest single cubic-bezier() by least squares (Levenberg-Marquardt), and its worst error."""
    xs = [i / samples for i in range(1, samples)]
    target = [curve.func(x) for x in xs]

    def residuals(p):
        f = easing.cubic_bezier(*p)
        return [f(x) - y for x, y in zip(xs, target)]

    def bounded(p):
        return [min(1.0, max(0.0, v)) if i in (0, 2) else min(4.0, max(-3.0, v)) for i, v in enumerate(p)]

    best, best_cost = None, math.inf
    for start in ((0.25, 0.1, 0.25, 1.0), (0.2, 1.3, 0.4, 1.0), (0.6, -0.2, 0.4, 1.2), (0.6, 0.0, 0.9, 0.5),
                  (0.2, 0.0, 0.1, 1.0), (0.8, 0.0, 0.8, 1.0)):
        p, r, damping = list(start), residuals(start), 1e-3
        cost = sum(v * v for v in r)
        for _ in range(60):
            columns = []
            for i in range(4):
                q = p.copy()
                h = -1e-6 if q[i] > 0.5 else 1e-6
                q[i] += h
                columns.append([(a - b) / h for a, b in zip(residuals(q), r)])
            normal = [[sum(a * b for a, b in zip(ci, cj)) for cj in columns] for ci in columns]
            gradient = [-sum(a * b for a, b in zip(ci, r)) for ci in columns]
            for i in range(4):
                normal[i][i] += damping * (normal[i][i] + 1e-9)
            q = bounded([v + d for v, d in zip(p, _solve(normal, gradient))])
            trial = residuals(q)
            trial_cost = sum(v * v for v in trial)
            if trial_cost < cost:
                improvement = cost - trial_cost
                p, r, cost, damping = q, trial, trial_cost, damping / 4
                if improvement < 1e-12:
                    break
            else:
                damping *= 8
                if damping > 1e6:
                    break
        if cost < best_cost:
            best, best_cost = p, cost
    points = tuple(round(v, 3) for v in best)
    return points, max_error(easing.cubic_bezier(*points), curve.func)


def _solve(matrix, vector):
    """Gaussian elimination with partial pivoting for the small normal equations."""
    n = len(vector)
    m = [row + [v] for row, v in zip(matrix, vector)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda i: abs(m[i][col]))
        m[col], m[pivot] = m[pivot], m[col]
        if abs(m[col][col]) < 1e-15:
            return [0.0] * n
        for row in range(col + 1, n):
            factor = m[row][col] / m[col][col]
            m[row] = [a - factor * b for a, b in zip(m[row], m[col])]
    out = [0.0] * n
    for row in range(n - 1, -1, -1):
        out[row] = (m[row][n] - sum(m[row][k] * out[k] for k in range(row + 1, n))) / m[row][row]
    return out


def max_error(a: Callable[[float], float], b: Callable[[float], float], samples: int = 1000) -> float:
    return max(abs(a(i / samples) - b(i / samples)) for i in range(samples + 1))


# ---------------------------------------------------------------- emitting

def num(value: float, places: int = 4) -> str:
    text = f"{value:.{places}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def css_linear(points, places: int = 4) -> str:
    stops = []
    for i, (x, y) in enumerate(points):
        at = "" if i in (0, len(points) - 1) else f" {num(x * 100, places - 1)}%"
        stops.append(num(y, places) + at)
    return "linear(" + ", ".join(stops) + ")"


def gsap_path(segments) -> str:
    parts = [f"M{num(segments[0][0], 6)},{num(segments[0][1], 6)}"]
    for s in segments:
        parts.append("C" + " ".join(f"{num(s[i], 6)},{num(s[i + 1], 6)}" for i in (2, 4, 6)))
    return " ".join(parts)


def split_level_segments(segments):
    """Halve segments that leave a value and return to it: they have no from-to form.

    CSS-style per-segment easing scales by (end - start), which is zero for such an arc.
    """
    out = []
    pending = [list(s) for s in reversed(segments)]
    while pending:
        s = pending.pop()
        level = abs(s[7] - s[1]) < 1e-9
        if not level or (abs(s[3] - s[1]) < 1e-9 and abs(s[5] - s[1]) < 1e-9):
            out.append(s)
            continue
        # de Casteljau at 0.5; an S-shaped arc is level at its middle too, so cut it at 0.3
        t = 0.5 if abs(0.375 * (s[3] + s[5] - 2 * s[1])) > 1e-9 else 0.3
        p = [(s[i], s[i + 1]) for i in (0, 2, 4, 6)]
        mix = lambda a, b: (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))  # noqa: E731, B023
        ab, bc, cd = mix(p[0], p[1]), mix(p[1], p[2]), mix(p[2], p[3])
        left, right = mix(ab, bc), mix(bc, cd)
        middle = mix(left, right)
        out.append([*p[0], *ab, *left, *middle])
        pending.append([*middle, *right, *cd, *p[3]])
    return out


def unit_beziers(segments):
    """Per-segment cubic-bezier() numbers; needs split_level_segments first."""
    out = []
    for x0, y0, c1x, c1y, c2x, c2y, x3, y3 in segments:
        width, height = x3 - x0, y3 - y0
        if abs(height) < 1e-9:
            out.append([0.0, 0.0, 1.0, 1.0])
            continue
        out.append([round((c1x - x0) / width, 4) + 0.0, round((c1y - y0) / height, 4) + 0.0,
                    round((c2x - x0) / width, 4) + 0.0, round((c2y - y0) / height, 4) + 0.0])
    return out


def blender_keyframes(segments, frames=(1.0, 31.0), values=(0.0, 1.0)) -> list[dict]:
    """Keyframe points with FREE handles in (frame, value) coordinates."""
    f0, f1 = frames
    v0, v1 = values
    fx = lambda x: round(f0 + x * (f1 - f0), 5)  # noqa: E731
    vy = lambda y: round(v0 + y * (v1 - v0), 6)  # noqa: E731
    keys = []
    knots = [(segments[0][0], segments[0][1])] + [(s[6], s[7]) for s in segments]
    for i, (x, y) in enumerate(knots):
        before = segments[i - 1] if i else None
        after = segments[i] if i < len(segments) else None
        key = {"frame": fx(x), "value": vy(y), "interpolation": "BEZIER",
               "handle_left_type": "FREE", "handle_right_type": "FREE"}
        key["handle_left"] = [fx(before[4]), vy(before[5])] if before else [fx(x - (after[2] - x)), vy(y)]
        key["handle_right"] = [fx(after[2]), vy(after[3])] if after else [fx(x + (x - before[4])), vy(y)]
        keys.append(key)
    return keys


def convert(curve: Curve, targets: Sequence[str] = TARGETS, *, duration: float | None = None,
            values=(0.0, 1.0), fps: float = 30.0, start_frame: float | None = None, tolerance: float = 0.001) -> dict:
    duration = duration or curve.duration or 1.0
    segments = fit_segments(curve, tolerance)
    seg_error = 0.0 if curve.segments else max_error(easing.segments_curve(segments), curve.func)
    out: dict = {"duration_seconds": round(duration, 4), "fps": fps, "values": list(values)}
    if curve.note:
        out["note"] = curve.note
    if curve.spring:
        out["spring"] = springs.report(curve.spring)
    if curve.tail:
        out["end_correction"] = round(curve.tail, 6)  # blended in as p^3
    if "css" in targets:
        css: dict = {}
        if curve.bezier:
            css["cubic_bezier"] = "cubic-bezier(" + ", ".join(num(v) for v in curve.bezier) + ")"
            css["max_error"] = round(max_error(easing.parse_curve(css["cubic_bezier"]), curve.func), 5)
        else:
            # 0.9 leaves room for rounding the printed numbers
            points = fit_linear(curve, tolerance * 0.9, max(2000, math.ceil(20 / math.sqrt(tolerance))))
            text = css_linear(points, 4 if tolerance >= 0.001 else 6)
            css["linear"] = text
            css["stops"] = len(points)
            css["max_error"] = round(max_error(easing.linear_points(easing.parse_linear(text)), curve.func), 5)
            approx, error = fit_bezier(curve)
            css["nearest_cubic_bezier"] = "cubic-bezier(" + ", ".join(num(v) for v in approx) + ")"
            css["nearest_cubic_bezier_max_error"] = round(error, 5)
        css["animation"] = (f"transition-duration: {num(duration * 1000, 1)}ms; transition-timing-function: "
                            f"{css.get('cubic_bezier') or css['linear']};")
        out["css"] = css
    if "gsap" in targets:
        out["gsap"] = {"path": gsap_path(segments), "max_error": round(seg_error, 5),
                       "usage": f"gsap.fromTo(el, {{x: {num(values[0])}}}, {{x: {num(values[1])}, duration: {num(duration)}, "
                                f"ease: CustomEase.create('token', path, {{precision: 10}})}})"}
    segments = split_level_segments(segments)
    beziers = unit_beziers(segments)
    times = [round(segments[0][0], 5)] + [round(s[6], 5) for s in segments]
    levels = [round(values[0] + y * (values[1] - values[0]), 5) for y in [segments[0][1]] + [s[7] for s in segments]]
    if "motion" in targets:
        motion: dict = {}
        if curve.bezier:
            motion["transition"] = {"duration": duration, "ease": [round(v, 4) for v in curve.bezier]}
        else:
            motion["keyframes"] = levels
            motion["transition"] = {"duration": duration, "times": times, "ease": beziers}
            motion["max_error"] = round(seg_error, 5)
        if curve.spring:
            s = curve.spring
            motion["spring"] = {"type": "spring", "stiffness": round(s.stiffness, 4), "damping": round(s.damping, 4),
                                "mass": round(s.mass, 4), "velocity": round(s.velocity * (values[1] - values[0]), 4)}
        out["motion"] = motion
    if "remotion" in targets:
        first = 0.0 if start_frame is None else start_frame
        frames = [round(first + t * duration * fps, 4) for t in times]
        remotion: dict = {}
        if curve.bezier:
            args = ", ".join(num(v) for v in curve.bezier)
            remotion["interpolate"] = (f"interpolate(frame, [{num(frames[0])}, {num(frames[-1])}], "
                                       f"[{num(values[0])}, {num(values[1])}], {{easing: Easing.bezier({args}), "
                                       f"extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}})")
        else:
            eases = ", ".join("Easing.bezier(" + ", ".join(num(v) for v in b) + ")" for b in beziers)
            remotion["interpolate"] = (f"interpolate(frame, {json.dumps(frames)}, {json.dumps(levels)}, "
                                       f"{{easing: [{eases}], extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}})")
            remotion["max_error"] = round(seg_error, 5)
        s = curve.spring
        if s and s.velocity == 0 and s.zeta <= 1 + springs.CRITICAL_BAND:
            remotion["spring"] = {
                "config": {"stiffness": round(s.stiffness, 4), "damping": round(s.damping, 4), "mass": round(s.mass, 4)},
                "natural_frames_at_threshold_0.005": math.ceil(s.settle_time(0.005) * fps),
            }
        elif s:
            remotion["spring_note"] = ("spring() cannot take an initial velocity and draws overdamped configs as "
                                       "critically damped; use the interpolate() form")
        out["remotion"] = remotion
    if "blender" in targets:
        first = 1.0 if start_frame is None else start_frame
        frames = (first, first + duration * fps)
        out["blender"] = {"fps": fps, "values": list(values), "max_error": round(seg_error, 5),
                          "keyframes": blender_keyframes(segments, frames, values)}
    return out


# ---------------------------------------------------------------- tokens

def build_tokens(path: Path, out_dir: Path, tolerance: float = 0.002) -> list[Path]:
    """One token file in, tokens.css and tokens.json (all five targets) out."""
    spec = json.loads(path.read_text(encoding="utf-8"))
    css_lines, everything = [":root {"], {}
    for name, token in spec["tokens"].items():
        curve = read(token["curve"] if isinstance(token["curve"], str) else json.dumps(token["curve"]),
                     tolerance=tolerance)
        duration = token.get("duration_ms", 0) / 1000 or curve.duration
        if not duration:
            raise ValueError(f"token {name!r} needs duration_ms")
        result = convert(curve, duration=duration, fps=spec.get("fps", 30), tolerance=tolerance)
        everything[name] = result
        css = result["css"]
        css_lines.append(f"  --ease-{name}: {css.get('cubic_bezier') or css['linear']};")
        css_lines.append(f"  --duration-{name}: {num(duration * 1000, 0)}ms;")
    css_lines.append("}")
    css_lines += ["@media (prefers-reduced-motion: reduce) {", "  :root {"]
    css_lines += [f"    --duration-{name}: 1ms;" for name in spec["tokens"]]
    css_lines += ["  }", "}"]
    out_dir.mkdir(parents=True, exist_ok=True)
    css_file, json_file = out_dir / "tokens.css", out_dir / "tokens.json"
    css_file.write_text("\n".join(css_lines) + "\n", encoding="utf-8", newline="\n")
    json_file.write_text(json.dumps(everything, indent=2) + "\n", encoding="utf-8", newline="\n")
    return [css_file, json_file]


def join_values(argv: Sequence[str]) -> list[str]:
    """Let `--values -300,0` through: argparse would take the leading minus for an option."""
    out: list[str] = []
    for arg in argv:
        if out and out[-1] == "--values":
            out[-1] = f"--values={arg}"
        else:
            out.append(arg)
    return out


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--from", dest="source", help="curve to read (see above)")
    parser.add_argument("--to", default=",".join(TARGETS), help="comma separated: " + ", ".join(TARGETS))
    parser.add_argument("--duration", type=float, help="seconds; springs default to their settle time, others to 1")
    parser.add_argument("--values", default="0,1", help="from,to in real units")
    parser.add_argument("--fps", type=float, default=30.0)
    parser.add_argument("--start-frame", type=float, help="first frame (default: 1 in Blender output, 0 in Remotion)")
    parser.add_argument("--tolerance", type=float, default=0.001, help="fitting tolerance as a fraction of the move")
    parser.add_argument("--tokens", type=Path, help="motion token file to build")
    parser.add_argument("--out-dir", type=Path, default=Path("out/tokens"))
    parser.add_argument("--out", type=Path, help="write the JSON result here instead of stdout")
    args = parser.parse_args(join_values(sys.argv[1:] if argv is None else argv))
    try:
        if args.tokens:
            for file in build_tokens(args.tokens, args.out_dir):
                print(file.as_posix())
            return 0
        if not args.source:
            raise ValueError("give --from or --tokens")
        targets = [t.strip() for t in args.to.split(",") if t.strip()]
        unknown = set(targets) - set(TARGETS)
        if unknown:
            raise ValueError(f"unknown target(s) {sorted(unknown)}; choose from {', '.join(TARGETS)}")
        if args.duration is not None and args.duration <= 0:
            raise ValueError("--duration must be positive")
        values = tuple(float(v) for v in args.values.split(","))
        if len(values) != 2:
            raise ValueError("--values needs two numbers: from,to")
        curve = read(args.source, args.duration, args.tolerance, values[1] - values[0])
        if args.duration and curve.spring and abs(args.duration - curve.duration) > 1e-6:
            curve.note = (f"this spring settles in {curve.duration:.3f} s; --duration {args.duration} rescales the "
                          "curve, so the physics parameters below no longer match the table forms")
        result = convert(curve, targets, duration=args.duration, values=values, fps=args.fps,
                         start_frame=args.start_frame, tolerance=args.tolerance)
        text = json.dumps(result, indent=2)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(text + "\n", encoding="utf-8", newline="\n")
        else:
            print(text)
    except (ValueError, KeyError, TypeError, OSError) as problem:
        if isinstance(problem, KeyError):
            problem = f"missing field {problem}"
        print(f"error: {problem}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
