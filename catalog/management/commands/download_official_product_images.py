"""
python manage.py download_official_product_images

Reads every Product (with Brand, Category and ProductImage) from the database,
finds the exact model on the brand's *official* website, downloads the product
image from that verified page, validates it, and updates ProductImage /
Product.image.  Products whose official image cannot be verified are listed for
manual review; nothing unrelated is ever downloaded and nothing is deleted.

See catalog/official_images.py for the matching and validation rules.
"""
import csv
import hashlib
import html
import os
import re
import tempfile
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from PIL import Image

from catalog.models import Product, ProductImage
from catalog.official_images import (
    Fetcher, OfficialImageFinder, ProductIdentity, classify_existing_image,
    dhash, family_key, hamming, make_filename, variant_text,
)

REPORT_COLUMNS = [
    'product_id', 'product_name', 'brand', 'required_colour', 'model', 'category',
    'official_source', 'direct_image_url', 'image_dimensions',
    'download_status', 'local_image_path', 'notes',
]


def manufacturer_model(product):
    """Database model_number only when it is a real manufacturer code (not the internal TZ-xxx-nnn SKU)."""
    mn = (product.model_number or '').strip()
    return '' if not mn or re.match(r'^TZ-', mn, re.I) else mn


def load_manifest(path):
    """data/official_sources.csv: product_id or slug, source_page_url, optional source_image_url."""
    by_id, by_slug = {}, {}
    if not path or not Path(path).is_file():
        return by_id, by_slug
    with open(path, newline='', encoding='utf-8-sig') as fh:
        for row in csv.DictReader(fh):
            page = (row.get('source_page_url') or '').strip()
            if not page:
                continue
            entry = (page, (row.get('source_image_url') or '').strip())
            if (row.get('product_id') or '').strip().isdigit():
                by_id[int(row['product_id'].strip())] = entry
            if (row.get('slug') or '').strip():
                by_slug[row['slug'].strip()] = entry
    return by_id, by_slug


