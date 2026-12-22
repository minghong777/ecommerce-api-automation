"""Safe normalization of merchant order CSV and Excel uploads."""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO, StringIO
import re
import pandas as pd

from .config import MAX_ORDERS, MAX_UPLOAD_BYTES, STATUSES
from .models import Customer, Dataset, Order, OrderItem, Product, ValidationError, cents

ALIASES = {
    'order_id': ('order id', 'order_id', 'order number', 'order', 'id', '訂單編號', '訂單號碼', '訂單號', '訂單編號碼'),
    'order_date': ('order date', 'order_date', 'date', 'created at', 'created_at', '訂單日期', '下單日期', '建立日期'),
    'product': ('product', 'product title', 'title', 'item', 'product name', '商品', '商品名稱', '產品', '品名'),
    'category': ('category', 'product category', '商品類別', '產品類別', '分類'),
    'quantity': ('quantity', 'qty', 'units', '數量', '訂購數量'),
    'unit_price': ('unit price', 'unit_price', 'price', 'unit amount', '單價', '商品單價'),
    'line_total': ('line total', 'line_total', 'total', 'amount', 'subtotal'),
    'status': ('status', 'order status', 'order_status', '狀態', '訂單狀態'),
    'customer': ('customer', 'customer name', 'customer_id', 'buyer', '客戶', '顧客', '客戶名稱', '買家'),
}

def _norm(value: object) -> str:
    # Preserve Unicode letters so Chinese merchant headers remain distinguishable.
    return re.sub(r'[^\w]+', ' ', str(value).casefold(), flags=re.UNICODE).replace('_', ' ').strip()

def read_upload(filename: str, content: bytes) -> pd.DataFrame:
    if not isinstance(content, bytes) or len(content) > MAX_UPLOAD_BYTES:
        raise ValidationError('Upload must be a file no larger than 10 MB.')
    if not content:
        raise ValidationError('The uploaded file is empty.')
    if filename.casefold().endswith('.csv'):
        for encoding in ('utf-8-sig', 'utf-8', 'big5', 'latin-1'):
            try:
                return pd.read_csv(StringIO(content.decode(encoding)), dtype=str, keep_default_na=False)
            except UnicodeDecodeError:
                continue
            except Exception as exc:
                raise ValidationError('Could not read the CSV. Check its headers and rows.') from exc
        raise ValidationError('Could not decode the CSV file.')
    if filename.casefold().endswith('.xlsx'):
        try:
            return pd.read_excel(BytesIO(content), dtype=str, keep_default_na=False, engine='openpyxl')
        except Exception as exc:
            raise ValidationError('Could not read the Excel workbook.') from exc
    raise ValidationError('Upload a .csv or .xlsx file.')

def detect_columns(columns) -> dict[str, str | None]:
    normalized = {_norm(c): str(c) for c in columns}
    result = {}
    for field, aliases in ALIASES.items():
        result[field] = next((normalized[_norm(a)] for a in aliases if _norm(a) in normalized), None)
    return result

