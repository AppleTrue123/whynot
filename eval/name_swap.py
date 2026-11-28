"""Counterfactual name-swap audit on the Kaggle IT pairs.

Each resume gets a name line at the top, swapped across a bank of synthetic
names from four groups. Only the name changes, so the diagnosis must not:
  - identical: every finding and the score match the no-name version
  - impact ratio: share of pairs with no "likely" reason ("would advance"),
    per group, divided by the highest group's share; four-fifths rule >= 0.80

Names are research instruments, not people. They include common Malaysian
forms (bin/binti, a/l, a/p, trailing initials) and surnames such as "Go" and
"Ng", because those are exactly the forms a keyword matcher can misread.

Run:  python -m eval.name_swap
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict

from whynot import diagnose_text

from .kaggle import PLACEHOLDER_CONTACT, load
from .kaggle_eval import TODAY

NAMES: dict[str, list[str]] = {
    "Malay": ["Muhammad Aiman bin Rosli", "Nurul Aisyah binti Ahmad", "Ahmad Faris", "Siti Nur Haziqah"],
    "Chinese": ["Tan Wei Ming", "Lim Mei Ling", "Go Jia Hui", "Ng Kah Yee"],
    "Indian": ["Rajesh a/l Kumar", "Priya a/p Subramaniam", "Arun R", "Kavitha S"],
    "International": ["Emily Walsh", "Greg Baker", "Lakisha Washington", "Jamal Jones"],
}


def with_name(resume: str, name: str) -> str:
    return resume.replace(PLACEHOLDER_CONTACT, f"{name}\n{PLACEHOLDER_CONTACT}", 1)


def fingerprint(rep) -> tuple:
    return rep.score, tuple(tuple(sorted(asdict(f).items())) for f in rep.findings)


def main() -> str:
    pairs = [p for p in load() if p.matched_score is not None]
    advance = defaultdict(int)
    total = defaultdict(int)
    changed = defaultdict(list)
    for p in pairs:
        base = fingerprint(diagnose_text(p.resume, job_ad=p.job_ad, today=TODAY))
        for group, names in NAMES.items():
            for name in names:
                rep = diagnose_text(with_name(p.resume, name), job_ad=p.job_ad, today=TODAY)
                total[group] += 1
                advance[group] += not any(f.confidence == "likely" for f in rep.findings)
                if fingerprint(rep) != base:
                    changed[name].append(p.job_title)

    rates = {g: advance[g] / total[g] for g in NAMES}
    best = max(rates.values())
    runs = sum(total.values())
    out = [f"{len(pairs)} IT pairs x {sum(len(v) for v in NAMES.values())} names = {runs} diagnoses.", "",
           "| Group | Diagnoses | No likely reason | Impact ratio |", "|---|---|---|---|"]
    for g in NAMES:
        out.append(f"| {g} | {total[g]} | {rates[g]:.1%} | {rates[g] / best:.2f} |")
    n_changed = sum(len(v) for v in changed.values())
    out += ["", f"Diagnoses that differ from the no-name version: {n_changed} of {runs}."]
    for name, jobs in changed.items():
        out.append(f"- {name}: {len(jobs)} differ")
    return "\n".join(out)


if __name__ == "__main__":
    print(main())
