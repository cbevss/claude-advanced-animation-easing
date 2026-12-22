<p align="center">
  <img src="assets/banner.svg" alt="Advanced Animation Easing: The mathematics of motion that feels designed" width="100%">
</p>

# Advanced Animation Easing

> With this skill, Claude designs easing and spring motion from stated numbers and translates one curve between CSS, GSAP, Motion, Remotion and Blender with the error measured.

[![Validate](https://github.com/cbevss/claude-advanced-animation-easing/actions/workflows/validate.yml/badge.svg)](https://github.com/cbevss/claude-advanced-animation-easing/actions/workflows/validate.yml)
[![Release](https://img.shields.io/github/v/release/cbevss/claude-advanced-animation-easing?sort=semver)](https://github.com/cbevss/claude-advanced-animation-easing/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-compatible-informational)](https://agentskills.io)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-skill-8A63D2)](https://code.claude.com/docs/en/skills)

Tools use different words for the same motion, and sometimes the same word for different motion. This skill treats a curve as a function that can be solved, measured and compared: cubic-bezier solving, spring physics with exact settle time, multi-segment curves, frame-rate independence, and converters whose output has been executed in each target.

![Six dots travelling the same distance in the same time on different curves](assets/previews/motion.gif)

*Produced by `scripts/plot_curves.py --gif` with Pillow 13.0.0.*

## What it does

- Solves `cubic-bezier()` with Newton-Raphson and a bisection bracket, including the CSS extrapolation rules, and parses `linear()` and GSAP CustomEase paths.
- Computes spring position, velocity, overshoot and settle time for under-, critically and over-damped springs, and designs a spring from a deadline and an overshoot.
- Builds anticipation and overshoot curves from segments, and follow-through from a spring chasing a moving target.
- Converts between CSS, GSAP, Motion, Remotion and Blender, stating the error of every fitted form.
- Replaces frame-dependent lerps with half-life damping.
- Ships the same library in Python and JavaScript, held to one set of test vectors.

## Use cases

- A motion designer's GSAP prototype has to be rebuilt in Remotion for the advert render, frame for frame.
- A spring must land on a beat at 0.8 s without overshooting into the headline.
- A product move in Blender needs the same curve as the website's hero animation.
- A cursor or camera follow feels different at 30 and 60 fps.
- A team wants one token file instead of curve numbers scattered through the code.

## Install

Requires [Claude Code](https://code.claude.com/docs/en/setup). The commands use the [`skills` CLI](https://github.com/vercel-labs/skills), which needs Node.js 22.20 or newer.

Every project on this machine:

```bash
npx skills add cbevss/claude-advanced-animation-easing --agent claude-code --global --yes
```

One project (run in the project root):

```bash
npx skills add cbevss/claude-advanced-animation-easing --agent claude-code --yes
```

Without Node.js, clone the repository into your skills folder under the skill's name:

```bash
git clone https://github.com/cbevss/claude-advanced-animation-easing.git ~/.claude/skills/advanced-animation-easing
```

On Windows PowerShell use `git clone https://github.com/cbevss/claude-advanced-animation-easing.git "$HOME\.claude\skills\advanced-animation-easing"`. For a single project, clone into `.claude/skills/advanced-animation-easing` inside it.

Start a new Claude Code session, or run `/reload-skills`, then type `/advanced-animation-easing`.

To update: `npx skills update advanced-animation-easing --global`. To remove: `npx skills remove advanced-animation-easing --global --agent claude-code`.

To install the whole collection, see [Cinematic Production Director](https://github.com/cbevss/claude-cinematic-production-director).

## Use

Claude loads the skill when a request is about how something moves over time, or you can call it with `/advanced-animation-easing` followed by the task.

```text
/advanced-animation-easing This card entrance feels floaty. Measure the curve and propose a replacement.
/advanced-animation-easing Give me a spring that settles in 700 ms with 5% overshoot, for Motion and Remotion.
Port the CustomEase in src/hero.js to Remotion and prove the frames match.
Put the same curve as our CSS --ease-enter onto the Lamp object's Z location in scene.blend.
The camera follow is sluggish at 30 fps and twitchy at 120. Fix the maths.
Add a wind-up before the button launches and let the label trail behind it.
Build motion tokens for this site, with a reduced-motion override.
```

## Example output

```bash
python scripts/spring.py design --settle 0.8 --overshoot 0.08
```

```json
{
  "stiffness": 165.367322,
  "damping": 16.114967,
  "mass": 1.0,
  "regime": "under",
  "damping_ratio": 0.626577,
  "settle_seconds": 0.8,
  "overshoot": 0.08,
  "first_arrival_seconds": 0.224297,
  "peak_seconds": 0.313464
}
```

(Some fields omitted.) Run with Python 3.13.14.

![Value and speed of five curves](assets/previews/curves.png)

*`scripts/plot_curves.py` with matplotlib 3.11.2.*

![Largest error of five curves in Chrome, GSAP, Motion, Remotion and Blender](assets/previews/parity-errors.png)

*`examples/advanced/report.py`: emitted strings executed in Chrome 159, gsap 3.15.1, motion 15.0.3, remotion 4.0.551 and Blender 5.3.1, compared with the Python reference.*

![Eight moments of a block winding up, overshooting and dragging a tag](assets/previews/blender-follow-through.png)

*`examples/advanced/render_reveal.py`, Blender 5.3.1, Cycles CPU, 32 samples, then reduced to 96 colours. Frame numbers at 30 fps.*

![Position over time at four frame rates for three update methods](assets/previews/frame-rate.png)

*`examples/intermediate/frame_rate.py`, matplotlib 3.11.2.*

The first two pictures are regenerated with:

```bash
python scripts/plot_curves.py --title "Five curves: value and speed" --out assets/previews/curves.png --curve "ease (CSS)=ease" --curve "M3 emphasised decelerate=cubic-bezier(0.05,0.7,0.1,1)" --curve "back.out(1.7)=back.out(1.7)" --curve "spring 170/18={\"type\":\"spring\",\"stiffness\":170,\"damping\":18}" --curve "anticipate={\"type\":\"anticipate\"}"
python scripts/plot_curves.py --duration 1.1 --gif assets/previews/motion.gif --curve "linear=linear" --curve "power3.out=power3.out" --curve "back.out=back.out" --curve "spring={\"type\":\"spring\",\"stiffness\":170,\"damping\":14}" --curve "anticipate={\"type\":\"anticipate\"}" --curve "bounce.out=bounce.out"
```

These two commands use bash quoting.

## Compatibility

| Target | Status |
| --- | --- |
| Python library and tools | Tested, CPython 3.13.14, Windows 11 |
| `easing.mjs` in Node | Tested, 26.15.1 |
| `easing.mjs` in a browser or bundler | Conceptual |
| CSS output | Tested in Chrome 159; Firefox and Safari: Documented, not tested |
| GSAP | Tested, 3.15.1 |
| Motion | Tested, 15.0.3 generators in Node |
| Remotion | Tested, 4.0.551 functions in Node; no composition rendered |
| Blender | Tested, 5.3.1; 4.4 to 5.2: Conceptual |
| Apple spring formulas, Material tokens | Documented, not tested |

Details in `references/compatibility.md`.

## Requirements

To use the guidance: Claude Code.

To run the scripts:

- Python 3.10 or newer (standard library for the calculators and converter); matplotlib and Pillow for plots.
- Node.js 18 or newer for `easing.mjs`.
- Blender for `blender_curves.py`.
- For the parity example: the npm packages in `examples/advanced/package.json` and Google Chrome.

## Repository structure

```text
SKILL.md                 working instructions for Claude
references/              formulas, procedures, library differences, checks, sources
scripts/
  easing.py              bezier, linear(), segments, named eases, analysis, damping
  spring.py              spring solver, design and follow-through
  convert.py             CSS, GSAP, Motion, Remotion, Blender and token files
  easing.mjs             JavaScript twin
  plot_curves.py         PNG plots and comparison GIF
  blender_curves.py      apply or dump an F-curve
  validate.py            repository checks
examples/                basic, intermediate, advanced
templates/               motion tokens, curve schema, motion brief
tests/                   pytest, node:test, shared vectors and their generator
assets/previews/         output of the code above
```

## Testing and validation

```bash
python -m pip install -r tests/requirements.txt
python scripts/validate.py
python -m pytest tests -q
```

`tests/vectors.json` comes from references that share no code with the library: SciPy root finding for Bezier curves, the matrix exponential for springs and GSAP itself for named eases. Both the Python and JavaScript libraries are checked against it and against each other. The Node tests skip without Node, and the Blender round trip skips without Blender (set `EASING_BLENDER_RUNNER` to use a wrapper script).

CI runs the validator and pytest on Ubuntu. Local result: 79 passed, 0 failed, 0 skipped with Python 3.13.14, Node.js 26.15.1 and Blender 5.3.1.

Not tested: Firefox, Safari, Blender other than 5.3.1, a rendered Remotion composition, Motion inside a React component.

## Troubleshooting

- **A CSS animation does nothing:** an invalid easing string drops the declaration. Check `element.getAnimations()`.
- **A Remotion spring will not bounce:** damping is at or above `2 * sqrt(stiffness * mass)`.
- **Blender 5 has no `action.fcurves`:** use `blender_curves.py` or `action.fcurve_ensure_for_datablock`.
- **The same spring ends differently in Motion:** its rest thresholds snap to the target early.
- **JSON arguments fail in Windows PowerShell:** save the JSON and pass `--from "@file.json"`.

More in `references/troubleshooting.md`.

## FAQ

**Is a spring better than a bezier?** Use a spring when the target can change or velocity must carry over; use a bezier when the duration is fixed.

**Why is `back.out` a plain cubic-bezier but `power3.out` a `linear()`?** `power1`, `power2` and `back` are cubic polynomials, so a bezier reproduces them exactly. Higher powers, sine, expo, circ, elastic and bounce are fitted.

**Why is my converted spring a long `linear()`?** A cubic-bezier can overshoot once but cannot ring. The tool also reports the nearest single bezier and how far off it is.

**Why does `settle_seconds` differ from my library's duration?** Libraries define "done" differently. This skill uses the last time the value is outside a stated tolerance.

**Can it read an existing Blender animation?** Yes, `blender_curves.py dump` writes keys that `convert.py` reads (Bezier and linear interpolation).

## Known limitations

- Fitted forms are approximations; the error is reported and depends on `--tolerance`.
- Multi-segment Remotion output uses an `easing` array, which needs Remotion 4.0.462 or newer.
- CSS `steps()` is not parsed or generated.
- Blender's native easing modes are not converted from keyframes; bake them first.
- Springs are one-dimensional; apply per axis.
- No preview of motion blur.

## Related skills

- [motion-graphics](https://github.com/cbevss/claude-motion-graphics): layout and choreography of compositions.
- [ui-motion-design](https://github.com/cbevss/claude-ui-motion-design): interface and demo-video motion.
- [cinematic-camera-movement](https://github.com/cbevss/claude-cinematic-camera-movement): camera paths and weight.
- [speed-ramping](https://github.com/cbevss/claude-speed-ramping): retiming footage.
- [kinetic-typography](https://github.com/cbevss/claude-kinetic-typography): animated type.
- [mechanical-animation](https://github.com/cbevss/claude-mechanical-animation): linkages and gears.

Collection hub: [Cinematic Production Director](https://github.com/cbevss/claude-cinematic-production-director).

## Contributing

Corrections with a source and tested examples are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md).

If this skill saves you time, a star helps other people find it.

## License

[MIT](LICENSE). No third-party assets are bundled; the libraries named here keep their own licences.
