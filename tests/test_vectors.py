"""The Python library against references that do not share its code (see generate_vectors.py)."""
import math

import pytest

import easing
import spring


def test_bezier_matches_scipy_root(vectors):
    for case in vectors["bezier"]:
        curve = easing.cubic_bezier(*case["points"])
        for x, expected in zip(vectors["at"], case["values"]):
            assert curve(x) == pytest.approx(expected, abs=1e-9), (case["points"], x)


def test_named_eases_match_gsap(vectors):
    for name, values in vectors["named"].items():
        curve = easing.named(name)
        for x, expected in zip(vectors["at"], values):
            assert curve(x) == pytest.approx(expected, abs=1e-12), (name, x)


def test_spring_matches_matrix_exponential(vectors):
    for case in vectors["spring"]:
        s = spring.Spring(case["stiffness"], case["damping"], case["mass"], case["velocity"])
        for t, position, speed in zip(vectors["times"], case["position"], case["speed"]):
            assert s.value(t) == pytest.approx(position, abs=1e-9)
            assert s.speed(t) == pytest.approx(speed, abs=1e-7)
        for tolerance, expected in case["settle"].items():
            assert s.settle_time(float(tolerance)) == pytest.approx(expected, abs=1e-6), (case, tolerance)


def test_every_damping_regime_is_covered(vectors):
    regimes = {spring.Spring(c["stiffness"], c["damping"], c["mass"]).regime for c in vectors["spring"]}
    assert regimes == {"under", "critical", "over"}


def test_critical_settle_known_answer():
    # (1 + wt) e^-wt = 0.001 has the root wt = 9.23341...
    s = spring.Spring(100, 20, 1)
    assert s.settle_time(0.001) == pytest.approx(0.923341347, abs=1e-8)
    assert s.overshoot() == 0 and s.peak_time() is None


def test_undamped_never_settles():
    assert math.isinf(spring.Spring(100, 0, 1).settle_time())
