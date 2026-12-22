/*
 * JavaScript twin of easing.py and spring.py: ES module, no dependencies,
 * runs in Node 18+, browsers, Remotion and anywhere a (progress) => value
 * function is accepted. tests/vectors.json holds the values both must give.
 *
 *   node easing.mjs --curve "cubic-bezier(0.22,1,0.36,1)" --at 0,0.5,1
 *   node easing.mjs --spring 170,18,1 --tolerance 0.001
 */

export const CSS_KEYWORDS = Object.freeze({
  linear: [0, 0, 1, 1],
  ease: [0.25, 0.1, 0.25, 1],
  'ease-in': [0.42, 0, 1, 1],
  'ease-out': [0, 0, 0.58, 1],
  'ease-in-out': [0.42, 0, 0.58, 1],
});

const clamp01 = (p) => Math.min(1, Math.max(0, p));

// ---------------------------------------------------------------- cubic Bezier

const bez = (t, p1, p2) => {
  const u = 1 - t;
  return 3 * u * u * t * p1 + 3 * u * t * t * p2 + t * t * t;
};
const bezSlope = (t, p1, p2) => {
  const u = 1 - t;
  return 3 * u * u * p1 + 6 * u * t * (p2 - p1) + 3 * t * t * (1 - p2);
};

/** Parameter t with X(t) = x: Newton-Raphson kept inside a bisection bracket. */
export function solveT(x, x1, x2) {
  if (x <= 0) return 0;
  if (x >= 1) return 1;
  let lo = 0;
  let hi = 1;
  let t = x;
  for (let i = 0; i < 100; i++) {
    const error = bez(t, x1, x2) - x;
    if (Math.abs(error) < 1e-15) break;
    if (error > 0) hi = t;
    else lo = t;
    if (hi - lo < 1e-15) break;
    const slope = bezSlope(t, x1, x2);
    const step = slope > 1e-12 ? t - error / slope : -1;
    t = step > lo && step < hi ? step : 0.5 * (lo + hi);
  }
  return t;
}

export function cubicBezier(x1, y1, x2, y2) {
  for (const [name, v] of [['x1', x1], ['x2', x2]]) {
    if (!(v >= 0 && v <= 1)) throw new RangeError(`cubic-bezier ${name} = ${v}: x control values must be in 0..1`);
  }
  return (x) => {
    if (x < 0) {
      if (x1 > 0) return (x * y1) / x1;
      if (y1 === 0 && x2 > 0) return (x * y2) / x2;
      return 0;
    }
    if (x > 1) {
      if (x2 < 1) return 1 + ((x - 1) * (y2 - 1)) / (x2 - 1);
      if (y2 === 1 && x1 < 1) return 1 + ((x - 1) * (y1 - 1)) / (x1 - 1);
      return 1;
    }
    if (x === 0 || x === 1) return x;
    return bez(solveT(x, x1, x2), y1, y2);
  };
}

// ---------------------------------------------------------------- multi-segment

export const cubicValue = (t, a, b, c, d) => {
  const u = 1 - t;
  return u * u * u * a + 3 * u * u * t * b + 3 * u * t * t * c + t * t * t * d;
};

export function checkSegments(segments) {
  if (!segments.length) throw new RangeError('a curve needs at least one segment');
  segments.forEach((s, i) => {
    const [x0, , c1x, , c2x, , x3] = s;
    if (!(x3 > x0)) throw new RangeError(`segment ${i}: end time must be after start time`);
    const slack = 1e-9;
    for (const c of [c1x, c2x]) {
      if (!(c >= x0 - slack && c <= x3 + slack)) throw new RangeError(`segment ${i}: control times must stay inside the segment`);
    }
    if (i && (Math.abs(x0 - segments[i - 1][6]) > 1e-9 || Math.abs(s[1] - segments[i - 1][7]) > 1e-9)) {
      throw new RangeError(`segment ${i} does not start where segment ${i - 1} ends`);
    }
  });
}

