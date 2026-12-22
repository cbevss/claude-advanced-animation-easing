# Advanced techniques

## Velocity is what the eye checks

- Two curves chained with different speeds at the joint read as a bump even when the values meet. Match `dv/dp * distance / duration` on both sides, not the handle angles.
- A cut into a moving shot wants the incoming element already at speed: start with `y1 > 0` (or a spring with `v0`), not from rest.
- When an animation is interrupted, carry the current velocity into the next one. Springs do this naturally (`Spring.step` with the live state). A new tween from the current value with a rest-start ease stops dead and restarts.
- Hand-off from gesture to spring: `v0 = pointer_velocity / remaining_distance`.

## Asymmetry

Symmetrical in-out reads as mechanical. For travel between two visible places, start briskly and take longer to stop: a speed peak before 40 % of the duration. `analyse` reports `peak_speed_at`.

## Scale the curve with the mass

A large element with the same duration as a small one looks weightless. Either lengthen it (about 1.2 to 1.5 times for a full-screen panel against a chip) or lower `w0`. Keep the damping ratio across a family of elements so they share a material; vary frequency for size.

## Per-property curves

- Position and scale may overshoot. Opacity and colour must not: values past 1 are clipped, which creates a visible flat spot. Use a critically damped spring or a monotonic bezier (Material 3 separates "spatial" and "effects" springs for this reason).
- Scale interpolated linearly in value looks like it decelerates when growing. For large zooms interpolate `log(scale)` with the ease and exponentiate.
- Fade an entrance over the first 40 to 60 % of the travel so the element is solid while it is still moving.
- Position on two axes with different eases produces an arc. That is useful when intended and a fault when not.

## Overshoot budgets in pixels

Overshoot is a fraction of the move. 10 % of a 1400 px slide is 140 px and can carry an element off the safe area; 10 % of a 24 px nudge is 2.4 px and nobody sees it. Set overshoot as `wanted_pixels / distance` and feed `back_for_overshoot` or `zeta_for_overshoot`.

## Frame grid

- At 24 fps a 150 ms move has under four frames. The curve shape barely survives; choose which frame lands.
- A strong ease-out puts half the distance in the first one or two frames. `0.05,0.7,0.1,1` over 400 ms at 30 fps is 58 % of the way on frame 1 (`0.22,1,0.36,1`: 34 %). Either accept it as a snap, add motion blur, or soften to `0.22,1,0.36,1`.
- Put the perceived impact on the beat: the first arrival of a spring, not its settle.
- Slow moves under about 1 px per frame step visibly on hard edges. Shorten the duration or lengthen the distance.

## Library differences that bite

| Difference | Detail |
| --- | --- |
| "ease" | CSS `ease` is 0.80 at half time. Remotion `Easing.ease` is `bezier(0.42,0,1,1)`, an ease-in, 0.32 at half time. |
| Remotion `Easing.in` | returns the function unchanged; `out` and `inOut` transform it |
| expo | GSAP blends `2^(10(p-1))` with `p^6(1-p)` to start at exactly 0; Blender's EXPO differs by up to 0.007; Remotion `Easing.exp` is the raw power and starts at 0.00098 |
| back.inOut | GSAP reuses `s`; Blender and the classic Penner form multiply it by 1.525 (up to 0.066 apart here) |
| elastic | Blender's period is in frames and its defaults are unrelated to GSAP's; convert the curve, do not copy parameters |
| Blender AUTO easing | ease-in for SINE, QUAD, CUBIC, QUART, QUINT, EXPO, CIRC; ease-out for BACK, ELASTIC, BOUNCE |
| Spring rest | Motion's generator jumps to the target once inside its rest thresholds (0.005 and 0.01/s for a 0..1 move; 0.5 and 2/s for moves of 5 units or more). At stiffness 170, damping 18 sampled at 60 fps that was a 0.0024 step at frame 39 |
| Remotion overdamped | `spring()` draws `z > 1` with the critically damped formula: stiffness 100, damping 40 was 0.29 of the move away from the physics |
| Remotion low fps | each `spring()` step is capped at 64 ms, so compositions under about 15.6 fps run slow |
| Remotion extrapolation | `interpolate` extends past its range unless you pass `clamp` |

## Arbitrary curves as cubic segments

`fit_segments` places knots at the ends and at spring velocity zeros, builds Hermite segments from one-sided derivatives and halves any segment whose error exceeds the tolerance. Because control times sit at thirds, the result is identical in every Bezier runtime. Infinite slopes (circ) are limited, then resolved by subdivision.

## Reduced motion

Web delivery: under `prefers-reduced-motion: reduce`, replace travel, zoom and overshoot with a short fade or an instant change (WCAG 2.3.3, level AAA). This does not apply to a rendered video, where motion is the content.
