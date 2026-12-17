from __future__ import annotations


class RepeatedDescriptions:
    @staticmethod
    def group_key(company: str | None, description: str | None) -> tuple[str, str]:
        return " ".join((company or "").split()), description or ""

    @classmethod
    def representatives(cls, rows: list[tuple]) -> set[int]:
        chosen = {}
        for ad_id, company, description, date_posted in rows:
            key = cls.group_key(company, description)
            rank = (date_posted is None, date_posted or "", ad_id)
            if key not in chosen or rank < chosen[key][0]:
                chosen[key] = (rank, ad_id)
        return {ad_id for _, ad_id in chosen.values()}

    @classmethod
    def repeated_count(cls, rows: list[tuple]) -> int:
        counts = {}
        for _, company, description, _ in rows:
            key = cls.group_key(company, description)
            counts[key] = counts.get(key, 0) + 1
        return sum(n for n in counts.values() if n > 1)
