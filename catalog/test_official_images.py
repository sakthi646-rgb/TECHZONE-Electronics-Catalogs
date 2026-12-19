"""
Tests for catalog.official_images (no Django, no internet needed).

A local HTTP server plays the role of a manufacturer's official website so the
whole pipeline (robots.txt -> sitemap -> page identity -> image download ->
validation) is exercised for real.

Run with:  python -m unittest catalog.test_official_images -v
       or:  python manage.py test catalog.test_official_images
"""
import io
import os
import random
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

from PIL import Image, ImageDraw

os.environ['no_proxy'] = '*'

from catalog.official_images import (  # noqa: E402
    Fetcher, OfficialImageFinder, ProductIdentity, SitemapIndex, classify_existing_image,
    family_key, hamming, identity_matches, make_filename, validate_image_bytes,
    ImageRejected, is_placeholder_like,
)


def photo_like(seed, size=(900, 900), fmt='JPEG'):
    """A noisy, many-coloured image that looks like a photograph to the validators."""
    rnd = random.Random(seed)
    img = Image.new('RGB', size)
    buf = io.BytesIO()
    px = img.load()
    for x in range(size[0]):
        for y in range(size[1]):
            px[x, y] = ((x * 255 // size[0] + rnd.randint(0, 40)) % 256,
                        (y * 255 // size[1] + rnd.randint(0, 40)) % 256,
                        (seed * 37 + rnd.randint(0, 80)) % 256)
    buf = io.BytesIO()
    d = ImageDraw.Draw(img)
    for _ in range(12):          # seed-specific shapes so different seeds look structurally different
        x0, y0 = rnd.randint(0, size[0] - 60), rnd.randint(0, size[1] - 60)
        d.ellipse([x0, y0, x0 + rnd.randint(40, size[0] // 2), y0 + rnd.randint(40, size[1] // 2)],
                  fill=tuple(rnd.randint(0, 255) for _ in range(3)))
    img.save(buf, format=fmt)
    return buf.getvalue()


def placeholder_card():
    img = Image.new('RGB', (800, 600), (15, 23, 42))
    d = ImageDraw.Draw(img)
    d.rectangle([40, 40, 760, 560], outline=(37, 99, 235), width=4)
    d.text((60, 60), 'TECHZONE FALLBACK PRODUCT IMAGE', fill=(200, 200, 200))
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return buf.getvalue()


def page(title, image, h1=None):
    return (f'<html><head><title>{title}</title>'
            f'<meta property="og:image" content="{image}"></head>'
            f'<body><h1>{h1 or title}</h1></body></html>').encode()


class FakeSite(BaseHTTPRequestHandler):
    routes = {}

    def log_message(self, *a):
        pass

    def do_GET(self):
        route = self.routes.get(self.path)
        if route is None:
            self.send_response(404)
            self.end_headers()
            return
        status, ctype, body = route
        self.send_response(status)
        self.send_header('Content-Type', ctype)
        self.end_headers()
        self.wfile.write(body)


class PipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(('127.0.0.1', 0), FakeSite)
        cls.base = f'http://127.0.0.1:{cls.server.server_port}'
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.good_jpg = photo_like(1)
        cls.other_jpg = photo_like(2)
        FakeSite.routes = {
            '/robots.txt': (200, 'text/plain',
                            f'User-agent: *\nDisallow: /private/\nSitemap: {cls.base}/sitemap.xml\n'.encode()),
            '/sitemap.xml': (200, 'application/xml', (
                '<urlset>'
                f'<url><loc>{cls.base}/phones/galaxy-s25</loc></url>'
                f'<url><loc>{cls.base}/phones/galaxy-s25-ultra</loc></url>'
                f'<url><loc>{cls.base}/phones/galaxy-watch-6</loc></url>'
                f'<url><loc>{cls.base}/phones/galaxy-z-fold-6</loc></url>'
                f'<url><loc>{cls.base}/phones/galaxy-a55</loc></url>'
                f'<url><loc>{cls.base}/phones/galaxy-a56</loc></url>'
                f'<url><loc>{cls.base}/phones/galaxy-s24</loc></url>'
                f'<url><loc>{cls.base}/private/galaxy-s23</loc></url>'
                '</urlset>').encode()),
            '/phones/galaxy-s25': (200, 'text/html', page('Galaxy S25 | Test', '/img/s25.jpg')),
            '/phones/galaxy-s25-ultra': (200, 'text/html', page('Galaxy S25 Ultra | Test', '/img/s25u.jpg')),
            '/phones/galaxy-watch-6': (200, 'text/html', page('Galaxy Watch 6 | Test', '/img/watch.jpg')),
            # slug says Z Fold 6 but the page actually shows another product -> must be rejected
            '/phones/galaxy-z-fold-6': (200, 'text/html', page('Galaxy Z Flip 6 | Test', '/img/flip.jpg')),
            '/phones/galaxy-a55': (200, 'text/html', page('Galaxy A55 | Test', '/img/notimage')),
            '/phones/galaxy-a56': (200, 'text/html', page('Galaxy A56 | Test', '/img/tiny.jpg')),
            '/phones/galaxy-s24': (200, 'text/html', page('Galaxy S24 | Test', '/img/card.png')),
            '/private/galaxy-s23': (200, 'text/html', page('Galaxy S23 | Test', '/img/s25.jpg')),
            '/img/s25.jpg': (200, 'image/jpeg', cls.other_jpg),
            '/img/s25u.jpg': (200, 'image/jpeg', cls.good_jpg),
            '/img/watch.jpg': (200, 'image/jpeg', photo_like(3)),
            '/img/flip.jpg': (200, 'image/jpeg', photo_like(4)),
            '/img/notimage': (200, 'text/html', b'<html>not an image</html>'),
            '/img/tiny.jpg': (200, 'image/jpeg', photo_like(5, size=(120, 120))),
            '/img/card.png': (200, 'image/png', placeholder_card()),
        }
        fetcher = Fetcher(delay=0, timeout=5)
        cls.finder = OfficialImageFinder(
            fetcher=fetcher,
            domains_map={'testbrand': ('127.0.0.1',)},
            sitemap_index=SitemapIndex(fetcher, base_urls_for=lambda domains: [cls.base]),
        )

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def ident(self, name, brand='TestBrand', pid=1):
        return ProductIdentity(id=pid, brand=brand, name=name, category='Mobiles', model_number='TZ-MOB-001')

    # -- exact model ----------------------------------------------------
    def test_exact_model_downloaded_from_matching_page(self):
        r = self.finder.find(self.ident('Galaxy S25 Ultra (256GB)'))
        self.assertEqual(r.status, 'verified', r.reason)
        self.assertTrue(r.page_url.endswith('/phones/galaxy-s25-ultra'))
        self.assertEqual(r.image.width, 900)
        self.assertEqual(r.image.jpeg_bytes[:2], b'\xff\xd8')

    def test_base_model_never_gets_the_ultra_image(self):
        r = self.finder.find(self.ident('Galaxy S25'))
        self.assertEqual(r.status, 'verified', r.reason)
        self.assertTrue(r.page_url.endswith('/phones/galaxy-s25'))
        self.assertNotEqual(r.image.sha256, self.finder.find(self.ident('Galaxy S25 Ultra')).image.sha256)

    def test_variant_storage_shares_family_and_image_page(self):
        a, b = self.ident('Galaxy S25 Ultra (256GB)'), self.ident('Galaxy S25 Ultra (512GB)')
        self.assertEqual(family_key('X', a.name), family_key('X', b.name))
        self.assertNotEqual(make_filename('Samsung', a.name), make_filename('Samsung', b.name))

    def test_slug_matches_but_page_is_different_product(self):
        r = self.finder.find(self.ident('Galaxy Z Fold 6'))
        self.assertEqual(r.status, 'no_match')

    def test_unknown_model_goes_to_manual_review(self):
        r = self.finder.find(self.ident('Galaxy S99 Ultra'))
        self.assertIn(r.status, ('no_candidate', 'no_match'))
        self.assertIsNone(r.image)

    def test_unmapped_brand(self):
        r = self.finder.find(self.ident('Whatever 55', brand='Vu'))
        self.assertEqual(r.status, 'unmapped_brand')

    # -- robots / restrictions -----------------------------------------
    def test_robots_disallowed_path_is_not_fetched(self):
        r = self.finder.find(self.ident('Galaxy S23'))
        self.assertNotEqual(r.status, 'verified')

    def test_page_off_official_domain_is_refused(self):
        r = self.finder.find(self.ident('Galaxy S25 Ultra'), hinted_pages=['http://localhost:1/x'])
        # hinted off-domain page is blocked, sitemap page still verifies
        self.assertEqual(r.status, 'verified')
        self.assertTrue(all('localhost' not in u for u in [r.page_url]))

    # -- image validation ----------------------------------------------
    def test_html_served_as_image_rejected(self):
        r = self.finder.find(self.ident('Galaxy A55'))
        self.assertEqual(r.status, 'image_rejected')
        self.assertIn('not_an_image', r.reason)

    def test_low_resolution_rejected(self):
        r = self.finder.find(self.ident('Galaxy A56'))
        self.assertEqual(r.status, 'image_rejected')

    def test_placeholder_graphic_rejected(self):
        r = self.finder.find(self.ident('Galaxy S24'))
        self.assertEqual(r.status, 'image_rejected')

    def test_few_colour_card_is_placeholder_like_but_photo_is_not(self):
        card = Image.open(io.BytesIO(placeholder_card()))
        self.assertTrue(is_placeholder_like(card))
        self.assertFalse(is_placeholder_like(Image.open(io.BytesIO(photo_like(8)))))

    def test_validate_rejects_garbage_and_svg(self):
        with self.assertRaises(ImageRejected):
            validate_image_bytes(b'x' * 9000, 'image/jpeg')
        with self.assertRaises(ImageRejected):
            validate_image_bytes(b'<svg xmlns="http://www.w3.org/2000/svg"></svg>' * 200, 'image/svg+xml')

    def test_near_duplicate_hash_detectable(self):
        a = validate_image_bytes(photo_like(1), 'image/jpeg')
        b = validate_image_bytes(photo_like(1, fmt='PNG'), 'image/png')
        c = validate_image_bytes(photo_like(9), 'image/jpeg')
        self.assertLessEqual(hamming(a.dhash, b.dhash), 4)
        self.assertGreater(hamming(a.dhash, c.dhash), 4)

    def test_existing_file_classification(self):
        with tempfile.TemporaryDirectory() as d:
            ph, ok, bad = (os.path.join(d, n) for n in ('ph.png', 'ok.jpg', 'bad.jpg'))
            open(ph, 'wb').write(placeholder_card())
            open(ok, 'wb').write(photo_like(7))
            open(bad, 'wb').write(b'not an image')
            self.assertEqual(classify_existing_image(ph), 'placeholder_like')
            self.assertEqual(classify_existing_image(ok), 'valid')
            self.assertEqual(classify_existing_image(bad), 'corrupt')
            self.assertEqual(classify_existing_image(os.path.join(d, 'nope.jpg')), 'missing_file')


class IdentityTests(unittest.TestCase):
    def check(self, name, text, expected, model_number=''):
        ident = ProductIdentity(1, 'B', name, model_number=model_number)
        self.assertEqual(identity_matches(ident, [text])[0], expected, f'{name!r} vs {text!r}')

    def test_exact_and_near_models(self):
        self.check('Galaxy S25 Ultra', 'Samsung Galaxy S25 Ultra | Samsung India', True)
        self.check('Galaxy S25', 'Galaxy S25 Ultra', False)
        self.check('Galaxy S25', 'Galaxy S25 FE', False)
        self.check('Galaxy S25', 'Galaxy S25+', False)
        self.check('Galaxy S25+', 'Galaxy S25 Plus - Samsung', True)
        self.check('iPhone 15 Pro', 'iPhone 15 Pro Max - Apple', False)
        self.check('iPhone 15 Pro Max (256GB)', 'Buy iPhone 15 Pro Max - Apple', True)
        self.check('iPhone 15', 'iPhone 15 and iPhone 15 Plus', True)   # a separate phrase occurrence matches
        self.check('Pixel 8', 'Pixel 8a - Google Store', False)
        self.check('Pixel 8a (128GB)', 'Pixel 8a - Google Store', True)
        self.check('Redmi Pad', 'Redmi Pad 2', False)
        self.check('Galaxy Watch 6 (Bluetooth 40mm)', 'Galaxy Watch6 Classic', False)

    def test_asus_router_example(self):
        self.check('RT-AX86U Pro', 'ASUS RT-AX86U Pro AX5700 Dual Band WiFi 6 Router', True)
        self.check('RT-AX86U Pro', 'ASUS RT-AX86U AX5700 Router', False)

    def test_trailing_category_word_ignored(self):
        self.check('WF-1000XM5 Earbuds (Silver)', 'WF-1000XM5 Wireless Noise Cancelling Headphones | Sony', True)

    def test_internal_tz_code_not_used_as_manufacturer_model(self):
        self.check('Mystery Phone X1', 'TZ-MOB-001', False, model_number='TZ-MOB-001')
        self.check('Mystery Phone X1', 'Part AB-123 box', True, model_number='AB-123')

    def test_filenames(self):
        self.assertEqual(make_filename('ASUS', 'RT-AX86U Pro'), 'asus_rt_ax86u_pro.jpg')
        self.assertEqual(make_filename('Samsung', 'Galaxy S25 Ultra'), 'samsung_galaxy_s25_ultra.jpg')
        self.assertEqual(make_filename('Apple', 'iPhone 17 Pro'), 'apple_iphone_17_pro.jpg')
        self.assertEqual(make_filename('Xiaomi', 'Xiaomi 14 (512GB)'), 'xiaomi_14_512gb.jpg')
        self.assertEqual(make_filename('Apple iPad', 'iPad Pro 13 (M4)'), 'apple_ipad_pro_13_m4.jpg')


if __name__ == '__main__':
    unittest.main()
