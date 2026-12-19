import csv
import io
import json
import random
import urllib.request
from datetime import timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.utils.text import slugify
from PIL import Image, ImageDraw

from catalog.models import (
    Brand,
    Category,
    PriceHistory,
    Product,
    ProductImage,
    ProductSpecification,
)


CATEGORY_ICONS = {
    'Mobiles': 'bi-phone',
    'Televisions': 'bi-tv',
    'Laptops': 'bi-laptop',
    'Tablets': 'bi-tablet',
    'Accessories': 'bi-headphones',
    'Smartwatches': 'bi-smartwatch',
}

PALETTES = [
    ((15, 23, 42), (37, 99, 235)),
    ((10, 25, 47), (14, 165, 233)),
    ((17, 24, 39), (56, 189, 248)),
    ((20, 27, 45), (99, 102, 241)),
    ((15, 23, 42), (6, 182, 212)),
]


def _draw_silhouette(draw, cat_name, accent):
    cx, cy = 400, 260
    fill = (30, 41, 59)
    if cat_name in ('Mobiles', 'Tablets'):
        w, h = (90, 170) if cat_name == 'Mobiles' else (150, 195)
        draw.rounded_rectangle([cx - w, cy - h // 2, cx + w, cy + h // 2], radius=16, fill=fill, outline=accent, width=3)
        draw.rectangle([cx - w + 12, cy - h // 2 + 18, cx + w - 12, cy + h // 2 - 18], outline=(71, 85, 105), width=2)
    elif cat_name in ('Laptops', 'Televisions'):
        draw.rounded_rectangle([cx - 170, cy - 95, cx + 170, cy + 75], radius=10, fill=fill, outline=accent, width=3)
        if cat_name == 'Laptops':
            draw.polygon([(cx - 195, cy + 80), (cx + 195, cy + 80), (cx + 170, cy + 100), (cx - 170, cy + 100)], fill=(51, 65, 85), outline=accent)
        else:
            draw.rectangle([cx - 25, cy + 75, cx + 25, cy + 105], fill=(51, 65, 85))
            draw.rectangle([cx - 75, cy + 105, cx + 75, cy + 115], fill=accent)
    elif cat_name == 'Smartwatches':
        draw.rectangle([cx - 32, cy - 110, cx + 32, cy + 110], fill=(51, 65, 85))
        draw.rounded_rectangle([cx - 60, cy - 60, cx + 60, cy + 60], radius=24, fill=fill, outline=accent, width=3)
    else:
        draw.arc([cx - 95, cy - 95, cx + 95, cy + 60], start=180, end=360, fill=accent, width=6)
        draw.rounded_rectangle([cx - 110, cy - 20, cx - 65, cy + 65], radius=16, fill=fill, outline=accent, width=3)
        draw.rounded_rectangle([cx + 65, cy - 20, cx + 110, cy + 65], radius=16, fill=fill, outline=accent, width=3)


def _generate_fallback_image(brand_name, product_name, category_name, model_no, filename, idx):
    bg_color, accent = PALETTES[idx % len(PALETTES)]
    img = Image.new('RGB', (800, 600), color=bg_color)
    draw = ImageDraw.Draw(img)

    draw.rectangle([20, 20, 780, 580], outline=accent, width=3)
    draw.rectangle([38, 38, 280, 74], fill=accent)
    draw.text((52, 50), category_name.upper(), fill=(255, 255, 255))

    _draw_silhouette(draw, category_name, accent)

    draw.text((42, 460), f'{brand_name.upper()} | {model_no}', fill=(148, 163, 184))
    draw.text((42, 490), product_name[:52], fill=(248, 250, 252))
    draw.text((42, 535), 'TECHZONE CATALOG DEMONSTRATION IMAGE', fill=(100, 116, 139))

    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return ContentFile(buf.getvalue(), name=filename)


def _download_and_verify_image(url, filename):
    req = urllib.request.Request(url, headers={'User-Agent': 'TECHZONE-Catalog-Importer/1.0'})
    with urllib.request.urlopen(req, timeout=8) as resp:
        data = resp.read()
    img = Image.open(io.BytesIO(data))
    img.verify()
    return ContentFile(data, name=filename)


class Command(BaseCommand):
    help = 'Import electronics products from a CSV file into TECHZONE safely and idempotently.'

    def add_arguments(self, parser):
        parser.add_argument('csv_path', type=str, help='Path to the CSV file (e.g. data/techzone_products.csv)')

    def handle(self, *args, **options):
        csv_path = Path(options['csv_path'])
        if not csv_path.exists():
            raise CommandError(f'CSV file not found: {csv_path}')

        imported = skipped = errors = 0
        categories_created = brands_created = 0
        images_downloaded = placeholders_generated = 0

        rng = random.Random(2026)
        now = timezone.now()

        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row_num, row in enumerate(reader, start=2):
                try:
                    name = (row.get('product_name') or '').strip()
                    brand_name = (row.get('brand') or '').strip()
                    cat_name = (row.get('category') or '').strip()
                    if not name or not brand_name or not cat_name:
                        raise ValueError('Missing required product_name, brand, or category.')

                    slug = (row.get('slug') or '').strip() or slugify(f'{brand_name}-{name}')
                    if Product.objects.filter(slug=slug).exists():
                        skipped += 1
                        continue

                    try:
                        sale_price = Decimal(str(row.get('price') or '0').strip())
                        orig_price = Decimal(str(row.get('original_price') or sale_price).strip())
                    except (InvalidOperation, ValueError) as exc:
                        raise ValueError(f'Invalid price format: {exc}')

                    if sale_price < 0 or orig_price < 0:
                        raise ValueError('Prices cannot be negative.')
                    if sale_price > orig_price:
                        orig_price = sale_price

                    discount_price = sale_price if sale_price < orig_price else None
                    stock = max(0, int(row.get('stock_quantity') or 0))
                    rating = Decimal(str(row.get('rating') or '0.00').strip())
                    review_count = max(0, int(row.get('review_count') or 0))
                    model_number = (row.get('model_number') or '').strip()
                    description = (row.get('description') or '').strip() or f'{brand_name} {name}'
                    sku = f'TZ-{row_num:04d}-{slug[:18].upper()}'

                    cat_slug = slugify(cat_name)
                    category, c_created = Category.objects.get_or_create(
                        slug=cat_slug,
                        defaults={
                            'name': cat_name,
                            'icon': CATEGORY_ICONS.get(cat_name, 'bi-cpu'),
                            'description': f'Explore {cat_name} from leading electronics brands.',
                            'is_active': True,
                        },
                    )
                    if c_created:
                        categories_created += 1

                    brand_slug = slugify(brand_name)
                    brand, b_created = Brand.objects.get_or_create(
                        name=brand_name,
                        defaults={'slug': brand_slug},
                    )
                    if b_created:
                        brands_created += 1

                    # Handle existing verified local image, download, or tailored fallback
                    image_url = (row.get('image_url') or '').strip()
                    image_filename = (row.get('image_filename') or '').strip() or f'{slug}.png'
                    image_rel_path = (row.get('image_path') or '').strip() or f'products/{image_filename}'
                    local_disk_path = Path(settings.MEDIA_ROOT) / image_rel_path

                    image_file = None
                    if local_disk_path.exists():
                        try:
                            with Image.open(local_disk_path) as im:
                                im.verify()
                            # Re-use existing verified file in media/products/
                            image_file = image_rel_path
                            if image_url:
                                images_downloaded += 1
                            else:
                                placeholders_generated += 1
                        except Exception:
                            image_file = None

                    if image_file is None and image_url:
                        try:
                            image_file = _download_and_verify_image(image_url, image_filename)
                            images_downloaded += 1
                        except Exception:
                            image_file = None

                    if image_file is None:
                        image_file = _generate_fallback_image(
                            brand_name, name, cat_name, model_number, image_filename, row_num
                        )
                        placeholders_generated += 1

                    product = Product(
                        name=name,
                        slug=slug,
                        category=category,
                        brand=brand,
                        description=description,
                        model_number=model_number,
                        sku=sku,
                        price=orig_price,
                        discount_price=discount_price,
                        stock=stock,
                        is_active=True,
                        is_featured=(row_num % 15 == 0),
                        average_rating=rating,
                        total_reviews=review_count,
                    )
                    product.image = image_file
                    product.save()

                    ProductImage.objects.create(
                        product=product,
                        image=product.image,
                        is_primary=True,
                    )

                    # Specifications
                    specs_raw = (row.get('specifications') or '').strip()
                    if specs_raw:
                        specs_dict = json.loads(specs_raw)
                        for spec_key, spec_val in specs_dict.items():
                            ProductSpecification.objects.get_or_create(
                                product=product,
                                key=str(spec_key)[:120],
                                defaults={'value': str(spec_val)[:255]},
                            )

                    # Sample price history (demonstration data)
                    base_eff = product.effective_price
                    prev_p = (base_eff * Decimal('1.08')).quantize(Decimal('1.00'))
                    for days_ago, mult in [(60, Decimal('1.05')), (35, Decimal('1.02')), (15, Decimal('1.00'))]:
                        new_p = (base_eff * mult).quantize(Decimal('1.00'))
                        PriceHistory.objects.create(
                            product=product,
                            old_price=prev_p,
                            new_price=new_p,
                            changed_at=now - timedelta(days=days_ago + rng.randint(0, 3)),
                        )
                        prev_p = new_p

                    imported += 1
                except Exception as exc:
                    errors += 1
                    self.stdout.write(self.style.ERROR(f'Row {row_num} error: {exc}'))

        # Final Image Verification
        total_products = Product.objects.count()
        missing_images = Product.objects.filter(image='').count() + Product.objects.filter(image__isnull=True).count()
        broken_paths = 0
        seen_paths = set()
        duplicate_paths = 0
        for p in Product.objects.exclude(image='').exclude(image__isnull=True):
            p_path = Path(settings.MEDIA_ROOT) / p.image.name
            if not p_path.exists():
                broken_paths += 1
            if p.image.name in seen_paths:
                duplicate_paths += 1
            seen_paths.add(p.image.name)

        self.stdout.write(self.style.SUCCESS(
            f'import_products complete:\n'
            f'  Imported:               {imported}\n'
            f'  Skipped (duplicates):   {skipped}\n'
            f'  Errors:                 {errors}\n'
            f'  Categories created:     {categories_created} (total {Category.objects.count()})\n'
            f'  Brands created:         {brands_created} (total {Brand.objects.count()})\n'
            f'  Images downloaded:      {images_downloaded}\n'
            f'  Placeholders generated: {placeholders_generated}\n'
            f'  Verification -> Total products: {total_products}, Missing: {missing_images}, '
            f'Broken paths: {broken_paths}, Duplicate paths: {duplicate_paths}'
        ))
