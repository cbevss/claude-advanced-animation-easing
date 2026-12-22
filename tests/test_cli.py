import json
import os
import shutil
import subprocess
import sys

import pytest

from conftest import NODE, ROOT, run_python

SCRIPTS = ["scripts/easing.py", "scripts/spring.py", "scripts/convert.py", "scripts/plot_curves.py",
           "scripts/blender_curves.py", "examples/intermediate/frame_rate.py", "examples/advanced/cases.py",
           "examples/advanced/report.py"]


@pytest.mark.parametrize("script", SCRIPTS)
def test_help(script):
    done = run_python(script, "--help")
    assert done.returncode == 0, done.stderr
    assert "usage" in done.stdout


def test_documented_commands():
    done = run_python("scripts/spring.py", "design", "--settle", "0.8", "--overshoot", "0.08")
    assert json.loads(done.stdout)["settle_seconds"] == 0.8
    done = run_python("scripts/easing.py", "damp", "--alpha", "0.1", "--fps", "60")
    assert json.loads(done.stdout)["alpha_at_fps"]["30"] == 0.19
    done = run_python("scripts/convert.py", "--from", "ease", "--duration", "0.5", "--to", "css")
    assert json.loads(done.stdout)["css"]["cubic_bezier"] == "cubic-bezier(0.25, 0.1, 0.25, 1)"
    done = run_python("scripts/convert.py", "--from", "ease", "--to", "remotion", "--values", "-300,0")
    assert "[-300, 0]" in json.loads(done.stdout)["remotion"]["interpolate"]
    done = run_python("scripts/easing.py", "analyse", "--curve", '{"type":"anticipate"}')
    assert json.loads(done.stdout)["undershoot"] == 0.08
    done = run_python("scripts/spring.py", "sample", "--fps", "30")
    assert json.loads(done.stdout)[0] == {"frame": 0, "value": 0.0}


def test_errors_are_reported_with_exit_code_2():
    for script, args in [("scripts/convert.py", ["--from", "wobble"]),
                         ("scripts/easing.py", ["eval", "--curve", "cubic-bezier(2,0,0,1)"]),
                         ("scripts/easing.py", ["analyse", "--curve", "ease", "--duration", "1"]),
                         ("scripts/convert.py", ["--from", "M0"]),
                         ("scripts/convert.py", ["--from", '{"type":"design"}']),
                         ("scripts/spring.py", ["solve", "--stiffness", "-1"])]:
        done = run_python(script, *args)
        assert done.returncode == 2 and done.stderr.startswith("error:"), (script, done.stderr)


@pytest.mark.skipif(NODE is None, reason="Node.js is not installed")
def test_javascript_cli():
    done = subprocess.run([NODE, str(ROOT / "scripts" / "easing.mjs"), "--curve", "ease", "--at", "0.5"],
                          capture_output=True, text=True)
    assert json.loads(done.stdout) == [{"p": 0.5, "value": 0.802403}]


# EASING_BLENDER_RUNNER may name a Python wrapper that launches Blender; otherwise `blender` on PATH is used.
RUNNER = os.environ.get("EASING_BLENDER_RUNNER")


@pytest.mark.skipif(not RUNNER and shutil.which("blender") is None, reason="Blender is not on PATH")
def test_blender_round_trip(tmp_path):
    launch = [sys.executable, RUNNER] if RUNNER else [shutil.which("blender"), "-b", "-t", "4"]
    done = subprocess.run([*launch, "--factory-startup", "--python-exit-code", "1", "--python",
                           str(ROOT / "scripts" / "blender_curves.py"), "--", "apply", "--from", "back.out",
                           "--object", "Cube", "--save", str(tmp_path / "cube.blend")],
                          capture_output=True, text=True, timeout=3600)
    assert done.returncode == 0, done.stdout + done.stderr
    assert '"max_error_fraction"' in done.stdout
