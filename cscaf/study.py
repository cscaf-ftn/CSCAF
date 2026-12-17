from __future__ import annotations

import copy
import hashlib
import json
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import cached_property
from pathlib import Path

import yaml


@dataclass(frozen=True)
class Study:
    REPO_ROOT = Path(__file__).resolve().parents[1]
    CONFIG_FILE = REPO_ROOT / "config.yaml"
    DATABASE_FILE = REPO_ROOT / "database" / "CSCAF_public.db"
    SEGMENTATION_KEYS = ("engine", "version", "model", "model_revision", "tokenizer", "tokenizer_revision",
                         "half_precision", "split_on_input_newlines", "cleanup", "min_sentence_chars")
    EMBEDDING_KEYS = ("name", "revision", "precision", "embedding_dtype")

    config: dict = field(repr=False)
    root: Path = REPO_ROOT

    @classmethod
    def from_config(cls, path: Path | str | None = None) -> "Study":
        path = Path(path) if path else cls.CONFIG_FILE
        return cls(config=yaml.safe_load(path.read_text(encoding="utf-8")), root=path.resolve().parent)

    @property
    def tau(self) -> float:
        return float(self.config["threshold"]["tau"])

    @property
    def ends(self) -> tuple[float, ...]:
        return tuple(float(value) for value in self.config["sensitivity"]["tau_appendix"])

    @property
    def seed(self) -> int:
        return int(self.config["seed"])

    @property
    def curricula(self) -> list[str]:
        return list(self.config["sets"]["analysis_curricula"])

    @property
    def database_path(self) -> Path:
        return self.root / "database" / "CSCAF_public.db"

    @cached_property
    def run_id(self) -> str:
        return self.current_run(self.config)["run_id"]

    def run_record(self) -> dict:
        return self.current_run(self.config)

    def section(self, name: str):
        return self.config[name]

    def at_tau(self, value: float) -> "Study":
        moved = copy.deepcopy(self.config)
        moved["threshold"]["tau"] = value
        moved["bands"] = [{"min": value, "max": 1.01, "w": 1.0}, {"min": -1.0, "max": value, "w": 0.0}]
        return Study(config=moved, root=self.root)

    @staticmethod
    def _short(model_name: str) -> str:
        return model_name.split("/")[-1]

    @staticmethod
    def _code_version() -> str | None:
        try:
            return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=Study.REPO_ROOT, capture_output=True,
                                  text=True, check=True, timeout=10).stdout.strip() or None
        except (OSError, subprocess.SubprocessError):
            return None

    @staticmethod
    def current_run(config: dict) -> dict:
        segmentation, model = config["segmentation"], config["model"]
        fingerprint = {"segmentation": {key: segmentation.get(key) for key in Study.SEGMENTATION_KEYS},
                       "embedding": {key: model.get(key) for key in Study.EMBEDDING_KEYS}}
        if segmentation.get("preprocessing", {}).get("enabled", False):
            fingerprint["segmentation"]["preprocessing"] = segmentation["preprocessing"]
        config_hash = hashlib.sha256(json.dumps(fingerprint, sort_keys=True).encode("utf-8")).hexdigest()
        return {
            "run_id": f"{Study._short(segmentation['model'])}_{Study._short(model['name'])}_{config_hash[:8]}",
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "segmentation_engine": segmentation["engine"],
            "segmentation_model": segmentation["model"],
            "segmentation_revision": segmentation.get("model_revision"),
            "embedding_model": model["name"],
            "embedding_revision": model.get("revision"),
            "config_hash": config_hash,
            "code_version": Study._code_version(),
            "notes": None,
        }
