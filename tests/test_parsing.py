from datetime import date

import pytest

from whynot.jobad import parse_job_ad
from whynot.resume import experience_months, parse_resume, split_sections
from whynot.skills import find_skills


# ------------------------------------------------------------- skills

@pytest.mark.parametrize("text, present, absent", [
    ("JavaScript and TypeScript", {"JavaScript", "TypeScript"}, {"Java"}),
    ("C++ and C# developer", {"C++", "C#"}, {"C"}),
    ("Proficient in C and Python.", {"C", "Python"}, set()),
    ("MySQL and PostgreSQL", {"MySQL", "PostgreSQL"}, {"SQL"}),
    ("John C. Tan led R&D as a go-getter", set(), {"C", "R", "Go"}),
    ("mixed 50 ml of solution", set(), {"Machine Learning"}),
    ("Built ML models", {"Machine Learning"}, set()),
    ("GitHub Actions", {"GitHub"}, {"Git"}),
    ("rest of the team", set(), {"REST API"}),
])
def test_skill_boundaries(text, present, absent):
    found = find_skills(text)
    assert present <= set(found)
    assert not absent & set(found)


def test_surface_forms_keep_resume_spelling():
    assert find_skills("PowerBI dashboards and Power BI reports")["Power BI"] == ["PowerBI", "Power BI"]


# ------------------------------------------------------------- job ad

def test_job_ad_sections_and_preferences():
    r = parse_job_ad("""
Requirements:
- Strong SQL and Excel skills
- Bachelor's degree in Statistics or related field
- Java, Python or JavaScript

Nice to have:
- Docker
- Tableau is a plus
""")
    assert set(r.required) == {"SQL", "Excel"}          # bullet with "skills" isn't a heading
    assert "Statistics" not in r.required                # degree line names a field, not a skill
    assert [set(g) for g in r.required_any] == [{"Java", "Python", "JavaScript"}]
    assert set(r.preferred) == {"Docker", "Tableau"}
    assert r.degree_level == "bachelor" and r.degree_fields == ["Statistics"] and r.related_field_ok


@pytest.mark.parametrize("line, years", [
    ("Requirements:\n- 1-2 years of experience", 1.0),
    ("Requirements:\n- At least 6 months of experience", 0.5),
    ("Requirements:\n- Minimum 3+ years experience with Java", 3.0),
    ("Requirements:\n- No experience required, fresh graduates welcome", 0.0),
    ("Requirements:\n- 4-year degree; experience with Python", None),
])
def test_job_ad_years(line, years):
    assert parse_job_ad(line).min_years == years


def test_inline_preferred_overrides_required_section():
    r = parse_job_ad("Requirements:\n- Python\n- Docker experience preferred")
    assert set(r.required) == {"Python"} and set(r.preferred) == {"Docker"}


# ------------------------------------------------------------- resume

def test_sections_detected():
    s = split_sections("Name\nEDUCATION\nBSc\nWork Experience:\nIntern\nProjects\nApp\nTechnical Skills\nPython")
    assert {"education", "experience", "projects", "skills"} <= set(s)
    assert s["experience"] == "Intern"


def test_experience_months_merges_overlaps():
    text = "Intern A\nJan 2024 - Jun 2024\nIntern B\nApr 2024 - Aug 2024\nTutor\n03/2023 - 05/2023"
    assert experience_months(text, date(2025, 1, 1)) == 8 + 3


def test_experience_present_uses_today():
    assert experience_months("Oct 2025 - Present", date(2025, 12, 15)) == 3


@pytest.mark.parametrize("line, level", [
    ("B.Tech in Computer Science", "bachelor"),
    ("B.E in Electronics", "bachelor"),
    ("BCA, Bangalore University", "bachelor"),
    ("M.Tech in Software Engineering", "master"),
    ("MCA, Devi Ahilya University", "master"),
    ("Associate Degree in Software Development", "diploma"),
    ("High School Diploma, Springfield High", None),
])
def test_degree_abbreviations(line, level):
    from whynot.education import highest, levels_in
    assert highest(levels_in(line)) == level


def test_till_date_counts_as_ongoing():
    assert experience_months("Nov 2024 - Till Date", date(2025, 4, 15)) == 6


def test_skills_in_job_title_are_required():
    r = parse_job_ad("Full Stack Developer (Python, React js)\nResponsibilities:\n- Docker")
    assert {"Python", "React"} <= set(r.required) and "Docker" in r.preferred


@pytest.mark.parametrize("name", ["Arun R", "Go Jia Hui", "Lim C Hong"])
def test_name_line_never_counts_as_skill(name):
    p = parse_resume(f"{name}\na@x.com\nSKILLS\nPython")
    assert set(p.skills) == {"Python"}


def test_phone_not_confused_with_date_range():
    p = parse_resume("Ali\nali@x.com\nEDUCATION\nDiploma in IT\n2023 - 2024")
    assert p.phone is None
    assert p.degree_level == "diploma" and p.degree_fields == ["Information Technology"]
