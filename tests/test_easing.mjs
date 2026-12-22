import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { Spring, cubicBezier, damp, halfLifeFromAlpha, named } from '../scripts/easing.mjs';

const vectors = JSON.parse(readFileSync(new URL('./vectors.json', import.meta.url), 'utf8'));
const close = (actual, expected, tolerance, message) =>
  assert.ok(Math.abs(actual - expected) <= tolerance, `${message}: ${actual} != ${expected}`);

test('cubic Bezier matches the scipy reference', () => {
  for (const { points, values } of vectors.bezier) {
    const curve = cubicBezier(...points);
    vectors.at.forEach((x, i) => close(curve(x), values[i], 1e-9, `${points} at ${x}`));
  }
});

test('named eases match GSAP', () => {
  for (const [name, values] of Object.entries(vectors.named)) {
    const curve = named(name);
    vectors.at.forEach((x, i) => close(curve(x), values[i], 1e-12, `${name} at ${x}`));
  }
});

test('springs match the matrix-exponential reference', () => {
  for (const c of vectors.spring) {
    const s = new Spring(c);
    vectors.times.forEach((t, i) => {
      close(s.value(t), c.position[i], 1e-9, 'position');
      close(s.speed(t), c.speed[i], 1e-7, 'speed');
    });
    for (const [tolerance, expected] of Object.entries(c.settle)) {
      close(s.settleTime(Number(tolerance)), expected, 1e-6, `settle ${tolerance}`);
    }
  }
});

test('damping does not depend on the frame rate', () => {
  const half = halfLifeFromAlpha(0.2, 60);
  const run = (fps) => Array.from({ length: fps }).reduce((x) => damp(x, 1, half, 1 / fps), 0);
  close(run(24), run(144), 1e-12, 'one second');
});

test('invalid input throws', () => {
  assert.throws(() => cubicBezier(-0.1, 0, 1, 1), RangeError);
  assert.throws(() => named('wobble'), RangeError);
  assert.throws(() => new Spring({ stiffness: 0 }), RangeError);
});
