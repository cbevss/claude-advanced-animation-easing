# Sources

| Source | URL | Version or date of the source | Used for | Checked |
| --- | --- | --- | --- | --- |
| W3C, CSS Easing Functions Level 2 | https://www.w3.org/TR/css-easing-2/ | First Public Working Draft, 29 August 2024 | cubic-bezier ranges and extrapolation, linear(), steps(), keywords | 2026-12-22 |
| MDN, linear() easing function | https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/easing-function/linear | page as served | syntax, browser baseline | 2026-12-22 |
| MDN, Animation.currentTime | https://developer.mozilla.org/en-US/docs/Web/API/Animation/currentTime | page as served | seeking paused animations in the Chrome check | 2026-12-22 |
| Motion, React transitions | https://motion.dev/docs/react-transitions | page as served | spring options and precedence | 2026-12-22 |
| motion-dom spring generator source | https://unpkg.com/motion-dom@15.0.3/dist/es/animation/generators/spring.mjs | 15.0.3 | actual defaults, duration resolution, rest thresholds | 2026-12-22 |
| motion-dom default transitions source | https://unpkg.com/motion-dom@15.0.3/dist/es/animation/utils/default-transitions.mjs | 15.0.3 | defaults used by animate() | 2026-12-22 |
| Remotion, spring() | https://www.remotion.dev/docs/spring | page as served | parameters and order of operations | 2026-12-22 |
| Remotion, interpolate() | https://www.remotion.dev/docs/interpolate | page as served | easing arrays from 4.0.462, extrapolation defaults | 2026-12-22 |
| Remotion, Easing | https://www.remotion.dev/docs/easing | page as served | easing functions | 2026-12-22 |
| Remotion spring source | https://unpkg.com/remotion@4.0.551/dist/cjs/spring/spring-utils.js | 4.0.551 | overdamped behaviour, 64 ms cap | 2026-12-22 |
| Remotion easing source | https://unpkg.com/remotion@4.0.551/dist/cjs/easing.js | 4.0.551 | Easing.ease and Easing.in behaviour | 2026-12-22 |
| Remotion licence | https://unpkg.com/remotion@4.0.551/LICENSE.md | 4.0.551 | licence terms | 2026-12-22 |
| GSAP, CustomEase | https://gsap.com/docs/v3/Eases/CustomEase/ | page as served | path formats, registration | 2026-12-22 |
| GSAP, Eases | https://gsap.com/docs/v3/Eases/ | page as served | names and default ease | 2026-12-22 |
| GSAP core source | https://unpkg.com/gsap@3.15.1/src/gsap-core.js | 3.15.1 | ease definitions | 2026-12-22 |
| GSAP CustomEase source | https://unpkg.com/gsap@3.15.1/src/CustomEase.js | 3.15.1 | path normalisation and sampling | 2026-12-22 |
| GSAP standard licence | https://gsap.com/standard-license | page as served | licence terms | 2026-12-22 |
| Blender F-curve evaluation source | https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/blenkernel/intern/fcurve.cc | tag v5.3.0 | handle correction and root finding (behaviour re-measured in 5.3.1) | 2026-12-22 |
| Blender easing source | https://raw.githubusercontent.com/blender/blender/v5.3.0/source/blender/blenlib/intern/easing.cc | tag v5.3.0 | back and elastic definitions | 2026-12-22 |
| Apple, WWDC23 Animate with springs | https://developer.apple.com/videos/play/wwdc2023/10158/ | 2023 | duration and bounce conversion | 2026-12-22 |
| Material Components, Motion | https://raw.githubusercontent.com/material-components/material-components-android/master/docs/theming/Motion.md | master branch | easing, duration and spring tokens | 2026-12-22 |
| Nielsen Norman Group, animation duration | https://www.nngroup.com/articles/animation-duration/ | article as served | interface durations and ease direction | 2026-12-22 |
| Wikipedia, Twelve basic principles of animation | https://en.wikipedia.org/wiki/Twelve_basic_principles_of_animation | page as served | anticipation and follow-through | 2026-12-22 |
| WCAG 2.2, Understanding 2.3.3 | https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html | WCAG 2.2 | reduced motion | 2026-12-22 |
| Glenn Fiedler, Fix Your Timestep | https://gafferongames.com/post/fix_your_timestep/ | article as served | fixed step and accumulator | 2026-12-22 |
| Rory Driscoll, frame rate independent damping | https://www.rorydriscoll.com/2016/03/07/frame-rate-independent-damping-using-lerp/ | 7 March 2016 | exponential damping | 2026-12-22 |

Apple's session page prints the damping formula for `bounce >= 0` as `1 - 4 pi * bounce / duration`. That cannot be right as written: at bounce 0 it gives a damping of 1 whatever the duration, while the session calls bounce 0 critically damped, which is `4 pi / duration`. This skill uses damping ratio `1 - bounce`, and `1 / (1 + bounce)` below zero, the mapping motion-dom's source attributes to SwiftUI. It was not checked against SwiftUI itself.

Where documentation and code disagreed, the code that was run is what this skill follows: the Motion documentation page listed a stiffness default of 1 and other rest thresholds, while motion-dom 15.0.3 uses stiffness 100 and the thresholds in `advanced-techniques.md`.
