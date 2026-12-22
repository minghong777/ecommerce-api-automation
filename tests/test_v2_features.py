from datetime import date
from io import BytesIO

import httpx
import pandas as pd
import pytest

from src.api_client import fetch_products
from src.metrics import Filters, category_breakdown, customer_segments, executive_summary, issue_rates, period_comparison
from src.metrics import key_takeaways
from src.display import display_table
from src.models import ValidationError
from src.upload import dataset_from_frame, detect_columns, read_upload, sample_csv
from src.demo_data import generate_dataset


def test_api_filters_excluded_categories_after_raw_pagination():
    categories = ['vehicle', 'home', 'motorcycle', 'tech', 'mens-watches', 'beauty', 'womens-watches']
    rows = [{'id': i + 1, 'title': c, 'category': c, 'price': 20} for i, c in enumerate(categories)]
    def handler(request):
        skip, limit = int(request.url.params['skip']), int(request.url.params['limit'])
        part = rows[skip:skip + limit]
        return httpx.Response(200, json={'products':part,'total':len(rows),'skip':skip,'limit':limit})
    result = fetch_products(httpx.Client(transport=httpx.MockTransport(handler)), page_size=2)
    assert [p.category for p in result.products] == ['home','tech','beauty']
    assert result.excluded_count == 4 and result.total == 7 and result.requests == 4


def test_upload_csv_encoding_mapping_and_dataset():
    raw = 'Order ID,Order Date,Product,Category,Qty,Line Total,Status,Customer\nA1,2026-12-01,茶杯,Home,2,19.99,complete,林小姐\n'.encode('big5')
    frame = read_upload('orders.csv', raw)
    mapping = detect_columns(frame.columns)
    data = dataset_from_frame(frame, mapping)
    data.validate()
    assert data.orders[0].status == 'completed'
    assert data.items[0].quantity == 2 and data.items[0].unit_price_at_purchase == 1000
    assert data.customers[0].display_name == '林小姐'


@pytest.mark.parametrize('headers', [
    {'訂單編號':'A1','訂單日期':'2026-12-01','商品':'茶杯','單價':'24.95','數量':'2','狀態':'completed','客戶':'林小姐'},
    {'訂單號碼':'A1','下單日期':'2026-12-01','商品名稱':'茶杯','商品單價':'24.95','訂購數量':'2','訂單狀態':'completed','顧客':'林小姐'},
])
def test_upload_maps_traditional_chinese_merchant_headers(headers):
    frame = pd.DataFrame([headers])
    mapping = detect_columns(frame.columns)
    assert all(mapping[field] for field in ('order_id','order_date','product','unit_price','quantity','status','customer'))
    assert len(dataset_from_frame(frame, mapping).orders) == 1


def test_upload_excel_and_sample_template():
    excel = BytesIO(); pd.DataFrame([{'Order ID':'X1','Order Date':'2026-12-03','Product':'Pen','Unit Price':'1.25'}]).to_excel(excel,index=False)
    frame = read_upload('orders.xlsx', excel.getvalue())
    data = dataset_from_frame(frame, detect_columns(frame.columns))
    assert len(data.orders) == 1 and data.orders[0].status == 'completed'
    assert 'Order ID' in sample_csv()


def test_upload_errors():
    with pytest.raises(ValidationError): read_upload('bad.exe', b'x')
    frame = pd.DataFrame([{'Order ID':'','Order Date':'not a date','Product':'X','Unit Price':'abc'}])
    mapping = detect_columns(frame.columns)
    with pytest.raises(ValidationError): dataset_from_frame(frame, mapping)
    with pytest.raises(ValidationError): read_upload('big.csv', b'x' * 10_000_001)


def test_demo_dates_reach_december_2026():
    data = generate_dataset()
    assert min(o.order_date.date() for o in data.orders) == date(2026, 10, 1)
    assert max(o.order_date.date() for o in data.orders) == date(2026, 12, 20)


def test_v2_metrics_and_summary():
    data = generate_dataset(order_count=80)
    filters = Filters(date(2026,10,1), date(2026,12,20))
    comparison = period_comparison(data, filters)
    assert comparison['current_start'] == '2026-11-21'
    assert comparison['current_end'] == '2026-12-20'
    rates = issue_rates(data)
    assert set(rates) == {'refund_rate','cancellation_rate','issue_rate'}
    assert category_breakdown(data)
    assert len(customer_segments(data)) == 2
    summary = executive_summary(data, filters)
    assert 'CommerceFlow Operations Summary' in summary and 'Top category:' in summary

def test_key_takeaways_are_plain_and_include_comparison_and_repeat_share():
    data = generate_dataset(order_count=80)
    filters = Filters(date(2026,10,1), date(2026,12,20))
    insights = key_takeaways(data, filters)
    assert len(insights) == 4
    assert '2026-11-21' in insights[0] and '2026-12-20' in insights[0]
    assert insights[1].startswith('Best-selling product:') and 'Leading category:' in insights[1]
    assert 'Refund rate:' in insights[2] and 'cancellation rate:' in insights[2]
    assert 'Repeat customers (2 or more paid orders) accounted for' in insights[3]
    assert 'compared with' in insights[0]

def test_display_table_labels_and_formats_without_mutating_values():
    result = display_table([{'order_id':'A1', 'order_date':'2026-12-01T00:00:00+00:00',
                             'unit_price_at_purchase':123456, 'share_pct':12.5, 'units_sold':1200}])
    assert list(result.columns) == ['Order ID', 'Order date (UTC)', 'Unit price at purchase (USD)', 'Share of sales (%)', 'Units sold']
    assert result.iloc[0].tolist() == ['A1', '2026-12-01 00:00', '$1,234.56', '12.50%', '1,200']


def test_display_table_formats_order_date_in_utc_and_category_title_case():
    result = display_table([{'order_date':'2026-10-01T21:46:00-05:00','category':'home goods'}])
    assert result.iloc[0].tolist() == ['2026-10-02 02:46', 'Home Goods']
