import csv
import io
import json
import re
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from PIL import Image, ImageDraw

BASE_DIR = Path(__file__).resolve().parent.parent
CSV_PATH = BASE_DIR / 'data' / 'techzone_products.csv'
PRODUCTS_MEDIA_DIR = BASE_DIR / 'media' / 'products'
PRODUCTS_MEDIA_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {'User-Agent': 'TECHZONE-Catalog/1.0 (https://github.com/techzone-demo)'}

PALETTES = [
    (37, 99, 235),
    (14, 165, 233),
    (79, 70, 229),
    (15, 23, 42),
    (2, 132, 199),
]


def _draw_clean_fallback(cat_name, brand_name, product_name, model_no, dest_path, idx):
    """Create a clean white-background product card image when a photo is unavailable."""
    accent = PALETTES[idx % len(PALETTES)]
    img = Image.new('RGB', (800, 600), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)

    cx, cy = 400, 250
    panel_fill = (241, 245, 249)
    if cat_name in ('Mobiles', 'Tablets'):
        w, h = (90, 175) if cat_name == 'Mobiles' else (150, 195)
        draw.rounded_rectangle([cx - w, cy - h // 2, cx + w, cy + h // 2], radius=16, fill=panel_fill, outline=accent, width=4)
        draw.rectangle([cx - w + 12, cy - h // 2 + 18, cx + w - 12, cy + h // 2 - 18], outline=(148, 163, 184), width=2)
    elif cat_name in ('Laptops', 'Televisions'):
        draw.rounded_rectangle([cx - 175, cy - 95, cx + 175, cy + 75], radius=10, fill=panel_fill, outline=accent, width=4)
        if cat_name == 'Laptops':
            draw.polygon([(cx - 200, cy + 80), (cx + 200, cy + 80), (cx + 175, cy + 102), (cx - 175, cy + 102)], fill=(203, 213, 225), outline=accent)
        else:
            draw.rectangle([cx - 25, cy + 75, cx + 25, cy + 105], fill=(203, 213, 225))
            draw.rectangle([cx - 80, cy + 105, cx + 80, cy + 115], fill=accent)
    elif cat_name == 'Smartwatches':
        draw.rectangle([cx - 32, cy - 110, cx + 32, cy + 110], fill=(203, 213, 225))
        draw.rounded_rectangle([cx - 60, cy - 60, cx + 60, cy + 60], radius=24, fill=panel_fill, outline=accent, width=4)
    else:
        draw.arc([cx - 95, cy - 95, cx + 95, cy + 60], start=180, end=360, fill=accent, width=6)
        draw.rounded_rectangle([cx - 110, cy - 20, cx - 65, cy + 65], radius=16, fill=panel_fill, outline=accent, width=4)
        draw.rounded_rectangle([cx + 65, cy - 20, cx + 110, cy + 65], radius=16, fill=panel_fill, outline=accent, width=4)

    draw.rectangle([40, 40, 260, 74], fill=accent)
    draw.text((54, 51), cat_name.upper(), fill=(255, 255, 255))
    draw.text((40, 455), f'{brand_name.upper()} | {model_no}', fill=(100, 116, 139))
    draw.text((40, 485), product_name[:54], fill=(15, 23, 42))
    draw.text((40, 528), 'TECHZONE FALLBACK PRODUCT IMAGE', fill=(148, 163, 184))
    img.save(dest_path, format='PNG')


REJECT_KEYWORDS = ('logo', 'icon', 'banner', 'screenshot', 'diagram', 'map', 'chart', 'flag')


def _download_valid_bytes(url):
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


def _search_wikimedia(query):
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
    url = f'https://commons.wikimedia.org/w/api.php?{params}'
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=8) as resp:
        data = json.loads(resp.read().decode('utf-8'))

    pages = data.get('query', {}).get('pages', {})
    for page in sorted(pages.values(), key=lambda p: p.get('index', 99)):
        title_lower = page.get('title', '').lower()
        if any(bad in title_lower for bad in REJECT_KEYWORDS):
            continue
        info = (page.get('imageinfo') or [{}])[0]
        mime = info.get('mime', '')
        thumb_url = info.get('thumburl') or info.get('url')
        if thumb_url and mime in ('image/jpeg', 'image/png', 'image/webp', 'image/svg+xml'):
            return thumb_url
    return None


def _search_openverse(query):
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
            return url
    return None


def _process_row(idx, row):
    name = row['product_name']
    brand = row['brand']
    cat = row['category']
    model_no = row['model_number']
    filename = row['image_filename']
    dest_path = PRODUCTS_MEDIA_DIR / filename

    clean_model = re.sub(r'\s*\([^)]*\)', '', name).strip()
    query = f'{brand} {clean_model}'

    downloaded = False
    found_url = ''

    for searcher in (_search_wikimedia, _search_openverse):
        try:
            img_url = searcher(query)
            if img_url:
                png_bytes = _download_valid_bytes(img_url)
                if png_bytes:
                    dest_path.write_bytes(png_bytes)
                    found_url = img_url
                    downloaded = True
                    break
        except Exception:
            continue

    if not downloaded:
        _draw_clean_fallback(cat, brand, name, model_no, dest_path, idx)

    return idx, found_url, downloaded


def main():
    with open(CSV_PATH, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        rows = list(reader)

    downloaded_count = 0
    fallback_count = 0

    with ThreadPoolExecutor(max_workers=6) as executor:
        futures = [executor.submit(_process_row, idx, row) for idx, row in enumerate(rows)]
        for fut in as_completed(futures):
            idx, found_url, downloaded = fut.result()
            rows[idx]['image_url'] = found_url
            if downloaded:
                downloaded_count += 1
            else:
                fallback_count += 1

    with open(CSV_PATH, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f'Image fetch complete: {downloaded_count} downloaded from Wikimedia Commons, {fallback_count} white-background fallbacks generated.')


if __name__ == '__main__':
    main()