class Command(BaseCommand):
    help = ('Download and verify official manufacturer product images for the products already '
            'in the database. Unverifiable products are reported for manual review.')

    def add_arguments(self, parser):
        parser.add_argument('--missing-only', action='store_true',
                            help='Skip products that already have a valid (non-placeholder) image file.')
        parser.add_argument('--product-id', type=int, help='Process only this product ID.')
        parser.add_argument('--category', type=str, help='Only this category (name or slug).')
        parser.add_argument('--dry-run', action='store_true',
                            help='Look up and verify but write no files and change no database rows.')
        parser.add_argument('--force', action='store_true',
                            help='Re-verify products whose image is already verified.')
        parser.add_argument('--limit', type=int, help='Process at most N products (useful for a first trial).')
        parser.add_argument('--manifest', type=str, default=None,
                            help='CSV of known official page URLs (default: data/official_sources.csv).')
        parser.add_argument('--no-sitemap', action='store_true',
                            help='Do not search official sitemaps; use manifest / stored URLs only.')
        parser.add_argument('--delay', type=float, default=1.0,
                            help='Minimum seconds between requests to the same host (default 1.0).')
        parser.add_argument('--report-dir', type=str, default=None,
                            help='Where to write the CSV/HTML report (default: <project>/reports).')

    # ------------------------------------------------------------------
    def handle(self, *args, **options):
        media_root = Path(settings.MEDIA_ROOT)
        base_dir = Path(settings.BASE_DIR)
        dry = options['dry_run']

        qs = (Product.objects.select_related('brand', 'category')
              .prefetch_related('images').order_by('id'))
        if options['product_id']:
            qs = qs.filter(id=options['product_id'])
            if not qs.exists():
                raise CommandError(f'No product with id {options["product_id"]}.')
        if options['category']:
            arg = options['category'].strip()
            qs = qs.filter(Q(category__slug__iexact=arg) | Q(category__name__iexact=arg))
        if options['limit']:
            qs = qs[:options['limit']]

        manifest_path = options['manifest'] or str(base_dir / 'data' / 'official_sources.csv')
        by_id, by_slug = load_manifest(manifest_path)

        finder = OfficialImageFinder(fetcher=Fetcher(delay=options['delay']),
                                     use_sitemaps=not options['no_sitemap'])

        # hashes of images already *verified* earlier, so a different model cannot reuse one
        known = []           # (sha256, dhash, family, label)
        for pi in ProductImage.objects.filter(verification_status='verified').select_related('product__brand'):
            full = media_root / pi.image.name if pi.image else None
            if full and full.is_file():
                try:
                    raw = full.read_bytes()
                    with Image.open(full) as im:
                        known.append((hashlib.sha256(raw).hexdigest(), dhash(im),
                                      family_key(pi.product.brand.name, pi.product.name), pi.product.name))
                except Exception:
                    continue

        counts = dict(scanned=0, exact=0, downloaded=0, would_download=0, preserved_verified=0,
                      preserved_unverified=0, manual=0, failed=0)
        rows = []

        for product in qs:
            counts['scanned'] += 1
            row = self._process(product, finder, by_id, by_slug, known, media_root, options, counts)
            rows.append(row)
            self.stdout.write(f"[{counts['scanned']:>3}] {row['download_status']:<22} {row['brand']} | {row['product_name']}")

        report_dir = Path(options['report_dir'] or (base_dir / 'reports'))
        csv_path, html_path = self._write_reports(rows, report_dir, media_root)
        self._print_summary(rows, counts, dry, csv_path, html_path)

    # ------------------------------------------------------------------
    def _process(self, product, finder, by_id, by_slug, known, media_root, options, counts):
        dry = options['dry_run']
        brand = product.brand.name
        name = product.name
        images = list(product.images.all())
        primary = next((i for i in images if i.is_primary), None) or (images[0] if images else None)
        current = product.image.name if product.image else (primary.image.name if primary and primary.image else '')
        state = classify_existing_image(str(media_root / current)) if current else 'none'
        domains = finder.domains_for(brand)

        row = dict(product_id=product.id, product_name=name, brand=brand,
                   required_colour=variant_text(name) or 'N/A',
                   model=manufacturer_model(product) or base_model_label(name),
                   category=product.category.name, official_source=', '.join(domains) or 'no official domain configured',
                   direct_image_url='', image_dimensions='',
                   download_status='', local_image_path=current, notes='')

        verified_already = bool(primary and primary.verification_status == 'verified'
                                and primary.source_page_url and state == 'valid')
        if verified_already and not options['force']:
            counts['preserved_verified'] += 1
            row.update(download_status='preserved_verified', notes='already verified against an official page')
            return row
        if options['missing_only'] and state == 'valid':
            counts['preserved_unverified'] += 1
            row.update(download_status='preserved_unverified',
                       notes='valid image file kept; its source/model is NOT verified (run without --missing-only to try official source)')
            return row

        hinted = []
        manifest_entry = by_id.get(product.id) or by_slug.get(product.slug)
        hinted_image = ''
        if manifest_entry:
            hinted.append(manifest_entry[0])
            hinted_image = manifest_entry[1]
        if primary and primary.source_page_url and primary.source_page_url not in hinted:
            hinted.append(primary.source_page_url)
            hinted_image = hinted_image or primary.source_image_url

        ident = ProductIdentity(id=product.id, brand=brand, name=name,
                                category=product.category.name, model_number=manufacturer_model(product))
        try:
            result = finder.find(ident, hinted_pages=hinted, hinted_image=hinted_image)
        except Exception as exc:                                   # never abort the whole run
            result = None
            row.update(download_status='error', notes=f'unexpected error: {exc}')
            counts['failed'] += 1
            counts['manual'] += 1
            return row

        if result.page_verified:
            counts['exact'] += 1
        row['official_source'] = result.page_url or row['official_source']

        placeholder_note = ' Current image is a generated placeholder.' if state == 'placeholder_like' else ''

        if result.status != 'verified':
            counts['manual'] += 1
            if result.status in ('image_rejected', 'fetch_failed', 'robots_blocked') :
                counts['failed'] += 1
            row.update(download_status=f'manual_review:{result.status}', notes=result.reason + placeholder_note)
            if not dry and primary and primary.verification_status != 'verified':
                ProductImage.objects.filter(pk=primary.pk).update(verification_status='manual_review')
            return row

        # ---- verified page + image: duplicate & shared-colour guard ----
        fam = family_key(brand, name)
        img = result.image
        row['direct_image_url'] = result.image_url
        row['image_dimensions'] = f'{img.width}x{img.height}'

        for sha, dh, other_fam, label in known:
            if (sha == img.sha256 or hamming(dh, img.dhash) <= 3):
                reason_msg = (
                    f'image shared with different model "{label}"'
                    if other_fam != fam
                    else f'image shared with another colour variant "{label}"'
                )
                counts['manual'] += 1
                counts['failed'] += 1
                row.update(download_status='manual_review:duplicate_or_shared_colour', notes=reason_msg)
                return row

        if dry:
            known.append((img.sha256, img.dhash, fam, name))
            counts['would_download'] += 1
            row.update(download_status='dry_run_verified',
                       notes=f'would save {img.width}x{img.height} from {result.image_url}{placeholder_note}')
            return row

        # ---- write file (verified before it is put in place), then update DB ----
        rel = self._save_file(product, brand, name, img, media_root)
        if rel is None:
            counts['manual'] += 1
            counts['failed'] += 1
            row.update(download_status='manual_review:write_failed', notes='file written but failed re-verification; nothing changed')
            return row

        old = current
        with transaction.atomic():
            Product.objects.filter(pk=product.pk).update(image=rel, updated_at=timezone.now())
            pi = primary or ProductImage(product=product)
            pi.image = rel
            pi.is_primary = True
            pi.source_page_url = result.page_url[:500]
            pi.source_image_url = result.image_url[:500]
            pi.verification_status = 'verified'
            pi.downloaded_at = timezone.now()
            pi.save()
            ProductImage.objects.filter(product=product).exclude(pk=pi.pk).update(is_primary=False)

        known.append((img.sha256, img.dhash, fam, name))
        counts['downloaded'] += 1
        note = f'{img.width}x{img.height} {img.source_format} from {result.image_url}; model verified on page; storage/colour variant not separately verified'
        if old and old != rel:
            note += f'; previous unverified image kept on disk: {old}'
        row.update(download_status='downloaded_verified', local_image_path=rel, notes=note)
        return row

    # ------------------------------------------------------------------
    def _save_file(self, product, brand, name, img, media_root):
        """Write to media/products/<descriptive name>.jpg and re-verify the file on disk."""
        folder = media_root / 'products'
        folder.mkdir(parents=True, exist_ok=True)
        filename = make_filename(brand, name)
        target = folder / filename
        if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() != img.sha256:
            # a different file already owns this name -> never overwrite it
            filename = make_filename(brand, name).replace('.jpg', f'_{product.id}.jpg')
            target = folder / filename
        fd, tmp = tempfile.mkstemp(suffix='.jpg', dir=str(folder))
        try:
            with os.fdopen(fd, 'wb') as fh:
                fh.write(img.jpeg_bytes)
            if classify_existing_image(tmp) != 'valid' or hashlib.sha256(Path(tmp).read_bytes()).hexdigest() != img.sha256:
                return None
            os.replace(tmp, target)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)
        if classify_existing_image(str(target)) != 'valid':
            return None
        return f'products/{filename}'

    # ------------------------------------------------------------------
    def _write_reports(self, rows, report_dir, media_root):
        report_dir.mkdir(parents=True, exist_ok=True)
        stamp = timezone.now().strftime('%Y%m%d_%H%M%S')
        csv_path = report_dir / f'official_images_{stamp}.csv'
        html_path = report_dir / f'official_images_{stamp}.html'
        with open(csv_path, 'w', newline='', encoding='utf-8-sig') as fh:
            w = csv.DictWriter(fh, fieldnames=REPORT_COLUMNS)
            w.writeheader()
            w.writerows(rows)

        def cell(v):
            return html.escape(str(v))
        body = []
        for r in rows:
            thumb = ''
            preview_src = r.get('direct_image_url') or ''
            if r['local_image_path'] and r['download_status'] in ('downloaded_verified', 'preserved_verified'):
                rel = os.path.relpath(media_root / r['local_image_path'], report_dir).replace('\\', '/')
                thumb = f'<img src="{cell(rel)}" height="90">'
            elif preview_src:
                thumb = f'<img src="{cell(preview_src)}" height="90">'
            src = cell(r['official_source'])
            if r['official_source'].startswith('http'):
                src = f'<a href="{src}" target="_blank">{src}</a>'
            img_link = cell(r.get('direct_image_url', ''))
            if img_link.startswith('http'):
                img_link = f'<a href="{img_link}" target="_blank">{img_link}</a>'
            body.append(
                f"<tr><td>{cell(r['product_id'])}</td><td>{thumb}</td><td>{cell(r['product_name'])}</td>"
                f"<td>{cell(r['brand'])}</td><td>{cell(r.get('required_colour', ''))}</td>"
                f"<td>{src}</td><td>{img_link}</td><td>{cell(r.get('image_dimensions', ''))}</td>"
                f"<td>{cell(r['download_status'])}</td><td>{cell(r['notes'])}</td></tr>"
            )
        html_path.write_text(
            '<meta charset="utf-8"><title>TECHZONE Official Image Verification Report</title>'
            '<style>body{font:14px system-ui;margin:24px}td,th{border:1px solid #cbd5e1;padding:6px 10px;vertical-align:top}'
            'table{border-collapse:collapse;width:100%}th{background:#0f172a;color:#fff;text-align:left}</style>'
            '<h2>TECHZONE Official Image Verification Report</h2>'
            '<p>Review each candidate image against its Product ID, Brand, and Required Colour before approving.</p>'
            '<table><tr><th>ID</th><th>Preview</th><th>Product</th><th>Brand</th><th>Required Colour</th>'
            '<th>Official Product Page</th><th>Direct Image URL</th><th>Dimensions</th><th>Result</th><th>Reason / Notes</th></tr>'
            + ''.join(body) + '</table>', encoding='utf-8')
        return csv_path, html_path

    def _print_summary(self, rows, c, dry, csv_path, html_path):
        self.stdout.write('\nProduct name | Brand | Model | Official source | Download status | Local image path')
        self.stdout.write('-' * 100)
        for r in rows:
            self.stdout.write(' | '.join(str(r[k]) for k in
                                         ('product_name', 'brand', 'model', 'official_source', 'download_status', 'local_image_path')))
        label = 'Would download (dry run)' if dry else 'Successfully downloaded + verified on disk'
        self.stdout.write(self.style.SUCCESS(
            '\ndownload_official_product_images summary\n'
            f"  Total products scanned:                  {c['scanned']}\n"
            f"  Exact model matches (official page):     {c['exact']}\n"
            f"  {label + ':':<41}{c['would_download'] if dry else c['downloaded']}\n"
            f"  Existing images preserved, verified:     {c['preserved_verified']}\n"
            f"  Existing valid images kept, unverified:  {c['preserved_unverified']}\n"
            f"  Products requiring manual review:        {c['manual']}\n"
            f"  Failed downloads (subset of the above):  {c['failed']}\n"
            f'  Report: {csv_path}\n          {html_path}'))


def base_model_label(name):
    return re.sub(r'\s*\([^)]*\)', '', name or '').strip()
