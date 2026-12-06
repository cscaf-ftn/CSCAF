from __future__ import annotations

from collections import defaultdict

import numpy as np
from scipy.stats import mannwhitneyu

from cscaf.measures.curriculum_coverage import CurriculumCoverage
from cscaf.measures.role_mapping import RoleMapping


class KnownGroups:
    def __init__(self, study, storage):
        self.study = study
        self.storage = storage
        self.settings = study.config["known_groups"]

    @staticmethod
    def matches(text: str, needles: list[str]) -> bool:
        lowered = (text or "").lower()
        return any(needle in lowered for needle in needles)

    @staticmethod
    def _effect(selected: np.ndarray, rest: np.ndarray) -> tuple[float, float]:
        if len(selected) < 2 or len(rest) < 2:
            return float("nan"), float("nan")
        result = mannwhitneyu(selected, rest, alternative="greater")
        effect = 2 * result.statistic / (len(selected) * len(rest)) - 1
        return float(result.pvalue), float(effect)

    def advertisements(self, titles: dict, rows: list | None = None) -> list[dict]:
        threshold = self.study.tau
        per_role = RoleMapping.read(self.storage).statements_per_role()

        if rows is None:
            loaded = self.storage.similarities.advertisement_item_scores(self.study.run_id, None, None, None)
            if loaded is None:
                raise Exception("Error reading the job advertisement item scores")
            _, rows = loaded
        covered = defaultdict(set)
        for advertisement_id, rf_id, score in rows:
            if score >= threshold:
                covered[advertisement_id].add(int(rf_id))

        def share(advertisement_ids, role):
            statements = per_role[role]
            return np.array([len(covered.get(a, set()) & statements) / len(statements)
                             for a in advertisement_ids], dtype=float)

        report = []
        for role, needles in self.settings["advertisement_titles"].items():
            inside = [a for a, title in titles.items() if self.matches(title, needles)]
            outside = [a for a in titles if a not in set(inside)]
            entry = {"role": role, "keywords": needles, "advertisements": len(inside)}
            if len(inside) < self.settings["minimum_group"]:
                entry["enough"] = False
                report.append(entry)
                continue
            mine, others = share(inside, role), share(outside, role)
            ranking = sorted(per_role, key=lambda other: -share(inside, other).mean())
            p_value, effect = self._effect(mine, others)
            entry.update({"enough": True, "inside": float(mine.mean()), "outside": float(others.mean()),
                          "ratio": float(mine.mean() / others.mean()) if others.mean() else float("inf"),
                          "rank_of_role": ranking.index(role) + 1, "strongest_role": ranking[0],
                          "p_value": p_value, "effect_size": effect})
            report.append(entry)
        return report

    def curricula(self, courses: dict) -> list[dict]:
        mapping = RoleMapping.read(self.storage)
        coverage = CurriculumCoverage(self.study, self.storage).statements(None)
        per_curriculum = {key: CurriculumCoverage.roles(entry["items"], mapping) for key, entry in coverage.items()}

        report = []
        for role, needles in self.settings["course_names"].items():
            inside = [key for key in per_curriculum
                      if any(self.matches(name, needles) for name in courses.get(key, []))]
            outside = [key for key in per_curriculum if key not in set(inside)]
            entry = {"role": role, "keywords": needles, "with_course": len(inside),
                     "without_course": len(outside)}
            if not inside or not outside:
                entry["enough"] = False
                report.append(entry)
                continue
            mine = np.array([per_curriculum[key][role]["coverage"] for key in inside])
            others = np.array([per_curriculum[key][role]["coverage"] for key in outside])
            p_value, effect = self._effect(mine, others)
            entry.update({"enough": True, "inside": float(mine.mean()), "outside": float(others.mean()),
                          "ratio": float(mine.mean() / others.mean()) if others.mean() else float("inf"),
                          "p_value": p_value, "effect_size": effect})
            report.append(entry)
        return report

    def curricula_without_defining_courses(self, courses: dict, course_rows: list) -> list[dict]:
        tau = self.study.tau
        per_role = RoleMapping.read(self.storage).statements_per_role()
        best = defaultdict(lambda: defaultdict(list))
        for key, _, name, rf_id, score in course_rows:
            best[key][int(rf_id)].append((name, score))

        def coverage(key, role, leave_out):
            statements = per_role[role]
            covered = sum(1 for s in statements
                          if any(score >= tau for name, score in best[key].get(s, [])
                                 if not (leave_out and self.matches(name, leave_out))))
            return covered / len(statements)

        report = []
        keys = sorted(best)
        for role, needles in self.settings["course_names"].items():
            inside = [key for key in keys if any(self.matches(name, needles) for name in courses.get(key, []))]
            outside = [key for key in keys if key not in set(inside)]
            entry = {"role": role, "keywords": needles, "with_course": len(inside), "without_course": len(outside)}
            if not inside or not outside:
                entry["enough"] = False
                report.append(entry)
                continue
            mine = np.array([coverage(key, role, needles) for key in inside])
            others = np.array([coverage(key, role, None) for key in outside])
            p_value, effect = self._effect(mine, others)
            entry.update({"enough": True, "inside": float(mine.mean()), "outside": float(others.mean()),
                          "p_value": p_value, "effect_size": effect})
            report.append(entry)
        return report

    @staticmethod
    def summary(advertisements: list[dict], curricula: list[dict], alpha: float = 0.05) -> dict:
        ads = [entry for entry in advertisements if entry.get("enough")]
        programmes = [entry for entry in curricula if entry.get("enough")]
        higher = sum(1 for entry in ads if entry["inside"] > entry["outside"])
        first = sum(1 for entry in ads if entry["rank_of_role"] == 1)
        direction = sum(1 for entry in programmes if entry["inside"] > entry["outside"])
        significant = sum(1 for entry in programmes if entry["p_value"] < alpha)
        return {"advertisement_groups": len(ads), "advertisement_higher": higher,
                "advertisement_role_first": first, "curriculum_groups": len(programmes),
                "curriculum_direction": direction, "curriculum_significant": significant,
                "passes": higher == len(ads) and first > len(ads) / 2
                          and direction > len(programmes) / 2 and significant >= 3}
