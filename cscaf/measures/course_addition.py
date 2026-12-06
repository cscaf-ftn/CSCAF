from __future__ import annotations

from collections import Counter

from cscaf.measures.coverage_change import CoverageChange


class CourseAddition:
    def __init__(self, study):
        self.tau = study.tau

    @staticmethod
    def role_coverage(scores: dict, mapping, threshold: float) -> dict[str, float]:
        per_role: dict[str, list[int]] = {}
        for rf_id, roles in mapping.items():
            for entry in roles:
                per_role.setdefault(entry["role"], []).append(rf_id)
        return {role: sum(1 for rf_id in items if scores.get(rf_id, -1.0) >= threshold) / len(items)
                for role, items in per_role.items()}

    def change(self, base_scores: dict, added_scores: dict, mapping, curriculum_key: str = "", added: str = "",
               sentences_added: int = 0, target_statements: list[int] | None = None) -> CoverageChange:
        threshold = self.tau
        union = {rf_id: max(base_scores.get(rf_id, -1.0), added_scores.get(rf_id, -1.0))
                 for rf_id in mapping}
        crossed = [rf_id for rf_id in (target_statements or [])
                   if base_scores.get(rf_id, -1.0) < threshold <= union.get(rf_id, -1.0)]
        return CoverageChange(
            curriculum_key=curriculum_key, added=added, tau=threshold,
            sentences_added=sentences_added,
            before=self.role_coverage(base_scores, mapping, threshold),
            after=self.role_coverage(union, mapping, threshold),
            statements_before=sum(1 for rf_id in mapping if base_scores.get(rf_id, -1.0) >= threshold),
            statements_after=sum(1 for rf_id in mapping if union.get(rf_id, -1.0) >= threshold),
            crossed=crossed)

    @staticmethod
    def overlap_ceilings(mapping, role: str) -> dict[str, float]:
        roles_of = {rf_id: [entry["role"] for entry in entries] for rf_id, entries in mapping.items()}
        sizes = Counter(name for names in roles_of.values() for name in names)
        if role not in sizes:
            raise ValueError(f"role {role!r} is not in the item-role mapping")
        shared: Counter = Counter()
        for rf_id, names in roles_of.items():
            if role in names:
                for other in names:
                    if other != role:
                        shared[other] += 1
        ceilings = {other: count / sizes[other] for other, count in shared.items()}
        return dict(sorted(ceilings.items(), key=lambda pair: -pair[1]))

    @classmethod
    def within_ceiling(cls, change: CoverageChange, mapping, role: str) -> dict[str, dict]:
        ceilings = cls.overlap_ceilings(mapping, role)
        return {moved: {"delta": value, "ceiling": ceilings.get(moved, 0.0),
                        "within": value <= ceilings.get(moved, 0.0) + 1e-9}
                for moved, value in change.roles_moved.items() if moved != role}
