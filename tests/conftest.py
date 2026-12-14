import copy
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from spike.config import DEFAULT_CONFIG, parse_config  # noqa: E402


@pytest.fixture
def raw_cfg():
    with open(DEFAULT_CONFIG, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


@pytest.fixture
def cfg(raw_cfg):
    return parse_config(raw_cfg)


@pytest.fixture
def all_models_cfg(raw_cfg):
    raw = copy.deepcopy(raw_cfg)
    for g in raw["groups"].values():
        for m in g["models"]:
            m["enabled"] = True
    return parse_config(raw)
