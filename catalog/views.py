from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView, LogoutView
from django.db.models import Count, F, Q
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views import View
from django.views.decorators.http import require_POST
from django.views.generic import DetailView, FormView, ListView, TemplateView
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView

from .forms import (
    PriceAlertForm,
    ReviewForm,
    StyledAuthenticationForm,
    UserRegistrationForm,
)
from .models import (
    Brand,
    Category,
    PriceAlert,
    Product,
    Review,
    Wishlist,
)
from .serializers import (
    BrandSerializer,
    CategorySerializer,
    ProductDetailSerializer,
    ProductListSerializer,
    ReviewSerializer,
)
from .services import get_comparison_data, get_price_tracking_stats


def _get_wishlisted_ids(request):
    if request.user.is_authenticated:
        return set(Wishlist.objects.filter(user=request.user).values_list('product_id', flat=True))
    return set(request.session.get('wishlist_ids', []))


class HomeView(TemplateView):
    template_name = 'catalog/home.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        active_products = (
            Product.objects.filter(is_active=True)
            .select_related('brand', 'category')
            .prefetch_related('images')
        )

        context['categories'] = Category.objects.filter(is_active=True).annotate(
            product_count=Count('products', filter=Q(products__is_active=True))
        ).order_by('name')
        context['featured_products'] = active_products.filter(is_featured=True)[:8]
        context['trending_products'] = active_products.order_by(
            '-average_rating', '-total_reviews', '-created_at'
        )[:8]
        context['best_deals'] = (
            active_products.filter(discount_price__isnull=False, discount_price__lt=F('price'))
            .annotate(savings=F('price') - F('discount_price'))
            .order_by('-savings')[:8]
        )
        context['recent_products'] = active_products.order_by('-created_at')[:8]
        context['wishlisted_ids'] = _get_wishlisted_ids(self.request)
        return context


class ProductListView(ListView):
    model = Product
    template_name = 'catalog/product_list.html'
    context_object_name = 'products'
    paginate_by = 12

    def get_queryset(self):
        queryset = (
            Product.objects.filter(is_active=True)
            .select_related('brand', 'category')
            .prefetch_related('images')
            .annotate(effective_sort_price=Coalesce('discount_price', 'price'))
        )

        q = self.request.GET.get('q', '').strip()
        if q:
            queryset = queryset.filter(
                Q(name__icontains=q)
                | Q(description__icontains=q)
                | Q(brand__name__icontains=q)
                | Q(category__name__icontains=q)
                | Q(specifications__value__icontains=q)
            ).distinct()

        category_slug = self.request.GET.get('category', '').strip()
        if category_slug:
            queryset = queryset.filter(category__slug=category_slug)

        brand_slug = self.request.GET.get('brand', '').strip()
        if brand_slug:
            queryset = queryset.filter(brand__slug=brand_slug)

        min_price = self.request.GET.get('min_price', '').strip()
        if min_price:
            try:
                queryset = queryset.filter(effective_sort_price__gte=Decimal(min_price))
            except (InvalidOperation, ValueError):
                pass

        max_price = self.request.GET.get('max_price', '').strip()
        if max_price:
            try:
                queryset = queryset.filter(effective_sort_price__lte=Decimal(max_price))
            except (InvalidOperation, ValueError):
                pass

        sort = self.request.GET.get('sort', 'newest').strip()
        if sort == 'price_asc':
            queryset = queryset.order_by('effective_sort_price', '-created_at')
        elif sort == 'price_desc':
            queryset = queryset.order_by('-effective_sort_price', '-created_at')
        elif sort == 'rating_desc':
            queryset = queryset.order_by('-average_rating', '-total_reviews', '-created_at')
        elif sort == 'discount':
            queryset = queryset.order_by(
                F('price') - Coalesce('discount_price', 'price')
            ).reverse()
        else:
            queryset = queryset.order_by('-created_at')

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['categories'] = Category.objects.filter(is_active=True)
        context['brands'] = Brand.objects.all()
        context['wishlisted_ids'] = _get_wishlisted_ids(self.request)
        context['current_filters'] = {
            'q': self.request.GET.get('q', ''),
            'category': self.request.GET.get('category', ''),
            'brand': self.request.GET.get('brand', ''),
            'min_price': self.request.GET.get('min_price', ''),
            'max_price': self.request.GET.get('max_price', ''),
            'sort': self.request.GET.get('sort', 'newest'),
        }
        return context