export function segmentsCurve(segments) {
  checkSegments(segments);
  return (x) => {
    if (x <= segments[0][0]) return segments[0][1];
    const last = segments[segments.length - 1];
    if (x >= last[6]) return last[7];
    let i = segments.length - 1;
    while (segments[i][0] > x) i--;
    const [x0, y0, c1x, c1y, c2x, c2y, x3, y3] = segments[i];
    const width = x3 - x0;
    const t = solveT((x - x0) / width, clamp01((c1x - x0) / width), clamp01((c2x - x0) / width));
    return cubicValue(t, y0, c1y, c2y, y3);
  };
}

export function hermiteSegment(x0, y0, m0, x3, y3, m3) {
  const third = (x3 - x0) / 3;
  return [x0, y0, x0 + third, y0 + m0 * third, x3 - third, y3 - m3 * third, x3, y3];
}

export const keyed = (knots) =>
  knots.slice(1).map((b, i) => hermiteSegment(knots[i][0], knots[i][1], knots[i][2], b[0], b[1], b[2]));

export function anticipateOvershoot({ anticipation = 0.08, overshoot = 0.06, windUp = 0.22, arrive = 0.68 } = {}) {
  if (!(windUp > 0 && windUp < arrive && arrive < 1)) throw new RangeError('need 0 < windUp < arrive < 1');
  if (anticipation < 0 || overshoot < 0) throw new RangeError('anticipation and overshoot are not negative');
  return keyed([[0, 0, 0], [windUp, -anticipation, 0], [arrive, 1 + overshoot, 0], [1, 1, 0]]);
}

// ---------------------------------------------------------------- named eases

export const BACK_DEFAULT = 1.70158;
export const backOvershoot = (s) => (4 * s ** 3) / (27 * (s + 1) ** 2);

export function backForOvershoot(overshoot) {
  if (overshoot <= 0) return 0;
  let lo = 0;
  let hi = 1;
  while (backOvershoot(hi) < overshoot) hi *= 2;
  for (let i = 0; i < 100; i++) {
    const mid = 0.5 * (lo + hi);
    if (backOvershoot(mid) < overshoot) lo = mid;
    else hi = mid;
  }
  return 0.5 * (lo + hi);
}

function bounceOut(p) {
  if (p < 1 / 2.75) return 7.5625 * p * p;
  if (p < 2 / 2.75) return 7.5625 * (p - 1.5 / 2.75) ** 2 + 0.75;
  if (p < 2.5 / 2.75) return 7.5625 * (p - 2.25 / 2.75) ** 2 + 0.9375;
  return 7.5625 * (p - 2.625 / 2.75) ** 2 + 0.984375;
}

/** GSAP-compatible ease names: power2.out, back.inOut(2), elastic.out(1, 0.3). */
export function named(name) {
  const match = /^\s*([a-z]+[1-4]?)(?:\.(in|out|inOut))?(?:\(([^)]*)\))?\s*$/.exec(name);
  if (!match) throw new RangeError(`unknown ease ${name}`);
  const family = match[1];
  const mode = match[2] || 'out';
  const values = match[3] ? match[3].split(',').map(Number) : [];
  if (family === 'none') return clamp01;

  const powers = { power1: 2, power2: 3, power3: 4, power4: 5 };
  let easeIn;
  let easeOut;
  if (family in powers) easeIn = (p) => p ** powers[family];
  else if (family === 'sine') easeIn = (p) => (p === 1 ? 1 : 1 - Math.cos((p * Math.PI) / 2));
  else if (family === 'expo') easeIn = (p) => 2 ** (10 * (p - 1)) * p + p ** 6 * (1 - p);
  else if (family === 'circ') easeIn = (p) => 1 - Math.sqrt(1 - p * p);
  else if (family === 'back') {
    const s = values.length ? values[0] : BACK_DEFAULT;
    easeOut = (p) => (p ? (p - 1) ** 2 * ((s + 1) * (p - 1) + s) + 1 : 0);
  } else if (family === 'elastic') {
    const amplitude = values.length ? values[0] : 1;
    const period = values.length > 1 ? values[1] : mode === 'inOut' ? 0.45 : 0.3;
    const a = amplitude >= 1 ? amplitude : 1;
    const per = period / (amplitude < 1 ? amplitude : 1);
    const shift = (per / (2 * Math.PI)) * Math.asin(1 / a);
    easeOut = (p) => (p === 1 ? 1 : a * 2 ** (-10 * p) * Math.sin(((p - shift) * 2 * Math.PI) / per) + 1);
  } else if (family === 'bounce') easeOut = bounceOut;
  else throw new RangeError(`unknown ease family ${family}`);

  const inner = easeIn;
  const out = easeOut || ((p) => 1 - inner(1 - p));
  const into = easeIn || ((p) => 1 - out(1 - p));
  const chosen =
    mode === 'in' ? into
      : mode === 'out' ? out
        : (p) => (p < 0.5 ? (1 - out(1 - p * 2)) / 2 : 0.5 + out((p - 0.5) * 2) / 2);
  return (p) => chosen(clamp01(p));
}

