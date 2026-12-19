"""
Official manufacturer product-image discovery and verification.

This module has no Django dependency so the matching / validation logic can be
unit-tested on its own.  The management command
``download_official_product_images`` is a thin layer on top of it.

Design rules
------------
* Only pages on a brand's official domain(s) are ever used as a source.
* robots.txt is always honoured.  If robots.txt cannot be read because of a
  server error / network failure the host is treated as *disallowed*.
* A page counts as the right product only when the product's model phrase
  appears *contiguously* in the page title / og:title / <h1> / JSON-LD name and
  is not immediately followed by a model-changing word (``Ultra``, ``Pro``,
  ``Max``, ``Plus`` ...).  So "Galaxy S25" never matches "Galaxy S25 Ultra".
* The image is taken from that verified page (JSON-LD Product image, og:image,
  twitter:image).  Nothing is searched for on third-party sites.
* The downloaded file must be a real raster image (JPEG/PNG/WEBP), large
  enough, readable by Pillow, not placeholder-like, and not a duplicate of a
  different model's image.
"""
import gzip
import hashlib
import html
import io
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from dataclasses import dataclass, field

from PIL import Image

USER_AGENT = 'TECHZONE-OfficialImageBot/2.0 (catalog image verification; honours robots.txt)'

# Lower-cased Brand.name -> official domain(s).  Brands that are not listed
# (for example "Vu") are reported for manual review rather than guessed.
OFFICIAL_DOMAINS = {
    'apple': ('apple.com',),
    'apple ipad': ('apple.com',),
    'samsung': ('samsung.com',),
    'samsung galaxy tab': ('samsung.com',),
    'xiaomi': ('mi.com', 'xiaomi.com'),
    'redmi': ('mi.com', 'xiaomi.com'),
    'asus': ('asus.com',),
    'dell': ('dell.com',),
    'hp': ('hp.com',),
    'lenovo': ('lenovo.com',),
    'acer': ('acer.com',),
    'sony': ('sony.com', 'sony.co.in'),
    'lg': ('lg.com',),
    'oneplus': ('oneplus.com',),
    'google': ('store.google.com',),
    'google pixel': ('store.google.com',),
    'msi': ('msi.com',),
    'razer': ('razer.com',),
    'microsoft': ('microsoft.com',),
    'jbl': ('in.jbl.com', 'harmanaudio.in', 'jbl.com'),
    'logitech': ('logitech.com',),
    'canon': ('canon.com',),
    'nikon': ('nikon.com',),
    'garmin': ('garmin.com',),
    'amazfit': ('amazfit.com',),
    'fitbit': ('fitbit.com',),
    'huawei': ('huawei.com',),
    'realme': ('realme.com',),
    'oppo': ('oppo.com',),
    'vivo': ('vivo.com',),
    'motorola': ('motorola.com',),
    'nothing': ('nothing.tech',),
    'iqoo': ('iqoo.com',),
    'tcl': ('tcl.com',),
    'hisense': ('hisense.com',),
    'panasonic': ('panasonic.com',),
    'philips': ('philips.com',),
    'boat': ('boat-lifestyle.com',),
    'anker': ('anker.com',),
    'noise': ('gonoise.com',),
    'zebronics': ('zebronics.com',),
    'portronics': ('portronics.com',),
}

# A word right after the model phrase that means "this is a *different* model".
MODEL_CHANGING_WORDS = {
    'pro', 'max', 'plus', 'ultra', 'mini', 'fe', 'lite', 'air', 'se', 'neo',
    'edge', 'fold', 'flip', 'xl', 'classic', 'gt', 'turbo', 'prime', 'ti',
    'super', 'evo', 'slim', 'studio', 'elite', 'go', 'fit', 'active', 'sport',
}

# Descriptive words that official pages usually do not put next to the model.
GENERIC_TRAILING_WORDS = {
    'earbuds', 'earphones', 'headphones', 'headset', 'speaker', 'portable',
    'smartwatch', 'tv', 'television', 'laptop', 'notebook', 'smartphone',
    'phone', 'tablet', 'soundbar', 'mouse', 'keyboard', 'router', 'wireless',
    'bluetooth', 'gaming', 'camera', 'body', 'anc', '14w',
}

