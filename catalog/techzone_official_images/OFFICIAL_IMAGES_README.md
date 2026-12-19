# Official product image downloader

Copy these files into D:\intern\electronics_catalog (same relative paths), then:

    python manage.py migrate                      # nothing new; fields already exist (0003)
    python -m unittest catalog.test_official_images -v
    python manage.py download_official_product_images --dry-run --limit 10
    python manage.py download_official_product_images --category Mobiles
    python manage.py download_official_product_images --missing-only
    python manage.py download_official_product_images --product-id 12

Options: --missing-only  --product-id ID  --category NAME  --dry-run  --force  --limit N
         --manifest PATH  --no-sitemap  --delay SECONDS  --report-dir DIR

Reports (CSV + HTML with thumbnails) are written to reports/.

For products the automatic search cannot find, add the *official* product page to
data/official_sources.csv (product_id or slug, source_page_url[, source_image_url]).
Only pages on the brand's official domain are accepted, and robots.txt is always honoured.
