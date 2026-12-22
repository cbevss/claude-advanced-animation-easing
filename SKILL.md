---
name: advanced-animation-easing
description: "Designs easing and spring motion as maths: cubic-bezier solving, spring settle time and overshoot, anticipation, follow-through, frame-rate independence, and exact translation between CSS, GSAP, Motion, Remotion and Blender F-curves. Use when motion feels floaty, stiff or robotic, a spring needs tuning, or the same curve differs between tools. Not for choreographing compositions (motion-graphics), retiming footage (speed-ramping) or gears (mechanical-animation)."
license: MIT
compatibility: "Scripts need Python 3.10 or newer; easing.mjs needs Node 18 or newer. Plots need matplotlib and Pillow. blender_curves.py runs inside Blender (tested on 5.3.1)."
metadata:
  author: cbevss
  version: "1.0.0"
  collection: cinematic-production-skills
  category: animation
---

# Advanced animation easing

Choose, design, measure and port motion curves. The principle: a curve is a specification (value over progress, plus duration and distance), so compute it, state its overshoot, speed and settle time, and prove that every runtime draws the same numbers.

## Settle first

Look in the project before asking:

- Existing curves: `cubic-bezier(`, `linear(`, `ease:`, `Easing.`, `spring(`, `stiffness`, token files.
- Runtimes and versions (`package.json`, `.blend` scene frame rate), delivery frame rate, and whether frames are rendered or played live.

Ask only what cannot be read and changes the result: what the move should communicate, the deadline it must land by (beat, cue, cut), how far overshoot may go, and which runtimes must match.

## Choose the approach

| Need | Use | Avoid |
| --- | --- | --- |
| Fixed duration, entrance or exit | one cubic-bezier token | a spring retimed by guesswork |
| Arrive with life, deadline known | spring designed from settle time and overshoot | tuning stiffness by trial |
| Interrupted, dragged or live target | live spring (`Spring.step`) or half-life damping | restarting a tween from rest |
| Wind-up, drive, settle | `anticipate` multi-segment curve | stacking three tweens with unmatched speeds |
| Single clean overshoot | `back.out(s)`, s from the overshoot wanted | elastic |
| Spring or bounce in plain CSS | fitted `linear()` | the nearest cubic-bezier (cannot ring) |
| Same motion in several tools | `convert.py`, then a parity check | copying parameters by name |
| Attached part that trails | `spring.follow` | the same curve on parent and child |

## Workflow

1. **Specify the move**: element, distance in units, duration or deadline, frame rate, rest at each end. Exit: all five written.
2. **Pick or design the curve.** Arrivals decelerate, exits accelerate and are shorter, travel uses asymmetric in-out, continuous motion is linear. Exit: a token or a spring with stated settle and overshoot.
3. **Measure** with `easing.py analyse` (any curve, JSON forms included) or `spring.py solve`. Exit: overshoot in pixels fits the layout; opacity and colour curves are monotonic.
4. **Convert** with `convert.py --tolerance T`, T = 0.5 px / distance, the same value used to design the spring. Exit: each `max_error` times distance is under 1 px, and every `note` is read.
5. **Apply** through tokens, not retyped numbers. Exit: one source file holds the curve.
6. **Verify in the runtime**: sample values or keyframes, then watch at real speed. Exit: measured values match, landing is on its cue.

## Rules and reasons

- Duration and distance travel with the curve. A curve alone does not describe motion.
- `t` in a Bezier is not time: solve `X(t) = progress` first. Using progress as `t` is the usual home-made bug.
- Bezier x values stay in 0..1; y values may leave it. Otherwise time would run backwards.
- Settle time is computed, not `4 / (zeta * omega)`: that bound is for underdamped springs only.
- Tolerance for "settled" is `0.5 px / distance`.
- Cue sound and cuts to a spring's first arrival, not its settle. That is when the eye sees it land.
- Keep damping ratio constant across a family of elements; change frequency with size.
- Never `x += (target - x) * k` per frame. Use `damp(x, target, half_life, dt)`.
- Do not trust a library's parameter names to mean the same thing: three "duration + bounce" spring systems disagree (`references/fundamentals.md`).
- Remotion `Easing.ease` is an ease-in, not CSS `ease`. Its `spring()` cannot draw overdamped springs, and an `easing` array in `interpolate()` needs Remotion 4.0.462 or newer.
- Motion ignores `visualDuration` unless `bounce` or `duration` is set too: write both.
- Blender: FREE handles inside the key interval; "AUTO" easing means in for power curves and out for back, bounce, elastic.
- On the web, give travel and overshoot a `prefers-reduced-motion` alternative.

## Failure, cause, fix

