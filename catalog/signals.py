from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver
from django.utils import timezone

from .models import PriceHistory, Product, Review


@receiver(pre_save, sender=Product)
def track_previous_product_price(sender, instance, **kwargs):
    """Store previous effective price before saving to detect price changes."""
    if instance.pk:
        try:
            old = Product.objects.only('price', 'discount_price').get(pk=instance.pk)
            instance._old_effective_price = old.effective_price
        except Product.DoesNotExist:
            instance._old_effective_price = None
    else:
        instance._old_effective_price = None


@receiver(post_save, sender=Product)
def create_price_history_on_change(sender, instance, created, **kwargs):
    """Automatically create a PriceHistory record when a product is created or its effective price changes."""
    new_effective = instance.effective_price
    if created:
        PriceHistory.objects.create(
            product=instance,
            old_price=new_effective,
            new_price=new_effective,
            changed_at=timezone.now(),
        )
        return

    old_effective = getattr(instance, '_old_effective_price', None)
    if old_effective is not None and old_effective != new_effective:
        PriceHistory.objects.create(
            product=instance,
            old_price=old_effective,
            new_price=new_effective,
            changed_at=timezone.now(),
        )


@receiver(post_save, sender=Review)
def update_product_rating_on_save(sender, instance, **kwargs):
    instance.product.recalculate_rating()


@receiver(post_delete, sender=Review)
def update_product_rating_on_delete(sender, instance, **kwargs):
    instance.product.recalculate_rating()
