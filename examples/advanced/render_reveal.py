#!/usr/bin/env python3
"""Render a contact sheet of the product drop: wind-up, drive, overshoot and a dragged price tag.

    blender -b --factory-startup --python-exit-code 1 --python render_reveal.py -- --out out/reveal.png

Each row is one moment. The block follows the "anticipate" curve on an F-curve; the
tag hangs from it on a spring (follow-through), baked one key per frame.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import bpy  # type: ignore

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
import blender_curves  # noqa: E402
import spring  # noqa: E402

FPS, FRAMES, TRAVEL = 30, 36, 8.0
ROWS = (0, 4, 8, 14, 20, 25, 30, 36)


def material(name, colour):
    mat = bpy.data.materials.new(name)
    if mat.node_tree is None:  # Blender 4.x; 5.x materials always have nodes
        mat.use_nodes = True
    shader = mat.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (*colour, 1.0)
    shader.inputs["Roughness"].default_value = 0.45
    return mat


def box(name, size, location, mat):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location)
    obj = bpy.context.object
    obj.name, obj.scale = name, size
    obj.data.materials.append(mat)
    return obj


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=HERE / "out" / "reveal.png")
    parser.add_argument("--samples", type=int, default=32)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps, scene.render.fps_base = FPS, 1.0

    # 1. the hero move, authored as a curve
    driver = bpy.data.objects.new("driver", None)
    scene.collection.objects.link(driver)
    report = blender_curves.apply_curve(driver, '{"type": "anticipate"}', "location", 0, frame_start=0,
                                        duration=(FRAMES - 6) / FPS, values=(0.0, TRAVEL))
    fcurve = blender_curves.channel(driver, "location", 0, create=False)
    hero = [fcurve.evaluate(f) for f in range(FRAMES + 1)]
    # 2. follow-through: the tag is dragged behind the hero by an underdamped spring
    tag = spring.follow(hero, spring.from_perceptual(0.22, 0.35), 1.0 / FPS)

    hero_mat = material("hero", (0.08, 0.55, 0.85))
    tag_mat = material("tag", (0.95, 0.45, 0.06))
    ghost = material("start", (0.12, 0.14, 0.18))
    for row, frame in enumerate(ROWS):
        z = (len(ROWS) - 1 - row) * 1.45
        box(f"rail{row}", (TRAVEL, 0.05, 0.03), (TRAVEL / 2, 0.6, z - 0.5), ghost)
        for x in (0.0, TRAVEL):
            box(f"mark{row}{x}", (0.04, 0.05, 1.1), (x, 0.6, z), ghost)
        box(f"hero{row}", (0.95, 0.5, 0.95), (hero[frame], 0.0, z), hero_mat)
        box(f"tag{row}", (0.55, 0.3, 0.32), (tag[frame] - 1.05, 0.0, z - 0.2), tag_mat)
        bpy.ops.object.text_add(location=(-3.3, 0.0, z - 0.17), rotation=(1.5707963, 0.0, 0.0))
        label = bpy.context.object
        label.data.body, label.data.size = f"f{frame:02d}", 0.55
        label.data.materials.append(material(f"label{row}", (0.6, 0.65, 0.72)))

    top = (len(ROWS) - 1) * 1.45
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    camera.data.type, camera.data.ortho_scale = "ORTHO", 13.4
    camera.location, camera.rotation_euler = (TRAVEL / 2 - 0.75, -20.0, top / 2), (1.5707963, 0.0, 0.0)
    scene.collection.objects.link(camera)
    scene.camera = camera
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy, sun.rotation_euler = 3.0, (0.8, 0.0, 0.5)
    scene.collection.objects.link(sun)
    scene.world = bpy.data.worlds.new("world")
    if scene.world.node_tree is None:
        scene.world.use_nodes = True
    background = scene.world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (0.012, 0.016, 0.025, 1.0)

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "Standard"
    scene.render.resolution_x, scene.render.resolution_y = 960, 820
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(args.out.resolve())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.render.render(write_still=True)
    lag = max(abs(h - t) for h, t in zip(hero, tag))
    print(f"REVEAL error={report['max_error_fraction']} hero_min={min(hero):.3f} hero_max={max(hero):.3f} "
          f"tag_max={max(tag):.3f} largest_lag={lag:.3f}")


if __name__ == "__main__":
    main()
