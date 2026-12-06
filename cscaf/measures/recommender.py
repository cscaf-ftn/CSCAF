from __future__ import annotations

from cscaf.measures.recommendation import Recommendation
from cscaf.measures.recommended_statement import RecommendedStatement


class Recommender:
    SKILLS = "skills"
    KNOWLEDGE = "knowledge"
    PER_SUBSECTION = 2

    def __init__(self, study, per_subsection: int = PER_SUBSECTION):
        self.tau = study.tau
        self.per_subsection = per_subsection

    def recommend(self, items: dict, mapping, role: str, curriculum_key: str = "",
                  matches: dict | None = None) -> Recommendation:
        threshold = self.tau
        own: list[tuple[int, str, str]] = []
        role_name = ""
        for rf_id, roles in mapping.items():
            for entry in roles:
                if entry["role"] == role:
                    role_name = entry["role_name"]
                    own.append((rf_id, entry["subsection"], entry["statement"]))
        if not own:
            raise ValueError(f"role {role!r} is not in the item-role mapping")

        below: dict[str, list[RecommendedStatement]] = {self.SKILLS: [], self.KNOWLEDGE: []}
        for rf_id, subsection, statement in own:
            similarity = items.get(rf_id, {}).get("similarity")
            if similarity is None or similarity >= threshold:
                continue
            match = (matches or {}).get(rf_id) or {}
            below.setdefault(subsection, []).append(RecommendedStatement(
                rf_sentence_id=rf_id, statement=statement, subsection=subsection,
                similarity=float(similarity), distance_to_tau=float(threshold - similarity),
                closest_sentence=match.get("sentence"), closest_course=match.get("course")))

        chosen: list[RecommendedStatement] = []
        for name in (self.SKILLS, self.KNOWLEDGE):
            ordered = sorted(below.get(name, []), key=lambda s: (-s.similarity, s.rf_sentence_id))
            chosen += ordered[:self.per_subsection]

        return Recommendation(
            curriculum_key=curriculum_key, role=role, role_name=role_name, tau=threshold,
            statements=chosen, fully_covered=not chosen,
            statements_below_tau={name: len(below.get(name, [])) for name in (self.SKILLS, self.KNOWLEDGE)})

    @staticmethod
    def best_matches(storage, run_id: str, curriculum_key: str) -> dict:
        rows = storage.similarities.curriculum_best_match_sentences(run_id)
        if rows is None:
            raise Exception("Error reading the curriculum best matches")
        return {row[0]: {"sentence": row[3], "course": row[6], "similarity": float(row[4])}
                for row in rows if row[5] == curriculum_key}
