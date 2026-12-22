"""Single financial calculation path for UI and exports; integer USD cents."""
from dataclasses import asdict, dataclass
from datetime import date, timezone
from .config import PAID_STATUSES, STATUSES
from .models import Dataset


@dataclass(frozen=True)
class Filters:
    start: date
    end: date
    statuses: tuple[str, ...] = STATUSES
    search: str = ''


def filter_dataset(data: Dataset, filters: Filters) -> Dataset:
    if filters.start > filters.end or any(s not in STATUSES for s in filters.statuses):
        raise ValueError('Invalid filter range or status.')
    orders = tuple(o for o in data.orders
                   if filters.start <= o.order_date.astimezone(timezone.utc).date() <= filters.end
                   and o.status in filters.statuses and filters.search.strip().casefold() in o.order_id.casefold())
    ids = {o.order_id for o in orders}
    return Dataset(data.products, data.customers, orders, tuple(i for i in data.items if i.order_id in ids))


def order_rows(data: Dataset) -> list[dict]:
    subtotals = dict.fromkeys((o.order_id for o in data.orders), 0)
    units = subtotals.copy()
    for item in data.items:
        subtotals[item.order_id] += item.quantity * item.unit_price_at_purchase
        units[item.order_id] += item.quantity
    result = []
    for order in data.orders:
        gmv = subtotals[order.order_id]
        charged = gmv - order.discount_amount + order.shipping_fee
        recognized = order.status in PAID_STATUSES
        result.append({**asdict(order), 'order_date': order.order_date.astimezone(timezone.utc).isoformat(),
                       'gmv': gmv, 'units': units[order.order_id],
                       'refunds': charged if order.status == 'refunded' else 0,
                       'net_sales': charged if recognized else 0})
    return result


def calculate(data: Dataset) -> dict[str, int]:
    rows = order_rows(data)
    paid = [r for r in rows if r['status'] in PAID_STATUSES]
    net = sum(r['net_sales'] for r in rows)
    count = len(paid)
    return {
        'gmv': sum(r['gmv'] for r in rows),
        'discounts': sum(r['discount_amount'] for r in paid),
        'shipping_fees': sum(r['shipping_fee'] for r in paid),
        'refunds': sum(r['refunds'] for r in rows),
        'cancelled_orders': sum(r['status'] == 'cancelled' for r in rows),
        'cancelled_gmv': sum(r['gmv'] for r in rows if r['status'] == 'cancelled'),
        'refunded_orders': sum(r['status'] == 'refunded' for r in rows),
        'paid_gmv': sum(r['gmv'] for r in paid),
        'net_sales': net, 'paid_order_count': count,
        'average_order_value': (net * 2 + count) // (2 * count) if count else 0,
        'units_sold': sum(r['units'] for r in paid), 'selected_order_count': len(rows),
    }


def daily_sales(data: Dataset, filters: Filters) -> list[dict]:
    from datetime import timedelta
    totals = {}
    for row in order_rows(data):
        day = row['order_date'][:10]
        totals[day] = totals.get(day, 0) + row['net_sales']
    result = []
    day = filters.start
    if (filters.end - day).days > 3660:
        raise ValueError('Date range exceeds 10 years.')
    while day <= filters.end:
        result.append({'date': day.isoformat(), 'net_sales': totals.get(day.isoformat(), 0)})
        day += timedelta(days=1)
    return result


