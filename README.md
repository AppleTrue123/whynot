# WhyNot

An explainable tool that gives fresh graduates an educated guess at why their job
application was rejected. Upload a resume (PDF/DOCX) and paste the job ad, or pick a
typical entry-level IT role. You get likely reasons ranked by evidence, each with a fix.

This is the prototype for the Capstone Project 2 report *An Explainable, Applicant-Facing
Rejection Diagnosis System for Fresh-Graduate IT Job Applications* by Liau Ze Xi, Sunway
University. The report calls it "the prototype"; WhyNot is its name in the app.

## Run it

Built and tested with Python 3.13.

```bash
pip install -r requirements-dev.txt
python -m streamlit run app.py
```

```bash
python -m pytest -q
```

There are 58 tests. Four need the Kaggle dataset, so a fresh clone shows 54 passed and
4 skipped.

```bash
python -m eval.seeded_defects
```

### Try the demo files

Upload a resume from `demo/` and paste in `demo/job_ad_junior_data_analyst.txt`. The people
in these resumes are made up.

| File | What to expect | Score |
|---|---|---|
| `1_good_resume.pdf` | No resume-side reason | 100 |
| `2_problem_resume_two_column.pdf` | Multi-column layout ranked first | 62 |
| `3_same_resume_one_column.pdf` | Missing SQL, and "PowerBI" vs "Power BI" | 92 |
| `4_header_email_and_table.docx` | Email only in the page header, a table, and a missing preferred skill (Machine Learning) | 95 |

## How it works

Every reason is a readable rule, not a black-box model (explainable by construction).
Identical input on the same day always gives identical output ("Present" in a date range
means the day you run it).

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
| `whynot/checks.py` | Seven check functions covering 18 possible reasons. Confidence and severity decide the ranking. |
| `whynot/education.py` | Detects degree level and field of study, for both resumes and job ads. |
| `whynot/report.py` | Runs everything and computes the transparent rubric match score. |
| `whynot/roles.py` | Typical job ads used when the applicant has no ad. |
| `eval/seeded_defects.py` | Seeded-defect evaluation against a keyword-matching baseline. |
| `eval/kaggle.py` | Loads the Kaggle dataset and rebuilds resume and job ad text from it. |
| `eval/kaggle_eval.py` | Agreement with `matched_score`, and seeded defects on the Kaggle resumes. |
| `eval/per_job.py` | Agreement with `matched_score` for each job ad. |
| `eval/name_swap.py` | Name-swap fairness audit. |
| `eval/timing.py` | Times a complete diagnosis for a PDF and a DOCX. |
| `eval/pdfgen.py` | Makes the one- and two-column test PDFs. |

### Rubric match score

| Criterion | Weight |
|---|---|
| Required skills | 40 |
| Preferred skills | 10 |
| Experience | 20 |
| Education | 20 |
| Evidence (projects, experience) | 10 |

## Evaluation

Saved outputs are in `results/`.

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

Download `resume_data.csv` from the
[Resume Dataset](https://www.kaggle.com/datasets/saugataroyarghya/resume-dataset) by Saugata
Roy Arghya (2024, CC BY-NC 4.0) and put it in `data/`, which is git-ignored. It has 344 structured resumes,
339 of them paired with all 28 job ads and five with only some, plus a `matched_score` per
pair. The 13 IT jobs give 4,425 pairs from 342 of the resumes. `eval/kaggle.py` documents how rows become resume and ad text: a placeholder contact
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
- Base pairs cover only 8 of the 13 jobs; the other 5 produced no clean, well-matched
  pair. The resumes skew experienced, and the ads come from one job market.
- The 10 "reword" top-1 misses are ties with an existing possible finding of equal
  severity; the injected reason was still in the top 3 in every case.

`python -m eval.per_job` breaks the agreement down by job ad. WhyNot agrees more than the
keyword checker on 10 of the 13.

### Name-swap fairness audit

```bash
python -m eval.name_swap
```

Inserts 16 synthetic names from four groups (Malay, Chinese, Indian, international) into
every Kaggle IT pair: 70,800 diagnoses (about 15 minutes on a laptop). The first run found that names such as "Arun R"
were read as the R programming language (the score and likely reasons changed in 267
diagnoses, all for AI Engineer, the only IT ad that lists R). The name line is now left
out of skill matching and word counts. After the fix, 0 of 70,800 diagnoses change and the
impact ratio is 1.00 for every group. A quick version runs in the tests
(`test_name_swap_gives_identical_diagnosis`).

### Speed

```bash
python -m eval.timing
```

The median time for a complete diagnosis over 30 runs was 40 ms for a PDF and 19 ms for a
DOCX, on a laptop with an Intel Core i7-13650HX. Times vary by machine.

### User feedback

Two IT participants, a final-year student and a fresh graduate, tried the tool with their own
resumes and filled in an anonymous form.

| Statement (1 = low, 5 = high) | Mean |
|---|---|
| Easy to use | 5.0 |
| Reasons easy to understand | 5.0 |
| Correctly showed why the application might be rejected | 4.5 |
| Suggested fixes were useful | 4.5 |
| Trust in the tool with their resume | 3.0 |

Both know the author and there are only two of them, so these are early impressions, not
evidence that generalises.

## Privacy

Uploaded files are processed in memory and never written to disk. Uploads are limited to
5 MB and 10 pages. A DOCX has no fixed pages, so its length is estimated at 500 words a page.
Streamlit usage statistics are switched off in `.streamlit/config.toml`.

## Known limits

- English, entry-level IT roles only; the skill list is hand-curated.
- Skills are matched by name. A resume that shows a skill without naming it isn't credited,
  which is also how most keyword filters behave.
- Experience only counts date ranges under an experience/internship heading.
- Soft skills ("good communication") aren't checked; they can't be verified from text.

## License

The code is under the [MIT License](LICENSE). The Kaggle dataset isn't included and has its
own license (CC BY-NC 4.0).
