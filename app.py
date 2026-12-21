from __future__ import annotations

import os
import time
from datetime import datetime, timezone
from typing import Any

import pandas as pd
import streamlit as st
from jobspy import scrape_jobs

from matching import add_skill_match_scores, normalize_jobs

st.set_page_config(page_title="India Job Radar", page_icon="🎯", layout="wide")

SITES = {
    "Naukri": "naukri",
    "LinkedIn": "linkedin",
    "Indeed": "indeed",
    "Glassdoor": "glassdoor",
    "Bayt": "bayt",
}
TOP_CITIES = [
    "Bengaluru", "Hyderabad", "Pune", "Mumbai", "Delhi NCR", "Gurugram",
    "Noida", "Chennai", "Kolkata", "Ahmedabad", "Jaipur", "Kochi",
    "Coimbatore", "Indore", "Chandigarh", "Visakhapatnam", "Remote",
]
JOB_TYPES = {
    "Any type": None,
    "Full-time": "fulltime",
    "Part-time": "parttime",
    "Contract": "contract",
    "Temporary": "temporary",
    "Internship": "internship",
    "Volunteer": "volunteer",
}
MAX_RESULTS_PER_SITE = 25
HOURS_OLD = 7 * 24
SESSION_DAILY_LIMIT = int(os.getenv("SESSION_DAILY_SEARCH_LIMIT", "3"))
COOLDOWN_SECONDS = int(os.getenv("SEARCH_COOLDOWN_SECONDS", "30"))


def check_quota() -> tuple[bool, str]:
    today = datetime.now(timezone.utc).date().isoformat()
    if st.session_state.get("quota_day") != today:
        st.session_state.quota_day = today
        st.session_state.search_count = 0
        st.session_state.last_search_at = 0.0
    used = st.session_state.get("search_count", 0)
    if used >= SESSION_DAILY_LIMIT:
        return False, f"Daily session limit reached ({SESSION_DAILY_LIMIT} searches). Try again tomorrow."
    remaining = COOLDOWN_SECONDS - (time.time() - st.session_state.get("last_search_at", 0.0))
    if remaining > 0:
        return False, f"Please wait {int(remaining) + 1} seconds before searching again."
    return True, ""


@st.cache_data(ttl=900, show_spinner=False)
def search_jobs_cached(
    sites: tuple[str, ...], search_term: str, location: str, per_site: int,
) -> pd.DataFrame:
    return scrape_jobs(
        site_name=list(sites),
        search_term=search_term,
        location=location,
        results_wanted=per_site,
        hours_old=HOURS_OLD,
        country_indeed="India",
        verbose=0,
        fetch_description=False,
    )


def safe_text(value: Any, fallback: str = "Not provided") -> str:
    if value is None:
        return fallback
    try:
        if pd.isna(value):
            return fallback
    except (TypeError, ValueError):
        pass
    return str(value)


def init_state() -> None:
    st.session_state.setdefault("jobs", pd.DataFrame())
    st.session_state.setdefault("application_status", {})
    st.session_state.setdefault("last_query", {})


init_state()

st.markdown("# 🎯 India Job Radar")
st.caption("Personal job search · India · postings from the last 7 days · newest first")
st.info(
    "Personal-use build. Search providers conservatively, rank results against skills you enter, "
    "then open the original listing in your own browser. Sign in and submit directly on the provider site."
)

