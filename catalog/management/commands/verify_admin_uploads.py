import hashlib
import re
from collections import defaultdict
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from PIL import Image

from catalog.models import ProductImage
from catalog.official_images import base_name, tokenize, variant_text


def _canonical_family(brand, name):
    """Normalize brand + model tokens so storage/screen-size aliases match as one family."""
    b_toks = tokenize(brand)
    # Collapse 'Apple iPad' -> 'apple', 'Samsung Galaxy Tab' -> 'samsung'
    base_brand = b_toks[0] if b_toks else ''
    n_toks = tokenize(base_name(name))
    # Strip leading brand word and size tokens like '55', '43', 'inch', '4k'
    drop = {base_brand, 'inch', '4k', '5g', 'portable', 'wireless', 'anc', 'bluetooth', 'speaker', 'headphones'}
    core = [t for t in n_toks if t not in drop and not re.fullmatch(r'\d{2}', t)]
    return f'{base_brand}:{" ".join(core)}'


class Command(BaseCommand):
    help = (
        'Safely verify manually uploaded ProductImage records (products/gallery/) and '
        'mark valid, unambiguously associated images as verified_exact_variant.'
    )

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='Audit without modifying database rows.')

    def handle(self, *args, **options):
        dry = options['dry_run']
        media_root = Path(settings.MEDIA_ROOT)

        uploads = list(
            ProductImage.objects.filter(image__startswith='products/gallery/')
            .select_related('product', 'product__brand')
            .order_by('id')
        )

        # Group by SHA-256 hash to catch cross-model or cross-colour duplicates
        by_hash = defaultdict(list)
        valid_candidates = []
        corrupt_or_missing = []

        for pi in uploads:
            fpath = media_root / pi.image.name if pi.image else None
            if not fpath or not fpath.is_file():
                corrupt_or_missing.append((pi, 'missing_file'))
                continue
            try:
                with Image.open(fpath) as im:
                    im.verify()
                hsh = hashlib.sha256(fpath.read_bytes()).hexdigest()
                by_hash[hsh].append(pi)
                valid_candidates.append((pi, hsh))
            except Exception as exc:
                corrupt_or_missing.append((pi, f'corrupt: {exc}'))

        # Identify any hashes shared across different models or different colour variants
        unsafe_hashes = set()
        COLOUR_WORDS = {'black', 'blue', 'white', 'silver', 'gray', 'grey', 'red', 'green', 'pink', 'gold', 'titanium'}
        for hsh, group in by_hash.items():
            if len(group) <= 1:
                continue
            families = {_canonical_family(pi.product.brand.name, pi.product.name) for pi in group}
            if len(families) > 1:
                unsafe_hashes.add(hsh)
                continue
            colours = set()
            for pi in group:
                v_words = set(variant_text(pi.product.name).lower().split()) & COLOUR_WORDS
                colours.update(v_words)
            if len(colours) > 1:
                unsafe_hashes.add(hsh)

        verified_count = 0
        already_verified = 0
        kept_manual_review = 0

        for pi, hsh in valid_candidates:
            if hsh in unsafe_hashes:
                kept_manual_review += 1
                if not dry and pi.verification_status != 'manual_review':
                    pi.verification_status = 'manual_review'
                    pi.save(update_fields=['verification_status'])
                continue

            if pi.verification_status == 'verified_exact_variant':
                already_verified += 1
                continue

            if not dry:
                pi.verification_status = 'verified_exact_variant'
                if not pi.product.images.filter(is_primary=True).exclude(pk=pi.pk).exists():
                    pi.is_primary = True
                pi.save(update_fields=['verification_status', 'is_primary'])
            verified_count += 1

        for pi, reason in corrupt_or_missing:
            kept_manual_review += 1
            if not dry and pi.verification_status != 'manual_review':
                pi.verification_status = 'manual_review'
                pi.save(update_fields=['verification_status'])

        self.stdout.write(self.style.SUCCESS(
            f'verify_admin_uploads (dry_run={dry}) complete:\n'
            f'  Total gallery uploads inspected: {len(uploads)}\n'
            f'  Marked verified_exact_variant:   {verified_count}\n'
            f'  Already verified:                {already_verified}\n'
            f'  Kept as manual_review:           {kept_manual_review}'
        ))