class ProductDetailView(DetailView):
    model = Product
    template_name = 'catalog/product_detail.html'
    context_object_name = 'product'

    def get_queryset(self):
        return (
            Product.objects.filter(is_active=True)
            .select_related('brand', 'category')
            .prefetch_related('specifications', 'images', 'reviews__user', 'price_history')
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        product = self.object
        reviews = product.reviews.select_related('user').all()
        user_review = None
        user_alert = None
        in_wishlist = False

        if self.request.user.is_authenticated:
            user_review = reviews.filter(user=self.request.user).first()
            user_alert = PriceAlert.objects.filter(
                user=self.request.user, product=product
            ).first()
        in_wishlist = product.id in _get_wishlisted_ids(self.request)

        compare_ids = self.request.session.get('compare_ids', [])
        price_stats = get_price_tracking_stats(product)

        context['reviews'] = reviews
        context['user_review'] = user_review
        context['review_form'] = ReviewForm(instance=user_review)
        context['price_alert_form'] = PriceAlertForm(instance=user_alert)
        context['user_alert'] = user_alert
        context['in_wishlist'] = in_wishlist
        context['in_compare'] = product.id in compare_ids
        context['price_stats'] = price_stats
        context['specifications'] = product.specifications.all()
        context['related_products'] = (
            Product.objects.filter(category=product.category, is_active=True)
            .exclude(id=product.id)
            .select_related('brand', 'category')[:4]
        )
        return context


class PriceHistoryView(DetailView):
    model = Product
    template_name = 'catalog/price_history.html'
    context_object_name = 'product'

    def get_queryset(self):
        return Product.objects.filter(is_active=True).select_related('brand', 'category')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        product = self.object
        price_stats = get_price_tracking_stats(product)
        user_alert = None
        if self.request.user.is_authenticated:
            user_alert = PriceAlert.objects.filter(
                user=self.request.user, product=product
            ).first()
        context['price_stats'] = price_stats
        context['user_alert'] = user_alert
        context['price_alert_form'] = PriceAlertForm(instance=user_alert)
        return context


class ProductComparisonView(TemplateView):
    template_name = 'catalog/compare.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        ids_param = self.request.GET.get('ids', '').strip()
        if ids_param:
            product_ids = [x.strip() for x in ids_param.split(',') if x.strip()]
        else:
            product_ids = self.request.session.get('compare_ids', [])

        products, comparison_rows = get_comparison_data(product_ids)
        context['compared_products'] = products
        context['comparison_rows'] = comparison_rows
        context['all_products'] = (
            Product.objects.filter(is_active=True)
            .select_related('brand', 'category')
            .order_by('brand__name', 'name')
        )
        return context


@require_POST
def add_to_compare(request, product_id):
    product = get_object_or_404(Product, id=product_id, is_active=True)
    compare_ids = list(request.session.get('compare_ids', []))

    if product.id in compare_ids:
        messages.info(request, f'{product.name} is already in your comparison list.')
    elif len(compare_ids) >= 4:
        messages.warning(request, 'You can compare up to 4 products at a time. Remove one to add another.')
    else:
        compare_ids.append(product.id)
        request.session['compare_ids'] = compare_ids
        request.session.modified = True
        messages.success(request, f'Added {product.name} to comparison ({len(compare_ids)}/4).')

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'count': len(compare_ids), 'compare_ids': compare_ids})
    return redirect(request.POST.get('next') or request.META.get('HTTP_REFERER') or 'catalog:compare')


@require_POST
def remove_from_compare(request, product_id):
    compare_ids = [pid for pid in request.session.get('compare_ids', []) if pid != product_id]
    request.session['compare_ids'] = compare_ids
    request.session.modified = True
    messages.info(request, 'Product removed from comparison.')
    return redirect(request.POST.get('next') or 'catalog:compare')


