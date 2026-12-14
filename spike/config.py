"""Load config/watchlist.yaml into typed objects."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

DEFAULT_CONFIG = Path(__file__).resolve().parent.parent / "config" / "watchlist.yaml"


@dataclass
class Model:
    key: str
    label: str
    group: str
    patterns: list[re.Pattern]
    reject_patterns: list[re.Pattern]
    seed_median: dict[str, float]
    enabled: bool = True


@dataclass
class Group:
    name: str
    category_ids: list[str]
    models: list[Model]


@dataclass
class Config:
    raw: dict[str, Any]
    groups: list[Group]
    exclude_phrases: list[str] = field(default_factory=list)

    def section(self, name: str) -> dict[str, Any]:
        return self.raw.get(name, {})

    @property
    def enabled_models(self) -> list[Model]:
        return [m for g in self.groups for m in g.models if m.enabled]

    def active_groups(self) -> list[Group]:
        return [g for g in self.groups if any(m.enabled for m in g.models)]


def _compile(patterns: list[str]) -> list[re.Pattern]:
    return [re.compile(p, re.IGNORECASE) for p in patterns]


def parse_config(raw: dict[str, Any]) -> Config:
    groups = []
    for gname, g in (raw.get("groups") or {}).items():
        models = [
            Model(
                key=m["key"],
                label=m["label"],
                group=gname,
                patterns=_compile(m["patterns"]),
                reject_patterns=_compile(m.get("reject_patterns", [])),
                seed_median={k: float(v) for k, v in (m.get("seed_median") or {}).items()},
                enabled=bool(m.get("enabled", True)),
            )
            for m in g.get("models", [])
        ]
        groups.append(Group(gname, [str(c) for c in g.get("category_ids", [])], models))
    return Config(raw=raw, groups=groups, exclude_phrases=list(raw.get("exclude_phrases", [])))


def load_config(path: Path | str = DEFAULT_CONFIG) -> Config:
    with open(path, encoding="utf-8") as fh:
        return parse_config(yaml.safe_load(fh))
