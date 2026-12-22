"""Display-only labels and formatting for Streamlit tables."""
import pandas as pd
from decimal import Decimal

LABELS = {
    'order_id': 'Order ID', 'order_date': 'Order date (UTC)', 'customer_id': 'Customer ID',
    'status': 'Order status', 'shipping_fee': 'Shipping (USD)', 'discount_amount': 'Discount (USD)',
    'gmv': 'Gross merchandise value (USD)', 'units': 'Units', 'refunds': 'Refunds (USD)',
    'net_sales': 'Recognized sales (USD)', 'product_id': 'Product ID', 'title': 'Product',
    'category': 'Category', 'quantity': 'Quantity', 'unit_price': 'Unit price (USD)',
    'unit_price_at_purchase': 'Unit price at purchase (USD)', 'net_revenue': 'Net revenue (USD)',
    'units_sold': 'Units sold', 'order_count': 'Orders', 'customers': 'Customers',
    'revenue': 'Recognized sales (USD)', 'order_share_pct': 'Share of paid orders (%)',
    'revenue_share_pct': 'Share of recognized sales (%)', 'share_pct': 'Share of sales (%)',
    'segment': 'Customer segment', 'name': 'Customer', 'display_name': 'Customer',
}
MONEY = {'shipping_fee', 'discount_amount', 'gmv', 'refunds', 'net_sales', 'unit_price',
         'unit_price_at_purchase', 'net_revenue', 'revenue'}
PERCENT = {'order_share_pct', 'revenue_share_pct', 'share_pct'}
COUNT = {'units', 'quantity', 'units_sold', 'order_count', 'customers'}

def display_table(rows) -> pd.DataFrame:
    frame = rows.copy() if isinstance(rows, pd.DataFrame) else pd.DataFrame(rows)
    for column in frame.columns:
        if column in MONEY:
            def money(x):
                if pd.isna(x): return ''
                if isinstance(x, str) and x.startswith('$'): return x
                if isinstance(x, str) and '.' in x:
                    return f'${Decimal(x):,.2f}'
                return f'${int(x) / 100:,.2f}'
            frame[column] = frame[column].map(money)
        elif column in PERCENT:
            frame[column] = frame[column].map(lambda x: f'{float(x):,.2f}%' if pd.notna(x) else '')
        elif column in COUNT:
            frame[column] = frame[column].map(lambda x: f'{int(x):,}' if pd.notna(x) else '')
        elif column == 'order_date':
            def order_date(value):
                if pd.isna(value): return ''
                parsed = pd.to_datetime(value, utc=True, errors='coerce')
                return parsed.strftime('%Y-%m-%d %H:%M') if not pd.isna(parsed) else str(value)
            frame[column] = frame[column].map(order_date)
        elif column == 'category':
            frame[column] = frame[column].map(lambda x: str(x).title() if pd.notna(x) else '')
    return frame.rename(columns=lambda c: LABELS.get(c, str(c).replace('_', ' ').title()))
