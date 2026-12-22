"""Launch: streamlit run app.py"""
from dataclasses import asdict
from datetime import timezone
import os
import pandas as pd
import plotly.express as px
import streamlit as st
from src.api_client import APIError, fetch_products
from src.config import STATUSES
from src.demo_data import generate_dataset, offline_products
from src.metrics import Filters, calculate, daily_sales, filter_dataset, order_rows, status_distribution, top_products, period_comparison, issue_rates, category_breakdown, customer_segments, executive_summary, key_takeaways
from src.display import display_table
from src.reports import export_csv, export_excel, export_json, report
from src.upload import read_upload, detect_columns, dataset_from_frame, sample_csv
from src.models import ValidationError

st.set_page_config(page_title='CommerceFlow · Sales Dashboard', page_icon='🛍️', layout='wide')
# This entrypoint is public and preview-only. Private Sheets jobs use the CLI.
if any(os.environ.get(key) for key in ('GOOGLE_APPLICATION_CREDENTIALS', 'GOOGLE_SERVICE_ACCOUNT_JSON')):
    st.error('Google credentials must not be attached to this public dashboard. Remove them from the web environment and use the standalone CLI for private synchronization.')
    st.stop()
st.markdown('''<style>
.block-container{max-width:1440px;padding-top:2rem;padding-bottom:3rem}
h1{letter-spacing:-.045em} h2,h3{letter-spacing:-.025em}
[data-testid="stMetric"]{background:white;border:1px solid #dfe7ef;border-radius:14px;padding:18px}
[data-testid="stMetricValue"]{font-size:1.9rem}
.hero{padding:20px 24px;background:#162b45;border-radius:16px;color:#fff;margin-bottom:22px}
.hero p{color:#c5d7e6;margin:6px 0 0}.eyebrow{color:#52d5c0;font-size:12px;letter-spacing:2px;font-weight:700}
@media(max-width:640px){.block-container{padding:4.5rem 1rem 2rem}.hero{padding:18px}[data-testid="stMetricValue"]{font-size:1.5rem}}
</style>''', unsafe_allow_html=True)

@st.cache_data(ttl=900, max_entries=2, show_spinner=False)
def cached_products():
    return fetch_products()

@st.cache_data(max_entries=4, show_spinner=False)
def dataset(products):
    return generate_dataset(products)


def dollars(value: int) -> str:
    return f'${value / 100:,.2f}'


def display_rows(rows: list[dict]) -> pd.DataFrame:
    return display_table(rows)


def plot(fig):
    fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)',
                      margin=dict(l=10, r=10, t=25, b=10), font=dict(color='#162b45'),
                      colorway=['#087f8c', '#53b5a7', '#e3ac55', '#617ca5', '#d77777', '#a38cc5'])
    st.plotly_chart(fig, width='stretch', config={'displayModeBar': False})


def trend():
    frame = pd.DataFrame(daily_sales(selected, filters))
    frame['USD'] = frame['net_sales'] / 100
    st.subheader('Daily recognized sales')
    plot(px.area(frame, x='date', y='USD', color_discrete_sequence=['#087f8c'], labels={'date': 'Order date (UTC)', 'USD':'Recognized sales (USD)'}))


def products_chart():
    st.subheader('Top products')
    rows = top_products(selected)[:8]
    if rows:
        frame = pd.DataFrame(rows).sort_values('net_revenue')
        frame['USD'] = frame['net_revenue'] / 100
        plot(px.bar(frame, x='USD', y='title', orientation='h', color_discrete_sequence=['#087f8c'], labels={'title': 'Product', 'USD':'Recognized sales (USD)'}))
    else:
        st.info('No recognized product sales match these filters.')
    st.caption('Product revenue is after allocated discounts and excludes shipping.')

