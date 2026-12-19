import io
import random
from datetime import timedelta
from decimal import Decimal

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.utils import timezone
from django.utils.text import slugify
from PIL import Image, ImageDraw

from catalog.models import (
    Brand,
    Category,
    PriceHistory,
    Product,
    ProductSpecification,
)


CATEGORIES = [
    ('Laptops', 'bi-laptop', 'High-performance notebooks for work, creators, and gaming.'),
    ('Smartphones', 'bi-phone', 'Flagship and mid-range 5G smartphones with pro camera systems.'),
    ('Headphones', 'bi-headphones', 'Wireless ANC headphones, studio monitors, and earbuds.'),
    ('Monitors', 'bi-display', '4K UHD, OLED, and high-refresh-rate gaming monitors.'),
    ('Keyboards', 'bi-keyboard', 'Mechanical, wireless, and ergonomic productivity keyboards.'),
    ('Mice', 'bi-mouse', 'Precision wireless, ergonomic, and esports gaming mice.'),
    ('Cameras', 'bi-camera', 'Mirrorless, action, and content creator camera bodies.'),
    ('Tablets', 'bi-tablet', 'Portable tablets for digital art, media, and productivity.'),
]

BRANDS = [
    ('Apple', 'https://www.apple.com', 'Precision-engineered hardware and silicon.'),
    ('Samsung', 'https://www.samsung.com', 'Global leader in displays, smartphones, and memory.'),
    ('Dell', 'https://www.dell.com', 'Enterprise and creator laptops, workstations, and monitors.'),
    ('HP', 'https://www.hp.com', 'Reliable business and consumer computing solutions.'),
    ('ASUS', 'https://www.asus.com', 'Innovative motherboards, ROG gaming gear, and Zenbooks.'),
    ('Lenovo', 'https://www.lenovo.com', 'ThinkPad, Yoga, and Legion performance laptops.'),
    ('Sony', 'https://www.sony.com', 'Industry-leading audio, Alpha cameras, and imaging sensors.'),
    ('LG', 'https://www.lg.com', 'UltraGear and UltraFine OLED display technology.'),
    ('Logitech', 'https://www.logitech.com', 'Precision peripherals, mice, keyboards, and webcams.'),
]

