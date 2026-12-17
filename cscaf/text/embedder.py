from __future__ import annotations

import threading
from typing import Any, ClassVar, Sequence

import numpy as np


class Embedder:
    DEFAULT: ClassVar[str] = "default"
    _models: ClassVar[dict[tuple[str, str, str], Any]] = {}
    _lock: ClassVar[threading.Lock] = threading.Lock()

    def __init__(self, config: dict, model: str | None = None):
        self._config = config
        self._alias = model
        self._transformer = None

    @classmethod
    def resolve(cls, config: dict, model: str | None = None) -> tuple[str, str | None]:
        settings = config["model"]
        registry = settings.get("registry", {})
        if model in (None, cls.DEFAULT):
            return settings["name"], settings.get("revision")
        if model in registry:
            entry = registry[model]
            return entry["name"], entry.get("revision")
        for entry in registry.values():
            if entry["name"] == model:
                return entry["name"], entry.get("revision")
        raise ValueError(f"Unknown model {model!r}. Add it to config.yaml `model.registry` with its Hugging Face "
                         f"revision; known aliases: {sorted(registry)}")

    @classmethod
    def _load(cls, name: str, revision: str | None, device: str):
        import torch
        from sentence_transformers import SentenceTransformer

        if device.startswith("cuda") and not torch.cuda.is_available():
            raise RuntimeError(f"config.yaml requests device {device!r}, but no CUDA GPU is available")
        if revision is None:
            raise ValueError(f"{name} has no revision in config.yaml `model.registry`; pin it before use")
        return SentenceTransformer(name, device=device, revision=revision)

    @property
    def transformer(self):
        if self._transformer is None:
            name, revision = self.resolve(self._config, self._alias)
            device = self._config["model"].get("device", "cuda")
            key = (name, revision or "", device)
            with self._lock:
                if key not in self._models:
                    self._models[key] = self._load(name, revision, device)
            self._transformer = self._models[key]
        return self._transformer

    @property
    def model_name(self) -> str:
        return self.resolve(self._config, self._alias)[0]

    @property
    def dimension(self) -> int:
        return int(self.transformer.get_sentence_embedding_dimension())

    @property
    def dtype(self) -> str:
        return self._config["model"].get("embedding_dtype", "float32")

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        texts = list(texts)
        if not texts:
            return np.zeros((0, self.dimension), dtype=np.float32)
        return self.transformer.encode(texts, convert_to_numpy=True, show_progress_bar=False,
                                       batch_size=self._config["model"].get("batch_size", 32)).astype(np.float32)

    @staticmethod
    def as_matrix(embeddings) -> np.ndarray:
        if isinstance(embeddings, np.ndarray):
            return embeddings.astype(np.float32, copy=False)
        rows = [np.asarray(e.cpu() if hasattr(e, "cpu") else e, dtype=np.float32).reshape(-1) for e in embeddings]
        if not rows:
            return np.zeros((0, 0), dtype=np.float32)
        return np.vstack(rows)

    @staticmethod
    def cosine(embedding1, embedding2) -> float:
        a = Embedder.as_matrix([embedding1])[0]
        b = Embedder.as_matrix([embedding2])[0]
        if a.shape != b.shape:
            raise ValueError(f"Embedding dimensions mismatch: {a.shape} vs {b.shape}")
        denominator = float(np.linalg.norm(a) * np.linalg.norm(b))
        return 0.0 if denominator == 0 else float(a @ b / denominator)

    @staticmethod
    def similarity_matrix(rf_embeddings, unit_embeddings) -> np.ndarray:
        rf = Embedder.as_matrix(rf_embeddings)
        unit = Embedder.as_matrix(unit_embeddings)
        if rf.size == 0 or unit.size == 0:
            return np.zeros((len(rf), len(unit)), dtype=np.float32)
        if rf.shape[1] != unit.shape[1]:
            raise ValueError(f"Embedding dimensions mismatch: {rf.shape[1]} vs {unit.shape[1]}")
        rf_norm = rf / np.linalg.norm(rf, axis=1, keepdims=True).clip(min=1e-12)
        unit_norm = unit / np.linalg.norm(unit, axis=1, keepdims=True).clip(min=1e-12)
        return (rf_norm @ unit_norm.T).astype(np.float32)
