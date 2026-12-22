#!/usr/bin/env python3
"""Write any convert.py curve onto a Blender F-curve, or read an F-curve back.

Run inside Blender; tested on 5.3.1 (it uses the slotted action API):

    blender -b scene.blend --python-exit-code 1 --python blender_curves.py -- apply \\
        --from "back.out(1.7)" --object Cube --data-path location --index 0 \\
        --frame-start 1 --duration 0.8 --values 0,4 --save out.blend

    blender -b out.blend --python-exit-code 1 --python blender_curves.py -- dump \\
        --object Cube --data-path location --index 0 --out curve.json

`apply` replaces the keys on that one channel, then evaluates the F-curve every
tenth of a frame against the source curve and fails if they differ by more than
--max-error (fraction of the move).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import convert  # noqa: E402

try:
    import bpy  # type: ignore
except ImportError:  # --help and tests work without Blender
    bpy = None


def channel(obj, data_path: str, index: int, create: bool):
    """The F-curve for one channel of the object's assigned action slot."""
    anim = obj.animation_data or (obj.animation_data_create() if create else None)
    action = anim.action if anim else None
    if action is None:
        if not create:
            raise ValueError(f"{obj.name} has no action")
        action = bpy.data.actions.new(f"{obj.name}Action")
        anim.action = action
    if create:
        return action.fcurve_ensure_for_datablock(obj, data_path, index=index)
    from bpy_extras import anim_utils  # type: ignore

    bag = anim_utils.action_get_channelbag_for_slot(action, anim.action_slot)
    curve = bag.fcurves.find(data_path, index=index) if bag else None
    if curve is None:
        raise ValueError(f"{obj.name} has no F-curve {data_path}[{index}]")
    return curve


def write_keys(fcurve, keys: list[dict]) -> None:
    """Replace every keyframe on the F-curve with these FREE-handle Bezier keys."""
    fcurve.keyframe_points.clear()
    fcurve.keyframe_points.add(len(keys))
    for point, key in zip(fcurve.keyframe_points, keys):
        point.interpolation = key["interpolation"]
        point.handle_left_type = key["handle_left_type"]
        point.handle_right_type = key["handle_right_type"]
        point.co = (key["frame"], key["value"])
        point.handle_left = key["handle_left"]
        point.handle_right = key["handle_right"]
    fcurve.update()


def apply_curve(obj, source: str, data_path: str, index: int, *, frame_start: float = 1.0,
                duration: float | None = None, values=(0.0, 1.0), tolerance: float = 0.001) -> dict:
    """Keyframe a curve on obj and measure how far the F-curve is from it."""
    scene = bpy.context.scene
    fps = scene.render.fps / scene.render.fps_base
    curve = convert.read(source, duration, tolerance, values[1] - values[0])
    result = convert.convert(curve, ("blender",), duration=duration, values=values, fps=fps,
                             start_frame=frame_start, tolerance=tolerance)
    keys = result["blender"]["keyframes"]
    fcurve = channel(obj, data_path, index, create=True)
    write_keys(fcurve, keys)
    first, last = keys[0]["frame"], keys[-1]["frame"]
    move = values[1] - values[0]
    steps = max(1, int(round((last - first) * 10)))
    worst = 0.0
    for i in range(steps + 1):
        p = i / steps
        expected = values[0] + curve.func(p) * move
        worst = max(worst, abs(fcurve.evaluate(first + p * (last - first)) - expected))
    return {"object": obj.name, "data_path": data_path, "index": index, "fps": fps, "keys": len(keys),
            "first_frame": first, "last_frame": last, "duration_seconds": result["duration_seconds"],
            "max_error_fraction": round(worst / abs(move), 6) if move else round(worst, 6)}


def dump_curve(obj, data_path: str, index: int) -> dict:
    fcurve = channel(obj, data_path, index, create=False)
    scene = bpy.context.scene
    return {
        "fps": scene.render.fps / scene.render.fps_base,
        "keyframes": [{"frame": round(k.co[0], 5), "value": round(k.co[1], 6), "interpolation": k.interpolation,
                       "handle_left": [round(v, 6) for v in k.handle_left],
                       "handle_right": [round(v, 6) for v in k.handle_right]} for k in fcurve.keyframe_points],
    }


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                prog="blender ... --python blender_curves.py --")
    sub = p.add_subparsers(dest="command", required=True)
    for name in ("apply", "dump"):
        s = sub.add_parser(name)
        s.add_argument("--object", required=True)
        s.add_argument("--data-path", default="location")
        s.add_argument("--index", type=int, default=0, help="array index: 0 x, 1 y, 2 z")
        if name == "apply":
            s.add_argument("--from", dest="source", required=True, help="any curve convert.py reads")
            s.add_argument("--frame-start", type=float, default=1.0)
            s.add_argument("--duration", type=float, help="seconds, converted with the scene frame rate")
            s.add_argument("--values", default="0,1", help="from,to (radians for rotation_euler)")
            s.add_argument("--tolerance", type=float, default=0.001)
            s.add_argument("--max-error", type=float, default=0.005)
            s.add_argument("--save", type=Path, help="write the .blend here")
        else:
            s.add_argument("--out", type=Path, help="JSON file; default stdout")
    return p


def main(argv: list[str]) -> int:
    args = parser().parse_args(convert.join_values(argv))
    if bpy is None:
        print("error: run this inside Blender (see --help)", file=sys.stderr)
        return 2
    try:
        obj = bpy.data.objects.get(args.object)
        if obj is None:
            raise ValueError(f"no object named {args.object!r}; present: {', '.join(o.name for o in bpy.data.objects)}")
        if args.command == "apply":
            values = tuple(float(v) for v in args.values.split(","))
            report = apply_curve(obj, args.source, args.data_path, args.index, frame_start=args.frame_start,
                                 duration=args.duration, values=values, tolerance=args.tolerance)
            print("EASING " + json.dumps(report))
            if report["max_error_fraction"] > args.max_error:
                raise ValueError(f"F-curve differs from the source by {report['max_error_fraction']}")
            if args.save:
                args.save.parent.mkdir(parents=True, exist_ok=True)
                bpy.ops.wm.save_as_mainfile(filepath=str(args.save.resolve()))
        else:
            text = json.dumps(dump_curve(obj, args.data_path, args.index), indent=2)
            if args.out:
                args.out.parent.mkdir(parents=True, exist_ok=True)
                args.out.write_text(text + "\n", encoding="utf-8", newline="\n")
            else:
                print(text)
    except (ValueError, KeyError, TypeError) as problem:
        print(f"error: {problem}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ([] if bpy else sys.argv[1:])
    code = main(arguments)
    if code:
        raise SystemExit(code)
