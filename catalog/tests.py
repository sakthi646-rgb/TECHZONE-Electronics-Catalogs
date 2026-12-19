from decimal import Decimal
import io

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.test import TestCase
from django.urls import reverse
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
from .services import get_comparison_data, process_price_alerts


def _make_test_image(name='test.png'):
    img = Image.new('RGB', (100, 100), color=(15, 23, 42))
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return ContentFile(buf.getvalue(), name=name)


class CatalogModelAndServiceTests(TestCase):
    def setUp(self):
        self.user1 = User.objects.create_user(
            username='alice', email='alice@example.com', password='StrongPassword123!'
        )
        self.user2 = User.objects.create_user(
            username='bob', email='bob@example.com', password='StrongPassword123!'
        )
        self.cat_laptops = Category.objects.create(name='Laptops', icon='bi-laptop')
        self.brand_apple = Brand.objects.create(name='Apple')
        self.brand_dell = Brand.objects.create(name='Dell')

        self.product1 = Product.objects.create(
            name='MacBook Pro 14',
            category=self.cat_laptops,
            brand=self.brand_apple,
            description='Apple Silicon workstation laptop.',
            price=Decimal('199900.00'),
            discount_price=Decimal('184900.00'),
            stock=10,
            is_featured=True,
        )
        ProductSpecification.objects.create(product=self.product1, key='Processor', value='Apple M3 Pro')
        ProductSpecification.objects.create(product=self.product1, key='RAM', value='18GB')

        self.product2 = Product.objects.create(
            name='XPS 15 OLED',
            category=self.cat_laptops,
            brand=self.brand_dell,
            description='Dell creator laptop with OLED screen.',
            price=Decimal('179900.00'),
            discount_price=None,
            stock=5,
        )
        ProductSpecification.objects.create(product=self.product2, key='Processor', value='Intel Core i7-13700H')
        ProductSpecification.objects.create(product=self.product2, key='RAM', value='16GB')

    def test_category_and_brand_creation(self):
        self.assertEqual(self.cat_laptops.slug, 'laptops')
        self.assertEqual(self.brand_apple.name, 'Apple')

    def test_product_creation_and_validation(self):
        self.assertEqual(self.product1.effective_price, Decimal('184900.00'))
        self.assertTrue(self.product1.in_stock)
        invalid_product = Product(
            name='Invalid Laptop',
            category=self.cat_laptops,
            brand=self.brand_dell,
            description='Invalid pricing test.',
            price=Decimal('50000.00'),
            discount_price=Decimal('55000.00'),
        )
        with self.assertRaises(ValidationError):
            invalid_product.full_clean()

    def test_product_specifications_and_images(self):
        self.assertEqual(self.product1.specifications.count(), 2)
        pimg = ProductImage.objects.create(
            product=self.product1,
            image=_make_test_image('p1.png'),
            is_primary=True,
        )
        self.assertTrue(pimg.is_primary)
        self.assertEqual(self.product1.images.count(), 1)

    def test_price_history_recorded_on_change(self):
        self.assertEqual(self.product1.price_history.count(), 1)
        self.product1.discount_price = Decimal('174900.00')
        self.product1.save()
        self.assertEqual(self.product1.price_history.count(), 2)
        latest = self.product1.price_history.first()
        self.assertEqual(latest.old_price, Decimal('184900.00'))
        self.assertEqual(latest.new_price, Decimal('174900.00'))

    def test_product_comparison_service(self):
        products, rows = get_comparison_data([self.product1.id, self.product2.id])
        self.assertEqual(len(products), 2)
        proc_row = next(r for r in rows if r['label'] == 'Processor')
        self.assertTrue(proc_row['has_difference'])
        cat_row = next(r for r in rows if r['label'] == 'Category')
        self.assertFalse(cat_row['has_difference'])

    def test_review_submission_and_average_rating_calculation(self):
        r1 = Review.objects.create(
            product=self.product1, user=self.user1, rating=5, comment='Excellent laptop.'
        )
        Review.objects.create(
            product=self.product1, user=self.user2, rating=3, comment='Good but pricey.'
        )
        self.product1.refresh_from_db()
        self.assertEqual(self.product1.total_reviews, 2)
        self.assertEqual(self.product1.average_rating, Decimal('4.00'))

        r1.rating = 4
        r1.save()
        self.product1.refresh_from_db()
        self.assertEqual(self.product1.average_rating, Decimal('3.50'))

        r1.delete()
        self.product1.refresh_from_db()
        self.assertEqual(self.product1.total_reviews, 1)
        self.assertEqual(self.product1.average_rating, Decimal('3.00'))

    def test_price_alert_notification_and_deactivation(self):
        alert = PriceAlert.objects.create(
            user=self.user1,
            product=self.product1,
            target_price=Decimal('185000.00'),
        )
        triggered = process_price_alerts()
        self.assertEqual(triggered, 1)
        alert.refresh_from_db()
        self.assertFalse(alert.is_active)
        # Running again should not send duplicate notifications
        self.assertEqual(process_price_alerts(), 0)


class CatalogViewAndPermissionTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='tester', email='tester@example.com', password='StrongPassword123!'
        )
        self.other_user = User.objects.create_user(
            username='other', email='other@example.com', password='StrongPassword123!'
        )
        self.cat = Category.objects.create(name='Smartphones', icon='bi-phone')
        self.brand_apple = Brand.objects.create(name='Apple')
        self.brand_samsung = Brand.objects.create(name='Samsung')

        self.iphone = Product.objects.create(
            name='iPhone 15 Pro',
            category=self.cat,
            brand=self.brand_apple,
            description='Titanium flagship phone.',
            price=Decimal('134900.00'),
            discount_price=Decimal('129900.00'),
            stock=12,
        )
        self.galaxy = Product.objects.create(
            name='Galaxy S24',
            category=self.cat,
            brand=self.brand_samsung,
            description='Compact Android flagship.',
            price=Decimal('79999.00'),
            stock=20,
        )

    def test_authentication_permissions(self):
        # Anonymous wishlist uses session and returns 200
        self.assertEqual(self.client.get(reverse('catalog:wishlist')).status_code, 200)
        # Protected actions require login
        self.assertEqual(
            self.client.post(
                reverse('catalog:submit_review', kwargs={'slug': self.iphone.slug}),
                {'rating': 5, 'comment': 'Nice!'},
            ).status_code,
            302,
        )
        self.assertEqual(
            self.client.post(
                reverse('catalog:create_price_alert', kwargs={'slug': self.iphone.slug}),
                {'target_price': '120000.00'},
            ).status_code,
            302,
        )

    def test_anonymous_session_wishlist_and_user_wishlist(self):
        url = reverse('catalog:toggle_wishlist', kwargs={'product_id': self.iphone.id})
        # Anonymous session wishlist
        self.client.post(url)
        resp = self.client.get(reverse('catalog:wishlist'))
        self.assertContains(resp, 'iPhone 15 Pro')
        self.client.post(url)
        resp_after = self.client.get(reverse('catalog:wishlist'))
        self.assertNotContains(resp_after, 'iPhone 15 Pro')

        # Authenticated DB wishlist
        self.client.force_login(self.user)
        self.client.post(url)
        self.assertEqual(Wishlist.objects.filter(user=self.user, product=self.iphone).count(), 1)
        self.client.post(url)
        self.assertEqual(Wishlist.objects.filter(user=self.user, product=self.iphone).count(), 0)

    def test_compare_session_flow(self):
        self.client.post(reverse('catalog:add_to_compare', kwargs={'product_id': self.iphone.id}))
        self.client.post(reverse('catalog:add_to_compare', kwargs={'product_id': self.galaxy.id}))
        resp = self.client.get(reverse('catalog:compare'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'iPhone 15 Pro')
        self.assertContains(resp, 'Galaxy S24')

    def test_review_submission_view_and_owner_delete(self):
        self.client.force_login(self.user)
        self.client.post(
            reverse('catalog:submit_review', kwargs={'slug': self.iphone.slug}),
            {'rating': 5, 'comment': 'Super fast.'},
        )
        review = Review.objects.get(product=self.iphone, user=self.user)
        self.assertEqual(review.rating, 5)

        self.client.force_login(self.other_user)
        resp = self.client.post(reverse('catalog:delete_review', kwargs={'review_id': review.id}))
        self.assertEqual(resp.status_code, 404)

    def test_price_alert_creation_and_edit_view(self):
        self.client.force_login(self.user)
        resp = self.client.post(
            reverse('catalog:create_price_alert', kwargs={'slug': self.galaxy.slug}),
            {'target_price': '69999.00'},
        )
        self.assertEqual(resp.status_code, 302)
        alert = PriceAlert.objects.get(user=self.user, product=self.galaxy)
        self.assertFalse(alert.is_target_reached)

        self.client.post(
            reverse('catalog:edit_price_alert', kwargs={'alert_id': alert.id}),
            {'target_price': '85000.00'},
        )
        alert.refresh_from_db()
        self.assertEqual(alert.target_price, Decimal('85000.00'))
        self.assertTrue(alert.is_target_reached)

    def test_primary_image_renders_in_templates_via_product_image_fallback(self):
        ProductImage.objects.create(
            product=self.iphone,
            image=_make_test_image('iphone_test.png'),
            is_primary=True,
        )
        expected_url = self.iphone.primary_image.url
        self.assertTrue(expected_url.startswith('/media/'))

        self.assertContains(self.client.get(reverse('catalog:home')), expected_url)
        self.assertContains(self.client.get(reverse('catalog:product_list')), expected_url)
        self.assertContains(self.client.get(self.iphone.get_absolute_url()), expected_url)

        self.client.post(reverse('catalog:add_to_compare', kwargs={'product_id': self.iphone.id}))
        self.assertContains(self.client.get(reverse('catalog:compare')), expected_url)

        self.client.post(reverse('catalog:toggle_wishlist', kwargs={'product_id': self.iphone.id}))
        self.assertContains(self.client.get(reverse('catalog:wishlist')), expected_url)

    def test_official_image_matcher_and_provenance_fields(self):
        from catalog.management.commands.download_official_product_images import (
            extract_meta_image_from_html,
            get_official_domain,
            matches_exact_model,
        )

        self.assertEqual(get_official_domain('ASUS'), 'asus.com')
        self.assertEqual(get_official_domain('Samsung'), 'samsung.com')
        self.assertTrue(matches_exact_model('ASUS', 'RT-AX86U Pro', 'ASUS RT-AX86U Pro Dual-Band Wi-Fi 6 Router'))
        self.assertFalse(matches_exact_model('ASUS', 'RT-AX86U Pro', 'ASUS ROG Strix Laptop'))

        html_doc = '<html><head><meta property="og:image" content="https://www.asus.com/img/rt-ax86u-pro.jpg"></head></html>'
        self.assertEqual(
            extract_meta_image_from_html(html_doc, 'https://www.asus.com/'),
            'https://www.asus.com/img/rt-ax86u-pro.jpg',
        )

        pi = ProductImage.objects.create(
            product=self.iphone,
            image=_make_test_image('official_iphone.png'),
            is_primary=True,
            source_page_url='https://www.apple.com/iphone-15-pro/',
            source_image_url='https://www.apple.com/v/iphone-15-pro/image.jpg',
            verification_status='verified',
        )
        self.assertEqual(pi.verification_status, 'verified')
