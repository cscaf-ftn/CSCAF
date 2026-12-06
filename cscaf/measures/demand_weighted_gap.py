from __future__ import annotations


class DemandWeightedGap:
    @staticmethod
    def of_role(demand: dict, coverage: dict, statements) -> float | None:
        weight = sum(demand.get(s, 0.0) for s in statements)
        if weight == 0:
            return None
        uncovered = sum(demand.get(s, 0.0) * (1.0 - coverage.get(s, 0.0)) for s in statements)
        return uncovered / weight