@require_POST
def clear_compare(request):
    request.session['compare_ids'] = []
    request.session.modified = True
    messages.info(request, 'Comparison list cleared.')
    return redirect('catalog:compare')


class ReviewCreateView(LoginRequiredMixin, View):
    """Create or update the authenticated user's review for a product."""

    def post(self, request, slug):
        product = get_object_or_404(Product, slug=slug, is_active=True)
        existing = Review.objects.filter(product=product, user=request.user).first()
        form = ReviewForm(request.POST, instance=existing)
        if form.is_valid():
            review = form.save(commit=False)
            review.product = product
            review.user = request.user
            review.save()
            if existing:
                messages.success(request, 'Your review has been updated.')
            else:
                messages.success(request, 'Thank you! Your review has been published.')
        else:
            messages.error(request, 'Please correct the errors in your review.')
        return redirect(product.get_absolute_url())


@login_required
@require_POST
def delete_review(request, review_id):
    review = get_object_or_404(Review, id=review_id, user=request.user)
    product_url = review.product.get_absolute_url()
    review.delete()
    messages.info(request, 'Your review has been deleted.')
    return redirect(product_url)


class WishlistView(TemplateView):
    template_name = 'catalog/wishlist.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.request.user.is_authenticated:
            items = (
                Wishlist.objects.filter(user=self.request.user, product__is_active=True)
                .select_related('product', 'product__brand', 'product__category')
                .prefetch_related('product__images')
            )
            products = [item.product for item in items]
        else:
            session_ids = self.request.session.get('wishlist_ids', [])
            products_map = {
                p.id: p
                for p in Product.objects.filter(id__in=session_ids, is_active=True)
                .select_related('brand', 'category')
                .prefetch_related('images')
            }
            products = [products_map[pid] for pid in session_ids if pid in products_map]

        context['wishlist_products'] = products
        return context


@require_POST
def toggle_wishlist(request, product_id):
    product = get_object_or_404(Product, id=product_id, is_active=True)
    if request.user.is_authenticated:
        item, created = Wishlist.objects.get_or_create(user=request.user, product=product)
        if created:
            added = True
            messages.success(request, f'{product.name} saved to your wishlist.')
        else:
            item.delete()
            added = False
            messages.info(request, f'{product.name} removed from your wishlist.')
        count = Wishlist.objects.filter(user=request.user).count()
    else:
        wishlist_ids = list(request.session.get('wishlist_ids', []))
        if product.id in wishlist_ids:
            wishlist_ids.remove(product.id)
            added = False
            messages.info(request, f'{product.name} removed from your wishlist.')
        else:
            wishlist_ids.append(product.id)
            added = True
            messages.success(request, f'{product.name} saved to your session wishlist.')
        request.session['wishlist_ids'] = wishlist_ids
        request.session.modified = True
        count = len(wishlist_ids)

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'added': added, 'count': count})
    return redirect(request.POST.get('next') or request.META.get('HTTP_REFERER') or 'catalog:wishlist')


class PriceAlertCreateView(LoginRequiredMixin, View):
    """Create or update a target price drop alert for a product."""

    def post(self, request, slug):
        product = get_object_or_404(Product, slug=slug, is_active=True)
        existing = PriceAlert.objects.filter(user=request.user, product=product).first()
        form = PriceAlertForm(request.POST, instance=existing)
        if form.is_valid():
            alert = form.save(commit=False)
            alert.user = request.user
            alert.product = product
            alert.is_active = True
            alert.save()
            messages.success(
                request,
                f'Price alert set for {product.name} at ₹{alert.target_price:,.2f}.',
            )
        else:
            messages.error(request, 'Please enter a valid target price.')
        return redirect(request.POST.get('next') or product.get_absolute_url())


@login_required
@require_POST
def edit_price_alert(request, alert_id):
    alert = get_object_or_404(PriceAlert, id=alert_id, user=request.user)
    form = PriceAlertForm(request.POST, instance=alert)
    if form.is_valid():
        updated = form.save(commit=False)
        updated.is_active = True
        updated.save()
        messages.success(
            request,
            f'Updated target price for {alert.product.name} to ₹{updated.target_price:,.2f}.',
        )
    else:
        messages.error(request, 'Please enter a valid target price.')
    return redirect('catalog:price_alerts')


