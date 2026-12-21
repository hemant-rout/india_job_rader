import pandas as pd
from matching import add_skill_match_scores, normalize_jobs


def test_normalize_excludes_old_and_missing_dates():
    now = pd.Timestamp.now(tz="UTC")
    frame = pd.DataFrame({
        "title": ["Recent", "Old", "Unknown"],
        "date_posted": [now - pd.Timedelta(days=2), now - pd.Timedelta(days=9), None],
        "job_url": ["a", "b", "c"],
    })
    out = normalize_jobs(frame, None, False)
    assert out["title"].tolist() == ["Recent"]


def test_skill_match_is_explainable_and_exclusion_penalizes():
    frame = pd.DataFrame({
        "title": ["Senior Python Data Engineer", "Python Support Engineer"],
        "description": ["Spark and SQL platform", "Python customer support"],
        "company": ["A", "B"],
    })
    out = add_skill_match_scores(
        frame, ["Python", "Spark", "SQL"], excluded_terms=["support"], seniority="Senior"
    )
    assert out.loc[0, "match_score"] > out.loc[1, "match_score"]
    assert "python" in out.loc[0, "matched_skills"]
    assert out.loc[1, "excluded_match"] == "support"
