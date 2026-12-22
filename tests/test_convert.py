import json

import pytest

import convert
import easing
import spring
from conftest import ROOT

SOURCES = [
    "cubic-bezier(0.34, 1.56, 0.64, 1)", "back.out(1.7)", "bounce.out", "circ.in", "elastic.out",
    '{"type": "spring", "stiffness": 170, "damping": 18}', '{"type": "anticipate"}',
]


@pytest.mark.parametrize("source", SOURCES)
def test_every_emitted_form_reads_back_as_the_same_curve(source):
    curve = convert.read(source)
    out = convert.convert(curve, duration=1.0, fps=60, values=(100, 500))
    css = out["css"].get("cubic_bezier") or out["css"]["linear"]
    assert convert.max_error(convert.read(css).func, curve.func) <= 0.0025
    assert convert.max_error(convert.read(out["gsap"]["path"]).func, curve.func) <= 0.0012
    blender = convert.read(json.dumps(out["blender"]))
    assert convert.max_error(blender.func, curve.func) <= 0.0012


def test_remotion_frames_start_at_zero_and_blender_at_one():
    out = convert.convert(convert.read("ease"), duration=0.5, fps=30)
    assert "[0, 15]" in out["remotion"]["interpolate"]
    assert out["blender"]["keyframes"][0]["frame"] == 1.0


def test_number_formatting_keeps_trailing_zeros_of_integers():
    assert convert.num(400, 0) == "400"
    assert convert.num(1.5000, 4) == "1.5"
    assert convert.num(-0.00001) == "0"


def test_motion_duration_spring_matches_library_values():
    # getSpringOptions() from motion-dom 15.0.3
    for options, stiffness, damping in [
        ({"duration": 0.8, "bounce": 0.25}, 137.413586940, 17.583531233),
        ({"duration": 0.5, "bounce": 0.3}, 387.274579915, 27.551010447),
        ({"duration": 0.8, "bounce": -0.3}, 471.014356572, 62.008186199),
        ({"visualDuration": 0.5, "bounce": 0.2}, 109.662271123, 16.755160819),
    ]:
        s = convert.motion_spring({"type": "spring", **options})
        assert s.stiffness == pytest.approx(stiffness, rel=1e-7), options
        assert s.damping == pytest.approx(damping, rel=1e-7), options


def test_motion_physics_overrides_duration():
    s = convert.motion_spring({"type": "spring", "duration": 2, "bounce": 0.5, "stiffness": 300})
    assert (s.stiffness, s.damping, s.mass) == (300, 10, 1)


def test_overdamped_remotion_config_is_converted_as_remotion_draws_it():
    curve = convert.read('{"config": {"stiffness": 100, "damping": 40}}')
    assert curve.spring.zeta == pytest.approx(1.0) and "critically damped" in curve.note
    assert "spring" in convert.convert(curve)["remotion"]


def test_overdamped_physics_gets_no_remotion_spring_config():
    out = convert.convert(convert.read('{"type": "spring", "stiffness": 100, "damping": 40}'))
    assert "spring" not in out["remotion"] and "spring_note" in out["remotion"]


def test_overshoot_clamping():
    curve = convert.read('{"config": {"stiffness": 200, "damping": 10, "overshootClamping": true}}')
    assert max(curve.func(i / 500) for i in range(501)) == pytest.approx(1.0)


def test_blender_long_handles_are_corrected_like_blender_does():
    # Blender 5.3.1 evaluates these keys as 0.016772, 0.205609, 0.970356 at frames 2, 5, 8
    data = {"keyframes": [
        {"frame": 0, "value": 0, "handle_right": [25, 0], "handle_left": [-1, 0]},
        {"frame": 10, "value": 1, "handle_left": [2, 1], "handle_right": [11, 1]},
    ]}
    curve = convert.read(json.dumps(data))
    for frame, expected in ((2, 0.016772), (5, 0.205609), (8, 0.970356)):
        assert curve.func(frame / 10) == pytest.approx(expected, abs=1e-6)


