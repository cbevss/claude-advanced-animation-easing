import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
NODE = shutil.which("node")


@pytest.fixture(scope="session")
def vectors():
    return json.loads((ROOT / "tests" / "vectors.json").read_text(encoding="utf-8"))


def run_python(script, *args):
    return subprocess.run([sys.executable, str(ROOT / script), *map(str, args)], capture_output=True, text=True,
                          encoding="utf-8")
