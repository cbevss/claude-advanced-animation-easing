# Advanced: one product reveal in five runtimes

Five beats of an advert (card entrance, badge pop, product drop on a spring, call-to-action wind-up, coin bounce) are authored once. The strings `convert.py` emits are then executed unchanged by each runtime and compared with the Python reference every quarter frame. A Blender contact sheet shows the wind-up curve with a price tag dragged behind it on a spring.

```bash
cd examples/advanced
npm install
python cases.py
node parity.mjs
node parity_chrome.mjs
blender -b --factory-startup --python-exit-code 1 --python parity_blender.py
python report.py --chart out/parity.png
blender -b --factory-startup --python-exit-code 1 --python render_reveal.py -- --out out/reveal.png
```

Needs Node.js, an installed Google Chrome, Blender and, for the chart, matplotlib. Remotion is free only for individuals and organisations with up to 3 employees; see `references/compatibility.md`.

Expected: `report.py` prints a table and exits 0, with every error under 0.0015 of the move. Measured here:

| Curve | Chrome CSS | GSAP CustomEase | Motion keyframes | Remotion interpolate | Blender F-curve |
| --- | --- | --- | --- | --- | --- |
| card_enter | 0.00000 | 0.00065 | 0.00000 | 0.00000 | 0.00000 |
| badge_pop | 0.00004 | 0.00047 | 0.00004 | 0.00004 | 0.00000 |
| product_drop | 0.00094 | 0.00126 | 0.00037 | 0.00037 | 0.00036 |
| cta_anticipate | 0.00094 | 0.00062 | 0.00001 | 0.00001 | 0.00000 |
| coin_bounce | 0.00091 | 0.00098 | 0.00004 | 0.00004 | 0.00000 |

GSAP's figures use CustomEase's default precision; `{precision: 10}` brings all five under 0.0005. Chrome's figures are the `linear()` fit (tolerance 0.001); pass a smaller `--tolerance` to `convert.py` for tighter ones. `out/node.json` also records the spring engines compared directly, and `out/blender.json` how Blender's built-in interpolation modes compare with the GSAP names.

## Blender command line on an existing file

```bash
blender -b --factory-startup --python-exit-code 1 --python ../../scripts/blender_curves.py -- apply --from "back.out(1.7)" --object Cube --data-path location --index 0 --duration 0.8 --values 0,4 --save out/cube.blend
blender -b out/cube.blend --python-exit-code 1 --python ../../scripts/blender_curves.py -- dump --object Cube --data-path location --index 0 --out out/curve.json
python ../../scripts/convert.py --from @out/curve.json --to css,gsap
```

Expected: the F-curve matches to 0.000001 of the move, and the dumped keys convert back to `cubic-bezier(0.3333, 1.5667, 0.6667, 1)`.

Status: Tested with Node.js 26.15.1, gsap 3.15.1, motion 15.0.3, remotion 4.0.551, Chrome 159.0.8154.113 and Blender 5.3.1.