# (name, category, brand, price_inr, discount_inr, stock, featured, specs_dict)
SAMPLE_PRODUCTS = [
    # Laptops (10)
    ('MacBook Pro 14 M3 Pro', 'Laptops', 'Apple', 199900, 184900, 14, True, {
        'processor': 'Apple M3 Pro (11-core CPU)', 'ram': '18GB Unified', 'storage': '512GB NVMe SSD',
        'display': '14.2" Liquid Retina XDR 120Hz', 'graphics': '14-core Integrated GPU',
        'battery': '70Wh (Up to 18 hrs)', 'operating_system': 'macOS Sonoma',
        'connectivity': 'Wi-Fi 6E, Bluetooth 5.3, 3x Thunderbolt 4, HDMI', 'weight': '1.61 kg', 'warranty': '1 Year Apple Care',
    }),
    ('MacBook Air 15 M3', 'Laptops', 'Apple', 134900, 124900, 22, True, {
        'processor': 'Apple M3 (8-core CPU)', 'ram': '16GB Unified', 'storage': '512GB SSD',
        'display': '15.3" Liquid Retina IPS', 'graphics': '10-core Integrated GPU',
        'battery': '66.5Wh (Up to 18 hrs)', 'operating_system': 'macOS Sonoma',
        'connectivity': 'Wi-Fi 6E, Bluetooth 5.3, 2x Thunderbolt, MagSafe 3', 'weight': '1.51 kg', 'warranty': '1 Year',
    }),
    ('XPS 15 9530 OLED', 'Laptops', 'Dell', 189990, 169990, 9, True, {
        'processor': 'Intel Core i7-13700H', 'ram': '16GB DDR5', 'storage': '1TB PCIe 4.0 SSD',
        'display': '15.6" 3.5K OLED Touch', 'graphics': 'NVIDIA GeForce RTX 4060 8GB',
        'battery': '86Wh', 'operating_system': 'Windows 11 Pro',
        'connectivity': 'Wi-Fi 6E, 2x Thunderbolt 4, USB-C, SD Reader', 'weight': '1.92 kg', 'warranty': '1 Year Onsite',
    }),
    ('Inspiron 16 Plus', 'Laptops', 'Dell', 104990, 92990, 18, False, {
        'processor': 'Intel Core Ultra 7 155H', 'ram': '16GB LPDDR5X', 'storage': '1TB NVMe SSD',
        'display': '16.0" 2.5K 120Hz IPS', 'graphics': 'Intel Arc Graphics',
        'battery': '90Wh', 'operating_system': 'Windows 11 Home',
        'connectivity': 'Wi-Fi 6E, Thunderbolt 4, HDMI 2.1', 'weight': '1.87 kg', 'warranty': '1 Year',
    }),
    ('Spectre x360 14', 'Laptops', 'HP', 154999, 139999, 11, True, {
        'processor': 'Intel Core Ultra 7 155H', 'ram': '32GB LPDDR5X', 'storage': '1TB Gen4 SSD',
        'display': '14.0" 2.8K OLED 120Hz Touch', 'graphics': 'Intel Arc Graphics',
        'battery': '68Wh', 'operating_system': 'Windows 11 Home',
        'connectivity': 'Wi-Fi 7, Bluetooth 5.4, 2x Thunderbolt 4', 'weight': '1.44 kg', 'warranty': '1 Year',
    }),
    ('Pavilion Aero 13', 'Laptops', 'HP', 76990, 68990, 25, False, {
        'processor': 'AMD Ryzen 7 7735U', 'ram': '16GB LPDDR5', 'storage': '512GB NVMe SSD',
        'display': '13.3" WUXGA IPS Anti-Glare', 'graphics': 'AMD Radeon 680M',
        'battery': '43Wh', 'operating_system': 'Windows 11 Home',
        'connectivity': 'Wi-Fi 6, USB-C, HDMI 2.1', 'weight': '0.97 kg', 'warranty': '1 Year',
    }),
    ('ROG Zephyrus G16', 'Laptops', 'ASUS', 209990, 189990, 7, True, {
        'processor': 'Intel Core Ultra 9 185H', 'ram': '32GB LPDDR5X', 'storage': '1TB PCIe 4.0 SSD',
        'display': '16.0" 2.5K OLED 240Hz', 'graphics': 'NVIDIA GeForce RTX 4070 8GB',
        'battery': '90Wh', 'operating_system': 'Windows 11 Home',
        'connectivity': 'Wi-Fi 6E, Thunderbolt 4, HDMI 2.1, SD', 'weight': '1.85 kg', 'warranty': '1 Year',
    }),
    ('Zenbook 14 OLED', 'Laptops', 'ASUS', 99990, 89990, 19, False, {
        'processor': 'AMD Ryzen 7 8840HS', 'ram': '16GB LPDDR5X', 'storage': '1TB NVMe SSD',
        'display': '14.0" 3K OLED 120Hz', 'graphics': 'AMD Radeon 780M',
        'battery': '75Wh', 'operating_system': 'Windows 11 Home',
        'connectivity': 'Wi-Fi 6E, 2x USB4, HDMI 2.1', 'weight': '1.20 kg', 'warranty': '1 Year',
    }),
    ('ThinkPad X1 Carbon Gen 12', 'Laptops', 'Lenovo', 179990, 164990, 10, False, {
        'processor': 'Intel Core Ultra 7 155U', 'ram': '32GB LPDDR5X', 'storage': '1TB Gen4 SSD',
        'display': '14.0" 2.8K OLED Anti-Reflective', 'graphics': 'Intel Graphics',
        'battery': '57Wh', 'operating_system': 'Windows 11 Pro',
        'connectivity': 'Wi-Fi 6E, 2x Thunderbolt 4, 2x USB-A, HDMI', 'weight': '1.09 kg', 'warranty': '3 Years Premier',
    }),
    ('Legion Slim 5', 'Laptops', 'Lenovo', 129990, 114990, 16, False, {
        'processor': 'AMD Ryzen 7 7840HS', 'ram': '16GB DDR5', 'storage': '1TB NVMe SSD',
        'display': '16.0" WQXGA 165Hz IPS', 'graphics': 'NVIDIA GeForce RTX 4060 8GB',
        'battery': '80Wh', 'operating_system': 'Windows 11 Home',
        'connectivity': 'Wi-Fi 6E, USB-C, RJ45, HDMI 2.1', 'weight': '2.30 kg', 'warranty': '1 Year',
    }),

    # Smartphones (8)
    ('iPhone 15 Pro Max 256GB', 'Smartphones', 'Apple', 159900, 149900, 20, True, {
        'processor': 'Apple A17 Pro (3nm)', 'ram': '8GB', 'storage': '256GB NVMe',
        'display': '6.7" Super Retina XDR OLED 120Hz', 'graphics': '6-core Apple GPU',
        'battery': '4441mAh', 'operating_system': 'iOS 17',
        'connectivity': '5G, Wi-Fi 6E, Bluetooth 5.3, USB-C', 'weight': '221 g', 'warranty': '1 Year',
    }),
    ('iPhone 15 128GB', 'Smartphones', 'Apple', 79900, 71900, 35, False, {
        'processor': 'Apple A16 Bionic', 'ram': '6GB', 'storage': '128GB NVMe',
        'display': '6.1" Super Retina XDR OLED 60Hz', 'graphics': '5-core Apple GPU',
        'battery': '3349mAh', 'operating_system': 'iOS 17',
        'connectivity': '5G, Wi-Fi 6, Bluetooth 5.3, USB-C', 'weight': '171 g', 'warranty': '1 Year',
    }),
    ('Galaxy S24 Ultra 5G', 'Smartphones', 'Samsung', 129999, 119999, 18, True, {
        'processor': 'Snapdragon 8 Gen 3 for Galaxy', 'ram': '12GB LPDDR5X', 'storage': '256GB UFS 4.0',
        'display': '6.8" Dynamic AMOLED 2X QHD+ 120Hz', 'graphics': 'Adreno 750',
        'battery': '5000mAh (45W Fast Charge)', 'operating_system': 'Android 14 (One UI 6.1)',
        'connectivity': '5G, Wi-Fi 7, Bluetooth 5.3, UWB', 'weight': '232 g', 'warranty': '1 Year',
    }),
    ('Galaxy S24 5G', 'Smartphones', 'Samsung', 79999, 72999, 28, False, {
        'processor': 'Exynos 2400', 'ram': '8GB LPDDR5X', 'storage': '256GB UFS 4.0',
        'display': '6.2" Dynamic AMOLED 2X FHD+ 120Hz', 'graphics': 'Xclipse 940',
        'battery': '4000mAh', 'operating_system': 'Android 14',
        'connectivity': '5G, Wi-Fi 6E, Bluetooth 5.3', 'weight': '167 g', 'warranty': '1 Year',
    }),
    ('Galaxy Z Fold 5', 'Smartphones', 'Samsung', 154999, 139999, 8, False, {
        'processor': 'Snapdragon 8 Gen 2', 'ram': '12GB', 'storage': '256GB UFS 4.0',
        'display': '7.6" Foldable Dynamic AMOLED 2X', 'graphics': 'Adreno 740',
        'battery': '4400mAh', 'operating_system': 'Android 14',
        'connectivity': '5G, Wi-Fi 6E, Bluetooth 5.3', 'weight': '253 g', 'warranty': '1 Year',
    }),
    ('ROG Phone 8 Pro', 'Smartphones', 'ASUS', 94999, 89999, 12, False, {
        'processor': 'Snapdragon 8 Gen 3', 'ram': '16GB LPDDR5X', 'storage': '512GB UFS 4.0',
        'display': '6.78" LTPO AMOLED 165Hz', 'graphics': 'Adreno 750',
        'battery': '5500mAh (65W HyperCharge)', 'operating_system': 'Android 14',
        'connectivity': '5G, Wi-Fi 7, 3.5mm Jack, Dual USB-C', 'weight': '225 g', 'warranty': '1 Year',
    }),
    ('Xperia 1 V 5G', 'Smartphones', 'Sony', 109990, 99990, 6, False, {
        'processor': 'Snapdragon 8 Gen 2', 'ram': '12GB', 'storage': '256GB UFS 4.0',
        'display': '6.5" 4K HDR OLED 120Hz', 'graphics': 'Adreno 740',
        'battery': '5000mAh', 'operating_system': 'Android 14',
        'connectivity': '5G, Wi-Fi 6E, 3.5mm Audio Jack, microSD', 'weight': '187 g', 'warranty': '1 Year',
    }),
    ('Galaxy A55 5G', 'Smartphones', 'Samsung', 39999, 34999, 40, False, {
        'processor': 'Exynos 1480', 'ram': '8GB', 'storage': '128GB',
        'display': '6.6" Super AMOLED 120Hz', 'graphics': 'Xclipse 530',
        'battery': '5000mAh', 'operating_system': 'Android 14',
        'connectivity': '5G, Wi-Fi 6, Bluetooth 5.3', 'weight': '213 g', 'warranty': '1 Year',
    }),

    # Headphones (7)
    ('WH-1000XM5 Wireless ANC', 'Headphones', 'Sony', 34990, 27990, 30, True, {
        'processor': 'Integrated Processor V1 + QN1', 'ram': 'N/A', 'storage': 'N/A',
        'display': 'Touch Sensor Controls', 'graphics': 'N/A',
        'battery': 'Up to 30 hrs (ANC On)', 'operating_system': 'Cross-Platform',
        'connectivity': 'Bluetooth 5.2, LDAC, Multipoint, 3.5mm', 'weight': '250 g', 'warranty': '1 Year',
    }),
    ('WF-1000XM5 Earbuds', 'Headphones', 'Sony', 24990, 19990, 32, False, {
        'processor': 'Integrated Processor V2', 'ram': 'N/A', 'storage': 'N/A',
        'display': 'N/A', 'graphics': 'N/A',
        'battery': '24 hrs Total with Case', 'operating_system': 'Cross-Platform',
        'connectivity': 'Bluetooth 5.3, LDAC, USB-C, Qi Wireless', 'weight': '5.9 g per bud', 'warranty': '1 Year',
    }),
    ('AirPods Pro (2nd Gen USB-C)', 'Headphones', 'Apple', 24900, 21900, 45, True, {
        'processor': 'Apple H2 Headphone Chip', 'ram': 'N/A', 'storage': 'N/A',
        'display': 'N/A', 'graphics': 'N/A',
        'battery': '30 hrs Total with MagSafe Case', 'operating_system': 'iOS / macOS / Bluetooth',
        'connectivity': 'Bluetooth 5.3, MagSafe USB-C', 'weight': '5.3 g per bud', 'warranty': '1 Year',
    }),
    ('AirPods Max', 'Headphones', 'Apple', 59900, 54900, 10, False, {
        'processor': 'Dual Apple H1 Chips', 'ram': 'N/A', 'storage': 'N/A',
        'display': 'Digital Crown', 'graphics': 'N/A',
        'battery': 'Up to 20 hrs (ANC On)', 'operating_system': 'iOS / macOS / Bluetooth',
        'connectivity': 'Bluetooth 5.0, Lightning', 'weight': '384.8 g', 'warranty': '1 Year',
    }),
    ('Galaxy Buds2 Pro', 'Headphones', 'Samsung', 17999, 13999, 26, False, {
        'processor': '24-bit Hi-Fi Audio DSP', 'ram': 'N/A', 'storage': 'N/A',
        'display': 'N/A', 'graphics': 'N/A',
        'battery': '18 hrs Total (ANC On)', 'operating_system': 'Android / Bluetooth',
        'connectivity': 'Bluetooth 5.3, USB-C, Qi', 'weight': '5.5 g per bud', 'warranty': '1 Year',
    }),
    ('G Pro X 2 Lightspeed', 'Headphones', 'Logitech', 24995, 21495, 15, False, {
        'processor': '50mm Graphene Drivers', 'ram': 'N/A', 'storage': 'N/A',
        'display': 'N/A', 'graphics': 'N/A',
        'battery': 'Up to 50 hrs', 'operating_system': 'Windows / macOS / PS5',
        'connectivity': 'Lightspeed Wireless, Bluetooth, 3.5mm', 'weight': '345 g', 'warranty': '2 Years',
    }),
    ('ROG Delta S Wireless', 'Headphones', 'ASUS', 18990, 15990, 14, False, {
        'processor': '50mm ASUS Essence Drivers', 'ram': 'N/A', 'storage': 'N/A',
        'display': 'N/A', 'graphics': 'N/A',
        'battery': 'Up to 25 hrs', 'operating_system': 'PC / Mac / Switch',
        'connectivity': '2.4GHz Wireless, Bluetooth 5.0', 'weight': '318 g', 'warranty': '1 Year',
    }),

    # Monitors (7)
    ('UltraGear 27GR95QE OLED', 'Monitors', 'LG', 84990, 74990, 9, True, {
        'processor': 'N/A', 'ram': 'N/A', 'storage': 'N/A',
        'display': '27" QHD OLED 240Hz 0.03ms', 'graphics': 'FreeSync Premium / G-SYNC',
        'battery': 'AC Powered', 'operating_system': 'OnScreen Control',
        'connectivity': '2x HDMI 2.1, DisplayPort 1.4, USB Hub', 'weight': '7.35 kg', 'warranty': '3 Years',
    }),
    ('UltraFine 32UN880 Ergo 4K', 'Monitors', 'LG', 54990, 48990, 13, False, {
        'processor': 'N/A', 'ram': 'N/A', 'storage': 'N/A',
        'display': '31.5" 4K UHD IPS HDR10', 'graphics': '60Hz',
        'battery': 'AC Powered', 'operating_system': 'N/A',
        'connectivity': 'USB-C (60W PD), 2x HDMI, DisplayPort', 'weight': '10.6 kg', 'warranty': '3 Years',
    }),
    ('UltraSharp U2723QE 4K', 'Monitors', 'Dell', 62990, 56990, 16, True, {
        'processor': 'N/A', 'ram': 'N/A', 'storage': 'N/A',
        'display': '27" 4K IPS Black 2000:1 Contrast', 'graphics': '60Hz',
        'battery': 'AC Powered', 'operating_system': 'N/A',
        'connectivity': 'USB-C (90W PD), RJ45, HDMI, DP, USB Hub', 'weight': '6.64 kg', 'warranty': '3 Years',
    }),
    ('Alienware AW3423DWF QD-OLED', 'Monitors', 'Dell', 99990, 89990, 6, False, {
        'processor': 'N/A', 'ram': 'N/A', 'storage': 'N/A',
        'display': '34" WQHD Curved QD-OLED 165Hz', 'graphics': 'FreeSync Premium Pro',
        'battery': 'AC Powered', 'operating_system': 'N/A',
        'connectivity': '2x DisplayPort 1.4, HDMI 2.0, USB Hub', 'weight': '9.65 kg', 'warranty': '3 Years',
    }),
    ('Odyssey OLED G8 34"', 'Monitors', 'Samsung', 112990, 99990, 5, False, {
        'processor': 'Neo Quantum Processor', 'ram': 'N/A', 'storage': 'N/A',
        'display': '34" UWQHD OLED 175Hz 0.03ms', 'graphics': 'FreeSync Premium Pro',
        'battery': 'AC Powered', 'operating_system': 'Tizen Smart OS',
        'connectivity': 'Micro HDMI 2.1, Mini DP 1.4, USB-C 65W', 'weight': '7.5 kg', 'warranty': '3 Years',
    }),
    ('ProArt Display PA279CRV', 'Monitors', 'ASUS', 49990, 44990, 11, False, {
        'processor': 'N/A', 'ram': 'N/A', 'storage': 'N/A',
        'display': '27" 4K IPS 99% DCI-P3 Calibrated', 'graphics': '60Hz',
        'battery': 'AC Powered', 'operating_system': 'N/A',
        'connectivity': 'USB-C (96W PD), HDMI 2.0, DP Daisy Chain', 'weight': '5.78 kg', 'warranty': '3 Years',
    }),
    ('Omen 27qs QHD 240Hz', 'Monitors', 'HP', 42990, 37990, 14, False, {
        'processor': 'N/A', 'ram': 'N/A', 'storage': 'N/A',
        'display': '27" QHD IPS 240Hz 1ms', 'graphics': 'FreeSync Premium / G-SYNC',
        'battery': 'AC Powered', 'operating_system': 'OMEN Gaming Hub',
        'connectivity': '2x HDMI 2.0, DisplayPort 1.4, USB Hub', 'weight': '7.9 kg', 'warranty': '3 Years',
    }),

    # Keyboards (6)
    ('MX Mechanical Wireless', 'Keyboards', 'Logitech', 16995, 14495, 25, True, {
        'processor': 'N/A', 'ram': 'N/A', 'storage': 'N/A',
        'display': 'Smart Backlighting', 'graphics': 'N/A',
        'battery': 'Up to 15 days (Backlit) / 10 months', 'operating_system': 'Windows / macOS / Linux',
        'connectivity': 'Logi Bolt USB, Bluetooth Low Energy', 'weight': '828 g', 'warranty': '1 Year',
    }),
    ('MX Keys S Wireless', 'Keyboards', 'Logitech', 11995, 10295, 34, False, {
        'processor': 'N/A', 'ram': 'N/A', 'storage': 'N/A',
        'display': 'Smart Illumination', 'graphics': 'N/A',
        'battery': 'USB-C Rechargeable (10 days)', 'operating_system': 'Windows / macOS / Linux',
        'connectivity': 'Logi Bolt, Bluetooth', 'weight': '810 g', 'warranty': '1 Year',
    }),
    ('G915 TKL Lightspeed', 'Keyboards', 'Logitech', 19995, 16995, 12, False, {
        'processor': 'ARM 32-bit', 'ram': 'Onboard Memory', 'storage': '3 Profiles',
        'display': 'LIGHTSYNC RGB', 'graphics': 'N/A',
        'battery': '40 hrs (100% Brightness)', 'operating_system': 'Windows / macOS',
        'connectivity': 'Lightspeed Wireless, Bluetooth', 'weight': '810 g', 'warranty': '2 Years',
    }),
    ('Magic Keyboard with Touch ID', 'Keyboards', 'Apple', 14500, None, 20, False, {
        'processor': 'Apple Secure Enclave', 'ram': 'N/A', 'storage': 'N/A',
        'display': 'N/A', 'graphics': 'N/A',
        'battery': 'Rechargeable (1 month+)', 'operating_system': 'macOS (Apple Silicon)',
        'connectivity': 'Bluetooth, USB-C to Lightning', 'weight': '243 g', 'warranty': '1 Year',
    }),
    ('ROG Azoth 75% Custom', 'Keyboards', 'ASUS', 22990, 19990, 8, False, {
        'processor': 'ROG NX Hot-Swap Switches', 'ram': 'N/A', 'storage': '6 Onboard Profiles',
        'display': '2" OLED Status Display', 'graphics': 'Aura Sync RGB',
        'battery': 'Up to 2000 hrs (OLED/RGB Off)', 'operating_system': 'Windows / macOS',
        'connectivity': 'Tri-Mode: 2.4GHz, Bluetooth, USB-C', 'weight': '1186 g', 'warranty': '1 Year',
    }),
    ('KB900 Premier Collaboration', 'Keyboards', 'Dell', 10990, 9490, 17, False, {
        'processor': 'N/A', 'ram': 'N/A', 'storage': 'N/A',
        'display': 'Zoom/Teams Touch Controls', 'graphics': 'N/A',
        'battery': 'USB-C Rechargeable', 'operating_system': 'Windows / macOS',
        'connectivity': 'Dell Secure Link USB, Bluetooth 5.1', 'weight': '728 g', 'warranty': '3 Years',
    }),

    # Mice (6)
    ('MX Master 3S Wireless', 'Mice', 'Logitech', 9995, 8495, 42, True, {
        'processor': '8000 DPI Darkfield Sensor', 'ram': 'N/A', 'storage': 'N/A',
        'display': 'MagSpeed Electromagnetic Wheel', 'graphics': 'N/A',
        'battery': '500mAh (Up to 70 days)', 'operating_system': 'Windows / macOS / Linux',
        'connectivity': 'Logi Bolt USB, Bluetooth', 'weight': '141 g', 'warranty': '1 Year',
    }),
    ('G Pro X Superlight 2', 'Mice', 'Logitech', 14995, 12995, 18, False, {
        'processor': 'HERO 2 32K Sensor', 'ram': 'N/A', 'storage': 'Onboard Memory',
        'display': 'N/A', 'graphics': 'N/A',
        'battery': 'Up to 95 hrs', 'operating_system': 'Windows / macOS',
        'connectivity': 'Lightspeed Wireless (2000Hz), USB-C', 'weight': '60 g', 'warranty': '2 Years',
    }),
    ('Lift Vertical Ergonomic', 'Mice', 'Logitech', 6495, 5495, 29, False, {
        'processor': '4000 DPI Optical Sensor', 'ram': 'N/A', 'storage': 'N/A',
        'display': '57-Degree Vertical Angle', 'graphics': 'N/A',
        'battery': '1x AA (Up to 24 months)', 'operating_system': 'Windows / macOS / iPadOS',
        'connectivity': 'Logi Bolt USB, Bluetooth', 'weight': '125 g', 'warranty': '1 Year',
    }),
    ('ROG Harpe Ace Aim Lab', 'Mice', 'ASUS', 12990, 10990, 13, False, {
        'processor': 'ROG AimPoint 36K Sensor', 'ram': 'N/A', 'storage': '5 Profiles',
        'display': 'N/A', 'graphics': 'N/A',
        'battery': 'Up to 90 hrs', 'operating_system': 'Windows',
        'connectivity': '2.4GHz SpeedNova, Bluetooth, USB-C', 'weight': '54 g', 'warranty': '1 Year',
    }),
    ('Magic Mouse (USB-C)', 'Mice', 'Apple', 7500, None, 22, False, {
        'processor': 'Multi-Touch Surface', 'ram': 'N/A', 'storage': 'N/A',
        'display': 'N/A', 'graphics': 'N/A',
        'battery': 'Rechargeable (1 month+)', 'operating_system': 'macOS',
        'connectivity': 'Bluetooth, USB-C', 'weight': '99 g', 'warranty': '1 Year',
    }),
    ('MS700 Bluetooth Travel', 'Mice', 'Dell', 4990, 4290, 24, False, {
        'processor': '1600 DPI (Up to 4000)', 'ram': 'N/A', 'storage': 'N/A',
        'display': 'Twistable Flat Design', 'graphics': 'N/A',
        'battery': '2x AAA (Up to 24 months)', 'operating_system': 'Windows / macOS',
        'connectivity': 'Bluetooth 5.0 (3 Devices)', 'weight': '56.9 g', 'warranty': '3 Years',
    }),

    # Cameras (5)
    ('Alpha 7 IV Mirrorless Body', 'Cameras', 'Sony', 242990, 219990, 6, True, {
        'processor': 'BIONZ XR Image Processor', 'ram': 'N/A', 'storage': 'Dual CFexpress A / SD UHS-II',
        'display': '3.0" Vari-Angle Touch LCD', 'graphics': '33MP Full-Frame Exmor R CMOS',
        'battery': 'NP-FZ100 (Approx 580 shots)', 'operating_system': 'Sony Camera OS',
        'connectivity': 'Wi-Fi 5GHz, Bluetooth, USB-C 10Gbps, Full HDMI', 'weight': '658 g', 'warranty': '2 Years',
    }),
    ('Alpha ZV-E10 Vlogging Kit', 'Cameras', 'Sony', 69990, 61990, 15, False, {
        'processor': 'BIONZ X', 'ram': 'N/A', 'storage': 'SD UHS-I',
        'display': '3.0" Side-Flip Touch LCD', 'graphics': '24.2MP APS-C Exmor CMOS',
        'battery': 'NP-FW50', 'operating_system': 'Sony Camera OS',
        'connectivity': 'Wi-Fi, Bluetooth, USB-C, Micro HDMI, Mic Jack', 'weight': '343 g', 'warranty': '2 Years',
    }),
    ('Alpha 6700 APS-C Body', 'Cameras', 'Sony', 136990, 124990, 8, False, {
        'processor': 'BIONZ XR + AI Processing Unit', 'ram': 'N/A', 'storage': 'SD UHS-II',
        'display': '3.0" Vari-Angle Touch LCD', 'graphics': '26MP APS-C BSI CMOS',
        'battery': 'NP-FZ100', 'operating_system': 'Sony Camera OS',
        'connectivity': 'Wi-Fi, Bluetooth, USB-C, Micro HDMI', 'weight': '493 g', 'warranty': '2 Years',
    }),
    ('Brio 4K Stream Edition', 'Cameras', 'Logitech', 18995, 15995, 22, False, {
        'processor': 'RightLight 3 with HDR', 'ram': 'N/A', 'storage': 'N/A',
        'display': '4K Ultra HD 30fps / 1080p 60fps', 'graphics': '5x Digital Zoom',
        'battery': 'USB Powered', 'operating_system': 'Windows / macOS / ChromeOS',
        'connectivity': 'USB-C / USB-A 3.0', 'weight': '63 g', 'warranty': '1 Year',
    }),
    ('MX Brio 4K Ultra HD', 'Cameras', 'Logitech', 21995, 19495, 14, False, {
        'processor': 'Sony STARVIS Sensor', 'ram': 'N/A', 'storage': 'N/A',
        'display': '4K 30fps / 1080p 60fps', 'graphics': 'AI Image Enhancement',
        'battery': 'USB Powered', 'operating_system': 'Windows / macOS',
        'connectivity': 'USB-C 3.0', 'weight': '137 g', 'warranty': '1 Year',
    }),

    # Tablets (5)
    ('iPad Pro 11 M4 (256GB)', 'Tablets', 'Apple', 99900, 94900, 12, True, {
        'processor': 'Apple M4 (9-core CPU)', 'ram': '8GB', 'storage': '256GB',
        'display': '11" Ultra Retina XDR Tandem OLED', 'graphics': '10-core Apple GPU',
        'battery': '31.29Wh (Up to 10 hrs)', 'operating_system': 'iPadOS 17',
        'connectivity': 'Wi-Fi 6E, Thunderbolt / USB 4', 'weight': '444 g', 'warranty': '1 Year',
    }),
    ('iPad Air 11 M2 (128GB)', 'Tablets', 'Apple', 59900, 55900, 24, False, {
        'processor': 'Apple M2 (8-core CPU)', 'ram': '8GB', 'storage': '128GB',
        'display': '11" Liquid Retina IPS', 'graphics': '9-core Apple GPU',
        'battery': '28.93Wh (Up to 10 hrs)', 'operating_system': 'iPadOS 17',
        'connectivity': 'Wi-Fi 6E, USB-C', 'weight': '462 g', 'warranty': '1 Year',
    }),
    ('Galaxy Tab S9 Ultra', 'Tablets', 'Samsung', 108999, 96999, 9, True, {
        'processor': 'Snapdragon 8 Gen 2 for Galaxy', 'ram': '12GB', 'storage': '256GB + microSD',
        'display': '14.6" Dynamic AMOLED 2X 120Hz', 'graphics': 'Adreno 740',
        'battery': '11200mAh (45W Fast Charge)', 'operating_system': 'Android 14 (One UI)',
        'connectivity': 'Wi-Fi 6E, USB-C 3.2, S Pen Included', 'weight': '732 g', 'warranty': '1 Year',
    }),
    ('Galaxy Tab S9 FE', 'Tablets', 'Samsung', 36999, 31999, 30, False, {
        'processor': 'Exynos 1380', 'ram': '6GB', 'storage': '128GB + microSD',
        'display': '10.9" IPS LCD 90Hz', 'graphics': 'Mali-G68 MP5',
        'battery': '8000mAh', 'operating_system': 'Android 14',
        'connectivity': 'Wi-Fi 6, USB-C, S Pen Included', 'weight': '523 g', 'warranty': '1 Year',
    }),
    ('Tab P12 Pro OLED', 'Tablets', 'Lenovo', 62990, 54990, 11, False, {
        'processor': 'Snapdragon 870', 'ram': '8GB', 'storage': '256GB + microSD',
        'display': '12.6" 2K AMOLED 120Hz', 'graphics': 'Adreno 650',
        'battery': '10200mAh', 'operating_system': 'Android 13',
        'connectivity': 'Wi-Fi 6, USB-C 3.2', 'weight': '565 g', 'warranty': '1 Year',
    }),
]

