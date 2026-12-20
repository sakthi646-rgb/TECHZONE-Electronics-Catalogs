# TECHZONE | Electronics Product Catalog

Compare two to four devices, check how their prices have changed and save a shortlist. TECHZONE is a Django application with a responsive catalogue, a staff administration area and a REST API.

[Browse the catalogue](https://sakthi78.pythonanywhere.com/products/) · [Product API](https://sakthi78.pythonanywhere.com/api/products/) · [Project report](TECHZONE_Internship_Project_Report.pdf) · [Screenshots](screenshots/)

**Python Full Stack Internship** · Data Alcott Systems · Task `PY-EC-005`  
**Task submission link** · [https://www.freeinternships.in/blog/](https://www.freeinternships.in/blog/)

![Four smartwatches compared by model, brand, price, rating and stock](screenshots/07_watch_comparison.webp)

## Try the catalogue

1. **Find a product.** Search for `tv`, choose Televisions and set a price range of ₹25,000 to ₹1,00,000. This combination returned 21 products in the recorded demo.
2. **Compare models.** Add two to four products to Compare. The table marks differing specifications, prices and ratings. Use **Highlight differences only** to narrow the view.
3. **Save a shortlist.** Sign in and use the heart icon on a product card. Open **Wishlist** to revisit the saved items.
4. **Track a price.** Open **Price History** on a product page to see dated prices. The demo shows a Sony Bravia XR A80L at ₹1,47,830 with a saved target of ₹1,35,000.

The catalogue uses sample prices, stock levels, ratings and historical data. A saved alert confirms the target was recorded. Email delivery still needs an end-to-end test.

## Screenshots

| Search and filters | Technical specifications |
| --- | --- |
| ![Televisions filtered by keyword and price](screenshots/04_television_filters.webp) | ![AirPods Pro product page showing pricing and technical specifications](screenshots/06_product_details.webp) |
| **Wishlist** | **Price tracking** |
| ![Four saved products from different categories](screenshots/08_wishlist.webp) | ![Price history chart and an active target alert](screenshots/10_active_alert.webp) |

<details>
<summary>Mobile layout and staff tools</summary>

| Navigation | Catalogue | Sign-in |
| --- | --- | --- |
| ![Expanded phone navigation](screenshots/17_mobile_menu.webp) | ![Single-column mobile product card](screenshots/18_mobile_catalogue.webp) | ![Phone login form](screenshots/19_mobile_login.webp) |

Staff can manage [brands](screenshots/12_admin_brand.webp), inspect [product images](screenshots/13_admin_images.webp) and assign [group permissions](screenshots/14_admin_group.webp) through Django admin.

</details>

## Architecture

Django renders the storefront using HTML templates, CSS and JavaScript. Django REST Framework exposes catalogue records as JSON. Both interfaces use the same product models within each deployment. The separate Streamlit prototype consumes the REST API.

| Component | Purpose |
| --- | --- |
| `electronics/` | Project settings, root URLs and WSGI configuration |
| `catalog/` | Models, views, serializers, migrations and management commands |
| `templates/` and `static/` | Page layouts, styles and client-side interactions |
| `media/` | Uploaded product photos and brand logos |
| `data/techzone_products.csv` | Demonstration dataset for the CSV importer |

Products belong to a brand and category. Each product can have multiple images, specifications, price snapshots and reviews. Wishlist entries and price alerts associate a customer with a product.

## Data and restore results

| Environment | Database | Recorded result |
| --- | --- | --- |
| Local submission restore | MySQL 8.0.46 | 253 products, 19 tables and 0 user accounts |
| PythonAnywhere website | SQLite | 200 products across 17 API pages |

The two databases were populated separately. The MySQL dump preserves the schema and selected catalogue records. It excludes accounts, user reviews, wishlists, alerts, admin logs and sessions. Product image paths still require the corresponding files under `media/`.

## Run locally with MySQL

The following commands use Windows PowerShell. Install Git, Python and MySQL Server 8.0 first. Run the commands from a fresh working directory.

### 1. Prepare the Django environment

```powershell
git clone https://github.com/sakthi646-rgb/TECHZONE-Electronics-Catalogs.git
Set-Location TECHZONE-Electronics-Catalogs
py -3.12 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install --upgrade pip
& $python -m pip install Django djangorestframework Pillow python-dotenv mysqlclient
```

This is a suggested local setup using Python 3.12. The recorded PythonAnywhere environment used Python 3.13.1 and Django 4.2.30. Check the repository’s dependency pins before reproducing a particular build. The Streamlit dependencies alone do not install the Django backend.

### 2. Choose one data source

**For the 253-product submission**, use a fresh, isolated MySQL instance. Inspect `electronics_db.sql` first. Its `CREATE DATABASE`, `USE` and table replacement statements can affect an existing `electronics_db`. To protect an existing installation, change the database name in a working copy and use that name in the local settings below.

Locate the submission file in the checkout and import it only after reviewing the selected destination.

```powershell
$dump = @(Get-ChildItem -Path . -Filter electronics_db.sql -File -Recurse)
if ($dump.Count -ne 1) { throw "Select one reviewed SQL dump before importing." }
$mysql = "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe"
$src = $dump[0].FullName.Replace('\', '/')
& $mysql -u root -p -e "source $src"
if ($LASTEXITCODE -ne 0) { throw "MySQL import failed." }
```

**For the 200-product CSV demo**, create a fresh empty UTF-8 MySQL database instead. Run the CSV command in step 4 only for this option.

### 3. Connect Django to the chosen database

Create a local MySQL application account with access to the selected database. Keep credentials outside version control. The example below uses environment variable names that must match the database block in `electronics/settings.py`.

For a checkout that still uses fixed database values or SQLite, use this local configuration after `load_dotenv` in place of the existing `DATABASES` block.

```python
import os

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": os.environ["DB_NAME"],
        "USER": os.environ["DB_USER"],
        "PASSWORD": os.environ["DB_PASSWORD"],
        "HOST": os.getenv("DB_HOST", "127.0.0.1"),
        "PORT": os.getenv("DB_PORT", "3306"),
        "OPTIONS": {"charset": "utf8mb4"},
    }
}
```

Set `DB_NAME`, `DB_USER`, `DB_PASSWORD` and a private `SECRET_KEY` in your local environment or an ignored `.env` file. Ensure `127.0.0.1` and `localhost` are allowed for local development. Keep production credentials and private database backups out of Git.

### 4. Apply migrations and start the server

```powershell
& $python manage.py check
& $python manage.py migrate
```

For the **empty CSV demo database only**, run the importer once.

```powershell
& $python manage.py import_products data/techzone_products.csv
```

For either setup, create a local administrator and start Django.

```powershell
& $python manage.py createsuperuser
& $python manage.py runserver
```

Open the [local catalogue](http://127.0.0.1:8000/products/) or [local admin](http://127.0.0.1:8000/admin/). The import can generate fallback images when a photo is unavailable.

## REST API

The [hosted product list](https://sakthi78.pythonanywhere.com/api/products/) returned HTTP 200 in the captured deployment. Follow the JSON `next` link until it is null to retrieve all pages. Replace `<slug>` below with a product slug.

| Route | Resource |
| --- | --- |
| `/api/products/` | Paginated products |
| `/api/products/<slug>/` | Product details |
| `/api/products/<slug>/reviews/` | Product reviews |
| `/api/categories/` | Categories |
| `/api/brands/` | Brands |
| `/api/compare/` | Product comparison |

## Testing and deployment

Run checks in the local environment. Django's test runner needs permission to create a separate test database.

```powershell
& $python manage.py test
& $python manage.py shell -c "from catalog.models import Product; print(Product.objects.count())"
& $python manage.py process_price_alerts --help
```

For PythonAnywhere, point WSGI at `electronics.settings`, select the project virtual environment, configure the hosted domain and disable production debug output. Run `python manage.py collectstatic --noinput`, map `/static/` to `staticfiles/` and `/media/` to `media/`, then reload the web app.

The project report records the isolated restore, catalogue searches, four-way comparison, wishlist, saved price alert, review and phone layout. Remaining checks include notification delivery, the full product create/edit/delete cycle and tablet layouts.

## Author

**Sakthi** · B.Tech in Artificial Intelligence and Data Science  
Mountzion College of Engineering and Technology · 2024–2028
