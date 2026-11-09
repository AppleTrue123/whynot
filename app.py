"""WhyNot web interface. Run with:  streamlit run app.py"""

from __future__ import annotations

import html

import streamlit as st

from whynot import diagnose_file
from whynot.education import LEVEL_LABEL
from whynot.extract import ExtractionError
from whynot.roles import ROLES

st.set_page_config(page_title="WhyNot", page_icon="❔", layout="centered")

BADGE = {
    "likely": ("Likely", "#b42318", "#fee4e2"),
    "possible": ("Possible", "#b54708", "#fef0c7"),
    "outside": ("Outside your resume", "#475467", "#f2f4f7"),
}

st.markdown("""
<style>
.badge {display:inline-block;font-size:.75rem;font-weight:600;padding:.15em .7em;border-radius:999px;margin-bottom:.4rem}
.fix {color:#0f766e;font-weight:500}
</style>""", unsafe_allow_html=True)

st.title("WhyNot")
st.markdown("**Rejected? Find out why.** Upload your resume and the job ad to get an educated "
            "guess at why the application may have been turned down, and what to fix next time.")
st.info("This is an advisory guess, not the employer's actual decision. Your resume is processed "
        "in memory and not stored.", icon="ℹ️")

with st.form("diagnose"):
    upload = st.file_uploader("Your resume", type=["pdf", "docx"],
                              help="PDF or DOCX, up to 5 MB.")
    mode = st.radio("What did you apply for?", ["I have the job ad", "Use a typical role"],
                    horizontal=True)
    job_ad = st.text_area("Paste the job ad", height=200,
                          placeholder="Paste the full job description, including the requirements.")
    role = st.selectbox("Typical role (used if you don't paste an ad)", list(ROLES))
    submitted = st.form_submit_button("Find out why", type="primary")

if submitted:
    use_ad = mode == "I have the job ad"
    if upload is None:
        st.error("Please upload your resume first.")
        st.stop()
    if use_ad and not job_ad.strip():
        st.error("Please paste the job ad, or choose \"Use a typical role\".")
        st.stop()
    try:
        report = diagnose_file(upload.getvalue(), upload.name,
                               job_ad=job_ad if use_ad else None, role=None if use_ad else role)
    except ExtractionError as exc:
        st.error(str(exc))
        st.stop()

    st.divider()
    st.subheader("Your report")
    if not use_ad:
        st.caption(f"Compared with a typical \"{role}\" ad. A real job ad gives more specific results.")

    findings = [f for f in report.findings if f.confidence != "outside"]
    likely = sum(f.confidence == "likely" for f in findings)
    c1, c2, c3 = st.columns(3)
    c1.metric("Rubric match", f"{report.score}/100")
    c2.metric("Likely reasons", likely)
    c3.metric("Possible reasons", len(findings) - likely)

    if not findings:
        st.success("We didn't find a resume-side reason for this rejection. It may have come down "
                   "to things outside your resume (below).")

    for f in report.findings:
        label, fg, bg = BADGE[f.confidence]
        category = "" if f.confidence == "outside" else html.escape(f.category)
        with st.container(border=True):
            st.markdown(
                f'<span class="badge" style="color:{fg};background:{bg}">{label}</span> '
                f'<span style="color:#667085;font-size:.8rem">{category}</span>',
                unsafe_allow_html=True)
            st.markdown(f"**{html.escape(f.title)}**")
            st.markdown(html.escape(f.detail))
            if f.fix:
                st.markdown(f'<span class="fix">Fix: {html.escape(f.fix)}</span>', unsafe_allow_html=True)

    with st.expander("How the rubric match score is calculated"):
        st.caption("Each criterion has a fixed weight. The score is the sum of the points below.")
        for c in report.criteria:
            st.markdown(f"**{c.name}**: {c.points:g} / {c.weight} points ({html.escape(c.note)})")
            st.progress(c.fraction)

    with st.expander("The rubric we built from the ad"):
        r = report.rubric
        st.markdown(f"**Required skills:** {', '.join(r.required.values()) or 'none detected'}")
        for g in r.required_any:
            st.markdown(f"**Required, any one of:** {', '.join(g.values())}")
        st.markdown(f"**Preferred skills:** {', '.join(r.preferred.values()) or 'none detected'}")
        st.markdown("**Experience:** " + ("not stated" if r.min_years is None else
                                          "none required" if r.min_years == 0 else f"{r.min_years:g}+ years"))
        st.markdown("**Qualification:** " + (LEVEL_LABEL[r.degree_level] if r.degree_level else "not stated")
                    + (f" in {', '.join(r.degree_fields)}" if r.degree_fields else "")
                    + (" (or related field)" if r.related_field_ok else ""))

    with st.expander("What a screening system can read from your resume"):
        st.caption("This is the plain text we extracted. If something is missing or jumbled here, "
                   "an applicant tracking system probably sees the same problem.")
        st.text(report.extracted_text or "(no text could be extracted)")