st.sidebar.title('CommerceFlow')
st.sidebar.caption('Sales insights and shareable reports')
page = st.sidebar.radio('Workspace', ['Overview', 'API Connection / Data Source', 'Orders Explorer', 'Sales Analytics', 'Report Export', 'Google Sheets Integration'])
st.sidebar.divider()
source = st.session_state.get('source', 'Bundled fictional products · offline')
is_upload = st.session_state.get('uploaded_dataset') is not None
data_label = 'MERCHANT UPLOAD · SESSION ONLY' if is_upload else 'DEMO / SYNTHETIC DATA'
products = st.session_state.get('products', offline_products())
data = st.session_state.get('uploaded_dataset') or dataset(products)
first = min(o.order_date.date() for o in data.orders)
last = max(o.order_date.date() for o in data.orders)
st.sidebar.subheader('Report filters')
st.sidebar.caption('Applied across every workspace and report. Dates use UTC (Coordinated Universal Time).')
start = st.sidebar.date_input('Start date · UTC', first, min_value=first, max_value=last)
end = st.sidebar.date_input('End date · UTC', last, min_value=first, max_value=last)
statuses = st.sidebar.multiselect('Order statuses', STATUSES, default=list(STATUSES))
search = st.sidebar.text_input('Search order ID', placeholder='DEMO-00042', max_chars=60)
if start > end:
    st.error('Start date must be on or before end date.')
    st.stop()
filters = Filters(start, end, tuple(statuses), search)
selected = filter_dataset(data, filters)
kpis = calculate(selected)
st.sidebar.caption(f'{len(selected.orders)} / {len(data.orders)} orders selected')
if st.session_state.get('uploaded_dataset') is not None:
    st.sidebar.success('Merchant upload is active')
    if st.sidebar.button('Reset to demo dataset', width='stretch'):
        st.session_state.pop('uploaded_dataset', None)
        st.session_state.pop('source_notice', None)
        st.session_state.pop('upload_file_signature', None)
        st.session_state.update(source='Bundled fictional products · offline', products=offline_products())
        st.rerun()
st.sidebar.info((data_label + '\n\nUploaded orders remain in this Streamlit session only. Currency: USD.') if is_upload else 'DEMO / SYNTHETIC DATA\n\nAll customers, orders, and revenue are fictional. Currency: USD.')
st.markdown('<div class="hero"><div class="eyebrow">INDEPENDENT PORTFOLIO PROJECT</div><h1 style="color:white;font-size:2rem;margin:8px 0">E-commerce Sales & Operations Dashboard</h1><p>Help your team understand sales, spot order issues, and share clear reports from one workspace.</p></div>', unsafe_allow_html=True)
st.markdown('**How to use this demo:** 1. Choose demo data or upload orders, then set sidebar filters. 2. Review Overview insights. 3. Download or preview reports.')
st.caption(f'{data_label} · {source} · {start} → {end} UTC')
st.header(page)
descriptions = {'Overview':'A quick view of sales, customer activity, and operational signals.', 'API Connection / Data Source':'Choose demo products or load your own order file.', 'Orders Explorer':'Find an order and review its items.', 'Sales Analytics':'Explore sales, products, categories, and customer groups.', 'Report Export':'Download the report for the current filters.', 'Google Sheets Integration':'Preview a report prepared for Google Sheets; this page does not write to Sheets.'}
st.caption(descriptions[page])
if not selected.orders:
    st.info('No orders match these filters. Try widening the date range, choosing more statuses, or clearing part of the order ID search.')

if page == 'Overview':
    comp = period_comparison(selected, filters)
    cards = st.columns(4)
    window = f"{comp['current_start']}–{comp['current_end']} vs {comp['prior_start']}–{comp['prior_end']}"
    cards[0].metric('Recognized sales', dollars(kpis['net_sales']), f"{comp['sales_delta_pct']:+.2f}% vs prior", help=f'Paid, shipped, and completed orders, including shipping and less discounts. Comparison: current {comp["current_start"]} to {comp["current_end"]}; prior {comp["prior_start"]} to {comp["prior_end"]}.')
    cards[1].metric('Paid orders', f"{kpis['paid_order_count']:,}", f"{comp['paid_orders_delta_pct']:+.2f}% vs prior", help=f'Orders with paid, shipped, or completed status. “Vs prior” compares {window}.')
    cards[2].metric('Average order value', dollars(kpis['average_order_value']), f"{comp['aov_delta_pct']:+.2f}% vs prior", help=f'Recognized sales divided by paid orders. “Vs prior” compares {window}.')
    cards[3].metric('Units sold', f"{kpis['units_sold']:,}", help='Total item quantity in paid, shipped, and completed orders.')
    st.caption('Paid orders include paid, shipped, and completed. Recognized sales include shipping; pending, cancelled, and fully refunded orders contribute zero.')
    issues = issue_rates(selected)
    extra = st.columns(3)
    extra[0].metric('Refund rate', f"{issues['refund_rate']:.2f}%", help='Share of selected orders that were fully refunded. A rising rate can point to product, delivery, or expectation problems.')
    extra[1].metric('Cancellation rate', f"{issues['cancellation_rate']:.2f}%", help='Share of selected orders that were cancelled before completion.')
    extra[2].metric('Issue rate', f"{issues['issue_rate']:.2f}%", help='Share of selected orders that were refunded or cancelled.')
    st.subheader('Key takeaways')
    for takeaway in key_takeaways(selected, filters): st.write('• ' + takeaway)
    st.subheader('Operations update')
    st.text_area('Copyable stakeholder update', executive_summary(selected, filters), height=180, label_visibility='collapsed')
    left, right = st.columns([1.2, 1])
    with left: trend()
    with right: products_chart()
    st.subheader('Recent orders')
    st.dataframe(display_rows(sorted(order_rows(selected), key=lambda r: r['order_date'], reverse=True)[:10]), hide_index=True, width='stretch')