REJECT_IMAGE_WORDS = ('logo', 'icon', 'favicon', 'sprite', 'banner', 'avatar', 'placeholder', 'comparing')
NON_PRODUCT_URL_WORDS = ('/blog/', '/blogs/', '/article/', '/articles/', '/news/', '/press/', '/compare', '/vs-', '/guide/')


def is_non_product_url(url):
    low = (url or '').lower()
    return any(w in low for w in NON_PRODUCT_URL_WORDS)

MIN_SHORT_SIDE = 300
MAX_ASPECT_RATIO = 2.5
PLACEHOLDER_COLOR_LIMIT = 600     # unique colours on a 256px thumbnail
MAX_PAGE_BYTES = 3 * 1024 * 1024
MAX_IMAGE_BYTES = 25 * 1024 * 1024


# --------------------------------------------------------------------------
# Data classes / errors
# --------------------------------------------------------------------------
@dataclass
class ProductIdentity:
    id: int
    brand: str
    name: str
    category: str = ''
    model_number: str = ''          # manufacturer model number, '' if only an internal code


@dataclass
class ValidatedImage:
    jpeg_bytes: bytes
    width: int
    height: int
    sha256: str
    dhash: int
    source_format: str


@dataclass
class MatchResult:
    status: str                      # verified | unmapped_brand | no_candidate | no_match | image_rejected | fetch_failed | robots_blocked
    reason: str = ''
    page_url: str = ''
    image_url: str = ''
    image: ValidatedImage = None
    page_verified: bool = False      # the official page matched the exact model
    tried: list = field(default_factory=list)


class FetchError(Exception):
    pass


class BlockedError(FetchError):
    pass


class ImageRejected(Exception):
    pass


# --------------------------------------------------------------------------
# Text normalisation and exact-model identity
# --------------------------------------------------------------------------
def tokenize(text):
    text = html.unescape(text or '').lower().replace('+', ' plus ')
    return re.findall(r'[a-z0-9]+', text)


def base_name(name):
    """Product name without the parenthesised variant, e.g. '(256GB)'."""
    return re.sub(r'\s*\([^)]*\)', '', name or '').strip()


def variant_text(name):
    return ' '.join(re.findall(r'\(([^)]*)\)', name or '')).strip()


def model_tokens(name):
    """Tokens identifying the model: base name minus trailing generic words."""
    toks = tokenize(base_name(name))
    while len(toks) > 1 and toks[-1] in GENERIC_TRAILING_WORDS:
        toks.pop()
    return toks


def _find_phrase(cand, phrase):
    """Yield end indices (exclusive) of contiguous occurrences of phrase in cand."""
    n = len(phrase)
    if not n:
        return
    for i in range(len(cand) - n + 1):
        if cand[i:i + n] == phrase:
            yield i + n


def phrase_matches(phrase_tokens, text):
    """True if phrase occurs contiguously in text and is not followed by a model-changing word."""
    if not phrase_tokens:
        return False
    cand = tokenize(text)
    for end in _find_phrase(cand, phrase_tokens):
        nxt = cand[end] if end < len(cand) else ''
        if nxt in MODEL_CHANGING_WORDS:
            continue
        if nxt.isdigit() and len(nxt) <= 2:
            continue           # 'Redmi Pad' vs 'Redmi Pad 2', 'Surface Pro' vs 'Surface Pro 9'
        return True
    return False


def identity_matches(ident, texts):
    """
    Return (matched, matched_text).  ``texts`` are page title / og:title / h1 /
    JSON-LD names / URL slug.  Matches on the product's model phrase, or on a
    manufacturer model number when the database holds a real one.
    """
    phrases = []
    mt = model_tokens(ident.name)
    # A single bare word such as "Charge" is too weak to identify a model.
    if len(mt) >= 2 or any(ch.isdigit() for t in mt for ch in t):
        phrases.append(mt)
    if ident.model_number and not re.match(r'^TZ-', ident.model_number, re.I):
        phrases.append(tokenize(ident.model_number))
    for text in texts:
        if not text:
            continue
        for ph in phrases:
            if phrase_matches(ph, text):
                return True, text
    return False, ''


