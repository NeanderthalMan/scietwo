"""A run's on-disk state: one directory per run, append-only event log.

Layout of <runs_dir>/<run_id>/:
    problem.yaml      the problem as given
    config.yaml       the config the run started with
    events.jsonl      every stage round, verdict and spend record, in order
    artifacts/*.json  stage outputs (limitations, seed_ideas, baseline, traces, evolution, selection, ablation, paper, meta, audit, ...)
    work/             coding-agent workspaces (copies of the baseline)
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel

from .config import Config
from .problem import Problem


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "run"


def _to_jsonable(obj: Any) -> Any:
    if isinstance(obj, BaseModel):
        return obj.model_dump(mode="json")
    if isinstance(obj, (list, tuple)):
        return [_to_jsonable(o) for o in obj]
    if isinstance(obj, dict):
        return {k: _to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, Path):
        return str(obj)
    return obj


class Run:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.artifacts = self.root / "artifacts"
        self.work = self.root / "work"

    # --- lifecycle ---
    @classmethod
    def create(cls, cfg: Config, problem: Problem) -> "Run":
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        root = Path(cfg.runs_dir) / f"{stamp}-{_slug(problem.name)}"
        root.mkdir(parents=True, exist_ok=False)
        run = cls(root)
        run.artifacts.mkdir()
        run.work.mkdir()
        (root / "problem.yaml").write_text(yaml.safe_dump(_to_jsonable(problem), sort_keys=False))
        (root / "config.yaml").write_text(yaml.safe_dump(_to_jsonable(cfg), sort_keys=False))
        run.log("run.created", problem=problem.name)
        return run

    def problem(self) -> Problem:
        return Problem.model_validate(yaml.safe_load((self.root / "problem.yaml").read_text()))

    def config(self) -> Config:
        return Config.model_validate(yaml.safe_load((self.root / "config.yaml").read_text()))

    # --- events ---
    def log(self, event: str, **data: Any) -> None:
        rec = {"ts": _now(), "event": event, **_to_jsonable(data)}
        with (self.root / "events.jsonl").open("a") as f:
            f.write(json.dumps(rec) + "\n")

    def events(self, prefix: str = "") -> list[dict]:
        path = self.root / "events.jsonl"
        if not path.exists():
            return []
        out = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        return [e for e in out if e["event"].startswith(prefix)]

    # --- spend ---
    def spend_usd(self) -> float:
        return sum(e.get("cost_usd", 0.0) for e in self.events("spend."))

    # --- artifacts ---
    def save(self, name: str, obj: Any) -> Path:
        path = self.artifacts / f"{name}.json"
        path.write_text(json.dumps(_to_jsonable(obj), indent=2))
        self.log("artifact.saved", name=name)
        return path

    def load(self, name: str) -> Any:
        return json.loads((self.artifacts / f"{name}.json").read_text())

    def has(self, name: str) -> bool:
        return (self.artifacts / f"{name}.json").exists()