elif page == 'API Connection / Data Source':
    st.subheader('Use your own orders')
    st.write('Upload CSV or Excel orders to make that dataset active across the whole workspace. Currency amounts are interpreted as USD.')
    st.download_button('Download sample CSV template', sample_csv(), 'commerceflow_orders_template.csv', 'text/csv', on_click='ignore')
    if st.button('Try with sample data', type='primary'):
        try:
            frame = read_upload('commerceflow_orders_template.csv', sample_csv().encode('utf-8'))
            new_data = dataset_from_frame(frame, detect_columns(frame.columns))
            st.session_state.update(uploaded_dataset=new_data, products=new_data.products,
                                    source='Bundled sample order template', source_notice='Sample orders loaded. Explore them in every workspace.')
            st.session_state.pop('upload_file_signature', None)
            st.rerun()
        except ValidationError as error: st.error(str(error))
    uploaded = st.file_uploader('Upload orders file · CSV or XLSX · max 10 MB', type=['csv','xlsx'])
    if uploaded is not None:
        try:
            content = uploaded.getvalue()
            signature = (uploaded.name, hash(content))
            if st.session_state.get('upload_file_signature') != signature:
                for field in ('order_id','order_date','product','category','quantity','unit_price','line_total','status','customer'):
                    st.session_state.pop('upload_map_'+field, None)
                st.session_state['upload_file_signature'] = signature
            frame = read_upload(uploaded.name, content)
            if len(frame) > 5000: raise ValidationError('Upload exceeds the 5,000 row limit.')
            if frame.empty: raise ValidationError('This file has headers but no order rows. Add at least one row and upload it again.')
            guesses = detect_columns(frame.columns)
            st.caption(f'{len(frame):,} rows detected. Confirm column mapping, then apply.')
            fields = ('order_id','order_date','product','category','quantity','unit_price','line_total','status','customer')
            labels = {'order_id':'Order ID','order_date':'Order Date','product':'Product / Title','category':'Category (optional)','quantity':'Quantity (optional)','unit_price':'Unit Price','line_total':'Line Total','status':'Order Status (optional)','customer':'Customer (optional)'}
            options = ['(Choose a column)'] + list(frame.columns)
            mapping = {}
            cols = st.columns(3)
            for index, field in enumerate(fields):
                default = guesses.get(field)
                ix = options.index(default) if default in options else 0
                mapping[field] = cols[index % 3].selectbox(labels[field], options, index=ix, key='upload_map_'+field)
                if mapping[field] == '(Choose a column)': mapping[field] = None
            if st.button('Apply uploaded orders', type='primary'):
                try:
                    new_data = dataset_from_frame(frame, mapping)
                    st.session_state.update(uploaded_dataset=new_data, products=new_data.products,
                        source=f"Merchant upload · {uploaded.name}", source_notice=f'Loaded and validated {len(new_data.orders):,} orders.')
                    st.rerun()
                except ValidationError as error: st.error(str(error))
        except ValidationError as error: st.error(str(error))
    if st.session_state.get('uploaded_dataset') is not None:
        st.success(f"Active upload: {len(data.orders):,} orders")
        if st.button('Reset to demo dataset'):
            st.session_state.pop('uploaded_dataset', None); st.session_state.pop('source_notice', None); st.session_state.pop('upload_file_signature', None); st.session_state.update(source='Bundled fictional products · offline', products=offline_products()); st.rerun()
    st.divider()
    st.subheader('Product catalog source')
    st.write('Retrieve public product metadata from DummyJSON, then generate fictional commerce records. The API does not provide this dashboard’s orders or revenue.')
    a, b = st.columns(2)
    if a.button('Fetch products from DummyJSON', type='primary', width='stretch'):
        try:
            with st.spinner('Fetching validated, paginated products…'):
                result = cached_products()
            if not result.products:
                raise APIError(f'All {result.excluded_count} fetched products were in excluded high-ticket categories. The current dataset is retained.')
            st.session_state.pop('last_fetch_error', None)
            st.session_state.update(products=result.products,
                source='DummyJSON public product API + synthetic commerce',
                fetch_info={'status': 'Success', 'timestamp': result.fetched_at.isoformat(), 'requests': result.requests, 'total': result.total, 'excluded': result.excluded_count},
                source_notice=f'Loaded {len(result.products)} validated products.')
            st.rerun()
        except APIError as error:
            st.session_state['last_fetch_error'] = str(error)
            st.error(str(error))
            st.info('The current dataset is retained. You can use bundled products below.')
    if b.button('Use bundled offline products', width='stretch'):
        st.session_state.update(products=offline_products(), source='Bundled fictional products · offline',
                                source_notice='Offline catalog loaded; no network required.')
        st.rerun()
    if 'source_notice' in st.session_state:
        st.success(st.session_state['source_notice'])
    info = st.session_state.get('fetch_info')
    st.write(f'**Active source:** {source}')
    st.metric('Active product records', len(products))
    if info:
        st.caption(f'Last successful request: {info["timestamp"]} UTC · {info["requests"]} requests · {len(products)} retail products loaded · {info["excluded"]} excluded from {info["total"]} catalog products. Responses are cached for 15 minutes; at most 500 products are fetched.')
    else:
        st.caption('API request status: Not requested. Bundled fictional catalog is active.')
    if 'last_fetch_error' in st.session_state:
        st.warning('Last failed API attempt: ' + st.session_state['last_fetch_error'])
    st.caption('Changing the product catalog creates a new set of sample orders using those products. The fetch time shows when the cached catalog was retrieved.')
    st.dataframe(display_rows([asdict(p) for p in products]), hide_index=True, width='stretch')
