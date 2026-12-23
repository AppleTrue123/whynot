import io
from dataclasses import asdict
from datetime import date
from pathlib import Path

import docx
import pytest

from eval.pdfgen import text_to_pdf
from whynot import diagnose_file, diagnose_text
from whynot.extract import ExtractionError, extract

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
TODAY = date(2025, 12, 1)
RESUME = (SAMPLES / "resume_data_analyst.txt").read_text(encoding="utf-8")
AD = (SAMPLES / "job_ad_data_analyst.txt").read_text(encoding="utf-8")


def keys(report):
    return [f.key for f in report.findings]


def test_clean_resume_has_no_resume_side_reasons():
    rep = diagnose_text(RESUME, job_ad=AD, today=TODAY)
    assert keys(rep) == ["outside"]
    assert rep.score == 100


def test_missing_required_skill_ranks_first():
    rep = diagnose_text(RESUME.replace("SQL", "").replace("Excel", ""), job_ad=AD, today=TODAY)
    assert keys(rep)[0] == "missing_required"
    assert "SQL" in rep.findings[0].title and "Excel" in rep.findings[0].title
    assert rep.score < 100


def test_outside_finding_always_last():
    rep = diagnose_text("x", job_ad=AD, today=TODAY)
    assert keys(rep)[-1] == "outside"


def test_fallback_role():
    rep = diagnose_text(RESUME, role="Junior Data Analyst", today=TODAY)
    assert rep.rubric.source.startswith("typical")
    with pytest.raises(ValueError):
        diagnose_text(RESUME, today=TODAY)


def test_deterministic():
    a = diagnose_text(RESUME, job_ad=AD, today=TODAY)
    b = diagnose_text(RESUME, job_ad=AD, today=TODAY)
    assert [asdict(f) for f in a.findings] == [asdict(f) for f in b.findings]


@pytest.mark.parametrize("name", ["Nurul Aisyah binti Ahmad", "Rajesh Kumar", "Wong Mei Ling", "Emily Walsh",
                                  "Arun R", "Go Jia Hui", "Kavitha S"])
def test_name_swap_gives_identical_diagnosis(name):
    """Counterfactual fairness check: only the name changes, so nothing else may."""
    base = diagnose_text(RESUME, job_ad=AD, today=TODAY)
    swapped = diagnose_text(RESUME.replace("Aina Tan", name), job_ad=AD, today=TODAY)
    assert [asdict(f) for f in swapped.findings] == [asdict(f) for f in base.findings]
    assert swapped.score == base.score


# ------------------------------------------------------------- files

def test_single_column_pdf_is_clean():
    rep = diagnose_file(text_to_pdf(RESUME, 1), "cv.pdf", job_ad=AD, today=TODAY)
    assert keys(rep) == ["outside"]


def test_two_column_pdf_flagged():
    rep = diagnose_file(text_to_pdf(RESUME, 2), "cv.pdf", job_ad=AD, today=TODAY)
    assert keys(rep)[0] == "layout_columns"


def _docx(paragraphs, header=None, table=None) -> bytes:
    d = docx.Document()
    if header:
        d.sections[0].header.paragraphs[0].text = header
    for p in paragraphs:
        d.add_paragraph(p)
    if table:
        t = d.add_table(rows=1, cols=len(table))
        for cell, value in zip(t.rows[0].cells, table):
            cell.text = value
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def test_docx_header_contact_and_table():
    body = [l for l in RESUME.splitlines() if "@" not in l]
    data = _docx(body, header="aina.tan@example.com", table=["Python", "SQL"])
    text, sig = extract(data, "cv.docx")
    assert sig.contact_only_in_header and sig.tables == 1
    rep = diagnose_file(data, "cv.docx", job_ad=AD, today=TODAY)
    assert {"contact_in_header", "layout_tables"} <= set(keys(rep))
    assert "missing_email" not in keys(rep)
    # The 10-page limit applies to DOCX too, using the estimated page count.
    with pytest.raises(ExtractionError, match="over 10 pages"):
        extract(_docx(["word " * 6000]), "cv.docx")


@pytest.mark.parametrize("data, name, message", [
    (b"hello", "cv.txt", "PDF or DOCX"),
    (b"not a pdf", "cv.pdf", "couldn't be opened"),
    (b"not a zip", "cv.docx", "couldn't be opened"),
    (b"x" * (5 * 1024 * 1024 + 1), "cv.pdf", "larger than 5 MB"),
])
def test_bad_files_give_friendly_errors(data, name, message):
    with pytest.raises(ExtractionError, match=message):
        extract(data, name)


def test_image_only_pdf_flagged_unreadable():
    rep = diagnose_file(text_to_pdf("", 1), "scan.pdf", job_ad=AD, today=TODAY)
    assert keys(rep)[0] == "unreadable"