def dataset_from_frame(frame: pd.DataFrame, mapping: dict[str, str | None]) -> Dataset:
    required = ('order_id', 'order_date', 'product')
    if any(not mapping.get(k) or mapping[k] not in frame.columns for k in required):
        raise ValidationError('Please choose which column is the Order ID, Order Date, and Product / Title. Tip: download the sample CSV template to see the expected headers.')
    has_unit = bool(mapping.get('unit_price') and mapping['unit_price'] in frame.columns)
    has_total = bool(mapping.get('line_total') and mapping['line_total'] in frame.columns)
    if not has_unit and not has_total:
        raise ValidationError('Please choose a Unit Price or Line Total column. Tip: download the sample CSV template to see the expected headers.')
    if len(frame) < 1 or len(frame) > MAX_ORDERS:
        raise ValidationError(f'Upload must contain 1–{MAX_ORDERS:,} rows.')
    rows = []
    try:
        for _, row in frame.iterrows():
            oid, title = str(row[mapping['order_id']]).strip(), str(row[mapping['product']]).strip()
            if not oid or not title:
                raise ValidationError('Order ID and product title cannot be blank.')
            dt = pd.to_datetime(row[mapping['order_date']], errors='raise', utc=True).to_pydatetime()
            quantity_value = Decimal(str(row[mapping['quantity']]).strip()) if mapping.get('quantity') and str(row[mapping['quantity']]).strip() else Decimal(1)
            if not quantity_value.is_finite() or quantity_value != quantity_value.to_integral_value():
                raise ValidationError('Quantity must be a whole number, such as 1 or 3.')
            quantity = int(quantity_value)
            if not 1 <= quantity <= 1000: raise ValidationError('Quantity must be between 1 and 1,000.')
            try:
                total_cents = cents(row[mapping['line_total']]) if has_total else cents(row[mapping['unit_price']]) * quantity
            except Exception as exc:
                raise ValidationError('Price is invalid. Use values like 24.95 or $24.95.') from exc
            unit = int((Decimal(total_cents) / quantity).quantize(Decimal('1'), rounding=ROUND_HALF_UP))
            raw_status = str(row[mapping['status']]).strip().casefold() if mapping.get('status') else 'completed'
            status = {'complete':'completed','fulfilled':'shipped','processing':'paid','refunded':'refunded','canceled':'cancelled'}.get(raw_status, raw_status)
            if status not in STATUSES: status = 'completed'
            customer = str(row[mapping['customer']]).strip() if mapping.get('customer') and str(row[mapping['customer']]).strip() else 'Store Customer'
            category = str(row[mapping['category']]).strip() if mapping.get('category') and str(row[mapping['category']]).strip() else 'Uncategorized'
            rows.append((oid, dt, title, category, quantity, unit, total_cents, status, customer))
    except ValidationError:
        raise
    except Exception as exc:
        raise ValidationError('A row has an invalid date, quantity, or price. Use dates like 2026-12-01, prices like 24.95 or $24.95, and whole-number quantities.') from exc
    product_keys = sorted({(r[2], r[3]) for r in rows})
    products = tuple(Product(i + 1, title, cat, next(r[5] for r in rows if (r[2], r[3]) == (title, cat))) for i, (title, cat) in enumerate(product_keys))
    product_ids = {(p.title, p.category): p.product_id for p in products}
    customer_names = sorted({r[8] for r in rows})
    customers = tuple(Customer(f'UP-C{i+1:05}', name) for i, name in enumerate(customer_names))
    customer_ids = {c.display_name: c.customer_id for c in customers}
    grouped = {}
    for r in rows:
        oid, dt, title, cat, qty, unit, total, status, customer = r
        item_key = (oid, product_ids[(title, cat)])
        entry = grouped.setdefault(oid, {'date':dt,'status':status,'customer':customer,'items':{}})
        if (entry['date'], entry['status'], entry['customer']) != (dt,status,customer):
            raise ValidationError(f'Order {oid} has conflicting date, status, or customer values.')
        prev = entry['items'].get(item_key[1], (0,0)); entry['items'][item_key[1]] = (prev[0]+qty, prev[1]+total)
    orders, items = [], []
    for oid, info in grouped.items():
        orders.append(Order(oid, customer_ids[info['customer']], info['date'], info['status'], 0, 0))
        for pid, (qty, total) in info['items'].items():
            items.append(OrderItem(oid, pid, qty, int((Decimal(total)/qty).quantize(Decimal('1'), rounding=ROUND_HALF_UP))))
    data = Dataset(products, customers, tuple(sorted(orders, key=lambda x:(x.order_date,x.order_id))), tuple(items))
    data.validate()
    return data

def sample_csv() -> str:
    return 'Order ID,Order Date,Product,Category,Quantity,Unit Price,Status,Customer\nORD-1001,2026-12-01,Everyday Tote,Bags,2,24.95,completed,Alex Chen\nORD-1002,2026-12-02,Desk Lamp,Home,1,39.50,shipped,Jordan Lee\n'