CATEGORY_COLORS = {
    'Laptops': ((15, 23, 42), (37, 99, 235)),
    'Smartphones': ((17, 24, 39), (14, 165, 233)),
    'Headphones': ((15, 23, 42), (59, 130, 246)),
    'Monitors': ((10, 25, 47), (56, 189, 248)),
    'Keyboards': ((17, 24, 39), (99, 102, 241)),
    'Mice': ((15, 23, 42), (6, 182, 212)),
    'Cameras': ((24, 24, 27), (37, 99, 235)),
    'Tablets': ((15, 23, 42), (29, 78, 216)),
}


def generate_product_image(brand_name, product_name, category_name, slug):
    """Generate a clean dark-navy & electric-blue product placeholder image."""
    bg_color, accent = CATEGORY_COLORS.get(category_name, ((15, 23, 42), (37, 99, 235)))
    img = Image.new('RGB', (800, 600), color=bg_color)
    draw = ImageDraw.Draw(img)

    # Subtle geometric frame
    draw.rectangle([24, 24, 776, 576], outline=accent, width=3)
    draw.rectangle([40, 40, 220, 76], fill=accent)
    draw.text((54, 52), category_name.upper(), fill=(255, 255, 255))

    # Center device silhouette box
    draw.rounded_rectangle([220, 140, 580, 390], radius=18, fill=(30, 41, 59), outline=accent, width=2)
    draw.text((255, 235), brand_name.upper(), fill=(148, 163, 184))
    draw.text((255, 265), product_name[:32], fill=(248, 250, 252))
    draw.text((255, 450), 'TECHZONE DEMO CATALOG', fill=(100, 116, 139))

    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return ContentFile(buf.getvalue(), name=f'{slug}.png')


