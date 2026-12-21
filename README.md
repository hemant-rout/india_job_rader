# India Job Radar — v2 (Personal)

A personal Streamlit job-search dashboard built on [`python-jobspy`](https://github.com/speedyapply/JobSpy).

## v2 scope

- Personal-use deployment (not a public multi-tenant SaaS).
- Skills-based ranking using skills you enter; no resume upload required.
- Preferred and excluded keyword controls, seniority hint, and minimum match threshold.
- Browser-assisted workflow: opens the original job listing in a new browser tab; you authenticate and submit directly on the provider's website.
- Application status labels (`Reviewed`, `Interested`, `Applied`, `Skipped`) live only in the active Streamlit session.
- No provider credentials, cookies, OTPs, tokens, browser profiles, or passwords are requested, captured, or stored.
- Last 168 hours only; records with missing/unparseable posting dates are excluded.
- Newest-first table, duplicate removal, CSV export.
- Conservative request budget, caching, cooldown, and no proxy rotation or aggressive retries.

## Skill scoring

The score is a transparent heuristic, not an LLM or hiring prediction:
- Skill phrase overlap in title/description: up to 80 points.
- Skill matches in the title: up to 12 bonus points.
- Preferred keyword hits: up to 8 bonus points.
- Excluded keyword hits: 35-point penalty.
- Matching seniority hint: 5-point bonus.

Provider descriptions are not fetched separately (`fetch_description=False`) to reduce requests. If a source does not return descriptions in its normal search response, scoring will rely mainly on title/company/location text. Tune the skill list and minimum score to your search.

## Browser-assisted apply: important deployment limitation

A Streamlit app hosted on Render runs on a remote server. It cannot safely take over the user's local Chrome profile or reuse a user's already-authenticated browser session. This v2 therefore opens the provider's original listing in the user's browser using a normal link. The user signs in directly on that provider page, reviews the form, and submits manually.

This design intentionally does not automate login, CAPTCHA, OTP, form submission, or credential entry. It does not request or store provider credentials. Browser session data remains under the browser/provider's control.

## Request limits and privacy

Defaults:
- Up to 4 selected providers per search.
- Up to 25 results per provider.
- 168-hour query window and strict local date validation.
- 15-minute cache.
- 30-second cooldown.
- 3 searches per browser session per UTC day.
- No extra description fetches.
- No database, credential storage, or server-side application history.

The quota is a per-Streamlit-session guardrail, not a provider-enforced daily quota or a globally shared IP quota. It is suitable as a personal-use brake, not as an abuse/security boundary. If the app is shared, add authentication and Redis-backed shared quotas before exposing it broadly. Never attempt to evade provider rate limits; on 403/429, stop querying that source and respect its cooldown and terms.

## Run locally

Python 3.11 recommended.

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Deploy on Render

1. Push this folder to a GitHub repository.
2. In Render choose **New → Blueprint** and connect the repository.
3. Render reads `render.yaml`; deploy the web service.
4. For manual setup:
   - Build: `pip install -r requirements.txt`
   - Start: `streamlit run app.py --server.address 0.0.0.0 --server.port $PORT`
   - Health check: `/_stcore/health`

Render's free service may sleep when idle. Check current Render limits before deploying.

## Tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

## Provider compatibility

Provider names, availability, query semantics, fields, and access restrictions can change upstream. This is an unofficial JobSpy-based integration; review the provider's current terms and the upstream project's license before use.

## License

See `LICENSE`. The license for this project does not grant rights to provider content or override any provider's terms.
