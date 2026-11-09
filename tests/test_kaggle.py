"""Checks for the Kaggle loader. Skipped when data/resume_data.csv isn't present
(it's git-ignored, so a fresh clone won't have it)."""

import pytest

from eval import kaggle
from eval.pdfgen import text_to_pdf
from whynot.extract import extract

pytestmark = pytest.mark.skipif(not kaggle.DATA.exists(), reason="Kaggle dataset not downloaded")


@pytest.fixture(scope="module")
def pairs():
    return kaggle.load()


def test_loads_it_pairs(pairs):
    assert {p.job_title for p in pairs} == kaggle.IT_JOBS
    assert len({p.resume_id for p in pairs}) > 300


def test_resume_text_has_sections_and_no_job_copy(pairs):
    p = pairs[0]
    assert p.resume.startswith(kaggle.PLACEHOLDER_CONTACT)
    assert "EDUCATION" in p.resume and "SKILLS" in p.resume
    # The resume `responsibilities` column copies the job's; it must not leak in.
    job_resp = p.job_ad.split("Responsibilities:")[-1].strip().splitlines()[0].lstrip("- ")
    assert job_resp not in p.resume


def test_age_requirement_left_out(pairs):
    assert not any("Age " in p.job_ad for p in pairs)


def test_long_resume_paginates_and_two_columns_detected(pairs):
    longest = "\n".join([max(pairs, key=lambda p: len(p.resume)).resume] * 3)  # force several pages
    text, sig = extract(text_to_pdf(longest, 2), "cv.pdf")
    assert sig.pages >= 2 and sig.multi_column_pages
    assert len(text.split()) >= 0.9 * len(longest.split())   # nothing ran off the page
