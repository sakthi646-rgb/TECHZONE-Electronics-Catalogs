from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Avg, Count
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify


class Category(models.Model):
    """Product category such as Laptops, Smartphones, Monitors, etc."""

    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=60, default='bi-cpu', blank=True)
    image = models.ImageField(upload_to='categories/', blank=True, null=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = 'Categories'
        ordering = ['name']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return f"{reverse('catalog:product_list')}?category={self.slug}"


class Brand(models.Model):
    """Electronics manufacturer or brand."""

    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    logo = models.ImageField(upload_to='brands/', blank=True, null=True)
    description = models.TextField(blank=True)
    website = models.URLField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return f"{reverse('catalog:product_list')}?brand={self.slug}"


class Product(models.Model):
    """Core electronics product model."""

    name = models.CharField(max_length=255, db_index=True)
    slug = models.SlugField(max_length=255, unique=True)
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name='products',
    )
    brand = models.ForeignKey(
        Brand,
        on_delete=models.PROTECT,
        related_name='products',
    )
    description = models.TextField()
    model_number = models.CharField(max_length=120, blank=True)
    sku = models.CharField(max_length=120, unique=True, null=True, blank=True)
    price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    discount_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    stock = models.PositiveIntegerField(default=0)
    image = models.ImageField(upload_to='products/', blank=True, null=True)
    is_active = models.BooleanField(default=True, db_index=True)
    is_featured = models.BooleanField(default=False, db_index=True)
    average_rating = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=Decimal('0.00'),
    )
    total_reviews = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['is_active', 'category']),
            models.Index(fields=['is_active', 'brand']),
            models.Index(fields=['is_active', 'is_featured']),
            models.Index(fields=['price']),
            models.Index(fields=['average_rating']),
        ]

    def clean(self):
        super().clean()
        if self.discount_price is not None and self.price is not None:
            if self.discount_price > self.price:
                raise ValidationError({
                    'discount_price': 'Discount price must not exceed the original price.'
                })

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name)[:250]
            slug = base_slug
            counter = 1
            while Product.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base_slug}-{counter}'
                counter += 1
            self.slug = slug
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.brand.name} {self.name}'

    def get_absolute_url(self):
        return reverse('catalog:product_detail', kwargs={'slug': self.slug})

    @property
    def effective_price(self):
        if self.discount_price is not None and self.discount_price <= self.price:
            return self.discount_price
        return self.price

    @property
    def discount_percentage(self):
        if self.discount_price is not None and self.price and self.discount_price < self.price:
            return int(round(((self.price - self.discount_price) / self.price) * 100))
        return 0

    @property
    def in_stock(self):
        return self.stock > 0

    @property
    def catalog_image(self):
        """Return verified primary ProductImage first, or a valid non-placeholder Product.image."""
        if hasattr(self, '_cached_catalog_image'):
            return self._cached_catalog_image
        from pathlib import Path
        from catalog.official_images import classify_existing_image

        verified_statuses = {'verified', 'verified_exact_variant'}
        prefetched = getattr(self, '_prefetched_objects_cache', {}).get('images')
        if prefetched is not None:
            candidates = sorted(prefetched, key=lambda pi: (not pi.is_primary, pi.id or 0))
        else:
            candidates = list(self.images.order_by('-is_primary', 'id'))

        for pi in candidates:
            if pi.image and pi.verification_status in verified_statuses:
                full_path = Path(settings.MEDIA_ROOT) / pi.image.name
                if full_path.is_file():
                    self._cached_catalog_image = pi.image
                    return self._cached_catalog_image

        if self.image:
            full_path = Path(settings.MEDIA_ROOT) / self.image.name
            if classify_existing_image(str(full_path)) == 'valid':
                self._cached_catalog_image = self.image
                return self._cached_catalog_image

        self._cached_catalog_image = None
        return None

    @property
    def display_image(self):
        """Alias to catalog_image for shared template rendering."""
        return self.catalog_image

    @property
    def placeholder_meta(self):
        """Return (bootstrap_icon, label) for category-specific placeholders."""
        cat_name = (self.category.name if self.category_id else '').strip().lower()
        mapping = {
            'mobiles': ('bi-phone', 'Smartphone'),
            'smartphones': ('bi-phone', 'Smartphone'),
            'laptops': ('bi-laptop', 'Laptop'),
            'televisions': ('bi-tv', 'Television'),
            'tvs': ('bi-tv', 'Television'),
            'smart tvs': ('bi-tv', 'Television'),
            'tablets': ('bi-tablet', 'Tablet'),
            'accessories': ('bi-headphones', 'Accessory'),
            'computer accessories': ('bi-headphones', 'Accessory'),
            'smartwatches': ('bi-smartwatch', 'Smartwatch'),
            'cameras': ('bi-camera', 'Camera'),
            'computer components': ('bi-motherboard', 'Component'),
        }
        if cat_name in mapping:
            return mapping[cat_name]
        icon = (self.category.icon if self.category_id and self.category.icon else 'bi-cpu')
        label = (self.category.name if self.category_id else 'Electronics')
        return (icon, label)

    @property
    def primary_image(self):
        """Return verified ProductImage if present, else Product.image, else first ProductImage."""
        verified_statuses = {'verified', 'verified_exact_variant'}
        prefetched = getattr(self, '_prefetched_objects_cache', {}).get('images')
        if prefetched is not None:
            for pi in sorted(prefetched, key=lambda i: (not i.is_primary, i.id or 0)):
                if pi.image and pi.verification_status in verified_statuses:
                    return pi.image
            if self.image:
                return self.image
            for pi in sorted(prefetched, key=lambda i: (not i.is_primary, i.id or 0)):
                if pi.image:
                    return pi.image
            return None

        verified_pi = (
            self.images.filter(verification_status__in=verified_statuses)
            .order_by('-is_primary', 'id')
            .first()
        )
        if verified_pi and verified_pi.image:
            return verified_pi.image
        if self.image:
            return self.image
        primary = self.images.filter(is_primary=True).first() or self.images.first()
        return primary.image if primary and primary.image else None

    def get_specs_dict(self):
        return {spec.key: spec.value for spec in self.specifications.all()}

    def recalculate_rating(self):
        stats = self.reviews.aggregate(avg=Avg('rating'), cnt=Count('id'))
        avg = stats['avg'] or Decimal('0.00')
        cnt = stats['cnt'] or 0
        Product.objects.filter(pk=self.pk).update(
            average_rating=round(Decimal(str(avg)), 2),
            total_reviews=cnt,
        )
        self.average_rating = round(Decimal(str(avg)), 2)
        self.total_reviews = cnt


