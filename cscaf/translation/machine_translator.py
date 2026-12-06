from __future__ import annotations

import abc
import os
from pathlib import Path


class MachineTranslator(abc.ABC):
    name: str = "machine translation"
    max_texts: int = 50
    max_characters: int = 30_000
    monthly_characters: int | None = None
    characters_per_minute: int | None = None

    @abc.abstractmethod
    def translate(self, texts: list[str]) -> list[str]:
        pass

    def usage(self) -> dict | None:
        return None

    def check(self) -> str:
        return self.translate(["Test"])[0]

    @staticmethod
    def read_credential(environment_variable: str, *paths: Path, required: bool = True) -> str | None:
        value = os.environ.get(environment_variable)
        if value:
            return value.strip()
        for path in paths:
            if path.is_file():
                return path.read_text(encoding="utf-8").strip()
        if not required:
            return None
        names = " or ".join(str(path) for path in paths)
        raise SystemExit(f"No credential: set {environment_variable} or put it in {names}")
