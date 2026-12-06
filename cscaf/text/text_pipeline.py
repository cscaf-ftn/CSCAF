from __future__ import annotations

from typing import Sequence

import numpy as np

from cscaf.text.embedder import Embedder
from cscaf.text.sentence_segmenter import SentenceSegmenter


class TextPipeline:
    def __init__(self, study, model: str | None = None):
        self.study = study
        self.config = study.config
        self.embedder = Embedder(self.config, model)

    @property
    def model_name(self) -> str:
        return self.embedder.model_name

    @property
    def embedding_dimension(self) -> int:
        return self.embedder.dimension

    @property
    def embedding_dtype(self) -> str:
        return self.embedder.dtype

    def sentences_with_dropped(self, text: str) -> tuple[list[str], list[str]]:
        return SentenceSegmenter.split_many([text or ""], config=self.config)[0]

    def sentences_many(self, texts: Sequence[str]) -> list[list[str]]:
        texts = [text or "" for text in texts]
        if not texts:
            return []
        return [kept for kept, _ in SentenceSegmenter.split_many(texts, config=self.config)]

    def document_sentences(self, parts: Sequence[str]) -> list[str]:
        return SentenceSegmenter.split_document(list(parts), config=self.config)

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        return self.embedder.encode(texts)

    @staticmethod
    def similarity(sentence_embeddings: np.ndarray, statement_embeddings: np.ndarray) -> np.ndarray:
        return Embedder.similarity_matrix(statement_embeddings, sentence_embeddings).T
