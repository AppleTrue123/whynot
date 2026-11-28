# WhyNot

An explainable tool that gives fresh graduates an educated guess at why their job
application was rejected. Upload a resume (PDF/DOCX) and paste the job ad, or pick a
typical entry-level IT role. You get likely reasons ranked by evidence, each with a fix.

Capstone Project 2, Liau Ze Xi, Sunway University.

## Run it

```bash
pip install -r requirements-dev.txt
python -m streamlit run app.py
```

```bash
python -m pytest -q
```

```bash
python -m eval.seeded_defects
```

## How it works

Every reason is a readable rule, not a black-box model (explainable by construction).
Identical input always gives identical output.

```
resume file ──► extract.py ──► text + layout signals (columns, tables, text boxes, header-only contact)
                                  │
                                  ▼
                             resume.py  ──► sections, skills, degree, months of dated experience
job ad text ──► jobad.py ──► rubric: required skills (incl. "any one of" groups), preferred
   (or roles.py)                     skills, min. experience, degree level and field
                                  │
                                  ▼
                             checks.py  ──► findings: likely / possible / outside, with fixes
                             report.py  ──► ranked findings + rubric match score (weighted sum)
                                  │
                                  ▼
                               app.py   ──► Streamlit interface
```

| File | What it does |
|---|---|
| `whynot/skills.py` | Controlled skill vocabulary with aliases ("JS" = JavaScript). Add skills here. |
| `whynot/jobad.py` | Turns a job ad into a rubric using its section headings and wording ("preferred", "or"). |
| `whynot/resume.py` | Finds sections, contact details, qualification and dated experience. |
| `whynot/extract.py` | Reads PDF/DOCX in memory and records layout features that confuse ATS parsers. |
| `whynot/checks.py` | One function per rejection reason. Confidence and severity decide the ranking. |
| `whynot/report.py` | Runs everything and computes the transparent rubric match score. |
| `whynot/roles.py` | Typical job ads used when the applicant has no ad. |
| `eval/seeded_defects.py` | Seeded-defect evaluation against a keyword-matching baseline. |

### Rubric match score

| Criterion | Weight |
|---|---|
| Required skills | 40 |
| Preferred skills | 10 |
| Experience | 20 |
| Education | 20 |
| Evidence (projects, experience) | 10 |

## Evaluation

`eval/seeded_defects.py` takes resumes that match their ad well, injects one known defect
(remove a required skill, reword a skill, drop the projects section, shorten experience,
change the degree field, remove the email, switch to a two-column PDF), and checks whether
WhyNot ranks that defect first (top-1) or in its top 3. A keyword-matching baseline is
scored the same way. Clean resumes are also checked for false "likely" reasons.

**The two sample pairs in `samples/` only show the method works.** They were written
alongside the rules, so their scores aren't evidence of accuracy.

### Kaggle resume-job dataset

```bash
python -m eval.kaggle_eval
```

Put the Kaggle `resume_data.csv` in `data/` (git-ignored). It has 344 structured resumes, each
paired with the same 28 job ads, plus a `matched_score` per pair. The 13 IT jobs give 4,425
pairs. `eval/kaggle.py` documents how rows become resume and ad text: a placeholder contact
line is added, and the resume `responsibilities` column is dropped because it copies the
job's in every row. Age requirements are also left out.

Results (fixed date 2025-12-01, so they reproduce exactly):

| Check | WhyNot | Keyword checker |
|---|---|---|
| Seeded defects, top-1 (1,296 cases on 443 real base pairs) | 99% | 4% |
| Seeded defects, top-3 | 100% | |
| False "likely" reasons on clean bases (886 runs) | 0 | |
| Agreement with `matched_score`, within-job Spearman | 0.24 | 0.19 |
| Telling good (≥ 0.7) from poor (< 0.5) matches, within-job AUC | 0.67 | 0.62 |

Read these with their limits:

- `matched_score`'s method isn't documented, so the agreement figures are a weak outside
  check, not ground truth. Agreement is modest for both systems.
- Pooled across jobs, the keyword checker agrees better (0.21 vs 0.09). WhyNot's score isn't
  comparable across ads, e.g. ads that name few skills score nearly everyone high. The tool
  is used one ad at a time, so within-job is the fair comparison.
- Seeded-defect bases are pairs WhyNot already considers clean, so that test measures whether
  it finds an injected problem, not whether its "clean" verdicts are right.
- Base pairs cover only 8 of the 13 jobs; the other 5 rarely produce a clean, well-matched
  pair. The resumes skew experienced, and the ads come from one job market.
- The 10 "reword" top-1 misses are ties with an existing possible finding of equal
  severity; the injected reason was still in the top 3 in every case.

### Name-swap fairness audit

```bash
python -m eval.name_swap
```

Inserts 16 synthetic names from four groups (Malay, Chinese, Indian, international) into
every Kaggle IT pair: 70,800 diagnoses. The first run found that names such as "Arun R"
were read as the R programming language (123 diagnoses changed). The name line is now left
out of skill matching and word counts. After the fix, 0 of 70,800 diagnoses change and the
impact ratio is 1.00 for every group. A quick version runs in the tests
(`test_name_swap_gives_identical_diagnosis`).

## Privacy

Uploaded files are processed in memory and never written to disk. Uploads are limited to
5 MB and 10 pages. Streamlit usage statistics are switched off in `.streamlit/config.toml`.

## Known limits

- English, entry-level IT roles only; the skill list is hand-curated.
- Skills are matched by name. A resume that shows a skill without naming it isn't credited,
  which is also how most keyword filters behave.
- Experience only counts date ranges under an experience/internship heading.
- Soft skills ("good communication") aren't checked; they can't be verified from text.