elif page == 'Orders Explorer':
    st.write('Use the shared sidebar filters to search and narrow every report.')
    st.dataframe(display_rows(order_rows(selected)), hide_index=True, width='stretch')
    if selected.orders:
        oid = st.selectbox('Order detail', [o.order_id for o in selected.orders])
        order = next(o for o in selected.orders if o.order_id == oid)
        customer = next(c for c in selected.customers if c.customer_id == order.customer_id)
        st.write(f'**{customer.display_name}** · {order.status} · {order.order_date.astimezone(timezone.utc).isoformat()}')
        lookup = {p.product_id: p for p in products}
        rows = [{**asdict(i), 'title': lookup[i.product_id].title} for i in selected.items if i.order_id == oid]
        st.dataframe(display_rows(rows), hide_index=True, width='stretch')
        st.caption('Line items use purchase-time prices. Current catalog prices do not change historical revenue.')
elif page == 'Sales Analytics':
    trend()
    a, b = st.columns(2)
    with a: products_chart()
    with b:
        st.subheader('Order status distribution')
        plot(px.bar(pd.DataFrame(status_distribution(selected)), x='status', y='orders',
                    labels={'status':'Order status','orders':'Orders'}, title='Orders by status'))
    a, b = st.columns(2)
    with a:
        st.subheader('Category performance')
        cats = category_breakdown(selected)
        if cats:
            cf = pd.DataFrame(cats); cf['category'] = cf['category'].str.title(); cf['USD'] = cf['net_revenue'] / 100
            st.dataframe(display_rows(cats), hide_index=True, width='stretch')
            plot(px.bar(cf, x='category', y='USD', labels={'category':'Category','USD':'Recognized sales (USD)'}, title='Recognized sales by category'))
        else: st.info('No recognized category sales for this selection.')
    with b:
        st.subheader('Customer segments')
        segments = customer_segments(selected)
        st.dataframe(display_table(segments), hide_index=True, width='stretch')
    st.subheader('Financial reconciliation · USD')
    st.dataframe(pd.DataFrame([{'Metric': key.replace('_', ' ').title(), 'Value': dollars(kpis[key])} for key in
                              ['gmv', 'paid_gmv', 'discounts', 'shipping_fees', 'refunds', 'cancelled_gmv', 'net_sales']]), hide_index=True, width='stretch')
    st.caption('Selected GMV includes all statuses. Paid GMV − paid discounts + paid shipping = recognized sales. Refunds are full historical charge reversals, shown separately and not subtracted twice. All trends group by original order date.')