class ProductSpecification(models.Model):
    """Key-value technical specification entry for a product."""

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='specifications',
    )
    key = models.CharField(max_length=120)
    value = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['id']
        constraints = [
            models.UniqueConstraint(
                fields=['product', 'key'],
                name='unique_spec_key_per_product',
            ),
        ]

    def __str__(self):
        return f'{self.product.name}: {self.key} = {self.value}'


class ProductImage(models.Model):
    """Additional gallery images for a product."""

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='images',
    )
    image = models.ImageField(upload_to='products/gallery/')
    is_primary = models.BooleanField(default=False)
    source_page_url = models.URLField(max_length=500, blank=True)
    source_image_url = models.URLField(max_length=500, blank=True)
    verification_status = models.CharField(max_length=32, default='pending', blank=True)
    downloaded_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_primary', 'id']

    @property
    def is_verified(self):
        return self.verification_status in ('verified', 'verified_exact_variant')

    def __str__(self):
        return f'Image for {self.product.name}'


class PriceHistory(models.Model):
    """Historical price change log recorded automatically on price updates."""

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='price_history',
    )
    old_price = models.DecimalField(max_digits=12, decimal_places=2)
    new_price = models.DecimalField(max_digits=12, decimal_places=2)
    changed_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        verbose_name_plural = 'Price Histories'
        ordering = ['-changed_at', '-id']
        indexes = [
            models.Index(fields=['product', 'changed_at']),
        ]

    def __str__(self):
        return f'{self.product.name}: {self.old_price} -> {self.new_price} ({self.changed_at:%Y-%m-%d})'


class Review(models.Model):
    """Customer rating and review (one per user per product)."""

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='reviews',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='reviews',
    )
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['product', 'user'],
                name='unique_review_per_user_product',
            ),
        ]

    def __str__(self):
        return f'{self.user.username} - {self.product.name} ({self.rating}/5)'


class Wishlist(models.Model):
    """Saved wishlist item for an authenticated user."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='wishlist_items',
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='wishlisted_by',
    )
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-added_at']
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'product'],
                name='unique_wishlist_per_user_product',
            ),
        ]

    def __str__(self):
        return f'{self.user.username} -> {self.product.name}'


class PriceAlert(models.Model):
    """Target price drop alert configured by a user."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='price_alerts',
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='price_alerts',
    )
    target_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'product'],
                name='unique_price_alert_per_user_product',
            ),
        ]

    @property
    def is_target_reached(self):
        return self.product.effective_price <= self.target_price

    def __str__(self):
        return f'{self.user.username} alert on {self.product.name} <= {self.target_price}'
