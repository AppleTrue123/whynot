"""Render resume text to a simple PDF, in one or two columns, for tests and the evaluation."""

from __future__ import annotations

import io

from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

FONT, SIZE, LEADING = "Helvetica", 10, 13
TOP, BOTTOM, MARGIN, GUTTER = 60, 50, 50, 40


def _wrap(lines: list[str], width: float) -> list[str]:
    out = []
    for line in lines:
        out.extend(simpleSplit(line, FONT, SIZE, width) or [""])
    return out


def text_to_pdf(text: str, columns: int = 1) -> bytes:
    """Lay text out top to bottom, filling each column before the next and
    starting a new page when the last column is full."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, invariant=1)  # invariant: byte-identical output
    page_w, page_h = A4
    col_w = (page_w - 2 * MARGIN - GUTTER * (columns - 1)) / columns
    per_col = int((page_h - TOP - BOTTOM) / LEADING)
    wrapped = _wrap(text.splitlines(), col_w)
    if len(wrapped) <= per_col * columns:      # fits on one page: balance the columns
        per_col = max(1, -(-len(wrapped) // columns))
    c.setFont(FONT, SIZE)
    col = 0
    for start in range(0, max(len(wrapped), 1), per_col):
        if start and col == 0:
            c.showPage()
            c.setFont(FONT, SIZE)
        x = MARGIN + col * (col_w + GUTTER)
        y = page_h - TOP
        for line in wrapped[start:start + per_col]:
            c.drawString(x, y, line)
            y -= LEADING
        col = (col + 1) % columns
    c.save()
    return buf.getvalue()
