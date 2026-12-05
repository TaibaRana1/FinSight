"""Evidence store: every fact/metric is addressable by ID (traceability, NFR1)."""
from __future__ import annotations
import json, pathlib
from typing import Optional
from .schema import Fact


class EvidenceStore:
    def __init__(self, facts: list[Fact] | None = None):
        self._by_id: dict[str, Fact] = {}
        self.add(*(facts or []))

    def add(self, *facts: Fact):
        for f in facts:
            self._by_id[f.id] = f

    def by_id(self, fid: str) -> Optional[Fact]:
        return self._by_id.get(fid)

    def get(self, entity: str, metric: str, period: str) -> Optional[Fact]:
        return self._by_id.get(f"{entity}-{period}-{metric}")

    def all(self) -> list[Fact]:
        return sorted(self._by_id.values(), key=lambda f: (f.period_end, f.metric))

    def periods(self, entity: str, metric: str) -> list[str]:
        return [f.period for f in self.all() if f.entity == entity and f.metric == metric]

    def same_metric(self, entity: str, metric: str) -> list[Fact]:
        return [f for f in self.all() if f.entity == entity and f.metric == metric]

    def save(self, path: pathlib.Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps([json.loads(f.model_dump_json()) for f in self.all()], indent=1))

    @classmethod
    def load(cls, path: pathlib.Path) -> "EvidenceStore":
        return cls([Fact.model_validate(d) for d in json.loads(path.read_text())])
