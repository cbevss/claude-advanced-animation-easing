#!/usr/bin/env python3
"""Keyframe each case on an F-curve and compare Blender's evaluation with the reference.

    blender -b --factory-startup --python-exit-code 1 --python parity_blender.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import bpy  # type: ignore

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
import blender_curves  # noqa: E402

data = json.loads((HERE / "out" / "cases.json").read_text(encoding="utf-8"))
scene = bpy.context.scene
scene.render.fps, scene.render.fps_base = int(data["fps"]), 1.0
results = {"version": bpy.app.version_string, "curves": {}, "native": {}}


def new_object(name):
    obj = bpy.data.objects.new(name, None)
    scene.collection.objects.link(obj)
    return obj


for case in data["cases"]:
    obj = new_object(case["name"])
    fcurve = blender_curves.channel(obj, "location", 0, create=True)
    blender_curves.write_keys(fcurve, case["exports"]["blender"]["keyframes"])
    start, length = 1.0, data["duration"] * data["fps"]
    results["curves"][case["name"]] = max(
        abs(fcurve.evaluate(start + p * length) - ref) for p, ref in zip(data["at"], case["reference"]))

# Blender's built-in interpolation modes against the GSAP-compatible names.
NATIVE = {"QUAD": "power1", "CUBIC": "power2", "QUART": "power3", "QUINT": "power4", "SINE": "sine",
          "EXPO": "expo", "CIRC": "circ", "BACK": "back", "BOUNCE": "bounce", "ELASTIC": "elastic"}
import easing  # noqa: E402

obj = new_object("native")
fcurve = blender_curves.channel(obj, "location", 0, create=True)
fcurve.keyframe_points.insert(0, 0)
fcurve.keyframe_points.insert(100, 1)
for mode, family in NATIVE.items():
    for blender_easing, suffix in (("EASE_IN", "in"), ("EASE_OUT", "out"), ("EASE_IN_OUT", "inOut"), ("AUTO", None)):
        key = fcurve.keyframe_points[0]
        key.interpolation, key.easing = mode, blender_easing
        fcurve.update()
        values = [fcurve.evaluate(i) for i in range(101)]
        if suffix:
            reference = easing.named(f"{family}.{suffix}")
            results["native"][f"{mode} {blender_easing}"] = max(abs(v - reference(i / 100)) for i, v in enumerate(values))
        else:
            same = {s: max(abs(v - easing.named(f"{family}.{s}")(i / 100)) for i, v in enumerate(values))
                    for s in ("in", "out")}
            results["native"][f"{mode} AUTO behaves as"] = min(same, key=same.get)
(HERE / "out" / "blender.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
print("PARITY " + json.dumps(results))
