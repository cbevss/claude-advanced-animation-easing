/*
 * Execute the emitted GSAP path, Motion transition and Remotion snippet, and the
 * libraries' own springs, then compare with the Python reference.
 *
 *   node parity.mjs            reads out/cases.json, writes out/node.json
 */
import { readFileSync, writeFileSync } from 'node:fs';
import { gsap } from 'gsap';
import { CustomEase } from 'gsap/CustomEase';
import { keyframes, spring as motionSpring } from 'motion-dom';
import { Easing, interpolate, spring as remotionSpring, measureSpring } from 'remotion';
import { Spring, parsePath, segmentsCurve } from '../../scripts/easing.mjs';

gsap.registerPlugin(CustomEase);
const file = (name) => new URL(`./out/${name}`, import.meta.url);
const { at, fps, duration, cases } = JSON.parse(readFileSync(file('cases.json'), 'utf8'));
const worst = (values, reference) => values.reduce((m, v, i) => Math.max(m, Math.abs(v - reference[i])), 0);

const results = {};
for (const c of cases) {
  const { gsap: g, motion, remotion } = c.exports;
  const row = {};

  const ease = CustomEase.create(c.name, g.path);
  row.gsap_custom_ease = worst(at.map(ease), c.reference);
  if (/^(back|bounce)\./.test(c.source)) row.gsap_named = worst(at.map(gsap.parseEase(c.source)), c.reference);

  row.easing_mjs = worst(at.map(segmentsCurve(parsePath(g.path))), c.reference);

  const generator = keyframes({
    duration: duration * 1000,
    keyframes: motion.keyframes || [0, 1],
    times: motion.transition.times,
    ease: motion.transition.ease,
  });
  row.motion_keyframes = worst(at.map((p) => generator.next(p * duration * 1000).value), c.reference);

  const play = new Function('frame', 'interpolate', 'Easing', `return ${remotion.interpolate};`);
  row.remotion_interpolate = worst(at.map((p) => play(p * duration * fps, interpolate, Easing)), c.reference);
  results[c.name] = row;
}

// The same physics in three spring engines, sampled in real time (seconds).
const physics = { stiffness: 170, damping: 18, mass: 1 };
const mine = new Spring(physics);
const seconds = Array.from({ length: 61 }, (_, f) => f / fps);
const reference = seconds.map((t) => mine.value(t));
const motionGenerator = motionSpring({ keyframes: [0, 1], ...physics });
const motionValues = seconds.map((t) => ({ ...motionGenerator.next(t * 1000) }));
const motionDone = motionValues.findIndex((s) => s.done);
const springs = {
  motion_until_done: worst(motionValues.slice(0, motionDone).map((s) => s.value), reference),
  motion_snap_frame: motionDone,
  motion_snap_size: Math.abs(1 - mine.value(motionDone / fps)),
  remotion_spring: worst(seconds.map((t) => remotionSpring({ frame: t * fps, fps, config: physics })), reference),
  remotion_measure_frames: measureSpring({ fps, config: physics }),
  settle_frames_0_005: mine.settleTime(0.005) * fps,
  settle_frames_0_001: mine.settleTime(0.001) * fps,
};

// Overdamped: Remotion 4 uses the critically damped formula.
const heavy = { stiffness: 100, damping: 40, mass: 1 };
const times = Array.from({ length: 91 }, (_, f) => f / 30);
const drawn = times.map((t) => remotionSpring({ frame: t * 30, fps: 30, config: heavy }));
springs.overdamped_remotion_vs_physics = worst(drawn, times.map((t) => new Spring(heavy).value(t)));
springs.overdamped_remotion_vs_critical = worst(drawn, times.map((t) => new Spring({ ...heavy, damping: 20 }).value(t)));

// Remotion's own Bezier solver on a hard curve, against ours.
const hard = [1, 0, 0, 1];
const theirs = Easing.bezier(...hard);
const ours = segmentsCurve([[0, 0, 1, 0, 0, 1, 1, 1]]);
springs.remotion_bezier_hard_curve = worst(at.map(theirs), at.map(ours));
springs.remotion_easing_ease_at_half = Easing.ease(0.5);
springs.remotion_easing_in_is_identity = Easing.in(Easing.quad)(0.5) === Easing.quad(0.5);

writeFileSync(file('node.json'), JSON.stringify({ curves: results, springs }, null, 2));
console.log(JSON.stringify({ curves: results, springs }, null, 2));
