import csv
import json
from pathlib import Path
from django.utils.text import slugify

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / 'data'
DATA_DIR.mkdir(parents=True, exist_ok=True)
CSV_PATH = DATA_DIR / 'techzone_products.csv'

# Each entry: (category, brand, model_base, variants, base_price_inr, spec_template)
CATALOG_BLUEPRINTS = [
    # 1. MOBILES (40 products across 12 brands)
    ('Mobiles', 'Apple', 'iPhone 15 Pro Max', ['256GB', '512GB', '1TB'], 159900, {
        'Processor': 'Apple A17 Pro (3nm)', 'RAM': '8GB', 'Display': '6.7" Super Retina XDR 120Hz', 'Battery': '4441mAh', 'Operating System': 'iOS 17',
    }),
    ('Mobiles', 'Apple', 'iPhone 15', ['128GB', '256GB'], 79900, {
        'Processor': 'Apple A16 Bionic', 'RAM': '6GB', 'Display': '6.1" Super Retina XDR OLED', 'Battery': '3349mAh', 'Operating System': 'iOS 17',
    }),
    ('Mobiles', 'Samsung', 'Galaxy S24 Ultra', ['256GB', '512GB', '1TB'], 129999, {
        'Processor': 'Snapdragon 8 Gen 3', 'RAM': '12GB', 'Display': '6.8" Dynamic AMOLED 2X 120Hz', 'Battery': '5000mAh', 'Operating System': 'Android 14',
    }),
    ('Mobiles', 'Samsung', 'Galaxy A55 5G', ['128GB', '256GB'], 39999, {
        'Processor': 'Exynos 1480', 'RAM': '8GB', 'Display': '6.6" Super AMOLED 120Hz', 'Battery': '5000mAh', 'Operating System': 'Android 14',
    }),
    ('Mobiles', 'OnePlus', 'OnePlus 12 5G', ['256GB', '512GB'], 64999, {
        'Processor': 'Snapdragon 8 Gen 3', 'RAM': '12GB', 'Display': '6.82" 2K ProXDR AMOLED 120Hz', 'Battery': '5400mAh (100W)', 'Operating System': 'OxygenOS 14',
    }),
    ('Mobiles', 'OnePlus', 'OnePlus Nord 4 5G', ['128GB', '256GB'], 29999, {
        'Processor': 'Snapdragon 7+ Gen 3', 'RAM': '8GB', 'Display': '6.74" AMOLED 120Hz', 'Battery': '5500mAh', 'Operating System': 'OxygenOS 14',
    }),
    ('Mobiles', 'Xiaomi', 'Xiaomi 14 Ultra', ['512GB'], 99999, {
        'Processor': 'Snapdragon 8 Gen 3', 'RAM': '16GB', 'Display': '6.73" WQHD+ AMOLED 120Hz', 'Battery': '5000mAh', 'Operating System': 'HyperOS',
    }),
    ('Mobiles', 'Xiaomi', 'Xiaomi 14', ['256GB', '512GB'], 69999, {
        'Processor': 'Snapdragon 8 Gen 3', 'RAM': '12GB', 'Display': '6.36" LTPO OLED 120Hz', 'Battery': '4610mAh', 'Operating System': 'HyperOS',
    }),
    ('Mobiles', 'Redmi', 'Redmi Note 13 Pro+ 5G', ['256GB', '512GB'], 31999, {
        'Processor': 'Dimensity 7200-Ultra', 'RAM': '12GB', 'Display': '6.67" 1.5K Curved AMOLED', 'Battery': '5000mAh (120W)', 'Operating System': 'HyperOS',
    }),
    ('Mobiles', 'Redmi', 'Redmi 13 5G', ['128GB', '256GB'], 13999, {
        'Processor': 'Snapdragon 4 Gen 2 AE', 'RAM': '6GB', 'Display': '6.79" FHD+ 120Hz', 'Battery': '5030mAh', 'Operating System': 'HyperOS',
    }),
    ('Mobiles', 'Vivo', 'Vivo X100 Pro 5G', ['256GB', '512GB'], 89999, {
        'Processor': 'Dimensity 9300', 'RAM': '16GB', 'Display': '6.78" LTPO AMOLED 120Hz', 'Battery': '5400mAh', 'Operating System': 'Funtouch OS 14',
    }),
    ('Mobiles', 'Vivo', 'Vivo V30 Pro 5G', ['256GB'], 41999, {
        'Processor': 'Dimensity 8200', 'RAM': '8GB', 'Display': '6.78" AMOLED 120Hz', 'Battery': '5000mAh', 'Operating System': 'Funtouch OS 14',
    }),
    ('Mobiles', 'Oppo', 'Oppo Reno 12 Pro 5G', ['256GB', '512GB'], 36999, {
        'Processor': 'Dimensity 7300-Energy', 'RAM': '12GB', 'Display': '6.7" Quad-Curved AMOLED', 'Battery': '5000mAh', 'Operating System': 'ColorOS 14',
    }),
    ('Mobiles', 'Oppo', 'Oppo F27 Pro+ 5G', ['128GB', '256GB'], 27999, {
        'Processor': 'Dimensity 7050', 'RAM': '8GB', 'Display': '6.7" 3D Curved AMOLED', 'Battery': '5000mAh', 'Operating System': 'ColorOS 14',
    }),
    ('Mobiles', 'Realme', 'Realme GT 6 5G', ['256GB', '512GB'], 40999, {
        'Processor': 'Snapdragon 8s Gen 3', 'RAM': '12GB', 'Display': '6.78" 8T LTPO AMOLED', 'Battery': '5500mAh', 'Operating System': 'realme UI 5.0',
    }),
    ('Mobiles', 'Realme', 'Realme Narzo 70 Pro 5G', ['128GB', '256GB'], 19999, {
        'Processor': 'Dimensity 7050', 'RAM': '8GB', 'Display': '6.67" AMOLED 120Hz', 'Battery': '5000mAh', 'Operating System': 'realme UI 5.0',
    }),
    ('Mobiles', 'Google Pixel', 'Pixel 8 Pro', ['128GB', '256GB'], 106999, {
        'Processor': 'Google Tensor G3', 'RAM': '12GB', 'Display': '6.7" Super Actua OLED 120Hz', 'Battery': '5050mAh', 'Operating System': 'Android 14',
    }),
    ('Mobiles', 'Google Pixel', 'Pixel 8a', ['128GB', '256GB'], 52999, {
        'Processor': 'Google Tensor G3', 'RAM': '8GB', 'Display': '6.1" Actua OLED 120Hz', 'Battery': '4492mAh', 'Operating System': 'Android 14',
    }),
    ('Mobiles', 'Motorola', 'Motorola Edge 50 Ultra', ['512GB'], 59999, {
        'Processor': 'Snapdragon 8s Gen 3', 'RAM': '12GB', 'Display': '6.7" pOLED 144Hz', 'Battery': '4500mAh (125W)', 'Operating System': 'Hello UI (Android 14)',
    }),
    ('Mobiles', 'Nothing', 'Nothing Phone (2)', ['256GB', '512GB'], 44999, {
        'Processor': 'Snapdragon 8+ Gen 1', 'RAM': '12GB', 'Display': '6.7" LTPO OLED 120Hz', 'Battery': '4700mAh', 'Operating System': 'Nothing OS 2.5',
    }),
    ('Mobiles', 'iQOO', 'iQOO 12 5G', ['256GB', '512GB'], 52999, {
        'Processor': 'Snapdragon 8 Gen 3', 'RAM': '12GB', 'Display': '6.78" LTPO AMOLED 144Hz', 'Battery': '5000mAh (120W)', 'Operating System': 'Funtouch OS 14',
    }),

    # 2. TELEVISIONS (30 products across 9 brands)
    ('Televisions', 'Samsung', 'Neo QLED 4K QN90D', ['55-inch', '65-inch', '75-inch'], 139990, {
        'Display': '4K Neo QLED 120Hz', 'Processor': 'NQ4 AI Gen2 Processor', 'Operating System': 'Tizen Smart TV', 'Connectivity': '4x HDMI 2.1, Wi-Fi 6',
    }),
    ('Televisions', 'Samsung', 'Crystal 4K Vivid Pro', ['43-inch', '50-inch', '55-inch'], 36990, {
        'Display': '4K UHD LED HDR10+', 'Processor': 'Crystal Processor 4K', 'Operating System': 'Tizen Smart TV', 'Connectivity': '3x HDMI, Wi-Fi',
    }),
    ('Televisions', 'LG', 'OLED evo C4 4K', ['48-inch', '55-inch', '65-inch'], 129990, {
        'Display': '4K OLED evo 120Hz Dolby Vision', 'Processor': 'alpha 9 AI Gen7', 'Operating System': 'webOS 24', 'Connectivity': '4x HDMI 2.1, eARC',
    }),
    ('Televisions', 'LG', 'QNED82 4K Smart TV', ['50-inch', '55-inch'], 62990, {
        'Display': '4K QNED 120Hz', 'Processor': 'alpha 7 AI Gen6', 'Operating System': 'webOS 23', 'Connectivity': '4x HDMI, Wi-Fi',
    }),
    ('Televisions', 'Sony', 'Bravia XR A80L OLED', ['55-inch', '65-inch'], 164990, {
        'Display': '4K OLED 120Hz XR Triluminos', 'Processor': 'Cognitive Processor XR', 'Operating System': 'Google TV', 'Connectivity': '2x HDMI 2.1, eARC',
    }),
    ('Televisions', 'Sony', 'Bravia X74L 4K Google TV', ['43-inch', '55-inch'], 44990, {
        'Display': '4K Ultra HD LED', 'Processor': '4K Processor X1', 'Operating System': 'Google TV', 'Connectivity': '3x HDMI, Bluetooth 5.0',
    }),
    ('Televisions', 'Xiaomi', 'Smart TV X Pro 4K', ['43-inch', '50-inch', '55-inch'], 34999, {
        'Display': '4K Dolby Vision IQ', 'Processor': 'Quad-core A55', 'Operating System': 'Google TV', 'RAM': '2GB',
    }),
    ('Televisions', 'TCL', 'C655 QLED 4K Google TV', ['43-inch', '55-inch', '65-inch'], 36990, {
        'Display': '4K QLED Pro 120Hz DLG', 'Processor': 'AiPQ Pro Processor', 'Operating System': 'Google TV', 'Connectivity': '3x HDMI, eARC',
    }),
    ('Televisions', 'Hisense', 'U7N Mini-LED 4K TV', ['55-inch', '65-inch'], 59999, {
        'Display': '4K Mini-LED 144Hz', 'Processor': 'Hi-View Engine Pro', 'Operating System': 'VIDAA / Google TV', 'Connectivity': '2x HDMI 2.1',
    }),
    ('Televisions', 'Panasonic', 'MX750 4K Google TV', ['43-inch', '55-inch'], 38990, {
        'Display': '4K Studio Colour Engine', 'Processor': '4K Colour Engine', 'Operating System': 'Google TV', 'Connectivity': '3x HDMI, Wi-Fi',
    }),
    ('Televisions', 'Philips', '8100 Series 4K Ambilight TV', ['50-inch', '55-inch'], 49990, {
        'Display': '4K UHD LED Dolby Vision', 'Processor': 'Pixel Precise Ultra HD', 'Operating System': 'Google TV', 'Connectivity': '3x HDMI, eARC',
    }),
    ('Televisions', 'Vu', 'GloLED 4K Smart TV', ['43-inch', '50-inch', '55-inch'], 28999, {
        'Display': '4K GloLED 400 Nits', 'Processor': 'VuOn AI Processor', 'Operating System': 'Google TV', 'Connectivity': '3x HDMI, 104W DJ Sound',
    }),

    # 3. LAPTOPS (36 products across 10 brands)
    ('Laptops', 'Dell', 'XPS 15 9530 OLED', ['i7 / 16GB / 1TB', 'i9 / 32GB / 1TB'], 189990, {
        'Processor': 'Intel Core i7-13700H', 'RAM': '16GB DDR5', 'Storage': '1TB NVMe SSD', 'Display': '15.6" 3.5K OLED', 'Graphics': 'RTX 4060 8GB', 'Operating System': 'Windows 11 Pro',
    }),
    ('Laptops', 'Dell', 'Inspiron 14 Plus 7440', ['Core Ultra 5', 'Core Ultra 7'], 94990, {
        'Processor': 'Intel Core Ultra 7 155H', 'RAM': '16GB LPDDR5X', 'Storage': '1TB SSD', 'Display': '14.0" 2.2K IPS', 'Graphics': 'Intel Arc', 'Operating System': 'Windows 11 Home',
    }),
    ('Laptops', 'HP', 'Spectre x360 14', ['16GB / 1TB', '32GB / 1TB'], 154999, {
        'Processor': 'Intel Core Ultra 7 155H', 'RAM': '32GB LPDDR5X', 'Storage': '1TB Gen4 SSD', 'Display': '14.0" 2.8K OLED 120Hz', 'Graphics': 'Intel Arc', 'Operating System': 'Windows 11 Home',
    }),
    ('Laptops', 'HP', 'Victus 16 Gaming', ['Ryzen 7 / RTX 4050', 'i7 / RTX 4060'], 99990, {
        'Processor': 'AMD Ryzen 7 7840HS', 'RAM': '16GB DDR5', 'Storage': '1TB SSD', 'Display': '16.1" FHD 144Hz', 'Graphics': 'NVIDIA RTX 4060 8GB', 'Operating System': 'Windows 11 Home',
    }),
    ('Laptops', 'Lenovo', 'ThinkPad X1 Carbon Gen 12', ['16GB / 512GB', '32GB / 1TB'], 179990, {
        'Processor': 'Intel Core Ultra 7 155U', 'RAM': '32GB LPDDR5X', 'Storage': '1TB SSD', 'Display': '14.0" 2.8K OLED', 'Graphics': 'Intel Graphics', 'Operating System': 'Windows 11 Pro',
    }),
    ('Laptops', 'Lenovo', 'Legion Slim 5', ['RTX 4060', 'RTX 4070'], 129990, {
        'Processor': 'AMD Ryzen 7 7840HS', 'RAM': '16GB DDR5', 'Storage': '1TB NVMe SSD', 'Display': '16.0" WQXGA 165Hz', 'Graphics': 'NVIDIA RTX 4060 8GB', 'Operating System': 'Windows 11 Home',
    }),
    ('Laptops', 'ASUS', 'ROG Zephyrus G16', ['RTX 4060', 'RTX 4070'], 194990, {
        'Processor': 'Intel Core Ultra 9 185H', 'RAM': '32GB LPDDR5X', 'Storage': '1TB SSD', 'Display': '16.0" 2.5K OLED 240Hz', 'Graphics': 'NVIDIA RTX 4070 8GB', 'Operating System': 'Windows 11 Home',
    }),
    ('Laptops', 'ASUS', 'Zenbook 14 OLED', ['Ryzen 7 / 16GB', 'Core Ultra 7 / 16GB'], 99990, {
        'Processor': 'AMD Ryzen 7 8840HS', 'RAM': '16GB LPDDR5X', 'Storage': '1TB SSD', 'Display': '14.0" 3K OLED 120Hz', 'Graphics': 'Radeon 780M', 'Operating System': 'Windows 11 Home',
    }),
    ('Laptops', 'Acer', 'Predator Helios Neo 16', ['i7 / RTX 4050', 'i7 / RTX 4060'], 119990, {
        'Processor': 'Intel Core i7-14700HX', 'RAM': '16GB DDR5', 'Storage': '1TB SSD', 'Display': '16.0" WUXGA 165Hz', 'Graphics': 'NVIDIA RTX 4060 8GB', 'Operating System': 'Windows 11 Home',
    }),
    ('Laptops', 'Acer', 'Swift Go 14 OLED', ['Ultra 5 / 512GB', 'Ultra 7 / 1TB'], 84990, {
        'Processor': 'Intel Core Ultra 5 125H', 'RAM': '16GB LPDDR5X', 'Storage': '512GB SSD', 'Display': '14.0" 2.8K OLED 90Hz', 'Graphics': 'Intel Arc', 'Operating System': 'Windows 11 Home',
    }),
    ('Laptops', 'Apple', 'MacBook Pro 14 M3 Pro', ['18GB / 512GB', '18GB / 1TB'], 199900, {
        'Processor': 'Apple M3 Pro', 'RAM': '18GB Unified', 'Storage': '512GB SSD', 'Display': '14.2" Liquid Retina XDR', 'Battery': '70Wh (18 hrs)', 'Operating System': 'macOS Sonoma',
    }),
    ('Laptops', 'Apple', 'MacBook Air 15 M3', ['16GB / 256GB', '16GB / 512GB'], 134900, {
        'Processor': 'Apple M3', 'RAM': '16GB Unified', 'Storage': '512GB SSD', 'Display': '15.3" Liquid Retina', 'Battery': '18 hrs', 'Operating System': 'macOS Sonoma',
    }),
    ('Laptops', 'MSI', 'Stealth 16 AI Studio', ['RTX 4060', 'RTX 4070'], 174990, {
        'Processor': 'Intel Core Ultra 7 155H', 'RAM': '32GB DDR5', 'Storage': '1TB SSD', 'Display': '16.0" QHD+ 240Hz', 'Graphics': 'RTX 4070 8GB', 'Operating System': 'Windows 11 Pro',
    }),
    ('Laptops', 'MSI', 'Katana 15 B13V', ['i7 / RTX 4050', 'i7 / RTX 4060'], 104990, {
        'Processor': 'Intel Core i7-13620H', 'RAM': '16GB DDR5', 'Storage': '1TB SSD', 'Display': '15.6" FHD 144Hz', 'Graphics': 'RTX 4060 8GB', 'Operating System': 'Windows 11 Home',
    }),
    ('Laptops', 'Razer', 'Blade 15 Advanced', ['RTX 4060', 'RTX 4070'], 229990, {
        'Processor': 'Intel Core i7-13800H', 'RAM': '16GB DDR5', 'Storage': '1TB SSD', 'Display': '15.6" QHD 240Hz', 'Graphics': 'RTX 4070 8GB', 'Operating System': 'Windows 11 Home',
    }),
    ('Laptops', 'Razer', 'Blade 14 OLED', ['RTX 4060', 'RTX 4070'], 214990, {
        'Processor': 'AMD Ryzen 9 8945HS', 'RAM': '32GB DDR5', 'Storage': '1TB SSD', 'Display': '14.0" QHD+ 240Hz', 'Graphics': 'RTX 4070 8GB', 'Operating System': 'Windows 11 Home',
    }),
    ('Laptops', 'Samsung', 'Galaxy Book4 Pro', ['14-inch', '16-inch'], 131990, {
        'Processor': 'Intel Core Ultra 7 155H', 'RAM': '16GB LPDDR5X', 'Storage': '512GB SSD', 'Display': 'Dynamic AMOLED 2X 120Hz', 'Graphics': 'Intel Arc', 'Operating System': 'Windows 11 Home',
    }),
    ('Laptops', 'Microsoft', 'Surface Laptop 6 Studio', ['16GB / 512GB', '32GB / 1TB'], 149990, {
        'Processor': 'Intel Core Ultra 7 165H', 'RAM': '16GB LPDDR5X', 'Storage': '512GB SSD', 'Display': '13.8" PixelSense Touch 120Hz', 'Battery': 'Up to 18 hrs', 'Operating System': 'Windows 11 Pro',
    }),

    # 4. TABLETS (28 products across 6 brands)
    ('Tablets', 'Apple iPad', 'iPad Pro 11 M4', ['256GB Wi-Fi', '512GB Wi-Fi', '256GB 5G'], 99900, {
        'Processor': 'Apple M4', 'RAM': '8GB', 'Display': '11" Ultra Retina XDR Tandem OLED', 'Battery': '31.29Wh', 'Operating System': 'iPadOS 17',
    }),
    ('Tablets', 'Apple iPad', 'iPad Air 11 M2', ['128GB Wi-Fi', '256GB Wi-Fi', '128GB 5G'], 59900, {
        'Processor': 'Apple M2', 'RAM': '8GB', 'Display': '11" Liquid Retina IPS', 'Battery': '10 hrs', 'Operating System': 'iPadOS 17',
    }),
    ('Tablets', 'Apple iPad', 'iPad 10th Gen', ['64GB Wi-Fi', '256GB Wi-Fi'], 34900, {
        'Processor': 'Apple A14 Bionic', 'RAM': '4GB', 'Display': '10.9" Liquid Retina', 'Battery': '10 hrs', 'Operating System': 'iPadOS 17',
    }),
    ('Tablets', 'Samsung Galaxy Tab', 'Galaxy Tab S9 Ultra', ['256GB Wi-Fi', '512GB 5G'], 108999, {
        'Processor': 'Snapdragon 8 Gen 2', 'RAM': '12GB', 'Display': '14.6" Dynamic AMOLED 2X 120Hz', 'Battery': '11200mAh', 'Operating System': 'Android 14',
    }),
    ('Tablets', 'Samsung Galaxy Tab', 'Galaxy Tab S9 FE', ['128GB Wi-Fi', '128GB 5G', '256GB Wi-Fi'], 36999, {
        'Processor': 'Exynos 1380', 'RAM': '6GB', 'Display': '10.9" 90Hz IPS', 'Battery': '8000mAh', 'Operating System': 'Android 14',
    }),
    ('Tablets', 'Lenovo', 'Tab P12 Pro OLED', ['256GB Wi-Fi', '256GB 5G'], 62990, {
        'Processor': 'Snapdragon 870', 'RAM': '8GB', 'Display': '12.6" 2K AMOLED 120Hz', 'Battery': '10200mAh', 'Operating System': 'Android 13',
    }),
    ('Tablets', 'Lenovo', 'Tab M11 with Pen', ['128GB Wi-Fi', '128GB LTE'], 17999, {
        'Processor': 'MediaTek Helio G88', 'RAM': '8GB', 'Display': '11" FHD 90Hz', 'Battery': '7040mAh', 'Operating System': 'Android 13',
    }),
    ('Tablets', 'Xiaomi', 'Xiaomi Pad 6', ['128GB', '256GB'], 26999, {
        'Processor': 'Snapdragon 870', 'RAM': '8GB', 'Display': '11" 2.8K 144Hz IPS', 'Battery': '8840mAh', 'Operating System': 'HyperOS',
    }),
    ('Tablets', 'Xiaomi', 'Redmi Pad Pro 5G', ['128GB', '256GB'], 24999, {
        'Processor': 'Snapdragon 7s Gen 2', 'RAM': '8GB', 'Display': '12.1" 2.5K 120Hz', 'Battery': '10000mAh', 'Operating System': 'HyperOS',
    }),
    ('Tablets', 'OnePlus', 'OnePlus Pad 2', ['128GB', '256GB'], 39999, {
        'Processor': 'Snapdragon 8 Gen 3', 'RAM': '8GB', 'Display': '12.1" 3K 144Hz', 'Battery': '9510mAh', 'Operating System': 'OxygenOS 14',
    }),
    ('Tablets', 'OnePlus', 'OnePlus Pad Go', ['128GB Wi-Fi', '128GB LTE'], 19999, {
        'Processor': 'Helio G99', 'RAM': '8GB', 'Display': '11.35" 2.4K 90Hz', 'Battery': '8000mAh', 'Operating System': 'OxygenOS 13.2',
    }),
    ('Tablets', 'Huawei', 'MatePad Pro 13.2', ['256GB', '512GB'], 84990, {
        'Processor': 'Kirin 9000W', 'RAM': '12GB', 'Display': '13.2" Flexible OLED 144Hz', 'Battery': '10100mAh', 'Operating System': 'HarmonyOS 4',
    }),

    # 5. ACCESSORIES (36 products across 9 brands)
    ('Accessories', 'JBL', 'Flip 6 Portable Speaker', ['Black', 'Blue'], 11999, {
        'Battery': '12 hrs', 'Connectivity': 'Bluetooth 5.1, IP67 Waterproof, 30W',
    }),
    ('Accessories', 'JBL', 'Tune 770NC Wireless ANC', ['Black', 'Blue'], 7999, {
        'Battery': '70 hrs', 'Connectivity': 'Bluetooth 5.3, Adaptive ANC',
    }),
    ('Accessories', 'boAt', 'Airdopes 141 ANC', ['Black', 'White'], 1999, {
        'Battery': '42 hrs Total', 'Connectivity': 'Bluetooth 5.3, 32dB ANC, ENx',
    }),
    ('Accessories', 'boAt', 'Stone 1200 14W Speaker', ['Black', 'Blue'], 3999, {
        'Battery': '9 hrs', 'Connectivity': 'Bluetooth 5.0, IPX7, RGB LEDs',
    }),
    ('Accessories', 'Sony', 'WH-1000XM5 ANC Headphones', ['Black', 'Silver'], 34990, {
        'Processor': 'V1 + QN1', 'Battery': '30 hrs', 'Connectivity': 'Bluetooth 5.2, LDAC, Multipoint',
    }),
    ('Accessories', 'Sony', 'WF-1000XM5 Earbuds', ['Black', 'Silver'], 24990, {
        'Processor': 'Integrated V2', 'Battery': '24 hrs', 'Connectivity': 'Bluetooth 5.3, LDAC',
    }),
    ('Accessories', 'Logitech', 'MX Master 3S Wireless Mouse', ['Graphite', 'Pale Gray'], 9995, {
        'Battery': '70 days', 'Connectivity': 'Logi Bolt, Bluetooth, 8000 DPI',
    }),
    ('Accessories', 'Logitech', 'MX Mechanical Keyboard', ['Tactile Quiet', 'Linear'], 16995, {
        'Battery': '15 days backlit', 'Connectivity': 'Logi Bolt, Bluetooth LE',
    }),
    ('Accessories', 'Anker', 'Prime 27650mAh 250W Power Bank', ['Black', 'Space Gray'], 14999, {
        'Battery': '27650mAh (99.54Wh)', 'Connectivity': '2x USB-C PD 140W, 1x USB-A',
    }),
    ('Accessories', 'Anker', 'Soundcore Space One ANC', ['Black', 'Blue'], 8999, {
        'Battery': '40 hrs (ANC)', 'Connectivity': 'Bluetooth 5.3, LDAC',
    }),
    ('Accessories', 'Noise', 'Buds VS104 Max ANC', ['Jet Black', 'Silver'], 1799, {
        'Battery': '45 hrs Total', 'Connectivity': 'Bluetooth 5.3, Instacharge',
    }),
    ('Accessories', 'Noise', 'Two Wireless Over-Ear', ['Bold Black', 'Calm White'], 1999, {
        'Battery': '50 hrs', 'Connectivity': 'Bluetooth 5.3, Dual Pairing',
    }),
    ('Accessories', 'Zebronics', 'Zeb-Transformer Mechanical Kit', ['Black', 'White'], 1899, {
        'Connectivity': 'USB Wired, Multicolor LED, Aluminum Body',
    }),
    ('Accessories', 'Zebronics', 'Juke Bar 9550 Pro Dolby 5.2', ['Black'], 16999, {
        'Connectivity': 'HDMI eARC, Optical, Bluetooth 5.3, 625W',
    }),
    ('Accessories', 'Portronics', 'Konnect Spydr 31 3-in-1 Cable', ['Black'], 399, {
        'Connectivity': 'USB-C, Lightning, Micro USB 3A Fast Charge',
    }),
    ('Accessories', 'Portronics', 'Beem 440 Smart LED Projector', ['White'], 8999, {
        'Display': '720p HD 2000 Lumens', 'Connectivity': 'HDMI, USB, Wi-Fi, Android OS',
    }),
    ('Accessories', 'Apple', 'AirPods Pro (2nd Gen USB-C)', ['White'], 24900, {
        'Processor': 'Apple H2', 'Battery': '30 hrs with Case', 'Connectivity': 'Bluetooth 5.3, MagSafe USB-C',
    }),
    ('Accessories', 'Apple', 'MagSafe Charger (1m)', ['White'], 4500, {
        'Connectivity': '15W Wireless Qi2 / MagSafe USB-C',
    }),
    ('Accessories', 'JBL', 'Charge 5 Portable Speaker', ['Black', 'Red'], 15999, {
        'Battery': '20 hrs (7500mAh)', 'Connectivity': 'Bluetooth 5.1, IP67',
    }),
    ('Accessories', 'Logitech', 'G Pro X Superlight 2 Mouse', ['Black', 'White'], 14995, {
        'Battery': '95 hrs', 'Connectivity': 'Lightspeed Wireless 2000Hz, HERO 2 32K',
    }),

    # 6. SMARTWATCHES (30 products across 10 brands)
    ('Smartwatches', 'Apple', 'Watch Series 9 GPS', ['41mm', '45mm'], 41900, {
        'Processor': 'Apple S9 SiP', 'Display': 'Always-On Retina OLED', 'Battery': '18 hrs', 'Operating System': 'watchOS 10',
    }),
    ('Smartwatches', 'Apple', 'Watch Ultra 2 GPS + Cellular', ['49mm Titanium'], 89900, {
        'Processor': 'Apple S9 SiP', 'Display': '49mm 3000 nits OLED', 'Battery': '36 hrs', 'Operating System': 'watchOS 10',
    }),
    ('Smartwatches', 'Samsung', 'Galaxy Watch 6 Classic', ['43mm', '47mm'], 36999, {
        'Processor': 'Exynos W930', 'Display': 'Super AMOLED Sapphire', 'Battery': '425mAh', 'Operating System': 'Wear OS 4',
    }),
    ('Smartwatches', 'Samsung', 'Galaxy Watch 6 Bluetooth', ['40mm', '44mm'], 29999, {
        'Processor': 'Exynos W930', 'Display': 'Super AMOLED', 'Battery': '425mAh', 'Operating System': 'Wear OS 4',
    }),
    ('Smartwatches', 'Garmin', 'Forerunner 265 AMOLED', ['42mm', '46mm'], 50490, {
        'Display': '1.3" AMOLED', 'Battery': 'Up to 13 days', 'Connectivity': 'Multi-band GPS, ANT+, Bluetooth',
    }),
    ('Smartwatches', 'Garmin', 'Fenix 7 Pro Solar', ['47mm'], 89990, {
        'Display': '1.3" Power Glass Solar', 'Battery': 'Up to 22 days', 'Connectivity': 'Multi-band GPS, 10 ATM',
    }),
    ('Smartwatches', 'Amazfit', 'GTR 4 AMOLED GPS', ['Black', 'Brown'], 16999, {
        'Display': '1.43" AMOLED', 'Battery': '14 days', 'Operating System': 'Zepp OS 2.0',
    }),
    ('Smartwatches', 'Amazfit', 'T-Rex Ultra Rugged', ['Black'], 39999, {
        'Display': '1.39" AMOLED 1000 nits', 'Battery': '20 days', 'Connectivity': 'Dual-Band GPS, 10 ATM',
    }),
    ('Smartwatches', 'Noise', 'ColorFit Ultra 3', ['Jet Black', 'Metal Strap'], 4499, {
        'Display': '1.96" AMOLED', 'Battery': '7 days', 'Connectivity': 'Bluetooth 5.3 Calling',
    }),
    ('Smartwatches', 'Noise', 'ColorFit Pro 5 Max', ['Jet Black', 'Space Blue'], 4999, {
        'Display': '1.96" AMOLED', 'Battery': '7 days', 'Connectivity': 'BT Calling, VO2 Max',
    }),
    ('Smartwatches', 'boAt', 'Lunar Peak AMOLED', ['Black', 'Silver'], 2999, {
        'Display': '1.45" AMOLED Always-On', 'Battery': '7 days', 'Connectivity': 'BT Calling, IP67',
    }),
    ('Smartwatches', 'boAt', 'Wave Sigma 3', ['Black', 'Blue'], 1799, {
        'Display': '2.01" HD Display', 'Battery': '7 days', 'Connectivity': 'BT Calling, Turn-by-Turn Nav',
    }),
    ('Smartwatches', 'Fitbit', 'Charge 6 Fitness Tracker', ['Obsidian', 'Porcelain'], 14999, {
        'Display': 'AMOLED Color Touch', 'Battery': '7 days', 'Connectivity': 'Built-in GPS, Google Maps/Wallet',
    }),
    ('Smartwatches', 'Fitbit', 'Versa 4 Smart Fitness', ['Black', 'Pink Sand'], 20499, {
        'Display': '1.58" AMOLED', 'Battery': '6+ days', 'Connectivity': 'GPS, 40+ Exercise Modes',
    }),
    ('Smartwatches', 'Huawei', 'Watch GT 4 46mm', ['Black', 'Green'], 19999, {
        'Display': '1.43" AMOLED', 'Battery': '14 days', 'Operating System': 'HarmonyOS 4.0',
    }),
    ('Smartwatches', 'OnePlus', 'Watch 2 Wear OS', ['Black Steel', 'Radiant Steel'], 24999, {
        'Processor': 'Snapdragon W5 + BES2700', 'Display': '1.43" AMOLED Sapphire', 'Battery': '100 hrs', 'Operating System': 'Wear OS 4',
    }),
    ('Smartwatches', 'Redmi', 'Watch 4 AMOLED', ['Obsidian Black', 'Silver Gray'], 5499, {
        'Display': '1.97" AMOLED 60Hz', 'Battery': '20 days', 'Operating System': 'HyperOS',
    }),
]