def top_products(data: Dataset) -> list[dict]:
    """Allocate each paid order discount by largest remainder, stable product-ID ties.

    Product net revenue excludes shipping. Allocations sum exactly to the discount.
    """
    products = {p.product_id: p for p in data.products}
    grouped = {}
    for item in data.items:
        grouped.setdefault(item.order_id, []).append(item)
    totals = {}
    for order in data.orders:
        if order.status not in PAID_STATUSES:
            continue
        items = sorted(grouped[order.order_id], key=lambda i: i.product_id)
        amounts = [i.quantity * i.unit_price_at_purchase for i in items]
        subtotal = sum(amounts)
        allocations = [amount * order.discount_amount // subtotal if subtotal else 0 for amount in amounts]
        remainders = [amount * order.discount_amount % subtotal if subtotal else 0 for amount in amounts]
        leftover = order.discount_amount - sum(allocations)
        for index in sorted(range(len(items)), key=lambda k: (-remainders[k], items[k].product_id))[:leftover]:
            allocations[index] += 1
        for item, amount, discount in zip(items, amounts, allocations):
            product = products[item.product_id]
            row = totals.setdefault(item.product_id, {'product_id': product.product_id, 'title': product.title,
                                                      'category': product.category, 'units_sold': 0, 'net_revenue': 0})
            row['units_sold'] += item.quantity
            row['net_revenue'] += amount - discount
    return sorted(totals.values(), key=lambda r: (-r['net_revenue'], r['product_id']))


def status_distribution(data: Dataset) -> list[dict]:
    return [{'status': status, 'orders': sum(o.status == status for o in data.orders)} for status in STATUSES]

def _delta(current: int, prior: int) -> float:
    return round((current - prior) * 100 / prior, 2) if prior else (100.0 if current else 0.0)

def period_comparison(data: Dataset, filters: Filters) -> dict:
    """Compare the selected window's recent half with its immediately preceding half."""
    from datetime import timedelta
    days = (filters.end - filters.start).days + 1
    if days >= 60:
        current_start, current_end = filters.end - timedelta(days=29), filters.end
        prior_start, prior_end = current_start - timedelta(days=30), current_start - timedelta(days=1)
    else:
        half = days // 2
        current_start = filters.start + timedelta(days=half)
        current_end = filters.end
        prior_start, prior_end = filters.start, current_start - timedelta(days=1)
    def get(a, b):
        return calculate(filter_dataset(data, Filters(a, b, filters.statuses, filters.search)))
    current = get(current_start,current_end)
    prior = get(prior_start,prior_end) if prior_start <= prior_end else calculate(Dataset(data.products,data.customers,(),()))
    return {'current_start':current_start.isoformat(),'current_end':current_end.isoformat(),
            'prior_start':prior_start.isoformat(),'prior_end':prior_end.isoformat(),
            'sales_delta_pct':_delta(current['net_sales'],prior['net_sales']),
            'paid_orders_delta_pct':_delta(current['paid_order_count'],prior['paid_order_count']),
            'aov_delta_pct':_delta(current['average_order_value'],prior['average_order_value']),
            'current':current,'prior':prior}

def issue_rates(data: Dataset) -> dict:
    n = len(data.orders)
    refunded = sum(o.status == 'refunded' for o in data.orders)
    cancelled = sum(o.status == 'cancelled' for o in data.orders)
    return {'refund_rate': round(refunded*100/n,2) if n else 0.0,
            'cancellation_rate': round(cancelled*100/n,2) if n else 0.0,
            'issue_rate': round((refunded+cancelled)*100/n,2) if n else 0.0}

def key_takeaways(data: Dataset, filters: Filters) -> list[str]:
    """Plain-language, deterministic highlights for the selected order window."""
    comparison = period_comparison(data, filters)
    rates = issue_rates(data)
    categories, products = category_breakdown(data), top_products(data)
    segments = customer_segments(data)
    paid_orders = calculate(data)['paid_order_count']
    repeat_orders = sum(o.status in PAID_STATUSES and
                        sum(x.status in PAID_STATUSES and x.customer_id == o.customer_id for x in data.orders) >= 2
                        for o in data.orders)
    repeat_share = round(repeat_orders * 100 / paid_orders, 2) if paid_orders else 0.0
    sales_change = comparison['sales_delta_pct']
    if sales_change > 0: change = f"Recognized sales rose {sales_change:.2f}%"
    elif sales_change < 0: change = f"Recognized sales fell {abs(sales_change):.2f}%"
    else: change = 'Recognized sales were unchanged'
    if comparison['prior_start'] <= comparison['prior_end']:
        change += (f" in {comparison['current_start']} to {comparison['current_end']} compared with "
                   f"{comparison['prior_start']} to {comparison['prior_end']}.")
    else:
        change += f" in {comparison['current_start']} to {comparison['current_end']} (no prior window to compare)."
    result = [change]
    if products:
        leading = f" Leading category: {categories[0]['category'].title()}." if categories else ''
        result.append(f"Best-selling product: {products[0]['title']}.{leading}")
    else:
        result.append('There were no recognized product or category sales in this selection.')
    flag = ' Review product, delivery, or expectation issues.' if rates['refund_rate'] >= 5 or rates['cancellation_rate'] >= 10 else ''
    result.append(f"Refund rate: {rates['refund_rate']:.2f}%; cancellation rate: {rates['cancellation_rate']:.2f}%.{flag}")
    result.append(f"Repeat customers (2 or more paid orders) accounted for {repeat_share:.2f}% of paid orders in this selection.")
    return result

def refund_rate(data: Dataset) -> float:
    return issue_rates(data)['refund_rate']

def cancellation_rate(data: Dataset) -> float:
    return issue_rates(data)['cancellation_rate']

def issue_rate(data: Dataset) -> float:
    return issue_rates(data)['issue_rate']

def category_breakdown(data: Dataset) -> list[dict]:
    products = {p.product_id:p for p in data.products}; grouped = {}
    for item in data.items: grouped.setdefault(item.order_id, []).append(item)
    totals = {}
    # Use the same largest-remainder discount allocation as the product report.
    for product in top_products(data):
        cat = product['category']
        row = totals.setdefault(cat, {'category':cat,'net_revenue':0,'units_sold':0,'order_ids':set()})
        row['net_revenue'] += product['net_revenue']; row['units_sold'] += product['units_sold']
    for order in data.orders:
        if order.status in PAID_STATUSES:
            for item in grouped[order.order_id]:
                totals[products[item.product_id].category]['order_ids'].add(order.order_id)
    total = sum(x['net_revenue'] for x in totals.values())
    return sorted(({'category':x['category'],'net_revenue':x['net_revenue'],'units_sold':x['units_sold'],
                    'order_count':len(x['order_ids']),'share_pct':round(x['net_revenue']*100/total,2) if total else 0.0}
                   for x in totals.values()), key=lambda x:(-x['net_revenue'],x['category']))

def customer_segments(data: Dataset) -> list[dict]:
    customers = {c.customer_id:c.display_name for c in data.customers}; counts={}; revenue={}
    for row in order_rows(data):
        if row['status'] in PAID_STATUSES:
            key=row['customer_id']; counts[key]=counts.get(key,0)+1; revenue[key]=revenue.get(key,0)+row['net_sales']
    total_orders=sum(counts.values()); total_revenue=sum(revenue.values())
    result=[]
    for label, ids in [('Repeat / VIP',{k for k,v in counts.items() if v>=2}),('One-Time buyers',{k for k,v in counts.items() if v==1})]:
        n=sum(counts[k] for k in ids); rev=sum(revenue[k] for k in ids)
        result.append({'segment':label,'customers':len(ids),'order_count':n,'revenue':rev,
                       'order_share_pct':round(n*100/total_orders,2) if total_orders else 0.0,
                       'revenue_share_pct':round(rev*100/total_revenue,2) if total_revenue else 0.0})
    return result

def executive_summary(data: Dataset, filters: Filters) -> str:
    k=calculate(data); comp=period_comparison(data,filters); issues=issue_rates(data); cats=category_breakdown(data); prods=top_products(data)
    topcat=cats[0]['category'] if cats else 'No category sales'; topprod=prods[0]['title'] if prods else 'No product sales'
    ops='Review cancellation and refund drivers; prioritize follow-up on the leading category.' if issues['issue_rate'] else 'Maintain fulfillment pace and monitor the leading category for replenishment opportunities.'
    return (f"**CommerceFlow Operations Summary · {filters.start} to {filters.end} UTC**\n\n"
            f"Recognized sales: ${k['net_sales']/100:,.2f} ({comp['sales_delta_pct']:+.2f}% vs prior period) · "
            f"Paid orders: {k['paid_order_count']} · AOV: ${k['average_order_value']/100:,.2f}\n"
            f"Refund rate: {issues['refund_rate']:.2f}% · Cancellation rate: {issues['cancellation_rate']:.2f}%\n"
            f"Top category: {topcat} · Top product: {topprod}\n\n**Operations note:** {ops}")
