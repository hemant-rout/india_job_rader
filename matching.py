from __future__ import annotations

import re
from typing import Iterable

import pandas as pd


def _clean_terms(terms: Iterable[str]) -> list[str]:
    return [str(term).strip().lower() for term in terms if str(term).strip()]


def normalize_jobs(frame: pd.DataFrame, job_type: str | None, remote_only: bool) -> pd.DataFrame:
    if frame is None or frame.empty:
        return pd.DataFrame()
    df = frame.copy()
    if "date_posted" not in df.columns:
        df["date_posted"] = pd.NaT
    df["date_posted"] = pd.to_datetime(df["date_posted"], errors="coerce", utc=True)
    cutoff = pd.Timestamp.now(tz="UTC") - pd.Timedelta(hours=168)
    df = df[df["date_posted"].notna() & (df["date_posted"] >= cutoff)]
    if job_type and "job_type" in df.columns:
        df = df[df["job_type"].astype(str).str.lower().str.contains(job_type.lower(), na=False)]
    if remote_only:
        if "is_remote" in df.columns:
            flags = df["is_remote"].fillna(False).astype(str).str.lower().isin(["true", "1", "yes"])
            df = df[flags]
        elif "location" in df.columns:
            df = df[df["location"].astype(str).str.contains("remote", case=False, na=False)]
    if "job_url" in df.columns:
        df = df.drop_duplicates(subset=["job_url"], keep="first")
    elif {"title", "company", "location"}.issubset(df.columns):
        df = df.drop_duplicates(subset=["title", "company", "location"], keep="first")
    return df.sort_values("date_posted", ascending=False).reset_index(drop=True)


def add_skill_match_scores(
    frame: pd.DataFrame,
    skills: Iterable[str],
    preferred_terms: Iterable[str] = (),
    excluded_terms: Iterable[str] = (),
    seniority: str = "Any",
) -> pd.DataFrame:
    """Add transparent rule-based skill-match score and explanation columns."""
    if frame is None or frame.empty:
        return pd.DataFrame() if frame is None else frame.copy()

    skill_terms = _clean_terms(skills)
    preferred = _clean_terms(preferred_terms)
    excluded = _clean_terms(excluded_terms)
    df = frame.copy()

    def row_text(row: pd.Series) -> str:
        parts = []
        for field in ("title", "description", "company", "location"):
            value = row.get(field, "")
            if value is not None and not pd.isna(value):
                parts.append(str(value).lower())
        return " ".join(parts)

    scores, matched_list, excluded_list = [], [], []
    for _, row in df.iterrows():
        title = str(row.get("title", "") or "").lower()
        text = row_text(row)
        matched = [skill for skill in skill_terms if re.search(r"(?<!\w)" + re.escape(skill) + r"(?!\w)", text)]
        title_hits = [skill for skill in skill_terms if re.search(r"(?<!\w)" + re.escape(skill) + r"(?!\w)", title)]
        preferred_hits = [term for term in preferred if term in text]
        excluded_hits = [term for term in excluded if term in text]

        # Skills are the primary signal; title overlap gets a modest bonus.
        score = (len(matched) / max(len(skill_terms), 1)) * 80
        score += min(len(title_hits) * 4, 12)
        score += min(len(preferred_hits) * 2, 8)
        score = min(score, 100)
        if excluded_hits:
            score = max(0, score - 35)

        if seniority != "Any":
            seniority_terms = {
                "Junior": ("junior", "entry level", "graduate", "associate"),
                "Mid-level": ("mid", "intermediate"),
                "Senior": ("senior", "sr.", "sr "),
                "Lead": ("lead", "principal"),
                "Manager": ("manager", "management"),
                "Director": ("director", "head of"),
                "VP": ("vp", "vice president"),
            }.get(seniority, ())
            if seniority_terms:
                has_seniority = any(term in title for term in seniority_terms)
                score = min(100, score + (5 if has_seniority else 0))

        scores.append(round(score))
        matched_list.append(", ".join(matched) if matched else "—")
        excluded_list.append(", ".join(excluded_hits))

    df["match_score"] = scores
    df["matched_skills"] = matched_list
    df["excluded_match"] = excluded_list
    return df