with st.container(border=True):
    st.markdown("#### 1. Search filters")
    c1, c2, c3 = st.columns([1.35, 1, 1])
    with c1:
        selected_site_labels = st.multiselect(
            "Job sites (popular sources first)", list(SITES.keys()),
            default=["Naukri", "LinkedIn", "Indeed"], max_selections=4,
            help="Select up to four sources per search.",
        )
    with c2:
        job_type_label = st.selectbox("Job type", list(JOB_TYPES.keys()), index=0)
    with c3:
        city = st.selectbox("Location / city", TOP_CITIES, index=1)

    c4, c5, c6 = st.columns([2, 1, 1])
    with c4:
        search_term = st.text_input(
            "Target role / primary search phrase",
            placeholder="e.g. Senior Data Engineer, ML Engineer, GenAI",
        )
    with c5:
        remote_only = st.checkbox("Remote only", value=False)
    with c6:
        per_site = st.select_slider("Results per site", options=[5, 10, 15, 20, 25], value=15)

    st.markdown("#### 2. Your skills and preferences")
    st.caption("Enter skills as comma-separated phrases. Matching is calculated locally from returned job titles and any descriptions supplied by the provider.")
    s1, s2 = st.columns([2, 1])
    with s1:
        skills_text = st.text_area(
            "Skills to match",
            value="Python, SQL, Machine Learning, GenAI, Spark, Databricks, AWS",
            height=90,
            help="Example: Python, LangChain, RAG, FastAPI, Spark, AWS",
        )
    with s2:
        seniority = st.selectbox("Target seniority", ["Any", "Junior", "Mid-level", "Senior", "Lead", "Manager", "Director", "VP"])
        min_match = st.slider("Minimum skill-match score", 0, 100, 20, 5)

    p1, p2 = st.columns(2)
    with p1:
        preferred_terms = st.text_input("Preferred keywords (optional)", placeholder="platform, product company, MLOps")
    with p2:
        excluded_terms = st.text_input("Exclude keywords (optional)", placeholder="internship, support, sales")

    search_clicked = st.button("🔎 Find and rank jobs", type="primary", use_container_width=True)

if search_clicked:
    if not search_term.strip():
        st.warning("Enter a target role or primary search phrase.")
    elif not selected_site_labels:
        st.warning("Select at least one job site.")
    elif not [x.strip() for x in skills_text.split(",") if x.strip()]:
        st.warning("Enter at least one skill to calculate a skills match.")
    else:
        allowed, reason = check_quota()
        if not allowed:
            st.warning(reason)
        else:
            st.session_state.search_count = st.session_state.get("search_count", 0) + 1
            st.session_state.last_search_at = time.time()
            selected_sites = tuple(SITES[label] for label in selected_site_labels)
            location = "India" if city == "Remote" else f"{city}, India"
            try:
                with st.spinner("Searching selected providers and ranking matches..."):
                    raw = search_jobs_cached(selected_sites, search_term.strip(), location, int(per_site))
                    results = normalize_jobs(raw, JOB_TYPES[job_type_label], remote_only)
                    results = add_skill_match_scores(
                        results,
                        skills=[x.strip() for x in skills_text.split(",") if x.strip()],
                        preferred_terms=[x.strip() for x in preferred_terms.split(",") if x.strip()],
                        excluded_terms=[x.strip() for x in excluded_terms.split(",") if x.strip()],
                        seniority=seniority,
                    )
                    if not results.empty:
                        results = results[results["match_score"] >= min_match].sort_values(
                            ["match_score", "date_posted"], ascending=[False, False]
                        ).reset_index(drop=True)
                st.session_state.jobs = results
                st.session_state.application_status = {}
                st.session_state.last_query = {
                    "term": search_term.strip(), "location": location,
                    "sites": ", ".join(selected_site_labels),
                    "skills": skills_text, "seniority": seniority,
                }
                if results.empty:
                    st.info("No jobs met the current filters. Try a broader search phrase or lower the minimum match score.")
            except Exception as exc:
                st.error(
                    "A provider request failed. Pause before retrying, reduce selected sources, "
                    "or try another provider. No proxy rotation or aggressive retries are used."
                )
                st.caption(f"Error category: {type(exc).__name__}")

