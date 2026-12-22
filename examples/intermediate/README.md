# Intermediate: motion tokens for a product card

A fictional desk-lamp card uses three tokens (`enter`, `drop`, `pop`) built from `templates/motion-tokens.json`, and a second script shows which animation code survives a change of frame rate.

```bash
cd examples/intermediate
python ../../scripts/convert.py --tokens ../../templates/motion-tokens.json --out-dir out/tokens
python frame_rate.py --plot out/frame_rate.png
```

Then open `card.html` in a browser (it loads `out/tokens/tokens.css`).

Expected:

- `tokens.css` defines `--ease-*` and `--duration-*` for six tokens, with 1 ms durations under `prefers-reduced-motion`.
- The card rises over 400 ms, the lamp drops on the spring token over 800 ms and the label pops over 450 ms. With reduced motion, all three only fade.
- `frame_rate.py`: a per-frame lerp of 0.15 is at 0.62 after 0.25 s at 24 fps and 1.00 at 144 fps; the half-life version is within 0.013 at all four rates (the rates do not all land exactly on 0.25 s). Semi-implicit Euler is off by up to 0.46 of the move at 24 fps; the exact step is within 1e-15.

Status: Tested with Python 3.13.14, matplotlib 3.11.2 and headless Chrome 159 (computed timing and reduced-motion behaviour read through `getAnimations()`).
