"""Parse extracted resume text into a profile: sections, skills, education, dated experience."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from . import education
from .skills import find_skills

SECTION_HEADINGS: dict[str, tuple[str, ...]] = {
    "summary": ("summary", "profile", "about me", "objective", "career objective",
                "professional summary", "personal profile"),
    "education": ("education", "academic background", "academic qualifications",
                  "education background", "educational background"),
    "experience": ("experience", "work experience", "professional experience", "employment",
                   "employment history", "work history", "internship", "internships",
                   "internship experience", "industrial training", "relevant experience"),
    "projects": ("projects", "academic projects", "personal projects", "project experience",
                 "key projects", "selected projects", "side projects", "final year project"),
    "skills": ("skills", "technical skills", "core skills", "skills and tools", "key skills",
               "technologies", "tools", "skills and technologies", "technical expertise"),
    "certifications": ("certifications", "certificates", "certification",
                       "licenses and certifications", "licences and certifications", "courses"),
    "activities": ("activities", "extracurricular activities", "co-curricular activities",
                   "leadership", "volunteering", "volunteer experience", "achievements",
                   "awards", "honours", "honors", "awards and achievements"),
    "other": ("languages", "references", "interests", "hobbies", "contact", "referees",
              "additional information"),
}
_HEADING_LOOKUP = {h: name for name, heads in SECTION_HEADINGS.items() for h in heads}

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"(?:\+?\d[\d\s\-()]{7,}\d)")

_MONTH = (r"jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|"
          r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?")
_DATE = rf"(?:(?:{_MONTH})\.?\s+\d{{4}}|\d{{1,2}}/\d{{4}}|\d{{4}})"
_RANGE = re.compile(
    rf"({_DATE})\s*(?:-|–|—|to|until)\s*({_DATE}|present|current|now|ongoing|today|till date|to date|till now)", re.I)
_ONGOING = ("present", "current", "now", "ongoing", "today", "till date", "to date", "till now")
_MONTH_NUM = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


@dataclass
class ResumeProfile:
    text: str
    sections: dict[str, str] = field(default_factory=dict)
    skills: dict[str, list[str]] = field(default_factory=dict)
    email: str | None = None
    phone: str | None = None
    degree_level: str | None = None
    degree_fields: list[str] = field(default_factory=list)
    experience_months: int = 0
    word_count: int = 0

    @property
    def has_projects(self) -> bool:
        return bool(self.sections.get("projects", "").strip())

    @property
    def has_experience(self) -> bool:
        return bool(self.sections.get("experience", "").strip())


def _heading(line: str) -> str | None:
    clean = re.sub(r"[^\w\s&/-]", "", line).strip().lower().replace("&", "and")
    clean = re.sub(r"\s+", " ", clean)
    return _HEADING_LOOKUP.get(clean)


def split_sections(text: str) -> dict[str, str]:
    sections: dict[str, list[str]] = {"header": []}
    current = "header"
    for line in text.splitlines():
        name = _heading(line)
        if name:
            current = name
            sections.setdefault(current, [])
            continue
        sections.setdefault(current, []).append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items()}


def _parse_date(s: str, *, is_end: bool, today: date) -> tuple[int, int] | None:
    s = re.sub(r"\s+", " ", s.strip().lower().rstrip("."))
    if s in _ONGOING:
        return today.year, today.month
    m = re.match(rf"({_MONTH})\.?\s+(\d{{4}})", s, re.I)
    if m:
        return int(m.group(2)), _MONTH_NUM[m.group(1)[:3]]
    m = re.match(r"(\d{1,2})/(\d{4})", s)
    if m and 1 <= int(m.group(1)) <= 12:
        return int(m.group(2)), int(m.group(1))
    m = re.match(r"(\d{4})$", s)
    if m:
        # Year only: assume mid-year so "2023 - 2024" counts as about a year.
        return int(m.group(1)), 6
    return None


def experience_months(text: str, today: date) -> int:
    """Total months covered by date ranges in text, overlapping ranges merged."""
    spans = []
    for m in _RANGE.finditer(text):
        start = _parse_date(m.group(1), is_end=False, today=today)
        end = _parse_date(m.group(2), is_end=True, today=today)
        if not start or not end:
            continue
        a, b = start[0] * 12 + start[1], end[0] * 12 + end[1]
        if b < a or b - a > 600:
            continue
        spans.append((a, b))
    spans.sort()
    total, cur = 0, None
    for a, b in spans:
        if cur and a <= cur[1] + 1:
            cur = (cur[0], max(cur[1], b))
        else:
            if cur:
                total += cur[1] - cur[0] + 1
            cur = (a, b)
    if cur:
        total += cur[1] - cur[0] + 1
    return total


def without_name_line(text: str) -> str:
    """Drop the candidate's name line so it can never count as a skill or as
    words. Names like "Arun R" or "Go Jia Hui" would otherwise read as the R
    and Go languages (found by the name-swap audit)."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        s = line.strip()
        if not s:
            continue
        looks_like_name = (len(s.split()) <= 6 and not re.search(r"[\d@|,:;]", s) and not _heading(s))
        return "\n".join(lines[:i] + lines[i + 1:]) if looks_like_name else text
    return text


def parse_resume(text: str, today: date | None = None) -> ResumeProfile:
    today = today or date.today()
    content = without_name_line(text)
    sections = split_sections(text)
    edu_text = sections.get("education") or "\n".join(
        l for l in text.splitlines() if education.EDU_CONTEXT.search(l))
    email = EMAIL.search(text)
    # At least 9 digits, so a date range like "2023 - 2024" isn't taken as a phone number.
    phone = next((m for m in PHONE.finditer(text) if sum(c.isdigit() for c in m.group(0)) >= 9), None)
    return ResumeProfile(
        text=text,
        sections=sections,
        skills=find_skills(content),
        email=email.group(0) if email else None,
        phone=phone.group(0).strip() if phone else None,
        degree_level=education.highest(education.levels_in(edu_text)),
        degree_fields=education.fields_in(edu_text),
        experience_months=experience_months(sections.get("experience", ""), today),
        word_count=len(content.split()),
    )
