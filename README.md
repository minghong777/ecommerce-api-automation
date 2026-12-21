# CommerceFlow — E-commerce Operations Reporting

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://ecommerce-api-automation.streamlit.app/)

**Live Demo:** [https://ecommerce-api-automation.streamlit.app/](https://ecommerce-api-automation.streamlit.app/)

Operations and finance teams often rebuild the same sales report by hand: pull product data, clean order records, add up revenue, then paste the result into a spreadsheet. That process is slow, easy to get wrong, and hard to audit when two people produce two different totals.

CommerceFlow automates that reporting loop with a Streamlit dashboard and a standalone CLI. It collects public product metadata, generates a consistent set of fictional orders, calculates sales with integer USD cents, and produces downloadable CSV, JSON, and Excel reports that can also be synchronized to Google Sheets. **DEMO / SYNTHETIC DATA:** all customers, orders, and revenue are fictional. This is a demonstration of API integration, data automation, and reporting controls, not a live store, a client engagement, or measured business performance.

Built by **Ming-Hong Wei (魏名宏)** for FinTech and Web3 Business Development, Growth, and Client Relationship roles. GitHub: [minghong777](https://github.com/minghong777).

![Synthetic sales dashboard](docs/portfolio/screenshots/01-dashboard.png)

<details>
<summary>View orders, analytics, and report export</summary>

**Orders and line items**

![Synthetic orders explorer](docs/portfolio/screenshots/02-orders.png)

**Sales analytics**

![Synthetic sales analytics and reconciliation](docs/portfolio/screenshots/03-sales-analytics.png)

**Downloadable reports**

![CSV, JSON, and Excel report export](docs/portfolio/screenshots/04-report-export.png)

</details>

[Verified Google Sheets API read-back](docs/portfolio/screenshots/06-google-sheets-verification.png) · [Demo walkthrough](docs/DEMO.md)

The public demo is hosted on Streamlit Community Cloud and may take a moment to wake after inactivity. No account, API key, or Google login is required. Start on **Overview**, then use sidebar filters, **Orders Explorer**, **Sales Analytics**, and **Report Export**. Offline mode is the default; **API Connection / Data Source → Fetch products from DummyJSON** is optional. **Google Sheets Integration** previews a report only. Authorized synchronization runs separately through the CLI. No scheduled jobs are enabled.

- Source: [https://github.com/minghong777/ecommerce-api-automation](https://github.com/minghong777/ecommerce-api-automation)
- Case study: [PORTFOLIO.md](PORTFOLIO.md)
- Validation history: [VALIDATION.md](VALIDATION.md)
- Hosting notes: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)

## Verified features

- **Overview:** source disclosure, sales KPIs with period comparisons, refund and cancellation rates, a copyable client operations summary, daily trend, top products, and recent orders.
- **API Connection / Data Source:** upload and map CSV/XLSX order files, download a sample CSV template, or explicitly fetch DummyJSON product metadata. Uploads support UTF-8, UTF-8-SIG, Big5, and Latin-1 CSV, are capped at 10 MB and 5,000 rows, and become the active dataset across all workspaces. A reset returns to the demo dataset. API fetches exclude vehicles, motorcycles, and men's/women's watches; failed fetches leave the active dataset unchanged.
- **Orders Explorer:** shared order-ID search, inclusive UTC date range, and status filters, with normalized orders and purchase-time line items.
- **Sales Analytics:** revenue trend, status breakdown, product and category performance, customer segments, and financial reconciliation.
- **Report Export:** in-memory CSV, JSON, and a styled Excel workbook with Summary, Orders, OrderItems, and TopProducts sheets.
- **Google Sheets Integration:** credential status and filtered dry-run preview on the public app; trusted CLI synchronization for authorized writes. Scheduling examples stay inactive until configured on a trusted machine.
- Shared sidebar filters apply to KPIs, charts, tables, and exports. Selecting no statuses gives an empty result. The API catalog preview is independent of order filters.
- Integer USD cents for all internal money fields, with `Decimal` and `ROUND_HALF_UP` conversion from API prices.
- CSV and Excel formula-injection protection for strings that start with `=`, `+`, `-`, or `@`, including leading whitespace.
- Automated tests for generation, money rules, API failures, exports, Sheets sync, and dashboard workspaces.

[DummyJSON products](https://dummyjson.com/docs/products) supplies public sample product metadata only (`id`, `title`, `category`, `price`). It does **not** supply dashboard orders or revenue. The bundled `assets/products.json` catalog is authored fictional data. A fixed seed (`20261022`) produces 240 synthetic orders, 40 fictional customers (`Demo Customer 001`, and so on), and purchase-time line items dated October 1–December 20, 2026 UTC. Switching catalogs regenerates orders and can change revenue. A live catalog is capped at 500 raw records and excludes vehicle, motorcycle, and men's/women's watch categories.

## Verified results

- Offline baseline: **240** synthetic orders, **186** recognized orders, **USD 43,204.59** recognized sales, AOV **USD 232.28**, **1,142** units.
- Money is stored as integer USD cents, so totals reconcile without floating-point drift.
- CSV and Excel exports neutralize spreadsheet formula injection.
- On **2026-10-23**, two authorized Google Sheets synchronizations and full API read-back matched every cell, kept **240** unique orders, and produced **0** duplicates.
- Both snapshots contained 19 summary data rows, 240 orders with 240 unique IDs, and 12 product-sales rows. Recognized synthetic sales reconciled to USD 43,204.59. The existing unrelated worksheet was retained.
- These Sheets results are historical, not a live connection indicator. Credentials and destination identifiers are excluded from this repository.

Sanitized evidence: [docs/portfolio/sheets-verification.json](docs/portfolio/sheets-verification.json). Full dated record: [VALIDATION.md](VALIDATION.md).

## Architecture

```mermaid
flowchart LR
  DummyJSON[DummyJSON Products API] --> Client[src/api_client.py]
  Catalog[assets/products.json] --> Demo[src/demo_data.py]
  Client --> Transform[src/transform.py]
  Transform --> Models[src/models.py]
  Demo --> Models
  Models --> Metrics[src/metrics.py]
  Metrics --> Dashboard[app.py Streamlit UI]
  Metrics --> Reports[src/reports.py]
  Reports --> CLI[src/automation.py]
  CLI --> Sheets[src/sheets.py]
```

`api_client` and `demo_data` supply product catalogs; `transform` and `models` normalize records into immutable entities with integer-cent money. `metrics` applies shared filters and calculates KPIs, trends, and product allocations. The Streamlit dashboard and the `automation` CLI are separate presentation layers; only the CLI writes Google Sheets through `sheets`.

### Normalized schema

| Entity | Fields |
| --- | --- |
| Products | product_id, title, category, unit_price |
| Customers | customer_id, display_name |
| Orders | order_id, customer_id, order_date, status, shipping_fee, discount_amount |
| OrderItems | order_id, product_id, quantity, unit_price_at_purchase |

All internal money fields are integer USD cents, including names such as `unit_price`. IDs are unique; order, customer, and product foreign keys must exist. Order-product pairs are unique, quantities are positive integers, timestamps are timezone-aware, and each order must have items. Discounts cannot exceed merchandise totals. Unit prices are bounded at USD 1,000,000.

## Core metrics

Merchandise subtotal is `sum(quantity × unit_price_at_purchase)`. Full charge is `subtotal − discount_amount + shipping_fee`.

| Metric | Definition |
| --- | --- |
| Selected GMV | Merchandise subtotal for all selected orders, including pending, cancelled, and refunded; shipping and discounts excluded |
| Paid GMV | Subtotals for statuses `paid`, `shipped`, `completed` |
| Discounts | Discounts for those three recognized statuses |
| Shipping fees | Shipping for those three recognized statuses |
| Recognized sales / net sales | Paid GMV − paid discounts + paid shipping |
| Paid order count | Number of selected paid, shipped, or completed orders |
| AOV | Recognized sales ÷ paid order count, half-up rounded to a cent; zero when no paid orders |
| Units sold | Quantities on paid, shipped, or completed orders |
| Refunds | Full charge of orders currently marked `refunded`, including shipping |
| Cancelled orders / cancelled GMV | Count and merchandise value of selected cancelled orders; zero recognized sales |
| Daily sales | Recognized sales by original UTC order date; missing days shown as zero |
| Top product revenue | Recognized merchandise revenue after allocated discounts; excludes shipping |
| Status distribution | Count by current status among selected orders |

Only full refunds are modeled. Refunded orders have zero current recognized revenue and units sold; the original charge is disclosed as refunds and is not subtracted again. Pending and cancelled orders have zero recognized sales. `paid`, `shipped`, and `completed` are mutually exclusive current statuses. AOV includes shipping. Taxes and payment-processing fees are not modeled. These are demo operational metrics, not an accounting ledger.

Purchase-time prices are preserved independently of the product catalog. Product-level discounts use integer division and largest-remainder allocation; ties use ascending product ID. Product revenue plus recognized shipping therefore equals net sales. Dollar floats are used only for UI display and chart plotting.

## Safety controls

| Control | Behavior |
| --- | --- |
| Money | Integer USD cents internally; export amounts are exact decimal strings in USD |
| CSV | Filtered normalized orders, UTF-8 BOM, stable headers even for empty selections |
| JSON | Disclosure, source, UTC generation time, filter metadata, summary, orders, items, and product performance |
| Excel | Summary, Orders, OrderItems, TopProducts; styled headings and frozen rows |
| Formula injection | CSV/Excel strings starting with `=`, `+`, `-`, or `@` (including leading whitespace) are prefixed with an apostrophe; invalid XML controls are removed. JSON preserves text and is not executed |
| Export handling | Files are generated in memory, capped at 10 MB, and not stored by the application |
| API transport | HTTPS, explicit timeouts, at most 3 attempts per page with 0.25/0.5-second backoff for transport failures and HTTP 408/429/500/502/503/504. Other HTTP errors fail immediately |
| API limits | Streamed responses capped at 2 MB per page. Pagination checks totals, offsets, duplicates, and progress. Dataset limits: 500 products, 5,000 orders, 25,000 items |
| Public app | Refuses a credentialed environment. No Google Secrets or spreadsheet destination. Sheets writes stay in a separate private CLI process |
| Data handling | No arbitrary execution, credentials, customer PII, or external tracking. Only the public product dataset is shared through cache |

## Local quick start

Python 3.11+ is required; 3.12 is tested. The dashboard and CLI dry-run need no API keys, paid services, or credentials.

```bash
git clone https://github.com/minghong777/ecommerce-api-automation.git
cd ecommerce-api-automation
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app.py
```

Use any available Python 3.11+ executable in place of `python3.12`. The default URL is `http://localhost:8501`. If port 8501 is occupied:

```bash
.venv/bin/python -m streamlit run app.py --server.port 8502
```

Alternatively, with `uv`:

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

Start offline; use **API Connection / Data Source → Fetch products from DummyJSON** to opt into network access.

Stack: Python 3.11+, Streamlit >=1.66.1, httpx, pandas, Plotly, openpyxl, pytest. Optional Google Sheets writes use `google-auth` service-account authentication configured outside the repository. Optional Playwright is used for browser verification only.

## CLI & Google Sheets sync

The standalone CLI supports credential-free dry-run previews, local exports, and authorized Google Sheets snapshots. Writes use dedicated worksheets, service-account credentials, and idempotent atomic report snapshots. Existing unmanaged worksheet data is always refused. Cron and GitHub Actions examples under `examples/` stay inactive.

```bash
.venv/bin/python -m src.automation --help
.venv/bin/python -m src.automation --dry-run
.venv/bin/python -m src.automation --export-dir artifacts/automation
```

**Before real synchronization, read [Phase 3 setup and synchronization strategy](docs/PHASE3.md).** That guide covers Google authorization, protected credentials, exact command examples, data replacement semantics, retry and unknown-outcome behavior, scheduling, exit codes, and hosting limitations. Dry-run performs no Google requests and is not proof of remote access. Real Google writes have been verified separately; no scheduler has been activated.

Read all actual managed target values back without writing:

```bash
.venv/bin/python scripts/verify_sheets.py --evidence artifacts/readback.json
```

This command requires a securely configured environment. It fails if any cell, row count, order ID, or financial reconciliation differs from the expected offline report. Generated evidence excludes spreadsheet IDs and account credentials.

## Tests

```bash
.venv/bin/python -m pytest -q
```

GitHub Actions runs the same pytest suite on every push and pull request (Python 3.12). Tests cover deterministic generation, offline fixtures, referential integrity, integer currency and rounding, refund and cancellation policies, filters, reconciliation, exact exports, empty exports, formula injection, mocked API retries, errors, and pagination, Google Sheets synchronization, and Streamlit workspaces.

Optional real-browser verification (with the app running on port 8502 and Google Chrome installed):

```bash
uv pip install --python .venv/bin/python playwright
.venv/bin/python scripts/browser_check.py
```

This checks desktop navigation, actual downloads, filtered JSON export, and a 390-pixel mobile viewport. Outputs and screenshots are placed in ignored `artifacts/`.

## Streamlit Community Cloud deployment

**Live Demo:** [https://ecommerce-api-automation.streamlit.app/](https://ecommerce-api-automation.streamlit.app/)

The dashboard is deployed on Streamlit Community Cloud. Open the live demo to explore synthetic sales KPIs, filters, analytics, and CSV, JSON, and Excel downloads without a local install. The app may sleep after inactivity. Secrets stay empty: do not configure Google credentials or a spreadsheet destination in the public app.

1. Push this repository to GitHub and sign in to Streamlit Community Cloud.
2. Create an app from `minghong777/ecommerce-api-automation`, branch `main`, select `app.py` as the entry point, and choose Python 3.12.
3. Leave **Secrets** empty. The public web entrypoint refuses a credentialed environment. Google Sheets writes remain available only in a separately authorized private CLI process.

Further hosting details: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). Never substitute a private spreadsheet URL for the public demo link.

## Demo limitations

Synthetic data cannot establish actual business performance. Refunds have no separate refund timestamps, so this demo is a current-status view grouped by original order date, not period cash flow. There are no partial refunds, tax, FX, inventory updates, real checkout, persistent storage, logins, or an installed background scheduler. Catalog changes on the public DummyJSON service may change generated results. Network latency can trigger bounded retries; offline mode remains fully usable.

## License

MIT. See [LICENSE](LICENSE).
