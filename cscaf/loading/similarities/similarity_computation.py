from __future__ import annotations

import numpy as np


class SimilarityComputation:
    def __init__(self, storage, run_id: str):
        self.storage = storage
        self.run_id = run_id

    @staticmethod
    def cosine_similarity_matrix(rf_matrix: np.ndarray, sentence_matrix: np.ndarray) -> np.ndarray:
        rf = rf_matrix.astype(np.float64)
        sentences = sentence_matrix.astype(np.float64)
        rf /= np.linalg.norm(rf, axis=1, keepdims=True).clip(min=1e-12)
        sentences /= np.linalg.norm(sentences, axis=1, keepdims=True).clip(min=1e-12)
        return rf @ sentences.T

    def _statements(self) -> tuple[list[int], np.ndarray, str]:
        loaded = self.storage.framework.statement_embeddings(self.run_id)
        if loaded is None:
            raise Exception("Error reading the ECSF statements")
        rf_ids, rf_matrix, rf_model = loaded
        if not rf_ids:
            raise Exception(f"No ECSF statements for run {self.run_id}: load the reference framework first")
        return rf_ids, rf_matrix, rf_model
