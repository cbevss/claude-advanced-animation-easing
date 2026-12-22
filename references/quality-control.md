# Quality control

## Numbers

- [ ] Every curve comes from a token or a stated source; no untraceable magic numbers.
- [ ] Duration stated in ms or frames, distance in units, frame rate known.
- [ ] `analyse`: overshoot times distance is within the layout budget; opacity and colour curves are monotonic.
- [ ] Springs: settle time at tolerance `0.5 px / distance` is before the next cue or the shot end.
- [ ] Converted forms: `max_error * distance_px < 1` (CSS `linear()`, GSAP, fitted segments).
- [ ] Any `note`, `spring_note` or `end_correction` above the tolerance has been read and accepted.

## Behaviour

- [ ] Value at progress 1 is exactly the target; no snap visible on the last frame.
- [ ] Joined curves have matching speed at the joint (under 5 % difference), unless the break is an impact.
- [ ] Interrupting and retargeting keeps velocity.
- [ ] Incremental animation gives the same position after 1 s at 24, 30, 60 and 144 fps (under 0.1 px).
- [ ] No value leaves its legal range (negative scale, opacity, blur radius) during anticipation or overshoot.

## Watching it

- [ ] Played at real speed on the delivery device, then frame by frame across the fastest part and the landing.
- [ ] No frame shows a jump larger than the eye can connect, or motion blur covers it.
- [ ] The perceived landing sits on its sound or beat within one frame.
- [ ] Elements of the same family share damping ratio and ease; differences are deliberate.
- [ ] Web: the reduced-motion path was viewed with the preference turned on.
