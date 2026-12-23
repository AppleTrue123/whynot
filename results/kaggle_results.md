## Part 1: agreement with the dataset's matched_score

4425 IT resume-job pairs; 2781 good (>= 0.7), 324 poor (< 0.5).

Within-job: metric computed per job ad, then averaged over jobs. This matches real use (one ad, judge a resume against it). Pooled: all jobs mixed, shown for transparency; it penalises scores that aren't comparable across ads.

| Subset | System | Within-job Spearman | Within-job AUC | Pooled Spearman | Pooled AUC |
|---|---|---|---|---|---|
| All IT pairs (4425 pairs, 13 jobs) | WhyNot rubric score | 0.24 | 0.67 | 0.09 | 0.53 |
| All IT pairs (4425 pairs, 13 jobs) | WhyNot: fewer likely reasons | 0.11 | 0.57 | 0.06 | 0.54 |
| All IT pairs (4425 pairs, 13 jobs) | Keyword checker | 0.19 | 0.62 | 0.21 | 0.62 |
| Entry-level (<= 24 months) (1131 pairs, 13 jobs) | WhyNot rubric score | 0.14 | 0.71 | 0.17 | 0.60 |
| Entry-level (<= 24 months) (1131 pairs, 13 jobs) | WhyNot: fewer likely reasons | 0.01 | 0.55 | 0.09 | 0.58 |
| Entry-level (<= 24 months) (1131 pairs, 13 jobs) | Keyword checker | 0.16 | 0.62 | 0.27 | 0.63 |

## Part 2: seeded defects on real resumes

443 clean, well-matched base pairs across 8 jobs (238 distinct resumes).

| Defect | Cases | WhyNot top-1 | WhyNot top-3 | Keyword baseline top-1 |
|---|---|---|---|---|
| shorten experience | 224 | 100% | 100% | 0% |
| change degree field | 84 | 100% | 100% | 0% |
| remove email | 443 | 100% | 100% | 0% |
| two-column PDF layout | 443 | 100% | 100% | 0% |
| remove required skill | 50 | 100% | 100% | 98% |
| reword skill differently from ad | 52 | 81% | 100% | 0% |
| **All** | 1296 | 99% | 100% | 4% |

Clean resumes with a false "likely" reason: 0 of 886