// ---------------------------------------------------------------- parsing

export function parseCubicBezier(text) {
  const t = text.trim();
  if (t in CSS_KEYWORDS) return CSS_KEYWORDS[t];
  const match = /^cubic-bezier\(([^)]*)\)$/.exec(t);
  const parts = (match ? match[1] : t).split(/[,\s]+/).filter(Boolean).map(Number);
  if (parts.length !== 4 || parts.some(Number.isNaN)) throw new RangeError(`expected four numbers, got ${text}`);
  return parts;
}

export function parsePath(data) {
  const tokens = data.match(/[A-Za-z]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?/g) || [];
  if (tokens[0] !== 'M') throw new RangeError('path must start with an absolute M command');
  if (tokens.length < 3 || /[A-Za-z]$/.test(tokens[1]) || /[A-Za-z]$/.test(tokens[2])) throw new RangeError('M needs an x and a y');
  const segments = [];
  let command = 'M';
  let x = Number(tokens[1]);
  let y = Number(tokens[2]);
  let i = 3;
  while (i < tokens.length) {
    if (/^[A-Za-z]$/.test(tokens[i])) command = tokens[i++];
    else if (command === 'M') command = 'L';
    if (command === 'C') {
      const c = tokens.slice(i, i + 6).map(Number);
      if (c.length !== 6) throw new RangeError('incomplete C command');
      segments.push([x, y, ...c]);
      [x, y] = [c[4], c[5]];
      i += 6;
    } else if (command === 'L') {
      if (tokens.length < i + 2) throw new RangeError('incomplete L command');
      const ex = Number(tokens[i]);
      const ey = Number(tokens[i + 1]);
      segments.push([x, y, x + (ex - x) / 3, y + (ey - y) / 3, x + (2 * (ex - x)) / 3, y + (2 * (ey - y)) / 3, ex, ey]);
      [x, y] = [ex, ey];
      i += 2;
    } else throw new RangeError(`unsupported path command ${command}: use absolute M, C, L`);
  }
  checkSegments(segments);
  if (Math.abs(segments[0][0]) > 1e-9 || Math.abs(segments[segments.length - 1][6] - 1) > 1e-9) {
    throw new RangeError('path time must start at x = 0 and end at x = 1');
  }
  return segments;
}

export function parseLinear(text) {
  const match = /^\s*linear\(([\s\S]*)\)\s*$/.exec(text);
  if (!match) throw new RangeError('expected linear(...)');
  const points = [];
  let largest = -Infinity;
  for (const stop of match[1].split(',')) {
    const parts = stop.trim().split(/\s+/);
    const numbers = parts.filter((p) => !p.endsWith('%'));
    const inputs = parts.filter((p) => p.endsWith('%')).map((p) => Number(p.slice(0, -1)) / 100);
    if (numbers.length !== 1 || inputs.length > 2) throw new RangeError(`bad linear() stop ${stop}`);
    const value = Number(numbers[0]);
    for (let given of inputs.length ? inputs : [null]) {
      if (given !== null) {
        largest = Math.max(largest, given);
        given = largest;
      }
      points.push([given, value]);
    }
  }
  if (points.length < 2) throw new RangeError('linear() needs at least two stops');
  if (points[0][0] === null) {
    points[0][0] = 0;
    largest = Math.max(largest, 0);
  }
  if (points[points.length - 1][0] === null) points[points.length - 1][0] = Math.max(1, largest);
  for (let i = 1; i < points.length; i++) {
    if (points[i][0] !== null) continue;
    let j = i;
    while (points[j][0] === null) j++;
    const a = points[i - 1][0];
    const b = points[j][0];
    for (let k = i; k < j; k++) points[k][0] = a + ((b - a) * (k - i + 1)) / (j - i + 1);
    i = j;
  }
  return points;
}

