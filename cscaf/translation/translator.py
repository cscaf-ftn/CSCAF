from __future__ import annotations

from pathlib import Path

from cscaf.text.language_check import LanguageCheck
from cscaf.translation.azure_translator import AzureTranslator
from cscaf.translation.machine_translator import MachineTranslator


class Translator:
    def __init__(self, service: MachineTranslator):
        self.service = service

    @classmethod
    def azure(cls, credentials_folder: Path) -> "Translator":
        return cls(AzureTranslator.from_files(Path(credentials_folder)))

    def translate(self, text: str, source: str | None = None) -> str:
        lines = (text or "").split("\n")
        flagged = LanguageCheck.non_english_lines(text)
        by_language: dict[str, list[int]] = {}
        for number, language, _ in flagged:
            by_language.setdefault(source or language, []).append(number - 1)
        for language, indexes in by_language.items():
            translated = self.service.translate([lines[i] for i in indexes], source=language)
            for i, new in zip(indexes, translated):
                lines[i] = new
        return "\n".join(lines)