def family_key(brand, name):
    """Products that differ only by storage/colour variant share one family."""
    return ' '.join(tokenize(brand) + model_tokens(name))


def is_official_host(host, domains):
    host = (host or '').lower().rstrip('.')
    return any(host == d or host.endswith('.' + d) for d in domains)


def make_filename(brand, name, ext='jpg'):
    """asus_rt_ax86u_pro.jpg style name; variant text keeps variants distinct."""
    b = tokenize(brand)
    n = tokenize(base_name(name)) + tokenize(variant_text(name))
    # 'Apple iPad' + 'iPad Pro' -> apple_ipad_pro (drop the overlap)
    for k in range(min(len(b), len(n)), 0, -1):
        if b[-k:] == n[:k]:
            n = n[k:]
            break
    stem = '_'.join(b + n)[:120].strip('_') or 'product'
    return f'{stem}.{ext}'


# --------------------------------------------------------------------------
# HTTP with robots.txt, throttling and official-host enforcement
# --------------------------------------------------------------------------
class Fetcher:
    def __init__(self, delay=1.0, timeout=8):
        self.delay = delay
        self.timeout = timeout
        self._robots = {}            # base -> (parser|None, status, sitemaps, crawl_delay)
        self._last_hit = {}          # host -> timestamp

    # -- robots ------------------------------------------------------------
    def _load_robots(self, base):
        if base in self._robots:
            return self._robots[base]
        parser, allow_all, sitemaps, crawl_delay = None, False, [], None
        try:
            req = urllib.request.Request(base + '/robots.txt', headers={'User-Agent': USER_AGENT})
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                body = resp.read(512 * 1024).decode('utf-8', 'ignore')
            parser = urllib.robotparser.RobotFileParser()
            parser.parse(body.splitlines())
            sitemaps = parser.site_maps() or []
            crawl_delay = parser.crawl_delay(USER_AGENT)
        except urllib.error.HTTPError as exc:
            if 400 <= exc.code < 500:
                allow_all = True        # no robots.txt => no restrictions (RFC 9309)
            # 5xx => stay conservative: parser None and allow_all False => disallow
        except Exception:
            pass                        # unreachable => conservative: disallow
        self._robots[base] = (parser, allow_all, sitemaps, crawl_delay)
        return self._robots[base]

    def can_fetch(self, url):
        p = urllib.parse.urlparse(url)
        parser, allow_all, _, _ = self._load_robots(f'{p.scheme}://{p.netloc}')
        if allow_all:
            return True
        return bool(parser and parser.can_fetch(USER_AGENT, url))

    def sitemaps_for(self, base):
        return list(self._load_robots(base)[2])

    # -- GET ---------------------------------------------------------------
    def _throttle(self, host, base):
        crawl_delay = self._load_robots(base)[3]
        wait = max(self.delay, crawl_delay or 0)
        last = self._last_hit.get(host)
        if last is not None:
            remaining = wait - (time.monotonic() - last)
            if remaining > 0:
                time.sleep(remaining)
        self._last_hit[host] = time.monotonic()

    def get(self, url, max_bytes=MAX_PAGE_BYTES, require_domains=None):
        p = urllib.parse.urlparse(url)
        if p.scheme not in ('http', 'https'):
            raise FetchError('unsupported_scheme')
        if require_domains and not is_official_host(p.hostname, require_domains):
            raise BlockedError('not_official_domain')
        if not self.can_fetch(url):
            raise BlockedError('robots_disallowed_or_unreadable')
        self._throttle(p.hostname, f'{p.scheme}://{p.netloc}')
        req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT, 'Accept': '*/*'})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                final = resp.geturl()
                fp = urllib.parse.urlparse(final)
                if require_domains and not is_official_host(fp.hostname, require_domains):
                    raise BlockedError('redirected_off_official_domain')
                if final != url and not self.can_fetch(final):
                    raise BlockedError('robots_disallowed_after_redirect')
                status = resp.status
                ctype = (resp.headers.get('Content-Type') or '').lower()
                body = resp.read(max_bytes + 1)
        except urllib.error.HTTPError as exc:
            raise FetchError(f'http_{exc.code}')
        except urllib.error.URLError as exc:
            raise FetchError(f'network:{exc.reason}')
        except (TimeoutError, OSError) as exc:
            raise FetchError(f'network:{exc}')
        if len(body) > max_bytes:
            raise FetchError('response_too_large')
        return status, ctype, body, final


