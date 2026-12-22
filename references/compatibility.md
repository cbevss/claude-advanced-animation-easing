# Compatibility

Status words: `Tested` (run here), `Documented, not tested`, `Conceptual`.

| Component | Status | Version and scope |
| --- | --- | --- |
| Python library and command line | Tested | CPython 3.13.14, Windows 11; standard library only. `convert.py` also run once on 3.15.3 |
| `plot_curves.py` | Tested | matplotlib 3.11.2, Pillow 13.0.0 |
| `easing.mjs` | Tested | Node.js 26.15.1 |
| `easing.mjs` bundled by webpack or Vite, or loaded in a browser | Conceptual | no `node:` imports; not bundled here |
| CSS `cubic-bezier()` and `linear()` output | Tested | Chrome 159.0.8154.113 headless |
| Firefox and Safari | Documented, not tested | `linear()` is Baseline since December 2023 |
| GSAP CustomEase paths, named eases | Tested | gsap 3.15.1 in Node |
| Motion keyframes and springs | Tested | motion 15.0.3 generators in Node, not inside a React render |
| Motion 11 or 12 | Documented, not tested | spring resolution differs between majors; re-run the parity check |
| Remotion `interpolate` and `spring` | Tested | remotion 4.0.551 functions called from Node; no composition was rendered |
| Remotion 4.0.0 to 4.0.461 | Documented, not tested | `interpolate()` takes one easing function only; arrays start at 4.0.462, so use `spring()` or a function from `easing.mjs` for multi-segment curves |
| Blender F-curves | Tested | 5.3.1, background mode |
| Blender 4.4 to 5.2 | Conceptual | `blender_curves.py` uses the slotted action API introduced in the 4.4 series; not run there |
| Blender 4.3 and earlier | Conceptual | expected to fail: those versions have no slotted actions |
| `spring.follow` in a Blender scene | Tested | 5.3.1, `examples/advanced/render_reveal.py` |
| SwiftUI / Apple springs | Documented, not tested | formulas from WWDC23; unit-tested against them only |
| Material tokens | Documented, not tested | quoted from the Material Components documentation |

## Licences that affect users

- **Remotion** is free for individuals, for-profit organisations with up to 3 employees and non-profits; larger companies need a company licence.
- **GSAP**, including CustomEase, is free including commercial use under the GSAP standard licence, which forbids use in tools that compete with Webflow's visual animation builder.
- **Motion** is MIT. **Blender** is GPL; curves and renders you make are yours.
