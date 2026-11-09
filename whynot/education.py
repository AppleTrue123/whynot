"""Degree level and field-of-study detection, shared by the job-ad and resume parsers."""

from __future__ import annotations

import re

LEVEL_RANK = {"diploma": 1, "bachelor": 2, "master": 3, "phd": 4}
LEVEL_LABEL = {"diploma": "Diploma", "bachelor": "Bachelor's degree",
               "master": "Master's degree", "phd": "PhD"}

_LEVEL_PATTERNS = {
    "phd": re.compile(r"\bph\.?\s?d\b|\bdoctorate\b|\bdoctor of philosophy\b", re.I),
    "master": re.compile(
        r"\bmasters?\b|\bmaster's\b|\bm\.?\s?sc\b|\bmba\b|\bm\.?\s?eng\b|\bm\.?\s?tech\b|\bmca\b|\bm\.s\b", re.I),
    "bachelor": re.compile(
        r"\bbachelor|\bb\.?\s?sc\b|\bb\.?\s?eng\b|\bb\.?\s?tech\b|\bbcs\b|\bbca\b|\bbba\b|\bb\.s\b|"
        r"(?-i:\bBS\b)|\bb\.e\b|(?-i:\bBE\b)|\bdegree\b|\bundergraduate\b|\bhonou?rs\b|\(hons\)", re.I),
    "diploma": re.compile(r"\bdiploma\b|\bassociate (?:degree|of)\b", re.I),
}

# Removed before matching: secondary-school certificates aren't tertiary
# qualifications, and an associate degree is diploma-level, not a bachelor's.
_NOT_TERTIARY = re.compile(r"high school diploma|secondary school|\bssc\b|\bhsc\b|\bspm\b|\bstpm\b", re.I)
_ASSOCIATE = re.compile(r"\bassociate (?:degree|of [a-z ]+)", re.I)

FIELDS: dict[str, list[str]] = {
    "Computer Science": [r"computer science", r"computing", r"computer applications?",
                         r"(?-i:\bCSE\b)", r"(?-i:\bBCA\b)", r"(?-i:\bMCA\b)"],
    "Information Technology": [r"information technology", r"(?-i:\bIT\b)"],
    "Software Engineering": [r"software engineering", r"software development"],
    "Computer Engineering": [r"computer engineering"],
    "Data Science": [r"data science", r"data analytics"],
    "Information Systems": [r"information systems?"],
    "Artificial Intelligence": [r"artificial intelligence"],
    "Cybersecurity": [r"cyber\s?security", r"information security"],
    "Mathematics": [r"mathematics", r"\bmaths?\b", r"applied math"],
    "Statistics": [r"\bstatistics\b"],
    "Electrical / Electronic Engineering": [r"electrical", r"electronics?\b", r"(?-i:\bEEE\b)", r"(?-i:\bECE\b)"],
    "Business": [r"business administration", r"\bbusiness\b", r"accounting", r"finance", r"economics"],
}

_FIELD_PATTERNS = {name: re.compile("|".join(pats), re.I) for name, pats in FIELDS.items()}

_RELATED = re.compile(r"related (?:field|discipline|area)|or equivalent|equivalent (?:qualification|experience)|any (?:field|discipline)", re.I)

# Lines that are plausibly about a qualification (not e.g. "IT support").
EDU_CONTEXT = re.compile(
    r"degree|diploma|bachelor|master|ph\.?\s?d|graduat|b\.?\s?sc|b\.?\s?eng|b\.?\s?tech|bcs|bca|bba|"
    r"\(hons\)|honou?rs|university|college|major|qualification", re.I)


def levels_in(text: str) -> list[str]:
    text = _NOT_TERTIARY.sub(" ", text)
    found = ["diploma"] if _ASSOCIATE.search(text) else []
    text = _ASSOCIATE.sub(" ", text)
    found += [lvl for lvl, pat in _LEVEL_PATTERNS.items() if pat.search(text) and lvl not in found]
    return found


def fields_in(text: str) -> list[str]:
    return [name for name, pat in _FIELD_PATTERNS.items() if pat.search(text)]


def related_field_ok(text: str) -> bool:
    return bool(_RELATED.search(text))


def lowest(levels: list[str]) -> str | None:
    return min(levels, key=LEVEL_RANK.__getitem__) if levels else None


def highest(levels: list[str]) -> str | None:
    return max(levels, key=LEVEL_RANK.__getitem__) if levels else None
