# CommerceFlow case study

**Candidate:** Ming-Hong Wei (魏名宏)  
**Background:** Computer Science graduate, National Dong Hwa University  
**Target roles:** FinTech and Web3 business development, growth, and client relationship  
**Project role:** Designed and built a Python operations-reporting demo that connects APIs, exact financial calculations, dashboards, and spreadsheet delivery.

This case study is written for hiring managers and business stakeholders. It shows how a technical workflow can be explained in operational terms: what problem it solves, who uses the output, and which results were actually verified.

## The business problem

Sales and operations reporting often depends on a fragile handoff. Someone exports product or order data, rebuilds totals in a spreadsheet, and sends a file that other teams treat as official. Common failure modes are familiar in payments, commerce, and client operations:

- Two reports disagree because filters, refunds, or rounding were applied differently.
- Spreadsheet formulas execute untrusted text from an upstream system.
- A recurring Google Sheets update appends duplicate rows or overwrites a tab that people were editing by hand.
- Stakeholders cannot tell whether a number came from a live system, a cached extract, or a one-off calculation.

CommerceFlow is a compact demonstration of the controls that make an operations report usable in a business conversation: one definition of revenue, one filtered dataset, exact money, safe exports, and a verified spreadsheet snapshot.

## What was delivered

CommerceFlow is an independent Python project with a Streamlit dashboard and a standalone command-line job.

1. **Collect product data** from a public API, or start from a bundled offline catalog.
2. **Normalize commerce records** into products, customers, orders, and line items.
3. **Calculate shared KPIs** for every chart, table, and export from the same filters.
4. **Export CSV, JSON, and Excel** reports for operations review.
5. **Synchronize a Google Sheets snapshot** through a private CLI, then read every cell back through the API.

All customers, orders, and revenue in the demo are synthetic. The public product API supplies catalog metadata only.

## Business value

| Need | How the project addresses it |
|---|---|
| Faster operations reporting | Shared filters drive KPIs, order review, analytics, and downloads from one dataset, so a weekly pack does not have to be rebuilt by hand. |
| Financial accuracy | Internal amounts are integer USD cents. Recognized sales, discounts, shipping, refunds, and product allocations are documented and reconciled. |
| Spreadsheet safety | CSV and Excel exports neutralize formula-like text. Google Sheets writes store values as explicit strings so imported text cannot become a live formula. |
| Trusted recurring delivery | A dedicated CLI replaces app-owned report tabs as one snapshot, refuses unmanaged worksheets, and can be checked by reading every cell back. |
| Evidence over claims | Automated tests cover money rules, API failures, exports, sync behavior, and the dashboard. Historical Sheets evidence is dated and sanitized. |

These controls matter in FinTech and Web3 client work as well as e-commerce: counterparties ask where a number came from, whether it can be reproduced, and whether a spreadsheet handoff is safe to share.

## Verified results

Offline baseline, July–September 2026 UTC, bundled fictional catalog:

- 240 orders; 186 recognized paid/shipped/completed orders
- Recognized sales: **USD 43,204.59**
- Average order value: **USD 232.28**
- Units sold: **1,142**

Authorized Google Sheets verification on 2026-10-23:

- Two real synchronizations completed
- Full API read-back matched every managed cell
- 240 unique orders, **zero duplicates** after the repeat run
- Summary, orders, and product sales reconciled to the same recognized-sales total
- An unrelated existing worksheet was left unchanged

The public dashboard is preview-only. It does not hold Google credentials and does not write to Sheets. No cron job or scheduled Sheets workflow is enabled.

## How this maps to business development and client work

The useful skill is translation. An engineer needs the retry policy, integer-cent model, and ownership markers. A client or operations lead needs to know which orders count as revenue, why a refund is shown separately, and whether last night’s spreadsheet matches the dashboard. This project practices both sides of that conversation:

- Define the metric before presenting the chart.
- Separate demo data from live-system claims.
- Show the evidence: tests, read-back counts, and reconciliation totals.
- Keep private credentials and destination IDs out of public materials.

## Screenshots

| Order | File | Caption |
|---|---|---|
| 1 | `docs/portfolio/screenshots/01-dashboard.png` | Operations dashboard with synthetic sales KPIs, daily trends, and product performance. |
| 2 | `docs/portfolio/screenshots/02-orders.png` | Normalized order explorer with date, status, and order-ID filters. |
| 3 | `docs/portfolio/screenshots/03-sales-analytics.png` | Sales analytics and financial reconciliation using integer-cent calculations. |
| 4 | `docs/portfolio/screenshots/05-api-integration.png` | Public product API integration. Orders and revenue remain synthetic. |
| 5 | `docs/portfolio/screenshots/04-report-export.png` | Filtered CSV, JSON, and Excel business reports. |
| 6 | `docs/portfolio/screenshots/06-google-sheets-verification.png` | Historical Google Sheets read-back from 2026-10-23. This is dated evidence, not a live connection. |

## Links

- **Source code:** https://github.com/minghong777/ecommerce-api-automation
- **Live demo:** https://ecommerce-api-automation.streamlit.app/
- **Validation record:** [VALIDATION.md](VALIDATION.md)
- **Walkthrough:** [docs/DEMO.md](docs/DEMO.md)

The live demo is hosted on Streamlit Community Cloud and may need a moment to wake after inactivity. It uses synthetic data and requires no Google login. The source repository is public. Service-account credentials and private spreadsheet destinations are excluded from GitHub and from the public Streamlit environment.

## Disclosure

Independent portfolio project. DEMO / SYNTHETIC DATA. No real client engagement, customer records, transactions, or actual revenue.
