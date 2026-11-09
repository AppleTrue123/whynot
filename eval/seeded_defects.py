"""Seeded-defect evaluation.

Real rejection reasons are never published, so we create rejections with a
known cause: start from a resume that matches its job ad well, inject exactly
one defect, and check whether WhyNot ranks that defect first (top-1) or in its
top 3. A keyword-matching baseline (like common resume checkers) is scored the
same way.

Run:  python -m eval.seeded_defects
Add more resume/ad pairs to PAIRS (e.g. from the filtered Kaggle corpus) for
results that mean something; two pairs only show the method works.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Callable, Iterator

from whynot import diagnose_file, diagnose_text
from whynot.jobad import Rubric, parse_job_ad
from whynot.resume import _RANGE, EMAIL, split_sections
from whynot.skills import SKILLS, _alias_pattern

from .pdfgen import text_to_pdf

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
TODAY = date(2025, 12, 1)   # fixed, so results are reproducible

PAIRS = [
    ("resume_data_analyst.txt", "job_ad_data_analyst.txt"),
    ("resume_software_dev.txt", "job_ad_software_dev.txt"),
]


@dataclass
class Case:
    defect: str
    expected: str          # finding key that should come first
    resume: str
    pdf_columns: int = 0   # 0 = analyse as text; 1 or 2 = render to PDF first


# ------------------------------------------------------------- defects

def _remove_skill(text: str, skill: str) -> str:
    for alias in SKILLS[skill]:
        text = _alias_pattern(alias).sub("", text)
    return text


def remove_required_skill(text: str, r: Rubric) -> Iterator[Case]:
    for skill in sorted(r.required):
        new = _remove_skill(text, skill)
        if new != text:
            yield Case(f"remove required skill", "missing_required", new)


def abbreviate_skill(text: str, r: Rubric) -> Iterator[Case]:
    for skill, ad_form in sorted(r.all_skills().items()):
        # Only spellings that don't contain the ad's wording ("Microsoft Excel" still contains "Excel").
        others = [a for a in SKILLS[skill] if ad_form.lower() not in a.lower()]
        if not others:
            continue
        pattern = _alias_pattern(ad_form)
        if pattern.search(text):
            # Replace every spelling with one the ad doesn't use.
            new = text
            for alias in SKILLS[skill]:
                new = _alias_pattern(alias).sub(others[0], new)
            yield Case("reword skill differently from ad", "wording", new)


def _replace_section(text: str, name: str, new_body: str | None) -> str:
    """Rewrite one section. new_body=None deletes the section and its heading."""
    out, current, skipping = [], None, False
    from whynot.resume import _heading
    for line in text.splitlines():
        h = _heading(line)
        if h:
            current = h
            skipping = h == name and new_body is None
            if skipping:
                continue
            out.append(line)
            if h == name:
                out.append(new_body)
                skipping = True
            continue
        if not skipping:
            out.append(line)
    return "\n".join(out)


def remove_projects(text: str, r: Rubric) -> Iterator[Case]:
    if split_sections(text).get("projects") and split_sections(text).get("experience"):
        yield Case("remove projects section", "no_projects", _replace_section(text, "projects", None))


def shorten_experience(text: str, r: Rubric) -> Iterator[Case]:
    exp = split_sections(text).get("experience")
    if not r.min_years or not exp:
        return
    short = _RANGE.sub("Jun 2024 - Jul 2024", exp)
    if short != exp:
        yield Case("shorten experience", "experience", text.replace(exp, short))


def change_degree_field(text: str, r: Rubric) -> Iterator[Case]:
    edu = split_sections(text).get("education")
    if not edu or not r.degree_fields:
        return
    new_edu = re.sub(r"(Computer Science|Software Engineering|Information Technology|Data Science|"
                     r"Computer Applications?|\bCSE\b|\bMCA\b|\bBCA\b)", "Business Administration", edu)
    if new_edu != edu:
        yield Case("change degree field", "education_field", text.replace(edu, new_edu))


def remove_email(text: str, r: Rubric) -> Iterator[Case]:
    if EMAIL.search(text):
        yield Case("remove email", "missing_email", EMAIL.sub("", text))


def two_column_pdf(text: str, r: Rubric) -> Iterator[Case]:
    yield Case("two-column PDF layout", "layout_columns", text, pdf_columns=2)


DEFECTS: list[Callable[[str, Rubric], Iterator[Case]]] = [
    remove_required_skill, abbreviate_skill, remove_projects, shorten_experience,
    change_degree_field, remove_email, two_column_pdf,
]


# ------------------------------------------------------------- systems

def whynot_keys(case: Case, ad: str) -> list[str]:
    if case.pdf_columns:
        rep = diagnose_file(text_to_pdf(case.resume, case.pdf_columns), "resume.pdf", job_ad=ad, today=TODAY)
    else:
        rep = diagnose_text(case.resume, job_ad=ad, today=TODAY)
    return [f.key for f in rep.findings if f.confidence != "outside"]


def baseline_keys(case: Case, ad: str) -> list[str]:
    """Keyword checker: reports only ad keywords missing from the resume by exact text match."""
    r = parse_job_ad(ad)
    text = case.resume.lower()
    keys = []
    if any(form.lower() not in text for form in r.required.values()):
        keys.append("missing_required")
    if any(form.lower() not in text for form in r.preferred.values()):
        keys.append("missing_preferred")
    return keys


# ------------------------------------------------------------- run

def run() -> str:
    pairs = [((SAMPLES / r).read_text(encoding="utf-8"), (SAMPLES / a).read_text(encoding="utf-8"))
             for r, a in PAIRS]
    return evaluate(pairs)


def evaluate(pairs: list[tuple[str, str]]) -> str:
    """Seeded-defect results as a markdown table, for (resume text, job ad text) pairs."""
    hits = defaultdict(lambda: {"n": 0, "top1": 0, "top3": 0, "base1": 0})
    clean_alarms, clean_total = 0, 0
    for text, ad in pairs:
        rubric = parse_job_ad(ad)

        # Control: the untouched resume (as text and as a 1-column PDF) should raise no "likely" reason.
        for case in (Case("clean", "", text), Case("clean", "", text, pdf_columns=1)):
            clean_total += 1
            rep = (diagnose_file(text_to_pdf(text, 1), "r.pdf", job_ad=ad, today=TODAY) if case.pdf_columns
                   else diagnose_text(text, job_ad=ad, today=TODAY))
            clean_alarms += any(f.confidence == "likely" for f in rep.findings)

        for make in DEFECTS:
            for case in make(text, rubric):
                keys = whynot_keys(case, ad)
                base = baseline_keys(case, ad)
                h = hits[case.defect]
                h["n"] += 1
                h["top1"] += keys[:1] == [case.expected]
                h["top3"] += case.expected in keys[:3]
                h["base1"] += base[:1] == [case.expected]

    def pct(a: int, b: int) -> str:
        return f"{100 * a / b:.0f}%" if b else "-"

    rows = ["| Defect | Cases | WhyNot top-1 | WhyNot top-3 | Keyword baseline top-1 |",
            "|---|---|---|---|---|"]
    tot = {"n": 0, "top1": 0, "top3": 0, "base1": 0}
    for defect, h in hits.items():
        rows.append(f"| {defect} | {h['n']} | {pct(h['top1'], h['n'])} | {pct(h['top3'], h['n'])} | {pct(h['base1'], h['n'])} |")
        for k in tot:
            tot[k] += h[k]
    rows.append(f"| **All** | {tot['n']} | {pct(tot['top1'], tot['n'])} | {pct(tot['top3'], tot['n'])} | {pct(tot['base1'], tot['n'])} |")
    rows.append("")
    rows.append(f"Clean resumes with a false \"likely\" reason: {clean_alarms} of {clean_total}")
    return "\n".join(rows)


if __name__ == "__main__":
    print(run())