export function linearPoints(points) {
  return (x) => {
    let i = 0;
    while (i < points.length - 2 && points[i + 1][0] <= x) i++;
    const [x0, y0] = points[i];
    const [x1, y1] = points[i + 1];
    if (x1 === x0) return x >= x1 ? y1 : y0;
    return y0 + ((y1 - y0) * (x - x0)) / (x1 - x0);
  };
}

export function parseCurve(text) {
  const t = text.trim();
  if (t in CSS_KEYWORDS || t.startsWith('cubic-bezier(') || /^[-\d.eE+]+(?:\s*,\s*[-\d.eE+]+){3}$/.test(t)) {
    return cubicBezier(...parseCubicBezier(t));
  }
  if (t.startsWith('linear(')) return linearPoints(parseLinear(t));
  if (t.startsWith('M')) return segmentsCurve(parsePath(t));
  return named(t);
}

/** Any curve function as a CSS linear() string (longest chords within the tolerance). */
export function cssLinear(curve, { tolerance = 0.002, samples = 2000, knots = [] } = {}) {
  const xs = [...new Set([...Array.from({ length: samples + 1 }, (_, i) => i / samples), ...knots])].sort((a, b) => a - b);
  const ys = xs.map(curve);
  const picked = [0];
  for (let a = 0; a < xs.length - 1; a = picked[picked.length - 1]) {
    let lowest = -Infinity;
    let highest = Infinity;
    let best = a + 1;
    for (let i = a + 1; i < xs.length && lowest <= highest; i++) {
      const width = xs[i] - xs[a];
      const slope = (ys[i] - ys[a]) / width;
      if (slope >= lowest && slope <= highest) best = i;
      lowest = Math.max(lowest, (ys[i] - tolerance - ys[a]) / width);
      highest = Math.min(highest, (ys[i] + tolerance - ys[a]) / width);
    }
    picked.push(best);
  }
  const num = (v, places) => String(Number(v.toFixed(places)) + 0);
  const stops = picked.map((i, n) => num(ys[i], 4) + (n === 0 || n === picked.length - 1 ? '' : ` ${num(xs[i] * 100, 3)}%`));
  return `linear(${stops.join(', ')})`;
}

// ---------------------------------------------------------------- frame-rate independence

export const damp = (current, target, halfLife, dt) =>
  halfLife <= 0 ? target : target + (current - target) * 2 ** (-dt / halfLife);

export function halfLifeFromAlpha(alpha, fps) {
  if (!(alpha > 0 && alpha < 1 && fps > 0)) throw new RangeError('alpha must be between 0 and 1 and fps positive');
  return -Math.log(2) / (fps * Math.log1p(-alpha));
}

export const alphaFor = (halfLife, dt) => 1 - 2 ** (-dt / halfLife);

// ---------------------------------------------------------------- spring

const CRITICAL_BAND = 1e-6;

export class Spring {
  constructor({ stiffness = 100, damping = 10, mass = 1, velocity = 0 } = {}) {
    if (!(stiffness > 0 && mass > 0 && damping >= 0)) throw new RangeError('stiffness and mass must be positive and damping zero or more');
    Object.assign(this, { stiffness, damping, mass, velocity });
    this.omega0 = Math.sqrt(stiffness / mass);
    this.zeta = damping / (2 * Math.sqrt(stiffness * mass));
    this.sigma = this.zeta * this.omega0;
    this.regime = Math.abs(this.zeta - 1) < CRITICAL_BAND ? 'critical' : this.zeta < 1 ? 'under' : 'over';
    this.omegaD = this.omega0 * Math.sqrt(Math.max(0, 1 - this.zeta ** 2));
  }

