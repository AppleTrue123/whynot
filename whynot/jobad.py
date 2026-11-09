"""Turn a pasted job ad into an explicit, inspectable rubric."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import education
from .skills import find_skills

_PREFERRED_HEAD = ("preferred", "nice to have", "nice-to-have", "bonus", "good to have",
                   "plus", "advantage", "desirable", "would be great")
_REQUIRED_HEAD = ("requirement", "qualification", "must have", "must-have", "what you need",
                  "what we're looking for", "what we are looking for", "you have",
                  "you should have", "about you", "who you are", "skills", "essential")
_OTHER_HEAD = ("responsibilit", "what you'll do", "what you will do", "the role", "duties",
               "job description", "about us", "about the company", "benefits", "what we offer",
               "perks", "why join")

_INLINE_PREFERRED = re.compile(
    r"\bpreferred\b|\bpreferably\b|is a plus|are a plus|\bplus\b|an advantage|advantageous|"
    r"nice to have|nice-to-have|\bbonus\b|good to have|desirable", re.I)

_NO_EXPERIENCE = re.compile(
    r"no (?:prior |previous |working )?experience (?:is )?(?:required|needed|necessary)|"
    r"fresh graduates? (?:are )?(?:welcome|encouraged)|"
    r"fresh graduates? (?:may|can|are) (?:also )?(?:apply|be considered)", re.I)

_ALTERNATIVES = re.compile(r"\bor\b|\beither\b|\bany of\b|\bone of\b", re.I)

_YEARS = re.compile(
    r"(?:at least|minimum(?: of)?|min\.?)?\s*(\d+(?:\.\d+)?)\s*(?:\+|plus)?\s*"
    r"(?:(?:-|–|to)\s*\d+(?:\.\d+)?\s*)?(years?|yrs?|months?)\b", re.I)


@dataclass
class Rubric:
    required: dict[str, str] = field(default_factory=dict)    # skill -> ad's wording
    # "Java, Python or JavaScript": any one skill of each group satisfies it.
    required_any: list[dict[str, str]] = field(default_factory=list)
    preferred: dict[str, str] = field(default_factory=dict)

    def all_skills(self) -> dict[str, str]:
        out = dict(self.preferred)
        for group in self.required_any:
            out.update(group)
        out.update(self.required)
        return out
    min_years: float | None = None                           # None = not stated
    degree_level: str | None = None
    degree_fields: list[str] = field(default_factory=list)
    related_field_ok: bool = False
    source: str = "job ad"                                    # or a fallback role name


def _heading_kind(line: str) -> str | None:
    """Classify a short line as a section heading, or return None."""
    stripped = line.strip()
    # Bullet points and numbered items are content, never headings.
    if re.match(r"^(?:[-•*–·▪●]|\d+[.)])\s*", stripped):
        return None
    clean = stripped.strip(":#").strip().lower()
    if not clean or len(clean.split()) > 6 or clean.endswith("."):
        return None
    if any(k in clean for k in _PREFERRED_HEAD):
        return "preferred"
    if any(k in clean for k in _OTHER_HEAD):
        return "other"
    if any(k in clean for k in _REQUIRED_HEAD):
        return "required"
    return None


def _min_years(lines: list[str]) -> float | None:
    if any(_NO_EXPERIENCE.search(l) for l in lines):
        return 0.0
    for line in lines:
        if "experience" not in line.lower():
            continue
        for m in _YEARS.finditer(line):
            # Skip "4-year degree" style phrases.
            tail = line[m.end(): m.end() + 12].lower()
            if "degree" in tail or "program" in tail:
                continue
            value = float(m.group(1))
            return round(value / 12, 2) if m.group(2).lower().startswith("month") else value
    return None


def parse_job_ad(text: str, source: str = "job ad") -> Rubric:
    lines = [l for l in (s.strip() for s in text.splitlines()) if l]
    has_headings = any(_heading_kind(l) for l in lines)

    required: dict[str, str] = {}
    required_any: list[dict[str, str]] = []
    preferred: dict[str, str] = {}
    section = None

    # Skills named in the job title ("Full Stack Developer (Python, React)") are must-haves.
    if lines and not _heading_kind(lines[0]) and len(lines[0].split()) <= 12:
        for skill, forms in find_skills(lines[0]).items():
            required.setdefault(skill, forms[0])
        lines_to_scan = lines[1:]
    else:
        lines_to_scan = lines

    for line in lines_to_scan:
        kind = _heading_kind(line)
        if kind:
            section = kind
            # A heading like "Skills: Python, SQL" also carries content.
            if ":" not in line:
                continue
        # Degree lines name fields of study ("Statistics", "Data Science"), not skills.
        if education.levels_in(line):
            continue
        found = find_skills(line)
        if not found:
            continue
        if _INLINE_PREFERRED.search(line) or section == "preferred":
            target = preferred
        elif section == "required" or not has_headings:
            target = required
        else:
            # Skills mentioned only in responsibilities/intro: useful, not must-have.
            target = preferred
        if target is required and len(found) > 1 and _ALTERNATIVES.search(line):
            required_any.append({s: forms[0] for s, forms in found.items()})
            continue
        for skill, forms in found.items():
            target.setdefault(skill, forms[0])

    required_any = [g for g in required_any if not set(g) & set(required)]
    grouped = {s for g in required_any for s in g}
    for skill in list(preferred):
        if skill in required or skill in grouped:
            del preferred[skill]

    edu_lines = [l for l in lines if education.EDU_CONTEXT.search(l)]
    edu_text = "\n".join(edu_lines)
    return Rubric(
        required=required,
        required_any=required_any,
        preferred=preferred,
        min_years=_min_years(lines),
        degree_level=education.lowest(education.levels_in(edu_text)),
        degree_fields=education.fields_in(edu_text),
        related_field_ok=education.related_field_ok(edu_text),
        source=source,
    )
