from __future__ import annotations

import abc


class ReferenceFramework(abc.ABC):
    SUBSECTIONS: tuple[tuple[str, str], ...] = (("skills", "key_skills"), ("knowledge", "key_knowledge"))

    @abc.abstractmethod
    def _read(self) -> list[dict]:
        pass

    @abc.abstractmethod
    def short_name(self, title: str) -> str:
        pass

    @abc.abstractmethod
    def _check(self, profiles: list[dict]) -> None:
        pass

    def profiles(self) -> list[dict]:
        profiles = self._read()
        self._check(profiles)
        return profiles
