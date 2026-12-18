"""Remove duplicates: the same job posted on two boards, or posted twice."""
from __future__ import annotations

from difflib import SequenceMatcher

from .extract import Job, _norm


def _score(job: Job) -> int:
    """How complete a record is; the more complete copy wins."""
    return sum(bool(v) for v in (job.title, job.company, job.location, job.pay_min, job.skills, job.url))


def dedupe(jobs: list[Job], title_similarity: float = 0.88) -> tuple[list[Job], int]:
    kept: list[Job] = []
    removed = 0
    for job in jobs:
        dup_index = None
        for i, other in enumerate(kept):
            same_url = job.url and job.url == other.url
            same_company = _norm(job.company) == _norm(other.company) and _norm(job.company)
            similar_title = SequenceMatcher(None, _norm(job.title), _norm(other.title)).ratio() >= title_similarity
            a, b = set(_norm(job.location).split()), set(_norm(other.location).split())
            same_place = not a or not b or bool(a & b)  # "Berlin" matches "Berlin or Remote (EU)"
            if same_url or (same_company and similar_title and same_place):
                dup_index = i
                break
        if dup_index is None:
            kept.append(job)
        else:
            removed += 1
            if _score(job) > _score(kept[dup_index]):
                kept[dup_index] = job
    return kept, removed
