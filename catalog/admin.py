from pathlib import Path

from django.conf import settings
from django.contrib import admin, messages
from django.utils.html import format_html
from PIL import Image

from .models import (
    Brand,
    Category,
    PriceAlert,
    PriceHistory,
    Product,
    ProductImage,
    ProductSpecification,
    Review,
    Wishlist,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'is_active', 'created_at', 'updated_at')
    list_filter = ('is_active',)
    search_fields = ('name', 'description')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'website', 'created_at', 'updated_at')
    search_fields = ('name', 'description')
    prepopulated_fields = {'slug': ('name',)}


class ProductSpecificationInline(admin.TabularInline):
    model = ProductSpecification
    extra = 2


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1


class PriceHistoryInline(admin.TabularInline):
    model = PriceHistory
    extra = 0
    readonly_fields = ('old_price', 'new_price', 'changed_at')
    can_delete = False


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        'image_preview',
        'name',
        'sku',
        'brand',
        'category',
        'price',
        'discount_price',
        'stock',
        'is_active',
        'is_featured',
        'average_rating',
        'total_reviews',
    )
    list_filter = ('is_active', 'is_featured', 'category', 'brand', 'created_at')
    list_editable = ('price', 'discount_price', 'stock', 'is_active', 'is_featured')
    search_fields = ('name', 'sku', 'model_number', 'description', 'brand__name', 'category__name')
    prepopulated_fields = {'slug': ('name',)}
    readonly_fields = ('image_preview', 'average_rating', 'total_reviews', 'created_at', 'updated_at')
    inlines = [ProductSpecificationInline, ProductImageInline, PriceHistoryInline]

    @admin.display(description='Image')
    def image_preview(self, obj):
        img = obj.display_image
        if img:
            return format_html(
                '<img src="{}" style="width:48px;height:36px;object-fit:contain;background:#fff;border:1px solid #e2e8f0;border-radius:4px;" />',
                img.url,
            )
        _, label = obj.placeholder_meta
        return f'[{label} placeholder]'

    def save_formset(self, request, form, formset, change):
        instances = formset.save(commit=False)
        for obj in formset.deleted_objects:
            obj.delete()
        for inst in instances:
            if isinstance(inst, ProductImage) and inst.image:
                if inst.verification_status == 'pending':
                    inst.verification_status = 'verified_exact_variant'
                if not inst.product.images.filter(is_primary=True).exclude(pk=inst.pk).exists():
                    inst.is_primary = True
            inst.save()
        formset.save_m2m()


@admin.register(ProductSpecification)
class ProductSpecificationAdmin(admin.ModelAdmin):
    list_display = ('product', 'key', 'value', 'updated_at')
    list_filter = ('key',)
    search_fields = ('product__name', 'key', 'value')


@admin.register(ProductImage)
class ProductImageAdmin(admin.ModelAdmin):
    list_display = ('image_preview', 'product', 'is_primary', 'verification_status', 'downloaded_at', 'created_at')
    list_filter = ('is_primary', 'verification_status')
    search_fields = ('product__name', 'source_page_url', 'source_image_url')
    readonly_fields = ('image_preview', 'downloaded_at', 'created_at')
    actions = ['mark_as_verified_exact_variant', 'mark_as_manual_review']

    @admin.action(description='Mark selected valid images as verified_exact_variant')
    def mark_as_verified_exact_variant(self, request, queryset):
        verified_count = 0
        skipped_count = 0
        for pi in queryset.select_related('product'):
            if not pi.image:
                skipped_count += 1
                continue
            fpath = Path(settings.MEDIA_ROOT) / pi.image.name
            try:
                if not fpath.is_file():
                    skipped_count += 1
                    continue
                with Image.open(fpath) as im:
                    im.verify()
            except Exception:
                skipped_count += 1
                continue
            pi.verification_status = 'verified_exact_variant'
            if not pi.product.images.filter(is_primary=True).exclude(pk=pi.pk).exists():
                pi.is_primary = True
            pi.save(update_fields=['verification_status', 'is_primary'])
            verified_count += 1
        self.message_user(
            request,
            f'Marked {verified_count} image(s) as verified_exact_variant; skipped {skipped_count} invalid/missing.',
            level=messages.SUCCESS if verified_count else messages.WARNING,
        )

    @admin.action(description='Mark selected images as manual_review')
    def mark_as_manual_review(self, request, queryset):
        updated = queryset.update(verification_status='manual_review')
        self.message_user(request, f'Marked {updated} image(s) as manual_review.')

    @admin.display(description='Preview')
    def image_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="width:60px;height:45px;object-fit:contain;background:#fff;border:1px solid #e2e8f0;border-radius:4px;" />',
                obj.image.url,
            )
        return 'No image'

    def save_model(self, request, obj, form, change):
        if obj.image and obj.verification_status == 'pending':
            obj.verification_status = 'verified_exact_variant'
        if obj.image and not obj.product.images.filter(is_primary=True).exclude(pk=obj.pk).exists():
            obj.is_primary = True
        super().save_model(request, obj, form, change)


@admin.register(PriceHistory)
class PriceHistoryAdmin(admin.ModelAdmin):
    list_display = ('product', 'old_price', 'new_price', 'changed_at')
    list_filter = ('changed_at', 'product__category', 'product__brand')
    search_fields = ('product__name',)
    date_hierarchy = 'changed_at'
    readonly_fields = ('changed_at',)


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('product', 'user', 'rating', 'created_at', 'updated_at')
    list_filter = ('rating', 'created_at')
    search_fields = ('product__name', 'user__username', 'comment')
    readonly_fields = ('created_at', 'updated_at')


@admin.register(Wishlist)
class WishlistAdmin(admin.ModelAdmin):
    list_display = ('user', 'product', 'added_at')
    list_filter = ('added_at',)
    search_fields = ('user__username', 'product__name')


@admin.register(PriceAlert)
class PriceAlertAdmin(admin.ModelAdmin):
    list_display = ('user', 'product', 'target_price', 'is_active', 'created_at')
    list_filter = ('is_active', 'created_at')
    search_fields = ('user__username', 'product__name')
    readonly_fields = ('created_at',)
