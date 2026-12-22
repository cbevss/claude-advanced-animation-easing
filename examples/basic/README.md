# Basic: one curve, every format

Demonstrates reading one authored curve and writing it for CSS, GSAP, Motion, Remotion and Blender.

Run from the repository root:

```bash
python scripts/convert.py --from "cubic-bezier(0.22, 1, 0.36, 1)" --duration 0.6 --values 0,400 --fps 30
python scripts/convert.py --from '{"type":"spring","stiffness":170,"damping":18}' --to css,motion,remotion
python scripts/spring.py solve --stiffness 170 --damping 18
```

In Windows PowerShell 5.1, quotes inside an argument are stripped; put JSON in a file and pass `--from "@spring.json"`.

Expected: the first command gives `cubic-bezier(0.22, 1, 0.36, 1)`, the GSAP path `M0,0 C0.22,1 0.36,1 1,1`, a Remotion `interpolate` over frames 0 to 18 and Blender keys on frames 1 and 19, all with `max_error` 0 where a field is given. The spring settles in 0.7927 s with 4.99 % overshoot; its CSS form is a `linear()` with a `max_error` under 0.001.

Status: Tested with Python 3.13.14 on Windows 11.
