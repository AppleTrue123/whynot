"""Time a complete diagnosis of a sample resume as PDF and as DOCX (30 runs each).

Times depend on the machine, so they won't match results/timing.md exactly.

Run:  python -m eval.timing
"""

from __future__ import annotations

import io
from statistics import median
from time import perf_counter

import docx

from whynot import diagnose_file

from .pdfgen import text_to_pdf
from .seeded_defects import PAIRS, SAMPLES, TODAY

RUNS = 30


def _to_docx(text: str) -> bytes:
    doc = docx.Document()
    for line in text.splitlines():
        doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def main() -> str:
    resume, ad = ((SAMPLES / name).read_text(encoding="utf-8") for name in PAIRS[0])
    out = []
    for kind, data in (("pdf", text_to_pdf(resume, 1)), ("docx", _to_docx(resume))):
        times = []
        for _ in range(RUNS):
            start = perf_counter()
            diagnose_file(data, f"resume.{kind}", job_ad=ad, today=TODAY)
            times.append((perf_counter() - start) * 1000)
        out.append(f"{kind} median ms {median(times):.1f} max ms {max(times):.1f}")
    return "\n".join(out)


if __name__ == "__main__":
    print(main())
