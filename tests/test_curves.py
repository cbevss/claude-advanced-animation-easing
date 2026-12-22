import math

import pytest

import easing
import spring


def test_css_keyword_known_value():
    assert easing.parse_curve("ease")(0.5) == pytest.approx(0.8024033877, abs=1e-9)


def test_bezier_rejects_time_outside_unit_range():
    with pytest.raises(ValueError):
        easing.cubic_bezier(1.2, 0, 0.5, 1)


def test_css_extrapolation_uses_end_tangents():
    curve = easing.cubic_bezier(0.25, 0.5, 0.5, 1)
    assert curve(-0.1) == pytest.approx(-0.2)
    assert curve(1.2) == pytest.approx(1.0)  # second control sits level with the end
    assert easing.cubic_bezier(0.5, 0, 0.5, 0.5)(1.1) == pytest.approx(1.1)


def test_solver_survives_zero_slope():
    curve = easing.cubic_bezier(1, 0, 0, 1)
    values = [curve(i / 1000) for i in range(1001)]
    assert values[500] == pytest.approx(0.5)
    assert all(b >= a - 1e-9 for a, b in zip(values, values[1:]))


def test_linear_parsing_follows_the_specification():
    assert easing.parse_linear("linear(0, 0.25, 1)") == [(0.0, 0.0), (0.5, 0.25), (1.0, 1.0)]
    assert easing.parse_linear("linear(0, 0.5 25% 75%, 1)") == [(0, 0), (0.25, 0.5), (0.75, 0.5), (1, 1)]
    # an input lower than an earlier one is raised to it
    assert [x for x, _ in easing.parse_linear("linear(0, 0.4 60%, 0.5 20%, 1)")] == [0, 0.6, 0.6, 1]


def test_path_round_trip_and_validation():
    segments = easing.parse_path("M0,0 C0.2,0 0.3,0.5 0.5,0.6 L1,1")
    assert len(segments) == 2 and segments[1][6:] == [1, 1]
    with pytest.raises(ValueError):
        easing.parse_path("M0,0 C0.2,0 0.3,1 0.9,1")


def test_back_overshoot_inverse():
    assert easing.back_overshoot(easing.BACK_DEFAULT) == pytest.approx(0.1, abs=1e-4)
    for wanted in (0.02, 0.1, 0.35):
        s = easing.back_for_overshoot(wanted)
        assert max(easing.named(f"back.out({s})")(i / 4000) for i in range(4001)) - 1 == pytest.approx(wanted, abs=1e-6)


def test_back_out_is_exactly_one_bezier():
    s = 2.3
    bezier = easing.cubic_bezier(1 / 3, 1 + s / 3, 2 / 3, 1)
    assert all(bezier(i / 50) == pytest.approx(easing.named(f"back.out({s})")(i / 50), abs=1e-9) for i in range(51))


def test_anticipate_overshoot_hits_its_targets_with_zero_speed_at_joints():
    curve = easing.segments_curve(easing.anticipate_overshoot(0.1, 0.05, 0.2, 0.7))
    assert curve(0.2) == pytest.approx(-0.1) and curve(0.7) == pytest.approx(1.05) and curve(1.0) == 1.0
    for joint in (0.2, 0.7):
        assert abs(curve(joint + 1e-5) - curve(joint - 1e-5)) / 2e-5 < 1e-3


def test_damping_is_frame_rate_independent():
    half = easing.half_life_from_alpha(0.15, 60)
    results = []
    for fps in (24, 30, 60, 144):
        x = 0.0
        for _ in range(fps):
            x = easing.damp(x, 1.0, half, 1 / fps)
        results.append(x)
    assert max(results) - min(results) < 1e-12
    assert easing.alpha_for(half, 1 / 60) == pytest.approx(0.15)


@pytest.mark.parametrize("overshoot", [0.0, 0.02, 0.1, 0.3])
def test_design_from_settle_and_overshoot(overshoot):
    s = spring.from_settle(0.8, overshoot, 0.001)
    assert s.settle_time(0.001) == pytest.approx(0.8, abs=1e-6)
    assert s.overshoot() == pytest.approx(overshoot, abs=1e-9)


def test_apple_conversion_formulas():
    # stiffness = (2 pi / d)^2; damping ratio 1 - b, or 1 / (1 + b) for negative b (see references/sources.md)
    s = spring.from_perceptual(0.5, 0.2)
    assert s.stiffness == pytest.approx((2 * math.pi / 0.5) ** 2)
    assert s.damping == pytest.approx((1 - 0.2) * 4 * math.pi / 0.5)
    assert spring.from_perceptual(0.5, -0.2).damping == pytest.approx((1 / 0.8) * 4 * math.pi / 0.5)


def test_step_composes_exactly():
    s = spring.Spring(200, 12, 1.2)
    x, v = 0.0, 0.0
    for _ in range(37):
        x, v = s.step(x, v, 1.0, 1 / 73)
    assert x == pytest.approx(s.value(37 / 73), abs=1e-12)


def test_follow_through_lags_then_arrives():
    targets = [min(1.0, i / 10) for i in range(91)]
    out = spring.follow(targets, spring.from_perceptual(0.3, 0.3), 1 / 30)
    assert out[5] < targets[5] and max(out) > 1.0 and out[-1] == pytest.approx(1.0, abs=1e-4)


def test_analyse_reports_overshoot_and_monotonicity():
    report = easing.analyse(easing.named("back.out"))
    assert report["overshoot"] == pytest.approx(0.1, abs=1e-3) and not report["monotonic"]
    assert easing.analyse(easing.named("power2.inOut"))["peak_speed"] == pytest.approx(3.0, abs=1e-2)
