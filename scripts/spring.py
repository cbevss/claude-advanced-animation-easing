#!/usr/bin/env python3
"""Damped spring: closed-form motion, exact settle time and parameter conversions.

Library (standard library only) and command line tool. The spring runs from 0 to
a target of 1; `velocity` is the initial velocity toward the target in distances
per second.

    python spring.py solve --stiffness 170 --damping 18
    python spring.py design --settle 0.8 --overshoot 0.08
    python spring.py design --duration 0.5 --bounce 0.2
    python spring.py sample --stiffness 100 --damping 10 --fps 30
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from typing import Sequence

CRITICAL_BAND = 1e-6  # |zeta - 1| below this uses the critically damped formula


class Spring:
    def __init__(self, stiffness: float = 100.0, damping: float = 10.0, mass: float = 1.0,
                 velocity: float = 0.0) -> None:
        if not (stiffness > 0 and mass > 0 and damping >= 0):
            raise ValueError("stiffness and mass must be positive and damping zero or more")
        self.stiffness, self.damping, self.mass, self.velocity = float(stiffness), float(damping), float(mass), float(velocity)
        self.omega0 = math.sqrt(stiffness / mass)  # undamped angular frequency, rad/s
        self.zeta = damping / (2.0 * math.sqrt(stiffness * mass))  # damping ratio
        self.sigma = self.zeta * self.omega0  # envelope decay rate, 1/s

    @property
    def regime(self) -> str:
        if abs(self.zeta - 1.0) < CRITICAL_BAND:
            return "critical"
        return "under" if self.zeta < 1.0 else "over"

    @property
    def omega_d(self) -> float:
        return self.omega0 * math.sqrt(max(0.0, 1.0 - self.zeta ** 2))

    @property
    def critical_damping(self) -> float:
        return 2.0 * math.sqrt(self.stiffness * self.mass)

    def displacement(self, t: float, x0: float = -1.0, v0: float | None = None) -> tuple[float, float]:
        """(x, dx/dt) of x = position - target after t seconds, from state (x0, v0)."""
        v0 = self.velocity if v0 is None else v0
        w0, s = self.omega0, self.sigma
        if self.regime == "under":
            wd = self.omega_d
            a, b = x0, (v0 + s * x0) / wd
            e, c, sn = math.exp(-s * t), math.cos(wd * t), math.sin(wd * t)
            return e * (a * c + b * sn), e * ((b * wd - s * a) * c - (a * wd + s * b) * sn)
        if self.regime == "critical":
            b = v0 + w0 * x0
            e = math.exp(-w0 * t)
            return e * (x0 + b * t), e * (v0 - w0 * b * t)
        root = w0 * math.sqrt(self.zeta ** 2 - 1.0)
        r1, r2 = -s + root, -s - root  # r1 is the slow pole
        c1 = (v0 - r2 * x0) / (r1 - r2)
        c2 = x0 - c1
        e1, e2 = math.exp(r1 * t), math.exp(r2 * t)
        return c1 * e1 + c2 * e2, c1 * r1 * e1 + c2 * r2 * e2

    def value(self, t: float) -> float:
        return 1.0 + self.displacement(max(0.0, t))[0]

    def speed(self, t: float) -> float:
        return self.displacement(max(0.0, t))[1]

    def step(self, position: float, velocity: float, target: float, dt: float) -> tuple[float, float]:
        """Exact advance of a live spring by dt seconds. Retarget freely between calls."""
        x, v = self.displacement(dt, position - target, velocity)
        return target + x, v

    def stationary_times(self, count: int) -> list[float]:
        """Times of the first `count` velocity zeros after t = 0 (position extrema)."""
        v0 = self.velocity
        if self.regime == "under":
            wd, s = self.omega_d, self.sigma
            a, b = -1.0, (v0 - s) / wd
            # v(t) is proportional to p*cos(wd t) - q*sin(wd t)
            p, q = b * wd - s * a, a * wd + s * b
            if p == 0.0 and q == 0.0:
                return []
            first = math.atan2(p, q) % math.pi
            if first < 1e-12:
                first = math.pi
            return [(first + k * math.pi) / wd for k in range(count)]
        if self.regime == "critical":
            b = v0 - self.omega0
            t = v0 / (self.omega0 * b) if b != 0 else -1.0
        else:
            root = self.omega0 * math.sqrt(self.zeta ** 2 - 1.0)
            r1, r2 = -self.sigma + root, -self.sigma - root
            c1 = (v0 + r2) / (r1 - r2)
            c2 = -1.0 - c1
            ratio = -(c2 * r2) / (c1 * r1) if c1 != 0 else -1.0
            t = math.log(ratio) / (r1 - r2) if ratio > 0 else -1.0
        return [t] if t > 1e-12 and count else []

    def settle_time(self, tolerance: float = 0.001) -> float:
        """Last moment the spring is `tolerance` or more (fraction of the move) from the target.

        Exact, not sampled: |x| only decreases between an extremum and the next zero, so
        find the last extremum outside the band and bisect the stretch that follows it.
        """
        if not 0.0 < tolerance < 1.0:
            raise ValueError("tolerance must be between 0 and 1")
        if self.damping == 0:
            return math.inf
        start = 0.0
        if self.regime == "under":
            times = self.stationary_times(1)
            if times:
                first = times[0]
                size = abs(self.displacement(first)[0])
                period = math.pi / self.omega_d
                if size >= tolerance:
                    # extrema shrink geometrically by exp(-sigma * pi / omega_d)
                    k = int(math.floor(math.log(size / tolerance) / (self.sigma * period)))
                    start = first + max(0, k) * period
        else:
            for t in self.stationary_times(1):
                if abs(self.displacement(t)[0]) >= tolerance:
                    start = t
        if abs(self.displacement(start)[0]) < tolerance:
            return 0.0
        lo = start
        if self.regime == "under":
            # the stretch to the next extremum is monotonic: step to where it enters the band
            width = math.pi / self.omega_d / 512
            while abs(self.displacement(lo + width)[0]) >= tolerance:
                lo += width
            hi = lo + width
        else:
            hi = start + 1.0 / self.omega0
            while abs(self.displacement(hi)[0]) >= tolerance:
                hi = start + (hi - start) * 2.0
        for _ in range(100):
            mid = 0.5 * (lo + hi)
            lo, hi = (mid, hi) if abs(self.displacement(mid)[0]) >= tolerance else (lo, mid)
        return hi

    def overshoot(self) -> float:
        """Largest excursion past the target, as a fraction of the move."""
        peaks = [self.displacement(t)[0] for t in self.stationary_times(2)]
        return max([0.0, *peaks])

    def peak_time(self) -> float | None:
        for t in self.stationary_times(2):
            if self.displacement(t)[0] > 1e-12:
                return t
        return None

    def arrival_time(self) -> float | None:
        """First time the spring reaches the target; None if it only approaches it."""
        peak = self.peak_time()
        if peak is None:
            return None
        lo, hi = 0.0, peak
        for _ in range(100):
            mid = 0.5 * (lo + hi)
            lo, hi = (mid, hi) if self.displacement(mid)[0] < 0 else (lo, mid)
        return hi

    def perceptual(self) -> dict:
        """Apple's (duration, bounce) description of the same physics (mass folded in)."""
        duration = 2 * math.pi / self.omega0
        bounce = 1 - self.zeta if self.zeta <= 1 else 1 / self.zeta - 1
        return {"duration": duration, "bounce": bounce}

    def as_dict(self) -> dict:
        return {"stiffness": self.stiffness, "damping": self.damping, "mass": self.mass, "velocity": self.velocity}


