from datetime import date
from io import BytesIO

import httpx
import pandas as pd
import pytest

from src.api_client import fetch_products
from src.metrics import Filters, category_breakdown, customer_segments, executive_summary, issue_rates, period_comparison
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
