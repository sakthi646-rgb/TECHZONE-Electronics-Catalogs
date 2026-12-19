import io
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from PIL import Image

from catalog.management.commands.import_products import _generate_fallback_image
from catalog.models import Product, ProductImage

HEADERS = {'User-Agent': 'TECHZONE-Catalog/1.0 (https://github.com/techzone-demo)'}

DARK_PLACEHOLDER_COLORS = {
    (15, 23, 42),
    (10, 25, 47),
    (17, 24, 39),
    (20, 27, 45),
}

REJECT_KEYWORDS = ('logo', 'icon', 'banner', 'screenshot', 'diagram', 'map', 'chart', 'flag')


def _is_valid_real_photo(rel_path):
    """Verify file exists, is a valid image >= 200x200, and is not a generated placeholder."""
    if not rel_path:
        return False, 'missing'
    full_path = Path(settings.MEDIA_ROOT) / rel_path
    if not full_path.exists() or not full_path.is_file():
        return False, 'missing_file'
    if full_path.stat().st_size < 12000:
        return False, 'too_small_placeholder'
    try:
        with Image.open(full_path) as im:
            im.verify()
        with Image.open(full_path) as im:
            w, h = im.size
            if w < 200 or h < 200:
                return False, 'low_resolution'
            rgb = im.convert('RGB')
            corner = rgb.getpixel((5, 5))
            if corner in DARK_PLACEHOLDER_COLORS:
                return False, 'dark_blue_placeholder'
            if rgb.getcolors(maxcolors=128) is not None:
                return False, 'flat_placeholder'
        return True, 'ok'
    except Exception:
        return False, 'corrupt'


def _download_image_bytes(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=10) as resp:
        raw = resp.read()
    if len(raw) < 12000:
        return None
    im = Image.open(io.BytesIO(raw))
    im.verify()
    im = Image.open(io.BytesIO(raw))
    w, h = im.size
    if w < 200 or h < 200:
        return None
    rgba = im.convert('RGBA')
    bg = Image.new('RGB', rgba.size, (255, 255, 255))
    bg.paste(rgba, mask=rgba.split()[3] if rgba.mode == 'RGBA' else None)
    out = io.BytesIO()
    bg.save(out, format='PNG')
    return out.getvalue()


def _find_real_photo_bytes(brand_name, product_name):
    clean_model = re.sub(r'\s*\([^)]*\)', '', product_name).strip()
    query = f'{brand_name} {clean_model}'

    # 1. Try Wikimedia Commons
    try:
        params = urllib.parse.urlencode({
            'action': 'query',
            'generator': 'search',
            'gsrnamespace': '6',
            'gsrsearch': query,
            'gsrlimit': '5',
            'prop': 'imageinfo',
            'iiprop': 'url|mime',
            'iiurlwidth': '800',
            'format': 'json',
        })
        req = urllib.request.Request(f'https://commons.wikimedia.org/w/api.php?{params}', headers=HEADERS)
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode('utf-8'))
        pages = data.get('query', {}).get('pages', {})
        for page in sorted(pages.values(), key=lambda p: p.get('index', 99)):
            title_lower = page.get('title', '').lower()
            if any(bad in title_lower for bad in REJECT_KEYWORDS):
                continue
            info = (page.get('imageinfo') or [{}])[0]
            mime = info.get('mime', '')
            url = info.get('thumburl') or info.get('url')
            if url and mime in ('image/jpeg', 'image/png', 'image/webp', 'image/svg+xml'):
                raw = _download_image_bytes(url)
                if raw:
                    return raw, url
    except Exception:
        pass

    # 2. Try Openverse Creative Commons API
    try:
        params = urllib.parse.urlencode({'q': query, 'page_size': '5'})
        req = urllib.request.Request(f'https://api.openverse.org/v1/images/?{params}', headers=HEADERS)
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode('utf-8'))
        for item in data.get('results', []):
            title_lower = (item.get('title') or '').lower()
            if any(bad in title_lower for bad in REJECT_KEYWORDS):
                continue
            url = item.get('url') or item.get('thumbnail')
            if url:
                raw = _download_image_bytes(url)
                if raw:
                    return raw, url
    except Exception:
        pass

    return None, None


class Command(BaseCommand):
    help = 'Recheck, validate, and repair product images using real photographs where available.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--force-recheck',
            action='store_true',
            help='Recheck all existing images and replace dark-blue or low-detail placeholders with real photos.',
        )

    def handle(self, *args, **options):
        force = options['force_recheck']
        total = Product.objects.count()
        preserved = 0
        corrected_real = 0
        fallback_used = 0
        manual_needed = []

        qs = Product.objects.select_related('category', 'brand').prefetch_related('images')
        for idx, product in enumerate(qs):
            current_rel = product.image.name if product.image else ''
            is_ok, reason = _is_valid_real_photo(current_rel)

            if is_ok and not force:
                # Ensure ProductImage relationship exists
                if not product.images.filter(is_primary=True).exists():
                    ProductImage.objects.create(product=product, image=product.image, is_primary=True)
                preserved += 1
                continue

            if is_ok and force:
                if not product.images.filter(is_primary=True).exists():
                    ProductImage.objects.create(product=product, image=product.image, is_primary=True)
                preserved += 1
                continue

            # Image is missing, broken, or a placeholder -> try to fetch real photo
            raw_bytes, source_url = _find_real_photo_bytes(product.brand.name, product.name)
            filename = f'{product.slug}.png'

            if raw_bytes:
                product.image.save(filename, ContentFile(raw_bytes), save=True)
                product.images.update(is_primary=False)
                ProductImage.objects.create(product=product, image=product.image, is_primary=True)
                corrected_real += 1
            else:
                # Replace dark-blue placeholder with clean white-background fallback
                fallback = _generate_fallback_image(
                    product.brand.name,
                    product.name,
                    product.category.name,
                    product.model_number or f'TZ-{product.id:03d}',
                    filename,
                    idx,
                )
                product.image.save(filename, fallback, save=True)
                product.images.update(is_primary=False)
                ProductImage.objects.create(product=product, image=product.image, is_primary=True)
                fallback_used += 1
                manual_needed.append(f'{product.brand.name} {product.name} ({reason})')

        self.stdout.write(self.style.SUCCESS(
            f'repair_product_images complete:\n'
            f'  Total products checked: {total}\n'
            f'  Preserved valid photos: {preserved}\n'
            f'  Corrected with photos:  {corrected_real}\n'
            f'  White-bg fallbacks:     {fallback_used}\n'
            f'  Needs manual sourcing:  {len(manual_needed)}'
        ))
        if manual_needed:
            self.stdout.write('Products still needing manual photograph sourcing (showing up to 15):')
            for item in manual_needed[:15]:
                self.stdout.write(f'  - {item}')