| Failure | Cause | Fix |
| --- | --- | --- |
| Floaty | low frequency or symmetrical in-out, speed peaks late | shorten, or move the peak earlier |
| Robotic | linear or mirrored ease, everything identical | asymmetric curve, offsets between elements |
| Jumps at the start | very strong ease-out at low frame rate | softer curve, or motion blur |
| Bump where two tweens join | speeds differ at the joint | match them, or use one multi-segment curve |
| Snap on the last frame | curve cut off before settling | longer duration or tighter tolerance |
| Spring differs between tools | rest thresholds, overdamping, retiming | convert with `convert.py`, read the notes |
| Different at 30 and 60 fps | per-frame lerp or Euler steps | half-life damping, closed-form step |

## Acceptance criteria

- Overshoot, settle time and duration are stated as numbers and meet the brief.
- Converted curves differ from the source by less than 1 px at the real distance.
- Value at the end is exactly the target, with no visible snap.
- Incremental animation agrees within 0.1 px after 1 s at 24, 30, 60 and 144 fps.
- The motion has been sampled or watched in the target runtime, and the report says which.

## Scripts

All take `--help`. JSON goes to stdout; errors exit non-zero.

```bash
# evaluate, measure, convert per-frame lerp to half-life
python "${CLAUDE_SKILL_DIR}/scripts/easing.py" eval --curve "cubic-bezier(0.22,1,0.36,1)" --at 0,0.5,1
python "${CLAUDE_SKILL_DIR}/scripts/easing.py" analyse --curve "back.out(1.7)" --duration 0.6 --distance 400 --fps 30
python "${CLAUDE_SKILL_DIR}/scripts/easing.py" damp --alpha 0.15 --fps 60

# springs
python "${CLAUDE_SKILL_DIR}/scripts/spring.py" solve --stiffness 170 --damping 18
python "${CLAUDE_SKILL_DIR}/scripts/spring.py" design --settle 0.8 --overshoot 0.06
python "${CLAUDE_SKILL_DIR}/scripts/spring.py" sample --stiffness 170 --damping 18 --fps 30

# translate between CSS, GSAP, Motion, Remotion, Blender; build token files
python "${CLAUDE_SKILL_DIR}/scripts/convert.py" --from "back.out(1.7)" --duration 0.5 --values 0,400 --fps 30
python "${CLAUDE_SKILL_DIR}/scripts/convert.py" --tokens "${CLAUDE_SKILL_DIR}/templates/motion-tokens.json" --out-dir out/tokens

# plots and a moving comparison
python "${CLAUDE_SKILL_DIR}/scripts/plot_curves.py" --curve "A=ease" --curve "B=power3.out" --out curves.png --gif curves.gif

# Blender
blender -b scene.blend --python-exit-code 1 --python "${CLAUDE_SKILL_DIR}/scripts/blender_curves.py" -- apply --from "back.out" --object Cube --data-path location --index 0 --duration 0.8 --values 0,4 --save eased.blend

# JavaScript runtime library (also importable)
node "${CLAUDE_SKILL_DIR}/scripts/easing.mjs" --curve ease --at 0.5
```

Curve descriptions accepted by `--from`: CSS keyword, `cubic-bezier()`, `linear()`, GSAP ease name or CustomEase path, or JSON (`templates/curve.schema.json`): `spring`, `perceptual`, `design`, `anticipate`, `segments`, Motion transition, Remotion config, Blender keyframes. `@file.json` reads the description from a file, which avoids shell quoting (needed in Windows PowerShell 5.1).

## Read when

| File | Open it when |
| --- | --- |
| `references/fundamentals.md` | you need a formula, a preset, spring constants or an exact Bezier form |
| `references/workflows.md` | choosing, designing, porting, matching or applying a curve step by step |
| `references/advanced-techniques.md` | polishing feel, handling velocity, or a library behaves unexpectedly |
| `references/compatibility.md` | before claiming a runtime or version works; licence questions |
| `references/troubleshooting.md` | something looks or runs wrong |
| `references/quality-control.md` | before delivering |
| `references/sources.md` | checking a claim against its source |
| `examples/basic/README.md` | one curve into every format |
| `examples/intermediate/README.md` | tokens for a product card; frame-rate proof |
| `examples/advanced/README.md` | five-runtime parity check and Blender follow-through |
| `templates/motion-tokens.json` | starting a project token file |
| `templates/motion-brief.md` | collecting the move requirements |

## Related skills

- `motion-graphics`: layout, staggering and choreography of whole compositions.
- `ui-motion-design`: cursor paths, panel transitions and UI demo motion.
- `cinematic-camera-movement`: camera paths, weight and comfort limits.
- `speed-ramping`: retiming footage and time remapping.
- `kinetic-typography`: animated type and reading speed.
- `mechanical-animation`: linkages, gears and actuation.

If one is not installed, say where this skill's scope ends and continue with the basics rather than stopping.
