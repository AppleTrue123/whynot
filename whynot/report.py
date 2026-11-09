"""Put it together: resume + job ad (or fallback role) -> report.

The rubric match score is a transparent weighted sum: each criterion's share
and contribution is part of the report, so the number can always be explained.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from . import checks
from .education import LEVEL_RANK
from .extract import LayoutSignals, extract
from .jobad import Rubric, parse_job_ad
from .resume import ResumeProfile, parse_resume
from .roles import ROLES

WEIGHTS = {"Required skills": 40, "Preferred skills": 10, "Experience": 20,
           "Education": 20, "Evidence": 10}


@dataclass
class Criterion:
    name: str
    weight: int
    fraction: float      # 0..1
    note: str

    @property
    def points(self) -> float:
        return round(self.weight * self.fraction, 1)


@dataclass
class Report:
    findings: list[checks.Finding]
    criteria: list[Criterion]
    rubric: Rubric
    profile: ResumeProfile
    layout: LayoutSignals
    extracted_text: str = field(repr=False, default="")

    @property
    def score(self) -> int:
        return round(sum(c.points for c in self.criteria))


def _ratio(have: int, total: int) -> float:
    return 1.0 if total == 0 else have / total


def score_criteria(p: ResumeProfile, r: Rubric) -> list[Criterion]:
    singles_missing, groups_missing = checks.missing_required(p, r)
    req_total = len(r.required) + len(r.required_any)
    req_have = req_total - len(singles_missing) - len(groups_missing)
    pref_have = sum(1 for s in r.preferred if s in p.skills)

    if r.min_years:
        exp = min(1.0, p.experience_months / (r.min_years * 12))
        exp_note = f"{p.experience_months} of {r.min_years * 12:g} months asked for"
    else:
        exp, exp_note = 1.0, "No minimum stated"

    level_ok = (not r.degree_level or
                (p.degree_level is not None and LEVEL_RANK[p.degree_level] >= LEVEL_RANK[r.degree_level]))
    if not r.degree_fields:
        field_score = 1.0
    elif set(r.degree_fields) & set(p.degree_fields):
        field_score = 1.0
    else:
        field_score = 0.5 if r.related_field_ok else 0.0
    edu = 0.5 * level_ok + 0.5 * field_score
    edu_note = ("Level met" if level_ok else "Level not met") + ", " + (
        "field matches" if field_score == 1 else "related field" if field_score else "field differs")

    evidence = 0.5 * p.has_projects + 0.5 * p.has_experience
    ev_note = ", ".join(x for x, ok in (("projects", p.has_projects), ("experience", p.has_experience)) if ok) or "none found"

    return [
        Criterion("Required skills", WEIGHTS["Required skills"], _ratio(req_have, req_total),
                  f"{req_have} of {req_total} found"),
        Criterion("Preferred skills", WEIGHTS["Preferred skills"], _ratio(pref_have, len(r.preferred)),
                  f"{pref_have} of {len(r.preferred)} found"),
        Criterion("Experience", WEIGHTS["Experience"], exp, exp_note),
        Criterion("Education", WEIGHTS["Education"], edu, edu_note),
        Criterion("Evidence", WEIGHTS["Evidence"], evidence, ev_note.capitalize()),
    ]


def diagnose_text(resume_text: str, *, job_ad: str | None = None, role: str | None = None,
                  layout: LayoutSignals | None = None, today: date | None = None) -> Report:
    if job_ad and job_ad.strip():
        rubric = parse_job_ad(job_ad)
    elif role in ROLES:
        rubric = parse_job_ad(ROLES[role], source=f'typical "{role}" ad')
    else:
        raise ValueError("Provide a job ad or choose a typical role.")
    layout = layout or LayoutSignals(char_count=len(resume_text))
    profile = parse_resume(resume_text, today=today)
    return Report(
        findings=checks.run_all(profile, rubric, layout),
        criteria=score_criteria(profile, rubric),
        rubric=rubric,
        profile=profile,
        layout=layout,
        extracted_text=resume_text,
    )


def diagnose_file(data: bytes, filename: str, *, job_ad: str | None = None,
                  role: str | None = None, today: date | None = None) -> Report:
    text, layout = extract(data, filename)
    return diagnose_text(text, job_ad=job_ad, role=role, layout=layout, today=today)
