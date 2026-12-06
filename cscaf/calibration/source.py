from enum import StrEnum


class Source(StrEnum):
    CURRICULUM = "curriculum"
    JOB_ADVERTISEMENT = "job_advertisement"

    @classmethod
    def position(cls, value: str) -> int:
        return list(cls).index(cls(value))
