"""Read text out of PDF and DOCX resumes, and record layout features that
commonly confuse applicant tracking systems.

Everything happens in memory: nothing is written to disk.
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, field

MAX_BYTES = 5 * 1024 * 1024
MAX_PAGES = 10

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


class ExtractionError(ValueError):
    """The file can't be read as a resume. The message is safe to show the user."""


@dataclass
class LayoutSignals:
    file_type: str = "text"            # "pdf", "docx" or "text"
    pages: int = 1
    char_count: int = 0
    multi_column_pages: list[int] = field(default_factory=list)   # 1-based
    tables: int = 0
    images: int = 0
    text_boxes: bool = False           # DOCX text boxes are skipped by many parsers
    contact_only_in_header: bool = False


def extract(data: bytes, filename: str) -> tuple[str, LayoutSignals]:
    if len(data) > MAX_BYTES:
        raise ExtractionError("That file is larger than 5 MB. Please upload a smaller resume.")
    name = filename.lower()
    if name.endswith(".pdf"):
        return _extract_pdf(data)
    if name.endswith(".docx"):
        return _extract_docx(data)
    raise ExtractionError("Please upload a PDF or DOCX file.")


# ---------------------------------------------------------------- PDF

def _has_column_gutter(words: list[dict], width: float) -> bool:
    """True if some vertical line in the middle half of the page crosses no word
    while plenty of words sit on both sides of it: a two-column layout.
    Full-width bullet lines cross any gutter, so ordinary resumes don't trigger it."""
    if len(words) < 40:
        return False
    x = width * 0.25
    while x <= width * 0.75:
        crossing = any(w["x0"] - 1 <= x <= w["x1"] + 1 for w in words)
        if not crossing:
            left = sum(1 for w in words if w["x1"] < x)
            right = len(words) - left
            if left >= 0.2 * len(words) and right >= 0.2 * len(words):
                return True
        x += 3
    return False


def _extract_pdf(data: bytes) -> tuple[str, LayoutSignals]:
    import pdfplumber

    try:
        pdf = pdfplumber.open(io.BytesIO(data))
    except Exception as exc:  # pdfminer raises several unrelated types
        raise ExtractionError("This PDF couldn't be opened. It may be damaged or password-protected.") from exc

    sig = LayoutSignals(file_type="pdf")
    texts = []
    with pdf:
        sig.pages = len(pdf.pages)
        if sig.pages > MAX_PAGES:
            raise ExtractionError(f"This PDF has {sig.pages} pages; resumes over {MAX_PAGES} pages aren't supported.")
        for i, page in enumerate(pdf.pages, 1):
            texts.append(page.extract_text() or "")
            words = page.extract_words()
            if _has_column_gutter(words, float(page.width)):
                sig.multi_column_pages.append(i)
            sig.tables += len(page.find_tables())
            sig.images += len(page.images)
    text = "\n".join(texts).strip()
    sig.char_count = len(text)
    return text, sig


# ---------------------------------------------------------------- DOCX

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _extract_docx(data: bytes) -> tuple[str, LayoutSignals]:
    import docx
    from docx.opc.exceptions import PackageNotFoundError

    try:
        doc = docx.Document(io.BytesIO(data))
    except (PackageNotFoundError, KeyError, ValueError) as exc:
        raise ExtractionError("This DOCX file couldn't be opened. Try saving it again from Word.") from exc
    except Exception as exc:  # zipfile.BadZipFile and friends
        raise ExtractionError("This DOCX file couldn't be opened. Try saving it again from Word.") from exc

    sig = LayoutSignals(file_type="docx")
    body = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        sig.tables += 1
        for row in table.rows:
            cells = []
            for cell in row.cells:
                if cell.text.strip() and cell.text not in cells:
                    cells.append(cell.text)
            body.append("  ".join(cells))
    text = "\n".join(body).strip()

    root = doc.element.body
    sig.text_boxes = bool(root.findall(f".//{_W}txbxContent"))
    for section in doc.sections:
        cols = section._sectPr.find(f"{_W}cols")
        if cols is not None and int(cols.get(f"{_W}num", "1")) > 1:
            sig.multi_column_pages = [1]
    sig.images = len(doc.inline_shapes)

    header_text = "\n".join(
        p.text for s in doc.sections for part in (s.header, s.footer) for p in part.paragraphs)
    sig.contact_only_in_header = bool(_EMAIL.search(header_text)) and not _EMAIL.search(text)
    if sig.contact_only_in_header:
        # Keep it in the text so the rest of the analysis isn't misled; the
        # finding about headers is raised separately.
        text = header_text.strip() + "\n" + text

    sig.char_count = len(text)
    sig.pages = max(1, round(len(text.split()) / 500))  # DOCX has no fixed pages; estimate
    if sig.pages > MAX_PAGES:
        raise ExtractionError(f"This DOCX is about {sig.pages} pages long; resumes over {MAX_PAGES} pages aren't supported.")
    return text, sig