# ---------------------------------------------------------------- designing

def zeta_for_bounce(bounce: float) -> float:
    if not -1.0 < bounce < 1.0:
        raise ValueError("bounce must be between -1 and 1")
    return 1.0 - bounce if bounce >= 0 else 1.0 / (1.0 + bounce)


def zeta_for_overshoot(overshoot: float) -> float:
    """Damping ratio that overshoots by this fraction from rest."""
    if not 0.0 <= overshoot < 1.0:
        raise ValueError("overshoot is a fraction of the move, 0 up to (not including) 1")
    if overshoot == 0.0:
        return 1.0
    lg = math.log(overshoot)
    return -lg / math.sqrt(math.pi ** 2 + lg ** 2)


def _from_ratio(omega0: float, zeta: float, mass: float) -> Spring:
    stiffness = mass * omega0 ** 2
    return Spring(stiffness, 2 * zeta * math.sqrt(stiffness * mass), mass)


def from_perceptual(duration: float, bounce: float = 0.0, mass: float = 1.0) -> Spring:
    """Apple/SwiftUI Spring(duration:bounce:): omega0 = 2 pi / duration."""
    if duration <= 0:
        raise ValueError("duration must be positive")
    return _from_ratio(2 * math.pi / duration, zeta_for_bounce(bounce), mass)


def from_visual_duration(visual_duration: float, bounce: float = 0.0) -> Spring:
    """Motion's visualDuration + bounce, for bounce 0 and above: omega0 = 2 pi / (1.2 d)."""
    if visual_duration <= 0 or bounce < 0:
        raise ValueError("visual_duration must be positive and bounce 0 or more (negative bounce: use Motion itself)")
    return _from_ratio(2 * math.pi / (1.2 * visual_duration), max(zeta_for_bounce(bounce), 0.05), 1.0)