elif page == 'Report Export':
    st.write('Download the exact current selection. Files are generated in memory; no customer data is saved to a shared output folder.')
    st.write(f'**{len(selected.orders)} orders · {len(selected.items)} line items · {dollars(kpis["net_sales"])} recognized sales**')
    payload = report(selected, filters, source)
    a, b, c = st.columns(3)
    a.download_button('Download orders CSV', export_csv(payload), 'demo_filtered_orders.csv', 'text/csv', width='stretch', on_click='ignore')
    b.download_button('Download report JSON', export_json(payload), 'demo_sales_report.json', 'application/json', width='stretch', on_click='ignore')
    c.download_button('Download Excel workbook', export_excel(payload), 'demo_sales_report.xlsx', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', width='stretch', on_click='ignore')
    st.info('Excel sheets: Summary, Orders, OrderItems, TopProducts. CSV contains normalized orders. JSON includes metadata, summary, orders, line items, and product performance.')
    st.caption('All monetary exports use exact USD decimal strings. Spreadsheet formula-like text is escaped. Reports are limited to 10 MB.')
    with st.expander('Preview summary and filter metadata'):
        st.json({'metadata': payload['metadata'], 'summary': payload['summary']})
elif page == 'Google Sheets Integration':
    from src.sheets_auth import credential_status
    from src.sheets import SheetTargets, build_plan
    st.subheader('Google Sheets report preview')
    st.write('**Credential status:** ' + credential_status())
    st.caption('Configured does not mean authenticated. No Google request has been made by this page.')
    st.info('Public demo safety: this page only previews reports. Authorized writes run through the standalone CLI on a trusted machine; no credential upload or shared write button is exposed.')
    targets = SheetTargets(os.environ.get('GOOGLE_SHEETS_SUMMARY_SHEET', 'CommerceFlow_Summary'),
                           os.environ.get('GOOGLE_SHEETS_ORDERS_SHEET', 'CommerceFlow_Orders'),
                           os.environ.get('GOOGLE_SHEETS_PRODUCTS_SHEET', 'CommerceFlow_TopProducts'))
    try:
        preview = build_plan(report(selected, filters, source), targets).preview()
        c1,c2,c3,c4=st.columns(4)
        c1.metric('Credential status', credential_status())
        c2.metric('Target tabs', len(preview.get('worksheets', [])))
        c3.metric('Snapshot orders', len(selected.orders))
        c4.metric('Recognized sales', dollars(kpis['net_sales']))
        st.caption('Write mode: Public Dry-Run Preview · no Google request or write is made from this page.')
        tables = preview.get('worksheets', [])
        if isinstance(tables, dict): tables = [{'tab':name, **value} for name,value in tables.items() if isinstance(value,dict)]
        if isinstance(tables, list):
            st.subheader('Sync preview')
            for table in tables:
                st.markdown(f"**{table.get('name','Target tab')}** · {table.get('data_rows', 0)} rows")
                rows = table.get('preview', [])
                if rows:
                    headers = rows[0]
                    st.dataframe(display_table(pd.DataFrame(rows[1:], columns=headers)), hide_index=True, width='stretch')
        with st.expander('Technical details: structured preview payload'):
            st.json(preview)
    except ValueError as error:
        st.error(str(error))
    with st.expander('Technical details: private synchronization'):
        st.code('.venv/bin/python -m src.automation --dry-run', language='bash')
        st.caption('Private synchronization replaces the complete report snapshot in dedicated app-owned tabs, requires explicit replacement consent on reruns, and refuses existing unmanaged tabs.')
st.divider()
st.caption(('Merchant-provided data · held in the current session only' if is_upload else 'Independent portfolio demonstration · DEMO / SYNTHETIC DATA · No real customer records or client engagement'))