  /** [x, dx/dt] of x = position - target after t seconds, from state (x0, v0). */
  displacement(t, x0 = -1, v0 = this.velocity) {
    const { omega0: w0, sigma: s, omegaD: wd } = this;
    if (this.regime === 'under') {
      const a = x0;
      const b = (v0 + s * x0) / wd;
      const e = Math.exp(-s * t);
      const c = Math.cos(wd * t);
      const sn = Math.sin(wd * t);
      return [e * (a * c + b * sn), e * ((b * wd - s * a) * c - (a * wd + s * b) * sn)];
    }
    if (this.regime === 'critical') {
      const b = v0 + w0 * x0;
      const e = Math.exp(-w0 * t);
      return [e * (x0 + b * t), e * (v0 - w0 * b * t)];
    }
    const root = w0 * Math.sqrt(this.zeta ** 2 - 1);
    const r1 = -s + root;
    const r2 = -s - root;
    const c1 = (v0 - r2 * x0) / (r1 - r2);
    const c2 = x0 - c1;
    const e1 = Math.exp(r1 * t);
    const e2 = Math.exp(r2 * t);
    return [c1 * e1 + c2 * e2, c1 * r1 * e1 + c2 * r2 * e2];
  }

  value(t) { return 1 + this.displacement(Math.max(0, t))[0]; }

  speed(t) { return this.displacement(Math.max(0, t))[1]; }

  /** Exact advance of a live spring by dt seconds; retarget freely between calls. */
  step(position, velocity, target, dt) {
    const [x, v] = this.displacement(dt, position - target, velocity);
    return [target + x, v];
  }

  stationaryTimes(count) {
    const v0 = this.velocity;
    if (this.regime === 'under') {
      const wd = this.omegaD;
      const s = this.sigma;
      const a = -1;
      const b = (v0 - s) / wd;
      const p = b * wd - s * a;
      const q = a * wd + s * b;
      if (p === 0 && q === 0) return [];
      let first = Math.atan2(p, q) % Math.PI;
      if (first < 0) first += Math.PI;
      if (first < 1e-12) first = Math.PI;
      return Array.from({ length: count }, (_, k) => (first + k * Math.PI) / wd);
    }
    let t = -1;
    if (this.regime === 'critical') {
      const b = v0 - this.omega0;
      if (b !== 0) t = v0 / (this.omega0 * b);
    } else {
      const root = this.omega0 * Math.sqrt(this.zeta ** 2 - 1);
      const r1 = -this.sigma + root;
      const r2 = -this.sigma - root;
      const c1 = (v0 + r2) / (r1 - r2);
      const c2 = -1 - c1;
      const ratio = c1 !== 0 ? -(c2 * r2) / (c1 * r1) : -1;
      if (ratio > 0) t = Math.log(ratio) / (r1 - r2);
    }
    return t > 1e-12 && count ? [t] : [];
  }

  /** Last moment the spring is `tolerance` or more from the target. Exact. */
  settleTime(tolerance = 0.001) {
    if (!(tolerance > 0 && tolerance < 1)) throw new RangeError('tolerance must be between 0 and 1');
    if (this.damping === 0) return Infinity;
    const size = (t) => Math.abs(this.displacement(t)[0]);
    let start = 0;
    if (this.regime === 'under') {
      const [first] = this.stationaryTimes(1);
      if (first !== undefined && size(first) >= tolerance) {
        const period = Math.PI / this.omegaD;
        const k = Math.floor(Math.log(size(first) / tolerance) / (this.sigma * period));
        start = first + Math.max(0, k) * period;
      }
    } else {
      for (const t of this.stationaryTimes(1)) if (size(t) >= tolerance) start = t;
    }
    if (size(start) < tolerance) return 0;
    let lo = start;
    let hi;
    if (this.regime === 'under') {
      const width = Math.PI / this.omegaD / 512;
      while (size(lo + width) >= tolerance) lo += width;
      hi = lo + width;
    } else {
      hi = start + 1 / this.omega0;
      while (size(hi) >= tolerance) hi = start + (hi - start) * 2;
    }
    for (let i = 0; i < 100; i++) {
      const mid = 0.5 * (lo + hi);
      if (size(mid) >= tolerance) lo = mid;
      else hi = mid;
    }
    return hi;
  }

  overshoot() {
    return Math.max(0, ...this.stationaryTimes(2).map((t) => this.displacement(t)[0]));
  }