def test_fit_bezier_recovers_a_bezier():
    points, error = convert.fit_bezier(convert.read("cubic-bezier(0.2, 0, 0, 1)"))
    assert error < 0.004, points


def test_bad_input_is_rejected():
    for source in ("wobble.out", "cubic-bezier(2,0,0,1)", "{}", '{"keyframes": []}'):
        with pytest.raises(ValueError):
            convert.read(source)


def test_shipped_tokens_build(tmp_path):
    css, data = convert.build_tokens(ROOT / "templates" / "motion-tokens.json", tmp_path)
    text = css.read_text(encoding="utf-8")
    assert "--duration-enter: 400ms;" in text and "prefers-reduced-motion" in text
    tokens = json.loads(data.read_text(encoding="utf-8"))
    assert set(tokens) == {"enter", "exit", "move", "pop", "drop", "hero"}
    assert tokens["drop"]["spring"]["overshoot"] == pytest.approx(0.06)


def test_cubic_named_eases_become_exact_beziers():
    for name, css in (("back.out(1.7)", "cubic-bezier(0.3333, 1.5667, 0.6667, 1)"),
                      ("power2.out", "cubic-bezier(0.3333, 1, 0.6667, 1)"),
                      ("power1.in", "cubic-bezier(0.3333, 0, 0.6667, 0.3333)")):
        out = convert.convert(convert.read(name))
        assert out["css"]["cubic_bezier"] == css and out["css"]["max_error"] < 1e-4
    for name in ("power1.inOut", "back.in", "back.inOut(2.4)"):
        curve = convert.read(name)
        assert convert.max_error(easing.segments_curve(curve.segments), curve.func) < 1e-12, name


@pytest.mark.parametrize("tolerance", [0.01, 0.001, 0.0002])
def test_stated_tolerance_is_met_by_the_css_and_segment_forms(tolerance):
    for source in SOURCES:
        out = convert.convert(convert.read(source, tolerance=tolerance), tolerance=tolerance)
        assert out["css"]["max_error"] <= tolerance, source
        assert out["gsap"]["max_error"] <= tolerance * 1.05, source


def test_segment_that_returns_to_its_start_value_still_has_a_motion_form():
    arc = [[0, 0, 0.1, 0.4, 0.4, 0.4, 0.5, 0], [0.5, 0, 0.6, 0, 0.8, 1, 1, 1]]
    s_shape = [[0, 0, 0.1, 0.4, 0.4, -0.4, 0.5, 0], [0.5, 0, 0.6, 0, 0.8, 1, 1, 1]]
    for segments in (arc, s_shape):
        halves = convert.split_level_segments(segments)
        assert len(halves) == 3
        assert convert.max_error(easing.segments_curve(halves), easing.segments_curve(segments)) < 1e-12
        assert convert.convert(convert.segment_curve(segments))["motion"]["keyframes"]


def test_motion_visual_duration_defaults():
    # spring() from motion-dom 15.0.3 at 0.1 s and 0.3 s: without bounce or duration, visualDuration is ignored
    alone = convert.motion_spring({"type": "spring", "visualDuration": 0.5})
    assert (alone.value(0.1), alone.value(0.3)) == pytest.approx((0.3402998466, 1.1243547674))
    both = convert.motion_spring({"type": "spring", "visualDuration": 0.5, "duration": 0.5})
    assert (both.value(0.1), both.value(0.3)) == pytest.approx((0.2815978301, 0.8210255536))


def test_motion_velocity_is_in_property_units():
    source = '{"type": "spring", "stiffness": 100, "damping": 10, "velocity": 800}'
    curve = convert.read(source, move=400)
    assert curve.spring.value(0.1) == pytest.approx(0.447001285632)  # motion-dom 15.0.3, keyframes [0, 400]
    assert convert.convert(curve, values=(0, 400))["motion"]["spring"]["velocity"] == 800


def test_bezier_keys_without_handles_are_explained():
    with pytest.raises(ValueError, match="handle_right"):
        convert.read('{"keyframes": [{"frame": 1, "value": 0}, {"frame": 9, "value": 1}]}')
