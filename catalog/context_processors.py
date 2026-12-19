from .models import Category, Wishlist


def catalog_context(request):
    """Provide all active navigation categories, wishlist count, and compare count."""
    nav_categories = Category.objects.filter(is_active=True).order_by('name')
    compare_ids = request.session.get('compare_ids', [])
    if request.user.is_authenticated:
        wishlist_count = Wishlist.objects.filter(user=request.user).count()
    else:
        wishlist_count = len(request.session.get('wishlist_ids', []))

    return {
        'nav_categories': nav_categories,
        'compare_count': len(compare_ids),
        'compare_ids': compare_ids,
        'wishlist_count': wishlist_count,
    }
