from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping


class RoleMapping(Mapping):
    def __init__(self, rows):
        mapping = defaultdict(list)
        for rf_id, role, role_name, subsection, statement in rows:
            mapping[rf_id].append({"role": role, "role_name": role_name, "subsection": subsection,
                                   "statement": statement})
        self._mapping = dict(mapping)

    @classmethod
    def read(cls, storage) -> "RoleMapping":
        rows = storage.framework.item_roles()
        if not rows:
            raise ValueError("the item-role mapping is empty; load the reference framework first")
        return cls(rows)

    def __getitem__(self, rf_id):
        return self._mapping[rf_id]

    def __iter__(self):
        return iter(self._mapping)

    def __len__(self):
        return len(self._mapping)

    def statements_per_role(self) -> dict:
        per_role = defaultdict(set)
        for rf_id, roles in self._mapping.items():
            for role in roles:
                per_role[role["role"]].add(rf_id)
        return dict(per_role)

    def role_names(self) -> dict:
        return {entry["role"]: entry["role_name"] for entries in self._mapping.values() for entry in entries}