class Command(BaseCommand):
    help = 'Import 54 demonstration electronics products across 8 categories and 9 brands.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--reset',
            action='store_true',
            help='Delete existing sample products before importing.',
        )

    def handle(self, *args, **options):
        if options['reset']:
            Product.objects.all().delete()
            self.stdout.write(self.style.WARNING('Cleared existing products.'))

        cat_map = {}
        for name, icon, desc in CATEGORIES:
            cat, _ = Category.objects.get_or_create(
                name=name,
                defaults={'slug': slugify(name), 'icon': icon, 'description': desc},
            )
            cat_map[name] = cat

        brand_map = {}
        for name, website, desc in BRANDS:
            brand, _ = Brand.objects.get_or_create(
                name=name,
                defaults={'slug': slugify(name), 'website': website, 'description': desc},
            )
            brand_map[name] = brand

        created_count = 0
        rng = random.Random(42)

        for name, cat_name, brand_name, price, discount, stock, featured, specs in SAMPLE_PRODUCTS:
            slug = slugify(f'{brand_name}-{name}')
            if Product.objects.filter(slug=slug).exists():
                continue

            demo_description = (
                f'{brand_name} {name} — Demonstration catalog entry for TECHZONE. '
                f'Equipped with {specs.get("processor", "modern hardware")} and '
                f'{specs.get("display", "precision engineering")}. '
                f'Note: Displayed INR pricing and stock figures are demonstration data, '
                f'not live market prices.'
            )

            product = Product(
                name=name,
                slug=slug,
                category=cat_map[cat_name],
                brand=brand_map[brand_name],
                description=demo_description,
                price=Decimal(str(price)),
                discount_price=Decimal(str(discount)) if discount else None,
                stock=stock,
                is_active=True,
                is_featured=featured,
            )
            product.image = generate_product_image(brand_name, name, cat_name, slug)
            product.save()

            SPEC_LABELS = {
                'processor': 'Processor',
                'ram': 'RAM',
                'storage': 'Storage',
                'display': 'Display',
                'graphics': 'Graphics',
                'battery': 'Battery',
                'operating_system': 'Operating System',
                'connectivity': 'Connectivity',
                'weight': 'Weight',
                'warranty': 'Warranty',
            }
            for spec_key, spec_val in specs.items():
                if spec_val:
                    ProductSpecification.objects.create(
                        product=product,
                        key=SPEC_LABELS.get(spec_key, spec_key.replace('_', ' ').title()),
                        value=spec_val,
                    )

            # Seed 3 historical price changes over the past 60 days for Chart.js
            now = timezone.now()
            base_eff = product.effective_price
            prev_p = (base_eff * Decimal('1.08')).quantize(Decimal('1.00'))
            for days_ago, multiplier in [(60, Decimal('1.05')), (40, Decimal('1.02')), (20, Decimal('1.00'))]:
                new_p = (base_eff * multiplier).quantize(Decimal('1.00'))
                PriceHistory.objects.create(
                    product=product,
                    old_price=prev_p,
                    new_price=new_p,
                    changed_at=now - timedelta(days=days_ago + rng.randint(0, 4)),
                )
                prev_p = new_p

            created_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'Successfully imported {created_count} demonstration products '
                f'({Category.objects.count()} categories, {Brand.objects.count()} brands).'
            )
        )