def from_settle(settle: float, overshoot: float = 0.0, tolerance: float = 0.001, mass: float = 1.0) -> Spring:
    """The spring from rest that overshoots by `overshoot` and is inside `tolerance` at `settle`."""
    if settle <= 0:
        raise ValueError("settle must be positive")
    zeta = zeta_for_overshoot(overshoot)
    unit = _from_ratio(1.0, zeta, 1.0).settle_time(tolerance)  # time scales as 1 / omega0
    return _from_ratio(unit / settle, zeta, mass)


def follow(targets: Sequence[float], spring: Spring, dt: float) -> list[float]:
    """Follow-through: positions of a sprung part dragged by a moving target sampled every dt seconds.

    Each step is the exact solution for a target held at the mean of the two samples.
    """
    position, velocity = targets[0], 0.0
    out = [position]
    for previous, current in zip(targets, targets[1:]):
        position, velocity = spring.step(position, velocity, 0.5 * (previous + current), dt)
        out.append(position)
    return out


def report(spring: Spring, tolerance: float = 0.001) -> dict:
    settle = spring.settle_time(tolerance)
    peak = spring.peak_time()
    arrival = spring.arrival_time()
    perceptual = spring.perceptual()
    r = lambda v: None if v is None or math.isinf(v) else round(v, 6)  # noqa: E731
    return {
        "stiffness": r(spring.stiffness), "damping": r(spring.damping), "mass": r(spring.mass),
        "velocity": r(spring.velocity), "regime": spring.regime, "damping_ratio": r(spring.zeta),
        "critical_damping": r(spring.critical_damping), "natural_frequency_rad_s": r(spring.omega0),
        "natural_frequency_hz": r(spring.omega0 / (2 * math.pi)), "tolerance": tolerance,
        "settle_seconds": r(settle), "overshoot": r(spring.overshoot()), "first_arrival_seconds": r(arrival),
        "peak_seconds": r(peak), "perceptual_duration": r(perceptual["duration"]), "bounce": r(perceptual["bounce"]),
    }


def _add_physics(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--stiffness", type=float, default=100.0)
    parser.add_argument("--damping", type=float, default=10.0)
    parser.add_argument("--mass", type=float, default=1.0)
    parser.add_argument("--velocity", type=float, default=0.0, help="initial speed toward the target, distances per second")
    parser.add_argument("--tolerance", type=float, default=0.001, help="settle band as a fraction of the move")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Damped spring calculator.")
    sub = parser.add_subparsers(dest="command", required=True)
    _add_physics(sub.add_parser("solve", help="regime, settle time and overshoot of a spring"))
    d = sub.add_parser("design", help="stiffness and damping from intent")
    d.add_argument("--settle", type=float, help="seconds until inside --tolerance")
    d.add_argument("--overshoot", type=float, default=0.0, help="fraction, with --settle")
    d.add_argument("--duration", type=float, help="Apple perceptual duration, seconds")
    d.add_argument("--visual-duration", type=float, help="Motion visualDuration, seconds")
    d.add_argument("--bounce", type=float, default=0.0)
    d.add_argument("--mass", type=float, default=1.0)
    d.add_argument("--tolerance", type=float, default=0.001)
    s = sub.add_parser("sample", help="per-frame values until settled")
    _add_physics(s)
    s.add_argument("--fps", type=float, default=30.0)
    args = parser.parse_args(argv)

    try:
        if args.command == "design":
            chosen = [v for v in (args.settle, args.duration, args.visual_duration) if v is not None]
            if len(chosen) != 1:
                raise ValueError("give exactly one of --settle, --duration, --visual-duration")
            if args.settle is not None:
                spring = from_settle(args.settle, args.overshoot, args.tolerance, args.mass)
            elif args.duration is not None:
                spring = from_perceptual(args.duration, args.bounce, args.mass)
            else:
                spring = from_visual_duration(args.visual_duration, args.bounce)
            out = report(spring, args.tolerance)
        else:
            spring = Spring(args.stiffness, args.damping, args.mass, args.velocity)
            if args.command == "solve":
                out = report(spring, args.tolerance)
            else:
                settle = spring.settle_time(args.tolerance)
                if math.isinf(settle):
                    raise ValueError("an undamped spring never settles; raise --damping")
                frames = math.ceil(settle * args.fps - 1e-9)
                out = [{"frame": f, "value": round(spring.value(f / args.fps), 6)} for f in range(frames + 1)]
    except ValueError as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 2
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
