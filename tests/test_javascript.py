"""Run the node:test suite and compare the two libraries value by value."""
import json
import subprocess

import pytest

import easing
import spring
from conftest import NODE, ROOT

pytestmark = pytest.mark.skipif(NODE is None, reason="Node.js is not installed")


def node(*args):
    return subprocess.run([NODE, *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")


def test_node_suite():
    done = node("--test", "tests/test_easing.mjs")
    assert done.returncode == 0, done.stdout + done.stderr


def test_python_and_javascript_agree():
    curves = ["cubic-bezier(0.7,-0.4,0.3,1.4)", "back.inOut(2.2)", "elastic.out(1.3,0.25)", "bounce.inOut",
              "M0,0 C0.2,0 0.3,0.5 0.5,0.6 L1,1", "linear(0, 0.2 10%, 0.9 40% 60%, 1)", "expo.inOut"]
    springs = [[170, 18, 1, 0], [100, 20, 1, 5], [100, 45, 2, -2]]
    script = """
import * as e from './scripts/easing.mjs';
const curves = %s, springs = %s;
const at = Array.from({length: 101}, (_, i) => i / 100);
console.log(JSON.stringify({
  curves: curves.map((c) => at.map(e.parseCurve(c))),
  springs: springs.map(([stiffness, damping, mass, velocity]) => {
    const s = new e.Spring({stiffness, damping, mass, velocity});
    return [s.settleTime(0.001), s.settleTime(0.02), s.overshoot(), ...at.map((p) => s.value(p))];
  }),
  linear: e.cssLinear(e.named('back.out')),
  anticipate: e.anticipateOvershoot(),
  settle: e.fromSettle(0.7, 0.05).stiffness,
}));
""" % (json.dumps(curves), json.dumps(springs))
    done = node("--input-type=module", "-e", script)
    assert done.returncode == 0, done.stderr
    js = json.loads(done.stdout)
    at = [i / 100 for i in range(101)]
    for name, values in zip(curves, js["curves"]):
        curve = easing.parse_curve(name)
        assert values == pytest.approx([curve(p) for p in at], abs=1e-12), name
    for args, values in zip(springs, js["springs"]):
        s = spring.Spring(*args)
        mine = [s.settle_time(0.001), s.settle_time(0.02), s.overshoot(), *[s.value(p) for p in at]]
        assert values == pytest.approx(mine, abs=1e-9), args
    import convert

    assert js["linear"] == convert.css_linear(convert.fit_linear(convert.read("back.out")))
    for a, b in zip(js["anticipate"], easing.anticipate_overshoot()):
        assert a == pytest.approx(b)
    assert js["settle"] == pytest.approx(spring.from_settle(0.7, 0.05).stiffness)
