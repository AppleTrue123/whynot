"""Evaluate WhyNot on the Kaggle resume-job matching dataset (IT jobs only).

Part 1, agreement: does WhyNot's rubric score rank pairs the way the dataset's
matched_score does, compared with a keyword checker? (Spearman correlation, and
AUC for telling good matches, score >= 0.7, from poor ones, < 0.5.)
The dataset doesn't document how matched_score was produced, so this is a
weak external check, not ground truth.

Part 2, seeded defects on real resumes: start from pairs that both the dataset
(matched_score >= 0.7) and WhyNot (no "likely" reason) consider a good match,
inject one defect, and check that WhyNot ranks it first.

Run:  python -m eval.kaggle_eval
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date

from whynot import diagnose_text
from whynot.jobad import parse_job_ad

from .kaggle import load
from .seeded_defects import evaluate

TODAY = date(2025, 12, 1)
GOOD, POOR = 0.7, 0.5
ENTRY_MONTHS = 24


def _ranks(xs: list[float]) -> list[float]:
    order = sorted(range(len(xs)), key=xs.__getitem__)
    ranks = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def spearman(xs: list[float], ys: list[float]) -> float:
    rx, ry = _ranks(xs), _ranks(ys)
    n = len(xs)
    mx, my = sum(rx) / n, sum(ry) / n
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    var = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return cov / var if var else 0.0


def auc(pos: list[float], neg: list[float]) -> float:
    """Probability a random good pair outscores a random poor pair (ties count half)."""
    if not pos or not neg:
        return float("nan")
    ranks = _ranks(pos + neg)
    rpos = sum(ranks[: len(pos)])
    return (rpos - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))


def keyword_score(resume: str, ad: str) -> float:
    """Keyword checker: share of the ad's skill words found verbatim in the resume."""
    forms = list(parse_job_ad(ad).all_skills().values())
    if not forms:
        return 1.0
    text = resume.lower()
    return sum(f.lower() in text for f in forms) / len(forms)


def _metrics(rows: list[dict], key: str) -> tuple[float, float]:
    xs = [r[key] for r in rows]
    ys = [r["matched"] for r in rows]
    good = [r[key] for r in rows if r["matched"] >= GOOD]
    poor = [r[key] for r in rows if r["matched"] < POOR]
    return spearman(xs, ys), auc(good, poor)


def main() -> str:
    pairs = [p for p in load() if p.matched_score is not None]
    rows, bases = [], []
    for p in pairs:
        rep = diagnose_text(p.resume, job_ad=p.job_ad, today=TODAY)
        likely = sum(f.confidence == "likely" for f in rep.findings)
        rows.append({"matched": p.matched_score, "whynot": rep.score, "keyword": keyword_score(p.resume, p.job_ad),
                     "neg_likely": -likely, "entry": rep.profile.experience_months <= ENTRY_MONTHS,
                     "job": p.job_title})
        if p.matched_score >= GOOD and likely == 0:
            bases.append(p)

    out = ["## Part 1: agreement with the dataset's matched_score", ""]
    out.append(f"{len(rows)} IT resume-job pairs; {sum(r['matched'] >= GOOD for r in rows)} good "
               f"(>= {GOOD}), {sum(r['matched'] < POOR for r in rows)} poor (< {POOR}).")
    out.append("")
    out.append("Within-job: metric computed per job ad, then averaged over jobs. This matches real use "
               "(one ad, judge a resume against it). Pooled: all jobs mixed, shown for transparency; "
               "it penalises scores that aren't comparable across ads.")
    out.append("")
    out.append("| Subset | System | Within-job Spearman | Within-job AUC | Pooled Spearman | Pooled AUC |")
    out.append("|---|---|---|---|---|---|")
    for label, subset in (("All IT pairs", rows), (f"Entry-level (<= {ENTRY_MONTHS} months)",
                                                   [r for r in rows if r["entry"]])):
        by_job = defaultdict(list)
        for r in subset:
            by_job[r["job"]].append(r)
        for name, key in (("WhyNot rubric score", "whynot"), ("WhyNot: fewer likely reasons", "neg_likely"),
                          ("Keyword checker", "keyword")):
            per = [_metrics(js, key) for js in by_job.values() if len(js) >= 20]
            rhos = [p[0] for p in per]
            aucs = [p[1] for p in per if p[1] == p[1]]   # skip jobs with no poor matches (nan)
            rho, a = _metrics(subset, key)
            out.append(f"| {label} ({len(subset)} pairs, {len(per)} jobs) | {name} | "
                       f"{sum(rhos) / len(rhos):.2f} | {sum(aucs) / len(aucs):.2f} | {rho:.2f} | {a:.2f} |")

    out += ["", "## Part 2: seeded defects on real resumes", ""]
    per_job = defaultdict(int)
    for b in bases:
        per_job[b.job_title] += 1
    out.append(f"{len(bases)} clean, well-matched base pairs across {len(per_job)} jobs "
               f"({len({b.resume_id for b in bases})} distinct resumes).")
    out.append("")
    out.append(evaluate([(b.resume, b.job_ad) for b in bases]))
    return "\n".join(out)


if __name__ == "__main__":
    print(main())
