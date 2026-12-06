from __future__ import annotations

import re
from collections import defaultdict


class DuplicateCourses:
    _WHITESPACE = re.compile(r"\s+")

    @classmethod
    def find(cls, courses: list[dict]) -> list[dict]:
        by_name = defaultdict(list)
        for position, course in enumerate(courses):
            by_name[cls._normalise(course.get("name", ""))].append(position)
        groups = []
        for name, positions in by_name.items():
            if len(positions) < 2:
                continue
            texts = [cls._normalise(courses[position].get("text", "")) for position in positions]
            groups.append({"name": courses[positions[0]].get("name", ""), "positions": positions,
                           "identical_text": len(set(texts)) == 1,
                           "lengths": [len(courses[position].get("text", "") or "") for position in positions]})
        return sorted(groups, key=lambda group: group["positions"][0])

    @classmethod
    def drop(cls, document: dict) -> tuple[dict, dict]:
        courses = document.get("courses", [])
        dropped, kept_apart = [], []
        remove = set()
        for group in cls.find(courses):
            if group["identical_text"]:
                for position in group["positions"][1:]:
                    remove.add(position)
                    dropped.append({"name": group["name"], "position": position})
            else:
                kept_apart.append({"name": group["name"], "positions": group["positions"],
                                   "lengths": group["lengths"]})
        if not remove and not kept_apart:
            return document, {"dropped": [], "same_name_other_text": []}
        cleaned = {**document, "courses": [course for position, course in enumerate(courses)
                                           if position not in remove]}
        return cleaned, {"dropped": dropped, "same_name_other_text": kept_apart}

    @classmethod
    def _normalise(cls, text: str) -> str:
        return cls._WHITESPACE.sub(" ", (text or "").strip()).casefold()
