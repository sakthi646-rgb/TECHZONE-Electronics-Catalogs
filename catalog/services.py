from decimal import Decimal
from django.conf import settings
from django.core.mail import send_mail

from .models import PriceAlert, Product


STANDARD_SPEC_KEYS = [
    'Processor',
    'RAM',
    'Storage',
    'Display',
    'Graphics',
    'Battery',
    'Operating System',
]


def get_comparison_data(product_ids):
    """
    Fetch 2-4 active products by ID and build a structured comparison table
    from ProductSpecification key-value records, highlighting differences.
    """
    clean_ids = []
    for pid in product_ids:
        try:
            val = int(pid)
            if val not in clean_ids:
                clean_ids.append(val)
        except (TypeError, ValueError):
            continue
    clean_ids = clean_ids[:4]

    if not clean_ids:
        return [], []

    products_map = {
        p.id: p
        for p in Product.objects.filter(id__in=clean_ids, is_active=True)
        .select_related('brand', 'category')
        .prefetch_related('specifications', 'images')
    }
    products = [products_map[pid] for pid in clean_ids if pid in products_map]

    if not products:
        return [], []

    specs_by_product = {p.id: p.get_specs_dict() for p in products}

    # Collect standard spec keys first, then any additional keys present on these products
    extra_keys = []
    for p in products:
        for k in specs_by_product[p.id]:
            if k not in STANDARD_SPEC_KEYS and k not in extra_keys:
                extra_keys.append(k)
    all_spec_keys = STANDARD_SPEC_KEYS + extra_keys

    row_definitions = [
        ('Product Name', lambda p: p.name),
        ('Brand', lambda p: p.brand.name),
        ('Category', lambda p: p.category.name),
        ('Price (INR)', lambda p: f'₹{p.effective_price:,.2f}'),
        ('Original Price (INR)', lambda p: f'₹{p.price:,.2f}'),
        ('Customer Rating', lambda p: f'{p.average_rating} / 5 ({p.total_reviews} reviews)'),
        ('Stock Status', lambda p: f'In Stock ({p.stock})' if p.in_stock else 'Out of Stock'),
    ]

    comparison_rows = []
    for label, extractor in row_definitions:
        values = [extractor(p) for p in products]
        comparison_rows.append({
            'label': label,
            'values': values,
            'has_difference': len(set(values)) > 1,
        })

    for key in all_spec_keys:
        values = [specs_by_product[p.id].get(key, 'N/A') for p in products]
        comparison_rows.append({
            'label': key,
            'values': values,
            'has_difference': len(set(values)) > 1,
        })

    return products, comparison_rows


def get_price_tracking_stats(product):
    """Return price tracking metrics and Chart.js-ready history series for a product."""
    history = list(product.price_history.order_by('changed_at', 'id'))

    current_price = product.effective_price
    if history:
        prices = [h.new_price for h in history] + [h.old_price for h in history]
        lowest_price = min(prices)
        highest_price = max(prices)
        previous_price = history[-1].old_price
    else:
        lowest_price = current_price
        highest_price = current_price
        previous_price = current_price

    if previous_price and previous_price > Decimal('0.00'):
        price_change_pct = round(
            ((current_price - previous_price) / previous_price) * Decimal('100'),
            2,
        )
    else:
        price_change_pct = Decimal('0.00')

    chart_labels = [h.changed_at.strftime('%d %b %Y') for h in history]
    chart_prices = [float(h.new_price) for h in history]

    return {
        'history': list(reversed(history)),
        'current_price': current_price,
        'previous_price': previous_price,
        'lowest_price': lowest_price,
        'highest_price': highest_price,
        'price_change_pct': price_change_pct,
        'chart_labels': chart_labels,
        'chart_prices': chart_prices,
    }


def process_price_alerts():
    """
    Evaluate active price alerts, send email notifications when current price
    reaches or drops below target_price, and deactivate notified alerts to
    prevent duplicate notifications.
    """
    triggered_count = 0
    active_alerts = PriceAlert.objects.filter(
        is_active=True,
        product__is_active=True,
    ).select_related('user', 'product', 'product__brand')

    for alert in active_alerts:
        current_price = alert.product.effective_price
        if current_price <= alert.target_price:
            subject = f'TECHZONE Price Drop Alert: {alert.product.name}'
            message = (
                f'Hello {alert.user.username},\n\n'
                f'Good news! {alert.product.brand.name} {alert.product.name} is now '
                f'INR {current_price:,.2f}, which meets your target price of '
                f'INR {alert.target_price:,.2f}.\n\n'
                f'Visit TECHZONE to view the product.\n'
            )
            if alert.user.email:
                send_mail(
                    subject=subject,
                    message=message,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[alert.user.email],
                    fail_silently=True,
                )
            alert.is_active = False
            alert.save(update_fields=['is_active'])
            triggered_count += 1

    return triggered_count