jobs = st.session_state.get("jobs")
if isinstance(jobs, pd.DataFrame) and not jobs.empty:
    st.divider()
    st.markdown("### 3. Ranked opportunities")
    meta = st.session_state.get("last_query", {})
    st.caption(f"{meta.get('term', '')} · {meta.get('location', '')} · Sources: {meta.get('sites', '')}")
    a, b, c, d = st.columns(4)
    a.metric("Matching jobs", len(jobs))
    b.metric("Average match", f"{jobs['match_score'].mean():.0f}%")
    c.metric("Companies", jobs["company"].nunique() if "company" in jobs else "—")
    d.metric("Sources", jobs["site"].nunique() if "site" in jobs else "—")

    table = pd.DataFrame({
        "Match": jobs["match_score"].map(lambda x: f"{x}%"),
        "Job title": jobs.get("title", ""),
        "Company": jobs.get("company", ""),
        "Location": jobs.get("location", ""),
        "Source": jobs.get("site", ""),
        "Posted": jobs["date_posted"].dt.strftime("%d %b %Y"),
    })
    if "job_type" in jobs:
        table["Type"] = jobs["job_type"]
    st.dataframe(table, use_container_width=True, hide_index=True)

    st.markdown("#### Review and apply in your browser")
    st.caption(
        "Each button opens the provider's original listing in a new browser tab. "
        "Log in directly on that provider's site; this app never asks for or stores your credentials."
    )
    for idx, job in jobs.iterrows():
        title = safe_text(job.get("title"), "Untitled role")
        company = safe_text(job.get("company"), "Company not listed")
        posted = job.get("date_posted")
        posted_text = posted.strftime("%d %b %Y") if pd.notna(posted) else "Date unavailable"
        score = int(job.get("match_score", 0))
        job_url = safe_text(job.get("job_url"), "")
        key = str(job.get("job_url") or f"{title}|{company}|{idx}")
        current_status = st.session_state.application_status.get(key, "Not reviewed")
        with st.expander(f"{score}% match · {title} — {company} · {posted_text}", expanded=False):
            st.write(f"**Location:** {safe_text(job.get('location'))} · **Source:** {safe_text(job.get('site'))}")
            st.write(f"**Matched skills:** {safe_text(job.get('matched_skills'), 'No direct skill overlap detected')}")
            if safe_text(job.get("excluded_match"), ""):
                st.warning(f"Excluded keyword found: {safe_text(job.get('excluded_match'))}")
            if safe_text(job.get("description"), ""):
                description = safe_text(job.get("description"))
                st.write(description[:3500] + ("…" if len(description) > 3500 else ""))
            if job_url.startswith(("https://", "http://")):
                st.link_button("🌐 Open job in my browser", job_url, use_container_width=True)
            status_options = ["Not reviewed", "Reviewed", "Interested", "Applied", "Skipped"]
            selected_status = st.selectbox(
                "My status (stored only in this active session)",
                status_options,
                index=status_options.index(current_status) if current_status in status_options else 0,
                key=f"status_{idx}",
            )
            st.session_state.application_status[key] = selected_status

    st.download_button(
        "⬇️ Download ranked results (CSV)",
        jobs.to_csv(index=False).encode("utf-8"),
        "india_job_radar_ranked_jobs.csv",
        "text/csv",
    )

with st.sidebar:
    st.markdown("### Personal usage guardrails")
    st.write(f"Searches this browser session today: **{st.session_state.get('search_count', 0)} / {SESSION_DAILY_LIMIT}**")
    st.write(f"Cooldown: **{COOLDOWN_SECONDS}s**")
    st.write("Search window: **last 168 hours**")
    st.write("Cache: **15 minutes**")
    st.divider()
    st.markdown("### Browser and credential privacy")
    st.write(
        "The app opens public job URLs in your browser. You sign in and submit on the provider's own website. "
        "No passwords, OTPs, cookies, access tokens, or browser profiles are collected or persisted."
    )
    st.write(
        "Application status and search results live only in the active Streamlit session. "
        "They are not saved to a database. A downloaded CSV is created only when you choose to download it."
    )
    st.divider()
    st.markdown("### Skill match scoring")
    st.write(
        "A transparent heuristic score uses exact skill phrase matches in the job title and any description "
        "already returned by the provider, plus preferred/excluded keywords and seniority hints. "
        "It is a relevance aid, not an AI hiring prediction."
    )

st.divider()
st.caption(
    "Provider coverage and fields vary. Respect each provider's terms and access limits. "
    "A provider may return incomplete dates or descriptions. Jobs without a verifiable posted date are excluded."
)