@login_required
@require_POST
def create_price_alert_from_list(request):
    product_id = request.POST.get('product_id')
    product = get_object_or_404(Product, id=product_id, is_active=True)
    existing = PriceAlert.objects.filter(user=request.user, product=product).first()
    form = PriceAlertForm(request.POST, instance=existing)
    if form.is_valid():
        alert = form.save(commit=False)
        alert.user = request.user
        alert.product = product
        alert.is_active = True
        alert.save()
        messages.success(
            request,
            f'Price alert set for {product.name} at ₹{alert.target_price:,.2f}.',
        )
    else:
        messages.error(request, 'Please enter a valid target price.')
    return redirect('catalog:price_alerts')


@login_required
@require_POST
def delete_price_alert(request, alert_id):
    alert = get_object_or_404(PriceAlert, id=alert_id, user=request.user)
    alert.delete()
    messages.info(request, 'Price alert removed.')
    return redirect(request.POST.get('next') or 'catalog:price_alerts')


class PriceAlertListView(LoginRequiredMixin, ListView):
    model = PriceAlert
    template_name = 'catalog/price_alerts.html'
    context_object_name = 'alerts'

    def get_queryset(self):
        return (
            PriceAlert.objects.filter(user=self.request.user)
            .select_related('product', 'product__brand', 'product__category')
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['alert_form'] = PriceAlertForm()
        context['all_products'] = (
            Product.objects.filter(is_active=True)
            .select_related('brand', 'category')
            .order_by('brand__name', 'name')
        )
        return context


class RegisterView(FormView):
    template_name = 'registration/register.html'
    form_class = UserRegistrationForm
    success_url = reverse_lazy('catalog:home')

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect('catalog:home')
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        user = form.save()
        login(self.request, user)
        messages.success(self.request, f'Welcome to TECHZONE, {user.username}!')
        return super().form_valid(form)


class CustomLoginView(LoginView):
    template_name = 'registration/login.html'
    authentication_form = StyledAuthenticationForm
    redirect_authenticated_user = True


class CustomLogoutView(LogoutView):
    next_page = reverse_lazy('catalog:home')


# ==============================================================================
# Django REST Framework API Views
# ==============================================================================


class ProductListAPIView(generics.ListAPIView):
    serializer_class = ProductListSerializer

    def get_queryset(self):
        qs = Product.objects.filter(is_active=True).select_related('brand', 'category')
        category = self.request.query_params.get('category')
        brand = self.request.query_params.get('brand')
        q = self.request.query_params.get('q')
        if category:
            qs = qs.filter(category__slug=category)
        if brand:
            qs = qs.filter(brand__slug=brand)
        if q:
            qs = qs.filter(Q(name__icontains=q) | Q(brand__name__icontains=q))
        return qs


class ProductDetailAPIView(generics.RetrieveAPIView):
    serializer_class = ProductDetailSerializer
    lookup_field = 'slug'

    def get_queryset(self):
        return (
            Product.objects.filter(is_active=True)
            .select_related('brand', 'category')
            .prefetch_related('specifications', 'images', 'price_history')
        )


class CategoryListAPIView(generics.ListAPIView):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    pagination_class = None


class BrandListAPIView(generics.ListAPIView):
    queryset = Brand.objects.all()
    serializer_class = BrandSerializer
    pagination_class = None


class ProductReviewListAPIView(generics.ListAPIView):
    serializer_class = ReviewSerializer

    def get_queryset(self):
        return Review.objects.filter(
            product__slug=self.kwargs['slug'], product__is_active=True
        ).select_related('user')


class CompareAPIView(APIView):
    def get(self, request):
        ids_param = request.query_params.get('ids', '')
        product_ids = [x.strip() for x in ids_param.split(',') if x.strip()]
        products, rows = get_comparison_data(product_ids)
        return Response({
            'products': ProductDetailSerializer(products, many=True).data,
            'comparison_rows': rows,
        })
