"""The rejection-reason checks. Each one is a plain rule over the parsed resume,
the rubric and the layout signals, so every finding can be traced to its cause.

Confidence levels:
  likely   - strong evidence this would filter the application out
  possible - could have counted against it
  outside  - causes the tool can't see (always shown)
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .education import LEVEL_LABEL, LEVEL_RANK
from .extract import LayoutSignals
from .jobad import Rubric
from .resume import ResumeProfile

CONFIDENCE_ORDER = {"likely": 0, "possible": 1, "outside": 2}


@dataclass
class Finding:
    key: str            # stable id, used by the evaluation
    category: str       # Readability, Skills, Wording, Experience, Education, Evidence, Basics
    confidence: str     # likely | possible | outside
    severity: int       # tie-break within a confidence level (higher first)
    title: str
    detail: str
    fix: str = ""
    evidence: list[str] = field(default_factory=list)


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def check_readability(sig: LayoutSignals) -> list[Finding]:
    out = []
    if sig.file_type != "text" and sig.char_count < 300:
        out.append(Finding(
            "unreadable", "Readability", "likely", 10,
            "Almost no text could be read from your file",
            f"Only {sig.char_count} characters of text came out. The resume is probably an image or "
            "a scan, so a screening system sees a nearly blank page.",
            "Export your resume from Word or Google Docs as a text-based PDF instead of scanning it "
            "or saving it as an image."))
    if sig.multi_column_pages:
        out.append(Finding(
            "layout_columns", "Readability", "likely", 9,
            "Multi-column layout may be read out of order",
            "Your resume uses two or more columns. Many screening systems read straight across the "
            "page, mixing lines from different columns together.",
            "Use a single-column layout with plain section headings.",
            [f"Columns detected on page {', '.join(map(str, sig.multi_column_pages))}"]))
    if sig.text_boxes:
        out.append(Finding(
            "layout_textboxes", "Readability", "possible", 8,
            "Text inside text boxes may be skipped",
            "Parts of your resume are in text boxes. Many parsers ignore text boxes completely.",
            "Move that content into normal paragraphs."))
    if sig.tables:
        out.append(Finding(
            "layout_tables", "Readability", "possible", 6,
            "Tables can scramble your content",
            f"Your resume contains {_plural(sig.tables, 'table')}. Some systems read table cells in "
            "the wrong order or drop them.",
            "Replace tables with simple lines of text."))
    if sig.contact_only_in_header:
        out.append(Finding(
            "contact_in_header", "Readability", "possible", 7,
            "Contact details are only in the page header",
            "Your email appears only in the document header or footer, which many parsers skip, "
            "so the system may have no way to contact you.",
            "Put your name, email and phone in the main body at the top of the page."))
    return out


def check_basics(p: ResumeProfile, sig: LayoutSignals) -> list[Finding]:
    out = []
    if not p.email:
        out.append(Finding(
            "missing_email", "Basics", "likely", 9,
            "No email address found",
            "We couldn't find an email address in the text a screening system would read.",
            "Add a professional email address near the top."))
    if not p.phone:
        out.append(Finding(
            "missing_phone", "Basics", "possible", 4,
            "No phone number found",
            "We couldn't find a phone number.",
            "Add a phone number with country code, e.g. +60 12-345 6789."))
    if sig.pages > 2:
        out.append(Finding(
            "too_long", "Basics", "possible", 3,
            f"Resume is {sig.pages} pages",
            "Fresh-graduate resumes are usually expected to be one page, two at most.",
            "Cut it to the most relevant one or two pages."))
    if p.word_count < 120 and sig.char_count >= 300:
        out.append(Finding(
            "too_short", "Basics", "possible", 5,
            "Resume is very short",
            f"Your resume has about {p.word_count} words, which leaves little for a screener to match.",
            "Describe your projects and internships with what you did and the tools you used."))
    return out


def _or_list(words: list[str]) -> str:
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " or " + words[-1]


def missing_required(p: ResumeProfile, r: Rubric) -> tuple[list[str], list[dict[str, str]]]:
    singles = [s for s in r.required if s not in p.skills]
    groups = [g for g in r.required_any if not any(s in p.skills for s in g)]
    return singles, groups


def check_skills(p: ResumeProfile, r: Rubric) -> list[Finding]:
    out = []
    singles, groups = missing_required(p, r)
    missing_req = singles + [s for g in groups for s in g]
    if missing_req:
        group_parts = [f"one of {_or_list(list(g.values()))}" for g in groups]
        parts = [r.required[s] for s in singles] + group_parts
        listed = "; ".join(x for x in [", ".join(r.required[s] for s in singles), *group_parts] if x)
        out.append(Finding(
            "missing_required", "Skills", "likely", 8,
            f"Missing required {'skill' if len(parts) == 1 else 'skills'}: {listed}",
            f"The {r.source} lists {'this' if len(parts) == 1 else 'these'} as required, and "
            f"{'it does' if len(parts) == 1 else 'they do'}n't appear anywhere in your resume.",
            ("If you've used it, add it to your skills and name the project or internship where "
             "you used it. If you haven't, this role may need more preparation." if len(parts) == 1 else
             "For each one you've used, add it to your skills and name the project or internship "
             "where you used it. If you haven't, this role may need more preparation."),
            missing_req))
    missing_pref = [s for s in r.preferred if s not in p.skills]
    if missing_pref:
        listed = ", ".join(r.preferred[s] for s in missing_pref)
        out.append(Finding(
            "missing_preferred", "Skills", "possible", 4,
            f"Missing preferred {'skill' if len(missing_pref) == 1 else 'skills'}: {listed}",
            "These aren't must-haves, but other applicants who have them would rank higher.",
            "Add any of these you genuinely have.",
            missing_pref))
    return out


def check_wording(p: ResumeProfile, r: Rubric) -> list[Finding]:
    mismatches = []
    for skill, ad_form in r.all_skills().items():
        forms = p.skills.get(skill)
        if forms and ad_form.lower() not in (f.lower() for f in forms):
            mismatches.append((skill, ad_form, forms[0]))
    if not mismatches:
        return []
    pairs = "; ".join(f'"{yours}" vs "{theirs}"' for _s, theirs, yours in mismatches)
    return [Finding(
        "wording", "Wording", "possible", 6,
        "Different wording from the ad",
        f"You and the ad name the same skill differently ({pairs}: yours first). Exact-match "
        "keyword filters may treat these as different skills.",
        "Use the ad's exact wording, e.g. write the full name with the abbreviation in brackets.",
        [s for s, _a, _y in mismatches])]


def check_experience(p: ResumeProfile, r: Rubric) -> list[Finding]:
    if not r.min_years:
        return []
    needed = r.min_years * 12
    if p.experience_months >= needed:
        return []
    have = p.experience_months
    have_txt = "no dated work or internship experience" if have == 0 else f"about {_plural(have, 'month')} of dated work or internship experience"
    years = (_plural(round(needed), "month") if r.min_years < 1
             else f"{r.min_years:g} {'year' if r.min_years == 1 else 'years'}")
    return [Finding(
        "experience", "Experience", "likely" if have < needed * 0.5 else "possible", 7,
        f"The ad asks for {years} of experience",
        f"We found {have_txt}. Many entry-level ads still filter on years of experience.",
        "Count internships, part-time tech work and freelance projects as experience, each with "
        "start and end dates (e.g. Jun 2024 – Aug 2024). Otherwise, target roles that say "
        "\"fresh graduates welcome\".")]


def check_education(p: ResumeProfile, r: Rubric) -> list[Finding]:
    out = []
    if r.degree_level:
        if not p.degree_level:
            out.append(Finding(
                "education_missing", "Education", "possible", 6,
                "We couldn't find your qualification",
                f"The ad asks for a {LEVEL_LABEL[r.degree_level]}, but no degree or diploma was "
                "found in your resume's text.",
                "Write your qualification out in full, e.g. \"Bachelor of Science (Hons) in Computer "
                "Science\", under an Education heading."))
        elif LEVEL_RANK[p.degree_level] < LEVEL_RANK[r.degree_level]:
            out.append(Finding(
                "education_level", "Education", "likely", 8,
                f"The ad asks for a {LEVEL_LABEL[r.degree_level]}",
                f"Your highest qualification we found is a {LEVEL_LABEL[p.degree_level]}.",
                "Look for roles that accept your qualification, or mention a degree in progress "
                "with its expected graduation date."))
    if r.degree_fields and p.degree_fields and not set(r.degree_fields) & set(p.degree_fields):
        wanted = ", ".join(r.degree_fields)
        yours = ", ".join(p.degree_fields)
        out.append(Finding(
            "education_field", "Education", "possible" if r.related_field_ok else "likely",
            5 if r.related_field_ok else 7,
            "Your field of study differs from the ad's",
            f"The ad asks for {wanted}{' or a related field' if r.related_field_ok else ''}; "
            f"your resume shows {yours}.",
            "Highlight IT coursework, projects and certifications that show you cover the same ground."))
    return out


def check_evidence(p: ResumeProfile) -> list[Finding]:
    if p.has_projects or p.has_experience:
        if not p.has_projects:
            return [Finding(
                "no_projects", "Evidence", "possible", 5,
                "No projects section",
                "Fresh-graduate resumes are often judged on projects. Yours has no projects section "
                "to show what you've built.",
                "Add 2–3 projects (final-year project, coursework, personal) with the tools you used "
                "and what came out of each.")]
        return []
    return [Finding(
        "no_evidence", "Evidence", "likely", 7,
        "No projects or experience sections",
        "We found neither a projects nor an experience/internship section, so there's no evidence "
        "of what you can do beyond a skills list.",
        "Add a Projects section and any internship or part-time work, each with dates and tools.")]


OUTSIDE = Finding(
    "outside", "Outside your resume", "outside", 0,
    "Things this tool can't see",
    "Many rejections have nothing to do with your resume: hundreds of applicants for one role, an "
    "internal candidate, the role being filled or frozen, or someone else simply applying first.",
    "Keep applying, and apply early. A rejection isn't always a verdict on you.")


def run_all(p: ResumeProfile, r: Rubric, sig: LayoutSignals) -> list[Finding]:
    findings = (check_readability(sig) + check_basics(p, sig) + check_skills(p, r)
                + check_wording(p, r) + check_experience(p, r) + check_education(p, r)
                + check_evidence(p))
    findings.sort(key=lambda f: (CONFIDENCE_ORDER[f.confidence], -f.severity, f.key))
    return findings + [OUTSIDE]