def main():
    rows = []
    counter = 1
    for cat, brand, model_base, variants, base_price, specs in CATALOG_BLUEPRINTS:
        for v_idx, variant in enumerate(variants):
            product_name = f'{model_base} ({variant})'
            slug = slugify(f'{brand}-{product_name}')
            orig_price = base_price + (v_idx * int(base_price * 0.12))
            discount_pct = 8 + ((counter * 3) % 15)
            sale_price = int(round(orig_price * (100 - discount_pct) / 100))
            stock = 5 + ((counter * 7) % 45)
            availability = 'In Stock' if stock > 0 else 'Out of Stock'
            rating = round(4.0 + ((counter % 10) * 0.09), 2)
            review_count = 12 + ((counter * 11) % 240)
            model_number = f'TZ-{cat[:3].upper()}-{counter:03d}'
            image_filename = f'{slug}.png'

            product_specs = dict(specs)
            product_specs['Variant'] = variant
            product_specs['Model Number'] = model_number

            description = (
                f'{brand} {product_name} (Model: {model_number}). '
                f'Demonstration catalog entry for TECHZONE {cat}. '
                f'Displayed INR prices and availability are sample demonstration data, not live retailer prices.'
            )

            rows.append({
                'product_name': product_name,
                'brand': brand,
                'category': cat,
                'model_number': model_number,
                'slug': slug,
                'description': description,
                'price': f'{sale_price:.2f}',
                'original_price': f'{orig_price:.2f}',
                'discount_percentage': str(discount_pct),
                'stock_quantity': str(stock),
                'availability': availability,
                'rating': f'{rating:.2f}',
                'review_count': str(review_count),
                'image_url': '',
                'image_filename': image_filename,
                'image_path': f'products/{image_filename}',
                'specifications': json.dumps(product_specs),
            })
            counter += 1

    fieldnames = [
        'product_name',
        'brand',
        'category',
        'model_number',
        'slug',
        'description',
        'price',
        'original_price',
        'discount_percentage',
        'stock_quantity',
        'availability',
        'rating',
        'review_count',
        'image_url',
        'image_filename',
        'image_path',
        'specifications',
    ]

    with open(CSV_PATH, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f'Generated {len(rows)} products in {CSV_PATH}')


if __name__ == '__main__':
    main()
