# TECHZONE – Project Report
**Internship Task:** PY-EC-005 | DAS-EC-005

## 1. Project Objective
Design and build a full-stack Electronics Product Catalog & Comparison platform (**TECHZONE**) using Django, Django REST Framework, MySQL, and Bootstrap 5. The platform enables users to search and filter electronics, inspect technical specifications, compare 2–4 products side by side, track historical prices with Chart.js, configure price drop alerts, submit verified reviews, and manage wishlists.

## 2. Technology Stack
- **Backend:** Python 3.13, Django 4.2.30, Django REST Framework 3.17.2
- **Database:** MySQL 8.x (configured via `mysqlclient` 2.3.2 & `python-dotenv`)
- **Frontend:** HTML5, CSS3, Bootstrap 5.3, Bootstrap Icons 1.11, JavaScript ES6, Chart.js 4.4
- **Media & Utilities:** Pillow 13.0.0

## 3. System Architecture
- **MVT + Service Layer:** Django Models (`catalog/models.py`) handle persistence and validation; `catalog/signals.py` automates `PriceHistory` creation and `Product` rating recalculation; `catalog/services.py` encapsulates comparison diffing, price tracking analytics, and alert evaluation.
- **Presentation Layer:** Responsive Bootstrap 5 templates (`templates/`) styled with a dark-navy and electric-blue theme (`static/css/style.css`).
- **API Layer:** DRF read-only endpoints (`catalog/serializers.py`, `catalog/views.py`) expose JSON data for products, categories, brands, reviews, and comparisons.

## 4. Database Design
The schema comprises 10 core models:
1. `Category` (slugged categories with Bootstrap icon metadata)
2. `Brand` (manufacturer records with website & logo)
3. `Product` (indexed catalog items with INR `price`, `discount_price`, `stock`, `average_rating`, `total_reviews`)
4. `ProductSpecification` (1:1 technical specs: processor, RAM, storage, display, graphics, battery, OS, connectivity, weight, warranty)
5. `ProductImage` (1:N gallery images)
6. `PriceHistory` (automatic timestamped snapshots on product creation and price updates)
7. `Review` (1–5 star reviews with `UniqueConstraint(product, user)`)
8. `Wishlist` (saved items with `UniqueConstraint(user, product)`)
9. `PriceAlert` (target price alerts with `UniqueConstraint(user, product)` and trigger tracking)
10. `User` (built-in Django authentication model)

## 5. Implemented Features
- Home page with Hero, Categories, Featured, Best Deals, Trending, and Recently Added sections.
- Catalog page with keyword search, category/brand/price-range filtering, sorting, and pagination.
- Product Detail page with gallery switcher, specs table, Chart.js price history, reviews CRUD, wishlist toggle, and price alert form.
- Comparison page supporting 2–4 products with automatic difference highlighting.
- Dedicated Price Tracking page and User Price Alerts management page.
- Django Admin dashboard with inline specs, images, and price history.
- `import_sample_data` management command seeding 54 demonstration products across 8 categories and 9 brands.

## 6. Testing
Automated Django tests (`catalog/tests.py`) cover:
- Product creation, category/brand relationships, and discount price validation
- Automatic `PriceHistory` creation on price changes
- Review creation, editing, owner-only deletion, and `average_rating` recalculation
- Comparison service difference highlighting and session flow
- Wishlist operations and duplicate prevention
- Price alert creation and `process_price_alerts` triggering
- Authentication permissions and DRF API endpoints

All **13 tests** passed (`Ran 13 tests in 6.025s - OK`).

## 7. Screenshots
*(Capture screenshots of Home, Catalog, Product Detail, Comparison, Price Tracking, Wishlist, and Django Admin after starting the local server and connecting MySQL.)*

## 8. Learning Outcomes
- Designing normalized relational schemas in Django ORM with indexes and unique constraints.
- Implementing signal-driven audit trails (`PriceHistory`) and denormalized aggregate updates (`average_rating`).
- Building responsive, accessible UIs with Bootstrap 5 and interactive Chart.js visualizations.
- Writing automated unit and integration tests for views, permissions, and REST endpoints.