  /** The spring as a 0..1 curve: progress 1 is the settle time and lands exactly on 1. */
  curve({ tolerance = 0.001, duration } = {}) {
    const settle = duration || this.settleTime(tolerance);
    if (!(settle > 0 && Number.isFinite(settle))) throw new RangeError('this spring has no finite settle time');
    const residual = 1 - this.value(settle);
    const f = (p) => (p <= 0 ? 0 : p >= 1 ? 1 : this.value(p * settle) + residual * p ** 3);
    f.duration = settle;
    f.knots = this.stationaryTimes(12).filter((t) => t < settle).map((t) => t / settle);
    return f;
  }
}

export function zetaForBounce(bounce) {
  if (!(bounce > -1 && bounce < 1)) throw new RangeError('bounce must be between -1 and 1');
  return bounce >= 0 ? 1 - bounce : 1 / (1 + bounce);
}

export function zetaForOvershoot(overshoot) {
  if (!(overshoot >= 0 && overshoot < 1)) throw new RangeError('overshoot is a fraction of the move, 0 up to 1');
  if (overshoot === 0) return 1;
  const lg = Math.log(overshoot);
  return -lg / Math.sqrt(Math.PI ** 2 + lg ** 2);
}

function fromRatio(omega0, zeta, mass) {
  const stiffness = mass * omega0 ** 2;
  return new Spring({ stiffness, damping: 2 * zeta * Math.sqrt(stiffness * mass), mass });
}

export function fromPerceptual(duration, bounce = 0, mass = 1) {
  if (!(duration > 0)) throw new RangeError('duration must be positive');
  return fromRatio((2 * Math.PI) / duration, zetaForBounce(bounce), mass);
}

export function fromSettle(settle, overshoot = 0, tolerance = 0.001, mass = 1) {
  if (!(settle > 0)) throw new RangeError('settle must be positive');
  const zeta = zetaForOvershoot(overshoot);
  return fromRatio(fromRatio(1, zeta, 1).settleTime(tolerance) / settle, zeta, mass);
}

/** Follow-through: a sprung part dragged by a target sampled every dt seconds. */
export function follow(targets, spring, dt) {
  let position = targets[0];
  let velocity = 0;
  const out = [position];
  for (let i = 1; i < targets.length; i++) {
    [position, velocity] = spring.step(position, velocity, 0.5 * (targets[i - 1] + targets[i]), dt);
    out.push(position);
  }
  return out;
}

// ---------------------------------------------------------------- CLI

function cli(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i += 2) {
    if (!argv[i].startsWith('--') || argv[i + 1] === undefined) throw new RangeError(`bad argument ${argv[i]}`);
    args[argv[i].slice(2)] = argv[i + 1];
  }
  if (args.curve) {
    const curve = parseCurve(args.curve);
    const at = args.at ? args.at.split(',').map(Number) : Array.from({ length: 11 }, (_, i) => i / 10);
    return at.map((p) => ({ p, value: Number(curve(p).toFixed(6)) }));
  }
  if (args.spring) {
    const [stiffness, damping, mass = 1] = args.spring.split(',').map(Number);
    const spring = new Spring({ stiffness, damping, mass });
    const tolerance = Number(args.tolerance || 0.001);
    return { regime: spring.regime, dampingRatio: spring.zeta, settleSeconds: spring.settleTime(tolerance), overshoot: spring.overshoot() };
  }
  throw new RangeError('give --curve or --spring');
}

const HELP = `Usage:
  node easing.mjs --curve <css | linear() | path | ease name> [--at 0,0.5,1]
  node easing.mjs --spring stiffness,damping[,mass] [--tolerance 0.001]`;

// Run as a program only when this file is the entry point. No node: imports, so
// bundlers (webpack in Remotion, Vite) can include the module unchanged.
const entry = typeof process !== 'undefined' ? process.argv?.[1]?.replace(/\\/g, '/') : undefined;
if (entry && entry.endsWith('/easing.mjs') && import.meta.url.endsWith('/easing.mjs')) {
  const argv = process.argv.slice(2);
  if (!argv.length || argv.includes('--help')) console.log(HELP);
  else {
    try {
      console.log(JSON.stringify(cli(argv), null, 2));
    } catch (problem) {
      console.error(`error: ${problem.message}`);
      process.exitCode = 2;
    }
  }
}