# --------------------------------------------------------------------------
# Page metadata
# --------------------------------------------------------------------------
@dataclass
class PageMeta:
    texts: list
    image_urls: list      # [(url, origin)]


def _jsonld_products(node, out):
    if isinstance(node, list):
        for n in node:
            _jsonld_products(n, out)
    elif isinstance(node, dict):
        t = node.get('@type')
        types = t if isinstance(t, list) else [t]
        if 'Product' in types:
            out.append(node)
        for v in node.values():
            if isinstance(v, (list, dict)):
                _jsonld_products(v, out)


def extract_page_meta(html_text, base_url):
    texts, images = [], []

    m = re.search(r'<title[^>]*>(.*?)</title>', html_text, re.I | re.S)
    if m:
        texts.append(html.unescape(re.sub(r'\s+', ' ', m.group(1))).strip())
    for pat in (r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)["\']',
                r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:title["\']'):
        mm = re.search(pat, html_text, re.I)
        if mm:
            texts.append(html.unescape(mm.group(1)).strip())
    for h in re.findall(r'<h1[^>]*>(.*?)</h1>', html_text, re.I | re.S)[:3]:
        texts.append(html.unescape(re.sub(r'<[^>]+>|\s+', ' ', h)).strip())

    products = []
    for block in re.findall(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
                            html_text, re.I | re.S):
        try:
            _jsonld_products(json.loads(block.strip()), products)
        except ValueError:
            continue
    for prod in products:
        if isinstance(prod.get('name'), str):
            texts.append(prod['name'])
        img = prod.get('image')
        imgs = img if isinstance(img, list) else [img]
        for i in imgs:
            if isinstance(i, dict):
                i = i.get('url')
            if isinstance(i, str):
                images.append((urllib.parse.urljoin(base_url, i), 'json-ld'))

    for origin, pats in (
        ('og:image', (r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
                      r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']')),
        ('twitter:image', (r'<meta[^>]+name=["\']twitter:image["\'][^>]+content=["\']([^"\']+)["\']',)),
    ):
        for pat in pats:
            mm = re.search(pat, html_text, re.I)
            if mm:
                images.append((urllib.parse.urljoin(base_url, html.unescape(mm.group(1).strip())), origin))
                break

    clean, seen = [], set()
    for url, origin in images:
        path = urllib.parse.urlparse(url).path.lower()
        if url in seen or any(w in path for w in REJECT_IMAGE_WORDS) or is_non_product_url(url):
            continue
        if origin in ('og:image', 'twitter:image') and url.startswith('http://'):
            url = 'https://' + url[len('http://'):]
        seen.add(url)
        clean.append((url, origin))
    return PageMeta(texts=[t for t in texts if t], image_urls=clean)


# --------------------------------------------------------------------------
# Image validation
# --------------------------------------------------------------------------
def dhash(img, size=8):
    g = img.convert('L').resize((size + 1, size), Image.LANCZOS)
    px = list(g.getdata())
    bits = 0
    for row in range(size):
        for col in range(size):
            bits = (bits << 1) | (px[row * (size + 1) + col] > px[row * (size + 1) + col + 1])
    return bits


def hamming(a, b):
    return bin(a ^ b).count('1')


def is_placeholder_like(img):
    thumb = img.convert('RGB')
    thumb.thumbnail((256, 256))
    return thumb.getcolors(maxcolors=PLACEHOLDER_COLOR_LIMIT) is not None


def validate_image_bytes(raw, content_type):
    if not (content_type or '').startswith('image/'):
        raise ImageRejected(f'not_an_image_content_type:{content_type or "none"}')
    if len(raw) < 5000:
        raise ImageRejected('file_too_small')
    try:
        probe = Image.open(io.BytesIO(raw))
        probe.verify()
        img = Image.open(io.BytesIO(raw))
        img.load()
    except Exception:
        raise ImageRejected('unreadable_or_corrupt')
    fmt = (img.format or '').upper()
    if fmt not in ('JPEG', 'PNG', 'WEBP'):
        raise ImageRejected(f'unsupported_format:{fmt or "unknown"}')
    w, h = img.size
    if min(w, h) < MIN_SHORT_SIDE:
        raise ImageRejected(f'too_small:{w}x{h}')
    if max(w, h) / min(w, h) > MAX_ASPECT_RATIO:
        raise ImageRejected(f'odd_aspect_ratio:{w}x{h}')

    rgba = img.convert('RGBA')
    bg = Image.new('RGB', rgba.size, (255, 255, 255))
    bg.paste(rgba, mask=rgba.split()[3])
    if is_placeholder_like(bg):
        raise ImageRejected('placeholder_like_low_detail')
    out = io.BytesIO()
    bg.save(out, format='JPEG', quality=92, optimize=True)
    data = out.getvalue()
    return ValidatedImage(
        jpeg_bytes=data, width=w, height=h,
        sha256=hashlib.sha256(data).hexdigest(), dhash=dhash(bg), source_format=fmt,
    )


def classify_existing_image(path):
    """Classify a file already in MEDIA_ROOT: valid | placeholder_like | missing_file | corrupt | too_small."""
    try:
        with open(path, 'rb') as fh:
            raw = fh.read()
    except OSError:
        return 'missing_file'
    try:
        Image.open(io.BytesIO(raw)).verify()
        img = Image.open(io.BytesIO(raw))
        img.load()
    except Exception:
        return 'corrupt'
    if min(img.size) < MIN_SHORT_SIDE:
        return 'too_small'
    if is_placeholder_like(img):
        return 'placeholder_like'
    return 'valid'


# --------------------------------------------------------------------------
# Sitemap discovery (official sitemaps only, bounded)
# --------------------------------------------------------------------------
class SitemapIndex:
    PRODUCTISH = ('product', 'phone', 'laptop', 'tablet', 'watch', 'tv', 'audio', 'shop', 'store', 'mobile')

    def __init__(self, fetcher, max_files=3, max_urls=100000, base_urls_for=None):
        self.fetcher = fetcher
        # base_urls_for(domains) -> list of site roots; overridable for tests / odd sites
        self.base_urls_for = base_urls_for or (
            lambda domains: [f'https://{h}' for d in domains for h in (f'www.{d}', d)])
        self.max_files = max_files
        self.max_urls = max_urls
        self._cache = {}

    @staticmethod
    def _locs(body, url):
        if url.endswith('.gz') or body[:2] == b'\x1f\x8b':
            body = gzip.decompress(body)
        return re.findall(r'<loc>\s*(.*?)\s*</loc>', body.decode('utf-8', 'ignore'), re.S)

    def urls(self, domains):
        key = tuple(domains)
        if key in self._cache:
            return self._cache[key]
        found, queue, seen = [], [], set()
        for base in self.base_urls_for(domains):
            queue += self.fetcher.sitemaps_for(base) or [base + '/sitemap.xml']
        files = 0
        while queue and files < self.max_files and len(found) < self.max_urls:
            queue.sort(key=lambda u: (
                not any(w in u.lower() for w in self.PRODUCTISH),
                not any(r in u.lower() for r in ('/in-', '/us-', 'sitemap.xml', 'sitemap_index')),
            ))
            sm = queue.pop(0)
            if sm in seen:
                continue
            seen.add(sm)
            try:
                _, _, body, final = self.fetcher.get(sm, max_bytes=10 * 1024 * 1024, require_domains=domains)
                locs = self._locs(body, final)
            except (FetchError, OSError, ValueError):
                continue
            files += 1
            for loc in locs:
                if re.search(r'\.xml(\.gz)?$', loc, re.I):
                    queue.append(loc)
                else:
                    found.append(loc)
        self._cache[key] = found
        return found

    def candidates(self, domains, ident, limit=5):
        phrase = model_tokens(ident.name)
        if len(phrase) < 2 and not any(c.isdigit() for t in phrase for c in t):
            return []
        hits = []
        for url in self.urls(domains):
            if is_non_product_url(url):
                continue
            slug = urllib.parse.urlparse(url).path.replace('/', ' ')
            if phrase_matches(phrase, slug):
                hits.append(url)
        hits.sort(key=len)
        return hits[:limit]


# --------------------------------------------------------------------------
# Main pipeline
# --------------------------------------------------------------------------
class OfficialImageFinder:
    def __init__(self, fetcher=None, domains_map=None, use_sitemaps=True, sitemap_index=None):
        self.fetcher = fetcher or Fetcher()
        self.domains_map = domains_map if domains_map is not None else OFFICIAL_DOMAINS
        self.use_sitemaps = use_sitemaps
        self.sitemaps = sitemap_index or SitemapIndex(self.fetcher)

    def domains_for(self, brand):
        return self.domains_map.get((brand or '').strip().lower(), ())

    def find(self, ident, hinted_pages=(), hinted_image=''):
        domains = self.domains_for(ident.brand)
        if not domains:
            return MatchResult('unmapped_brand', f'no official domain configured for brand "{ident.brand}"')

        candidates = [u for u in hinted_pages if u]
        if self.use_sitemaps:
            try:
                for u in self.sitemaps.candidates(domains, ident):
                    if u not in candidates:
                        candidates.append(u)
            except Exception:              # sitemap discovery must never abort the run
                pass
        if not candidates:
            return MatchResult('no_candidate', 'no official page URL found (add one to data/official_sources.csv)')

        result = MatchResult('no_match', 'no candidate page matched the exact model')
        for page_url in candidates[:6]:
            if is_non_product_url(page_url):
                result.status, result.reason = 'no_match', f'{page_url}: skipped non-product blog/article URL'
                continue
            result.tried.append(page_url)
            try:
                _, ctype, body, final = self.fetcher.get(page_url, require_domains=domains)
            except BlockedError as exc:
                result.status, result.reason = 'robots_blocked', f'{page_url}: {exc}'
                continue
            except FetchError as exc:
                result.status, result.reason = 'fetch_failed', f'{page_url}: {exc}'
                continue
            if 'html' not in ctype:
                continue
            meta = extract_page_meta(body.decode('utf-8', 'ignore'), final)
            ok, _ = identity_matches(ident, meta.texts)
            result.page_verified = ok or result.page_verified
            if not ok:
                result.status, result.reason = 'no_match', f'{page_url}: page title/heading is not exactly "{base_name(ident.name)}"'
                continue

            image_urls = ([(hinted_image, 'manifest')] if hinted_image and page_url in hinted_pages else []) + meta.image_urls
            if not image_urls:
                result.status, result.reason = 'no_match', f'{page_url}: verified page exposes no product image'
                continue
            for img_url, origin in image_urls:
                try:
                    _, ictype, raw, _ = self.fetcher.get(img_url, max_bytes=MAX_IMAGE_BYTES)
                    validated = validate_image_bytes(raw, ictype)
                except BlockedError as exc:
                    result.status, result.reason = 'robots_blocked', f'{img_url}: {exc}'
                    continue
                except FetchError as exc:
                    result.status, result.reason = 'fetch_failed', f'{img_url}: {exc}'
                    continue
                except ImageRejected as exc:
                    result.status, result.reason = 'image_rejected', f'{img_url}: {exc}'
                    continue
                return MatchResult('verified', f'page identity verified; image from {origin}',
                                   page_url=final, image_url=img_url, image=validated,
                                   page_verified=True, tried=result.tried)
        return result
