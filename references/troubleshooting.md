# Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| The CSS animation does not run | a `linear()` or `cubic-bezier()` string is invalid, so the whole declaration is dropped | check `element.getAnimations()`; x values must be in 0..1 |
| Motion is faster or slower after porting | duration not carried over, or a perceptual "duration" read as total time | compare `settle_seconds`, not the duration parameter |
| Spring in Motion ignores `duration` and `bounce` | `stiffness`, `damping` or `mass` is also set | remove one set |
| Motion spring ends with a tiny jump | rest thresholds | lower `restDelta` and `restSpeed` |
| Remotion spring never bounces | `z >= 1`; more damping only makes it slower or, above critical, changes nothing | lower damping below `2 sqrt(k m)` |
| Remotion rejects or misreads an `easing` array | version older than 4.0.462 | upgrade, or `interpolate(curve(p), [0, 1], [a, b])` with a function from `easing.mjs` |
| Motion ignores `visualDuration` | neither `bounce` nor `duration` is set | add `bounce: 0` |
| Remotion value runs past the end | `interpolate` default is extend | `extrapolateRight: 'clamp'` |
| Remotion animation stretched or squashed | `durationInFrames` rescales the natural spring | omit it, or design with `--settle` |
| GSAP ease ignored | CustomEase not registered, or the name misspelt (GSAP falls back silently) | `gsap.registerPlugin(CustomEase)` before `create` |
| GSAP CustomEase is a pixel or two off on a long move | CustomEase samples the path coarsely | `CustomEase.create(id, path, {precision: 10})` |
| GSAP CustomEase path reshaped | the path does not start at x 0 and end at x 1, so it was normalised | emit paths from 0,0 to x = 1 |
| Blender curve differs from the numbers typed | a handle longer than the key interval is shortened at evaluation; handle type AUTO recalculates positions | use FREE handles inside the interval |
| Blender 5: `AttributeError: 'Action' object has no attribute 'fcurves'` | slotted actions | `action.fcurve_ensure_for_datablock(obj, path, index=i)` or `bpy_extras.anim_utils.action_get_channelbag_for_slot` |
| Blender animation timing wrong | frames computed at another rate (factory scene is 24 fps) | set the scene rate before applying |
| Motion smooth at 60 fps, sluggish at 30 | per-frame lerp factor | half-life damping |
| Spring explodes after a hitch | explicit integration with a long frame | closed-form `step`, or fixed sub-steps |
| Overshoot flattens on a fade or colour | value clipped at 1 | monotonic curve for that property |
| `error: ... no finite settle time` | damping 0 | give it some damping |
| Fitted path has many segments | bounce, elastic or a tight `--tolerance` | use the runtime's native ease, or raise the tolerance to `1 / distance_px` |
