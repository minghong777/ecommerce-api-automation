# Streamlit Community Cloud hosting notes

**Status:** publicly deployed at https://ecommerce-api-automation.streamlit.app/.
The source repository is https://github.com/minghong777/ecommerce-api-automation.
The Community Cloud app may sleep after inactivity and can be woken from the
public URL. No scheduler has been activated. Google credentials and the private
spreadsheet destination are not configured in the public app.

## Exact deployment configuration

| Setting | Value |
|---|---|
| Repository | `minghong777/ecommerce-api-automation` |
| Branch | `main` |
| Main file path | `app.py` |
| Python version | `3.12` (select in Advanced settings) |
| Dependency file | Root `requirements.txt` |
| Streamlit settings | `.streamlit/config.toml` |
| Secrets | **Leave empty** |
| Google credentials | **Do not configure in the public app** |
| Spreadsheet ID / private URL | **Do not configure in the public app** |
| Public URL | https://ecommerce-api-automation.streamlit.app/ |

Streamlit >=1.66.1 is required by the current layout API usage. The earlier lower
bound 1.45 allowed unsupported `width='stretch'` calls and has been corrected.
`requirements-lock.txt` is a record of the original tested local environment;
Community Cloud installs the root `requirements.txt`, not that snapshot. No
`packages.txt`, Chrome installation, API key, or Playwright dependency is required
for the deployed app. Browser verification tools are optional developer dependencies.

## Public/private boundary

- `app.py` serves only deterministic synthetic commerce data, charts, exports, and
  a Sheets dry-run preview. A product API fetch does not fetch customer orders.
- The web entrypoint stops with a safe message if service-account credential
  environment variables are present. It does not load the credentials or request
  Google tokens. Public deployment settings must still contain **no credentials**.
- No credential upload/input, Google write button, or scheduled callback exists.
- Google Sheets writes remain available in the separate local `src.automation` CLI
  when a trusted private process is explicitly configured and invoked with `--sync`.
- Historical Sheets evidence is dated and sanitized. It is not a live connection
  indicator, and no Google token or private destination belongs in the public app.
- No local absolute path is required by the application. Fixtures resolve relative
  to the source location. Setup examples use repository-relative working directories.

## Checks completed locally

Run from the project root:

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m src.automation --dry-run
.venv/bin/python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8502
# In another terminal, optional developer browser check:
.venv/bin/python scripts/browser_check.py --url http://127.0.0.1:8502
```

GitHub Actions also installs root requirements and runs pytest on push and pull
request. See VALIDATION.md for dated results.

## Redeploying or reviewing the public app

1. Sign in to https://share.streamlit.io using the owner account.
2. Confirm the repository, branch, and entrypoint from the table above.
3. Keep **Secrets empty**. Do not paste service-account JSON, a private key, or
   spreadsheet configuration.
4. Open https://ecommerce-api-automation.streamlit.app/ in a private/incognito
   window. If the Community Cloud sleep screen appears, wake the app.
5. Verify the six workspaces, offline data, mobile layout, and CSV/JSON/Excel
   downloads without signing in to Google.
6. Confirm the Sheets page is preview-only.

These hosting steps need no new Google Cloud project, service account, Google
OAuth consent, or paid resource for the public demo.

Official references:

- [Community Cloud deployment](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)
- [Dependency installation](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies)
- [Streamlit 1.45 dataframe API](https://docs.streamlit.io/1.45.0/develop/api-reference/data/st.dataframe)

## Release and scheduling boundary

The public GitHub repository and Streamlit demo are available for portfolio
review. Scheduling templates remain inactive under `examples/`, outside the
Sheets-sync workflow path. `.github/workflows/ci.yml` runs tests only; it does
not synchronize Google Sheets. Cron and a private Sheets job are not part of the
public Streamlit deployment. See PHASE3.md for separately authorized private
automation.
