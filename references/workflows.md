# Workflows

`S` below stands for `"${CLAUDE_SKILL_DIR}/scripts"`.

## 1. Choosing a curve for a move

1. Write the move down: element, distance, whether it starts and ends at rest, what comes after it (`templates/motion-brief.md`).
2. Pick by role. Arrives: decelerate (power3.out, `0.22,1,0.36,1`, or a spring). Leaves: accelerate, 20 to 35 % shorter than its arrival. Travels between two visible places: asymmetric ease in-out (`0.2,0,0,1`). Continuous (marquee, rotation, progress): linear. Follows a finger or a live value: spring or half-life, not a duration.
3. Pick the duration from distance and size. Interface feedback about 100 ms, a panel 200 to 300 ms, a large screen move up to 400 ms (Nielsen Norman Group). Film and advert type and product moves run longer, typically 0.4 to 1.2 s, because the viewer is watching and not operating.
4. Run `python S/easing.py analyse --curve "..." --duration D --distance PX --fps F`. Exit check: the largest per-frame step (`peak_units_per_frame`) is one the shot can carry. Above roughly a tenth of the object's own size per frame the motion reads as a jump unless it has motion blur.
5. Look at it moving: `python S/plot_curves.py --curve "A=..." --curve "B=..." --gif compare.gif --duration D --out compare.png`.

## 2. Designing a spring from intent

1. Decide the settle deadline (usually a beat or the next element's cue) and the overshoot the layout can take, in pixels, divided by the distance.
2. `python S/spring.py design --settle 0.8 --overshoot 0.06 --tolerance T` with `T = 0.5 / distance_px`.
3. Read back `stiffness`, `damping`, `first_arrival_seconds`, `peak_seconds`. The arrival is what the viewer feels; put the sound cue there, not at the settle.
4. Exit check: `settle_seconds` equals the deadline and `overshoot` equals the request.

Pass the same `--tolerance` to `convert.py` later. With the default 0.001 it would put progress 1 at a different settle time.

With a gesture or interrupted move, pass `--velocity` (distances per second, toward the target). Velocity changes overshoot and settle time, so re-run `solve`.

## 3. Translating a curve between runtimes

1. Get the source curve verbatim: the CSS string, the GSAP path or ease name, the Motion or Remotion config, or `blender_curves.py dump`.
2. `python S/convert.py --from "<source>" --duration D --fps F --values from,to`
3. Read the error fields. `max_error` 0 means identical. For fitted forms it is at most `--tolerance` (default 0.001) as a fraction of the move: multiply by the distance in pixels and require under 1 px. Halving the tolerance adds about 40 % more `linear()` stops.
   For GSAP, `max_error` describes the path. CustomEase then turns it into a point table of its own, which cost up to 0.0013 of the move at the default setting and under 0.0005 with `{precision: 10}` as the third argument of `create` (measured in 3.15.1).
4. Read `note`, `spring_note` and `end_correction`. They say where a runtime cannot do what the source asked.
5. Verify in the target: sample it at a few times and compare with `easing.py eval`. `examples/advanced` does this for all five.

Per target:

| Target | Single bezier | Anything else |
| --- | --- | --- |
| CSS | `cubic-bezier()` | `linear()` (fitted); `nearest_cubic_bezier` only if its error is acceptable |
| GSAP | `CustomEase.create(name, path)` | same, multi-segment path; use native `back`, `elastic`, `bounce` names when they are the source |
| Motion | `{duration, ease: [..]}` | keyframes + `times` + one bezier per segment, or native spring options |
| Remotion | `Easing.bezier` | `interpolate()` with knot frames and an easing array (4.0.462 or newer), or `spring()` |
| Blender | two keys with FREE handles | one key per knot |

## 4. Writing a curve into Blender

```bash
blender -b scene.blend --python-exit-code 1 --python S/blender_curves.py -- apply \
  --from "back.out(1.7)" --object Lamp --data-path location --index 2 \
  --frame-start 1 --duration 0.8 --values 3,0 --save scene_eased.blend
```

The frame rate comes from the scene. The script replaces the keys of that one channel, then samples the F-curve ten times per frame against the source. Exit check: the `EASING` line reports `max_error_fraction` under 0.005 and the exit code is 0. Keys may fall on fractional frames; that is intentional, rounding them moves the curve. For rotation use `--data-path rotation_euler` with values in radians.

## 5. Building project motion tokens

1. Copy `templates/motion-tokens.json`; name tokens by role (`enter`, `exit`, `move`), not by shape.
2. `python S/convert.py --tokens motion-tokens.json --out-dir out/tokens` writes `tokens.css` (with a reduced-motion override) and `tokens.json` holding every target form.
3. Import from those files only. A curve typed twice will drift.
4. Exit check: no `cubic-bezier(` or spring numbers in product code outside the token output.

## 6. Matching an existing motion

1. Extract positions per frame from the reference (tracking, or by eye at 6 to 10 frames).
2. Normalise to 0..1. One overshoot and ringing: it is a spring. Measure overshoot `M` and peak time `tp`; then `z = -ln M / sqrt(pi^2 + ln^2 M)` and `w0 = pi / (tp sqrt(1 - z^2))`, `k = w0^2`, `c = 2 z w0`.
3. Otherwise fit a bezier through `--from "linear(<samples>)"`: `convert.py` reports `nearest_cubic_bezier` and its error.
4. Exit check: overlay the plot of both; worst difference under 2 % of the move.

## 7. Follow-through

1. Animate the body with its curve.
2. Sample it per frame and pass the samples to `spring.follow(samples, spring.from_perceptual(0.2 to 0.4, 0.2 to 0.4), 1/fps)` (or `follow()` in `easing.mjs`).
3. Key the result on the child, one key per frame.
4. Exit check: the child lags during the drive, overshoots after the body stops and is still before the shot ends. Longer duration = looser, heavier part.
