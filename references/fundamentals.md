# Fundamentals

Units, formulas and reference numbers. Procedures are in `workflows.md`.

## Contents

- [The model](#the-model)
- [Cubic Bezier easing](#cubic-bezier-easing)
- [Exact Bezier forms](#exact-bezier-forms)
- [Reference curves](#reference-curves)
- [linear() and steps()](#linear-and-steps)
- [Springs](#springs)
- [Spring design table](#spring-design-table)
- [Perceptual parameters](#perceptual-parameters)
- [Overshoot, anticipation, follow-through](#overshoot-anticipation-follow-through)
- [Frame-rate independence](#frame-rate-independence)

## The model

An easing is a function from progress `p` (time, 0 to 1) to value `v` (0 = start pose, 1 = end pose). The rendered property is `from + v * (to - from)`. Duration and distance are separate numbers: the same curve over 40 px in 1 s and over 900 px in 0.25 s are different motions.

Speed in this skill is `dv/dp`, so 1.0 is linear. Physical speed is `dv/dp * distance / duration`; per frame, divide by the frame rate.

`easing.py analyse` reports overshoot, undershoot, monotonicity, peak speed and where it occurs, speeds at both ends and time to half distance. Judge curves on these, not on the shape of the handles.

## Cubic Bezier easing

`cubic-bezier(x1, y1, x2, y2)` is a cubic Bezier with P0 = (0,0) and P3 = (1,1):

```text
X(t) = 3(1-t)^2 t x1 + 3(1-t) t^2 x2 + t^3
Y(t) = 3(1-t)^2 t y1 + 3(1-t) t^2 y2 + t^3
```

`t` is not time. To evaluate at progress `x`, solve `X(t) = x`, then return `Y(t)`. CSS requires `x1` and `x2` in 0..1, which makes `X` non-decreasing and the root unique; `y1` and `y2` are free, which is where anticipation and overshoot come from.

Solver (`solve_t`): Newton-Raphson from `t = x`, with a bracket `[lo, hi]` updated from the sign of the error. If a Newton step leaves the bracket or the slope is near zero, take the midpoint. Plain Newton fails on curves such as `(1, 0, 0, 1)`, whose `X'(0.5)` is 0.

End speeds: start speed is `y1/x1` (if `x1 > 0`), end speed is `(1-y2)/(1-x2)` (if `x2 < 1`). A curve starts from rest when `y1 = 0` with `x1 > 0`, and lands at rest when `y2 = 1` with `x2 < 1`.

Outside 0..1 the specification extends the curve along its end tangents. This matters when a scroll or spring-driven input leaves the range.

## Exact Bezier forms

With `x1 = 1/3` and `x2 = 2/3`, `X(t) = t`, so `y` is an ordinary cubic polynomial of progress. These are exact, not approximations:

| Ease | cubic-bezier |
| --- | --- |
| power1.out (quadratic) | `0.3333, 0.6667, 0.6667, 1` |
| power1.in | `0.3333, 0, 0.6667, 0.3333` |
| power2.out (cubic) | `0.3333, 1, 0.6667, 1` |
| power2.in | `0.3333, 0, 0.6667, 0` |
| back.out(s) | `0.3333, 1 + s/3, 0.6667, 1` |
| back.in(s) | `0.3333, 0, 0.6667, -s/3` |
| any cubic with end slopes m0, m1 | `0.3333, m0/3, 0.6667, 1 - m1/3` |

The last row is cubic Hermite interpolation. `convert.py` builds multi-segment curves from it: every segment has its control times at thirds, so CSS, GSAP, Motion, Remotion and Blender all solve the same polynomial. It uses these exact forms for `power1`, `power2` and `back` (two segments for `inOut`); the other named eases are fitted.

## Reference curves

Measured with `easing.py analyse` (speed 1.0 = linear).

| Curve | cubic-bezier | Peak speed | Half distance at | Use |
| --- | --- | --- | --- | --- |
| CSS ease | 0.25, 0.1, 0.25, 1 | 2.29 | 0.29 | a browser default, rarely a choice |
| CSS ease-out | 0, 0, 0.58, 1 | 1.72 | 0.34 | gentle arrival |
| Material 3 standard | 0.2, 0, 0, 1 | 4.05 | 0.20 | move from one on-screen place to another |
| Strong arrival | 0.22, 1, 0.36, 1 | 4.54 | 0.13 | entrance that reads immediately |
| Material 3 emphasised decelerate | 0.05, 0.7, 0.1, 1 | 13.97 | 0.06 | large entrance; very fast first frame |
| Material 3 emphasised accelerate | 0.3, 0, 0.8, 0.15 | 4.25 (at the end) | 0.81 | exit |
| Material 3 standard decelerate | 0, 0, 0, 1 | unbounded (vertical start) | 0.13 | enter |
| Material 3 standard accelerate | 0.3, 0, 1, 1 | 1.43 (at the end) | 0.61 | leave |

Material 3 duration tokens run in 50 ms steps from 50 to 600 ms, then 700 to 1000 ms. Its full "emphasized" curve is a two-part path, not a single cubic-bezier.

Named families (GSAP definitions, `easing.named`): `power1` to `power4` are exponents 2 to 5. GSAP's default when none is given is `power1.out`.

## linear() and steps()

`linear(v0, v1 p1%, ..., vn)` is a polyline through (input, output) points. Missing inputs are spaced evenly between their neighbours; an input smaller than an earlier one is raised to it; a stop with two percentages makes a flat run. It is how springs and bounces reach CSS. It is Baseline since December 2023.

`steps(n, jump-start | jump-end | jump-none | jump-both)` holds values; use it for sprite sheets and typewriter cuts, never as an approximation of a curve.

## Springs

`m x'' + c x' + k x = 0`, where `x` is position minus target (starts at -1).

| Quantity | Formula |
| --- | --- |
| Undamped angular frequency | `w0 = sqrt(k/m)` rad/s; frequency `w0 / 2 pi` Hz |
| Damping ratio | `z = c / (2 sqrt(k m))` |
| Critical damping | `c = 2 sqrt(k m)` |
| Damped frequency (z < 1) | `wd = w0 sqrt(1 - z^2)` |
| Overshoot from rest | `exp(-pi z / sqrt(1 - z^2))` |
| Time of first peak from rest | `pi / wd` |
| Damping ratio for overshoot M | `z = -ln M / sqrt(pi^2 + (ln M)^2)` |

With `v0` the initial velocity toward the target (distances per second):

```text
under     x = e^(-z w0 t) (-cos wd t + ((v0 - z w0) / wd) sin wd t)
critical  x = -e^(-w0 t) (1 + (w0 - v0) t)
over      x = c1 e^(r1 t) + c2 e^(r2 t),  r = -w0 (z -+ sqrt(z^2 - 1)),
          c1 = (v0 + r2) / (r1 - r2),  c2 = -1 - c1
```

Scaling `k` and `c` with `m` (`k*a`, `c*a`, `m*a`) changes nothing. Only `w0`, `z` and `v0` shape the motion.

**Settle time** is the last moment `|x|` is at or above a tolerance. `spring.py` computes it exactly: find the last extremum outside the band, then bisect the monotonic stretch after it. The familiar `4 / (z w0)` (2 %) is an envelope bound for underdamped springs; it is wrong for `z >= 1`. Because the answer jumps as successive peaks fall inside the band, settle time is not smooth in `z`: a slightly bouncier spring can settle sooner.

Choose the tolerance from the distance: `tolerance = 0.5 px / distance`. 0.001 suits moves up to 500 px.

## Spring design table

From rest, mass 1. Times are `w0 * t`: divide by `w0` for seconds (or `w0 = value / wanted_seconds`).

| Overshoot | z | bounce (1 - z) | Settle 2 % | Settle 0.5 % | Settle 0.1 % | First peak |
| --- | --- | --- | --- | --- | --- | --- |
| 0 (critical) | 1.000 | 0.000 | 5.83 | 7.43 | 9.23 | none |
| 1 % | 0.826 | 0.174 | 3.97 | 7.10 | 8.66 | 5.57 |
| 2 % | 0.780 | 0.220 | 3.60 | 7.23 | 8.29 | 5.02 |
| 5 % | 0.690 | 0.310 | 6.00 | 6.94 | 10.34 | 4.34 |
| 10 % | 0.591 | 0.409 | 5.93 | 9.14 | 10.12 | 3.90 |
| 20 % | 0.456 | 0.544 | 8.33 | 11.64 | 15.17 | 3.53 |

Overdamped: `z = 1.5` needs 10.65 (2 %) and 18.50 (0.1 %); `z = 2` needs 14.88 and 26.06.

## Perceptual parameters

Three systems describe a spring by duration and bounce, and they do not mean the same thing by "duration".

| System | Frequency | Damping ratio |
| --- | --- | --- |
| Apple `Spring(duration:bounce:)` | `w0 = 2 pi / duration` | `1 - b` (b >= 0), `1 / (1 + b)` (b < 0) |
| Motion `visualDuration`, `bounce` | `w0 = 2 pi / (1.2 visualDuration)` | `1 - b`, floored at 0.05; `1 / (1 + b)` for b < 0, with `w0` raised so it arrives as early as b = 0 |
| Motion `duration`, `bounce` (seconds) | solved so the envelope (under) or remaining distance (otherwise) is 0.001 at `duration` | as above |

In motion-dom 15.0.3 a missing `bounce` counts as 0 with `visualDuration` and 0.3 with `duration`. `visualDuration` alone, with neither `bounce` nor `duration`, is ignored and the spring falls back to stiffness 100, damping 10. Motion's `velocity` is in property units per second, not distances: `convert.py` divides by the distance in `--values`. Springs defined by `duration` ignore velocity.

Material 3 publishes spring tokens as damping ratio and stiffness (mass 1): spatial moves use z 0.9 with stiffness 1400 / 700 / 300 (fast / default / slow); effects such as colour and opacity use z 1.0 with 3800 / 1600 / 800.

## Overshoot, anticipation, follow-through

- **Overshoot** passes the target and returns. `back.out(s)` peaks at `4 s^3 / (27 (s+1)^2)`:

| s | 0.544 | 0.743 | 1.165 | 1.500 | 1.702 | 2.164 | 2.592 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| overshoot | 1 % | 2 % | 5 % | 8 % | 10 % | 15 % | 20 % |

  A back ease has one overshoot and starts at full speed. A spring starts from rest and may ring.
- **Anticipation** moves away from the target before going to it. It prepares the eye. `anticipate_overshoot(anticipation, overshoot, wind_up, arrive)` builds wind-up, drive and settle with zero speed at both joints.
- **Follow-through and overlapping action**: attached parts keep moving after the body stops and do not share its timing. Drive the part with a spring whose target is the body (`spring.follow`), or offset a copy of the curve in time. A spring responds to what the body did; an offset only repeats it late.

## Frame-rate independence

A keyframed curve evaluated at `t = frame / fps` is independent by construction. Incremental updates are not.

- Exponential follow: `x = target + (x - target) * 2^(-dt / half_life)`.
- Converting `x += (target - x) * a` tuned at `f` fps: `half_life = -ln 2 / (f ln(1 - a))`. For another frame length, `a(dt) = 1 - 2^(-dt / half_life)`.
- A live spring: advance it with the closed-form solution from the current `(x, v)` (`Spring.step`), which is exact for any `dt` and allows retargeting.
- Semi-implicit Euler with step `h` is stable only while `h^2 k/m + 2 h c/m < 4` (checked numerically here), and is visibly inaccurate long before that. If the simulation is not linear, use a fixed step with an accumulator and interpolate between the last two states; cap the steps per frame.
