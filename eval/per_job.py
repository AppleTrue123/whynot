"""Within-job agreement with the dataset's matched_score, one row per job ad.

Run:  python -m eval.per_job
"""

from __future__ import annotations

from collections import defaultdict

from whynot import diagnose_text

from .kaggle import load
from .kaggle_eval import TODAY, _metrics, keyword_score


def main() -> str:
    by_job = defaultdict(list)
    for p in load():
        if p.matched_score is None:
            continue
        rep = diagnose_text(p.resume, job_ad=p.job_ad, today=TODAY)
        by_job[p.job_title].append({"matched": p.matched_score, "whynot": rep.score,
                                    "keyword": keyword_score(p.resume, p.job_ad)})

    rows = [(job, len(rs), *_metrics(rs, "whynot"), *_metrics(rs, "keyword")) for job, rs in by_job.items()]
    rows.sort(key=lambda r: -r[2])

    def num(x: float) -> str:
        return f"{x:.2f}" if x == x else "n/a"   # nan: the job has no poor matches

    out = ["| Job ad | Pairs | WhyNot Spearman | Keyword Spearman | WhyNot AUC | Keyword AUC |",
           "|---|---|---|---|---|---|"]
    for job, n, rho_w, auc_w, rho_k, auc_k in rows:
        out.append(f"| {job} | {n} | {num(rho_w)} | {num(rho_k)} | {num(auc_w)} | {num(auc_k)} |")
    return "\n".join(out)


if __name__ == "__main__":
    print(main())
