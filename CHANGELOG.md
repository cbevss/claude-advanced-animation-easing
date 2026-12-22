# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [1.0.0] - 2026-12-22

### Added

- Python library for cubic-bezier solving (Newton-Raphson with bisection), CSS `linear()` and CustomEase path parsing, multi-segment curves, GSAP-compatible named eases, curve analysis and frame-rate independent damping.
- Spring calculator: all damping regimes, exact settle time, overshoot, design from settle time and overshoot, Apple and Motion perceptual parameters, live stepping and follow-through.
- JavaScript twin of the library, checked against the same test vectors.
- Converter between CSS, GSAP, Motion, Remotion and Blender with fitting and stated errors; motion token builder.
- Blender script to apply a curve to an F-curve and to dump one back.
- Curve plotter and moving comparison GIF.
- References, three examples including a five-runtime parity check, templates and tests.
