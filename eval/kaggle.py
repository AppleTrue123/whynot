"""Load the Kaggle resume-job matching dataset (data/resume_data.csv).

The file holds 344 structured resumes, 339 of them paired with all 28 job ads
and five with only some (9,544 pairs; 4,425 pairs and 342 resumes for IT jobs),
and a `matched_score` (0-1) per pair whose method isn't documented.

How rows are turned into text:
- Resume text is rebuilt from the structured fields under the usual headings
  (SUMMARY, EDUCATION, EXPERIENCE, SKILLS, CERTIFICATIONS, ACTIVITIES).
- The dataset has no names or contact details, so a placeholder contact line is
  added; otherwise every resume would be flagged for a missing email.
- The resume `responsibilities` column is left out: in every row it is an exact
  copy of the job's `responsibilities.1`, not the candidate's own content.
- `address` and `online_links` are left out (personal data, not needed).
- Job ad text is rebuilt as a title, a Requirements section (education,
  experience, skills_required) and a Responsibilities section.
- `age_requirement` is left out: it isn't a resume-quality signal and an
  applicant can't act on it.
"""

from __future__ import annotations

import ast
import csv
from dataclasses import dataclass
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data" / "resume_data.csv"
PLACEHOLDER_CONTACT = "candidate@example.com | +60 12-000 0000"

IT_JOBS = {
    "Senior Software Engineer", "AI Engineer", "Database Administrator (DBA)",
    "System Administrator (Operation & Maintenance of Server, Storage & Service Desk System)",
    "Network Support Engineer", "Machine Learning (ML) Engineer", "Senior iOS Engineer",
    "Executive/ Sr. Executive -IT", "Intern (Generative AI Engineering - 2D/3D Image Generation)",
    "DevOps Engineer", "Data Engineer", "Full Stack Developer (Python,React js)", "Data Science Engineer",
}

_RESUME_FIELDS = ("career_objective", "skills", "educational_institution_name", "degree_names",
                  "passing_years", "educational_results", "major_field_of_studies",
                  "professional_company_names", "start_dates", "end_dates", "related_skils_in_job",
                  "positions", "extra_curricular_activity_types", "extra_curricular_organization_names",
                  "certification_providers", "certification_skills")


@dataclass(frozen=True)
class Pair:
    resume_id: int
    job_title: str
    resume: str
    job_ad: str
    matched_score: float | None


def _list(value: str) -> list:
    value = (value or "").strip()
    if not value:
        return []
    try:
        parsed = ast.literal_eval(value)   # literal_eval only: never executes code
    except (ValueError, SyntaxError):
        return [value]
    return parsed if isinstance(parsed, list) else [parsed]


def _clean(x) -> str:
    s = "" if x is None else str(x).strip()
    return "" if s.upper() in ("N/A", "NONE", "NAN") else s


def _at(items: list, i: int) -> str:
    return _clean(items[i]) if i < len(items) else ""


def resume_text(row: dict) -> str:
    out = [PLACEHOLDER_CONTACT, ""]
    if _clean(row["career_objective"]):
        out += ["SUMMARY", _clean(row["career_objective"]), ""]

    degrees = _list(row["degree_names"])
    if degrees:
        out.append("EDUCATION")
        majors, schools = _list(row["major_field_of_studies"]), _list(row["educational_institution_name"])
        years, results = _list(row["passing_years"]), _list(row["educational_results"])
        for i, degree in enumerate(degrees):
            line = _clean(degree)
            if _at(majors, i):
                line += f" in {_at(majors, i)}"
            if _at(schools, i):
                line += f", {_at(schools, i)}"
            if line:
                out.append(line)
            extra = ", ".join(x for x in (_at(years, i), _at(results, i)) if x)
            if extra:
                out.append(extra)
        out.append("")

    positions = _list(row["positions"])
    if any(_clean(p) for p in positions):
        out.append("EXPERIENCE")
        companies, starts, ends = (_list(row[k]) for k in ("professional_company_names", "start_dates", "end_dates"))
        used = _list(row["related_skils_in_job"])
        for i, pos in enumerate(positions):
            head = ", ".join(x for x in (_clean(pos), _at(companies, i)) if x)
            if head:
                out.append(head)
            if _at(starts, i) and _at(ends, i):
                out.append(f"{_at(starts, i)} - {_at(ends, i)}")
            if i < len(used) and isinstance(used[i], list) and any(_clean(s) for s in used[i]):
                out.append("Skills used: " + ", ".join(_clean(s) for s in used[i] if _clean(s)))
        out.append("")

    skills = [_clean(s) for s in _list(row["skills"]) if _clean(s)]
    if skills:
        out += ["SKILLS", ", ".join(skills), ""]

    certs = [_clean(s) for s in _list(row["certification_skills"]) if _clean(s)]
    if certs:
        providers = _list(row["certification_providers"])
        out.append("CERTIFICATIONS")
        out += [c + (f" ({_at(providers, i)})" if _at(providers, i) else "") for i, c in enumerate(certs)]
        out.append("")

    acts = [_clean(s) for s in _list(row["extra_curricular_activity_types"]) if _clean(s)]
    if acts:
        orgs = _list(row["extra_curricular_organization_names"])
        out.append("ACTIVITIES")
        out += [a + (f", {_at(orgs, i)}" if _at(orgs, i) else "") for i, a in enumerate(acts)]
    return "\n".join(out).strip()


def job_ad_text(row: dict) -> str:
    out = [row["job_position_name"].strip(), "", "Requirements:"]
    if _clean(row["educationaL_requirements"]):
        out.append(f"- {_clean(row['educationaL_requirements'])}")
    if _clean(row["experiencere_requirement"]):
        out.append(f"- {_clean(row['experiencere_requirement'])} of experience")
    if _clean(row["skills_required"]):
        out += [f"- {l.strip()}" for l in row["skills_required"].splitlines() if l.strip()]
    resp = [l.strip() for l in row["responsibilities.1"].splitlines() if l.strip()]
    if resp:
        out += ["", "Responsibilities:"] + [f"- {l}" for l in resp]
    return "\n".join(out)


def load(path: Path = DATA, it_only: bool = True) -> list[Pair]:
    if not path.exists():
        raise FileNotFoundError(f"{path} not found. Download the Kaggle dataset and unzip it into data/.")
    csv.field_size_limit(10**8)
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = [{k.replace("﻿", ""): v for k, v in r.items()} for r in csv.DictReader(f)]
    ids: dict[tuple, int] = {}
    pairs = []
    for row in rows:
        title = row["job_position_name"].strip()
        if it_only and title not in IT_JOBS:
            continue
        key = tuple(row[k] for k in _RESUME_FIELDS)
        rid = ids.setdefault(key, len(ids))
        score = float(row["matched_score"]) if row["matched_score"].strip() else None
        pairs.append(Pair(rid, title, resume_text(row), job_ad_text(row), score))
    return pairs
