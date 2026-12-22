import json

import pytest

from conftest import ROOT

jsonschema = pytest.importorskip("jsonschema")
SCHEMA = json.loads((ROOT / "templates" / "curve.schema.json").read_text(encoding="utf-8"))


def validator():
    return jsonschema.Draft202012Validator(SCHEMA)


def test_schema_is_valid():
    jsonschema.Draft202012Validator.check_schema(SCHEMA)


@pytest.mark.parametrize("data", [
    [0.2, 0, 0, 1],
    {"type": "spring", "stiffness": 170, "damping": 18},
    {"type": "perceptual", "duration": 0.5, "bounce": 0.2},
    {"type": "design", "settle": 0.8, "overshoot": 0.05},
    {"type": "anticipate"},
    {"ease": [0.2, 0, 0, 1], "duration": 0.3},
    {"config": {"damping": 200}},
    {"keyframes": [{"frame": 1, "value": 0, "interpolation": "LINEAR"}, {"frame": 9, "value": 1}]},
    {"segments": [[0, 0, 0.3, 0, 0.7, 1, 1, 1]]},
])
def test_accepts_documented_forms(data):
    validator().validate(data)


@pytest.mark.parametrize("data", [[1, 2], {"type": "spring", "stifness": 1}, {"type": "design"}, {"type": "wiggle"}])
def test_rejects_mistakes(data):
    assert not validator().is_valid(data)


def test_tokens_are_schema_valid():
    tokens = json.loads((ROOT / "templates" / "motion-tokens.json").read_text(encoding="utf-8"))["tokens"]
    for name, token in tokens.items():
        if isinstance(token["curve"], dict):
            validator().validate(token["curve"])
