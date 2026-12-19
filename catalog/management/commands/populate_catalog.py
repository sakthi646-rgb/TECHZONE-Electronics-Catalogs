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
    ProductImage,
    ProductSpecification,
)


CATEGORIES = [
    ('Smartphones', 'bi-phone', 'Flagship and 5G smartphones with advanced camera and OLED displays.'),
    ('Laptops', 'bi-laptop', 'Ultrabooks, creator workstations, and high-refresh gaming laptops.'),
    ('Desktop Computers', 'bi-pc-display', 'All-in-one desktops, mini PCs, and performance towers.'),
    ('Tablets', 'bi-tablet', 'Portable tablets for digital illustration, media, and productivity.'),
    ('Smart TVs', 'bi-tv', '4K OLED, QLED, and Mini-LED smart televisions with HDR.'),
    ('Smartwatches', 'bi-smartwatch', 'Fitness trackers, GPS sports watches, and LTE smartwatches.'),
    ('Headphones', 'bi-headphones', 'Wireless ANC over-ear headphones and true wireless earbuds.'),
    ('Speakers', 'bi-speaker', 'Portable Bluetooth speakers, soundbars, and smart speakers.'),
    ('Cameras', 'bi-camera', 'Full-frame mirrorless cameras, APS-C bodies, and 4K webcams.'),
    ('Gaming Consoles', 'bi-controller', 'Next-gen home and handheld gaming consoles.'),
    ('Computer Accessories', 'bi-keyboard', 'Mechanical keyboards, ergonomic mice, and USB-C docks.'),
    ('Computer Components', 'bi-motherboard', 'Graphics cards, processors, motherboards, and power supplies.'),
    ('Printers', 'bi-printer', 'Wireless ink tank, laser, and all-in-one office printers.'),
    ('Networking Devices', 'bi-router', 'Wi-Fi 6E/7 mesh systems, dual-band routers, and switches.'),
    ('Storage Devices', 'bi-device-ssd', 'External NVMe SSDs, internal M.2 drives, and portable HDDs.'),
]

BRANDS = [
    ('Apple', 'https://www.apple.com', 'Consumer electronics, Apple Silicon, and ecosystem devices.'),
    ('Samsung', 'https://www.samsung.com', 'Smartphones, OLED TVs, tablets, and SSD storage.'),
    ('Xiaomi', 'https://www.mi.com', 'Smartphones, smart TVs, and connected home electronics.'),
    ('OnePlus', 'https://www.oneplus.com', 'Fast-charging flagship smartphones, tablets, and audio.'),
    ('Google', 'https://store.google.com', 'Pixel smartphones, tablets, and smart wearables.'),
    ('Vivo', 'https://www.vivo.com', 'Imaging-focused smartphones and audio devices.'),
    ('Oppo', 'https://www.oppo.com', 'Flagship camera phones and wireless audio.'),
    ('Realme', 'https://www.realme.com', 'Performance-driven smartphones and accessories.'),
    ('Dell', 'https://www.dell.com', 'XPS, Inspiron, Alienware PCs, and UltraSharp displays.'),
    ('HP', 'https://www.hp.com', 'Spectre, Pavilion, Omen PCs, and LaserJet/Smart Tank printers.'),
    ('Lenovo', 'https://www.lenovo.com', 'ThinkPad, Yoga, Legion laptops, and Android tablets.'),
    ('ASUS', 'https://www.asus.com', 'ROG gaming laptops, Zenbooks, motherboards, and routers.'),
    ('Acer', 'https://www.acer.com', 'Predator, Swift, and Nitro laptops and monitors.'),
    ('MSI', 'https://www.msi.com', 'Gaming laptops, GPUs, motherboards, and desktops.'),
    ('Sony', 'https://www.sony.com', 'Alpha mirrorless cameras, PlayStation, and WH-1000X audio.'),
    ('LG', 'https://www.lg.com', 'OLED evo TVs, Gram laptops, and UltraGear displays.'),
    ('JBL', 'https://www.jbl.com', 'Portable Bluetooth speakers, soundbars, and headphones.'),
    ('Logitech', 'https://www.logitech.com', 'MX peripherals, gaming mice, keyboards, and webcams.'),
    ('Canon', 'https://www.canon.com', 'EOS R mirrorless cameras and PIXMA printers.'),
    ('Nikon', 'https://www.nikon.com', 'Z-series full-frame and APS-C mirrorless cameras.'),
    ('Microsoft', 'https://www.microsoft.com', 'Surface laptops, Xbox consoles, and accessories.'),
]

# 55 products distributed across all 15 categories and 21 brands
# (name, category, brand, model_no, sku, price_inr, discount_inr, stock, featured, specs_dict)
PRODUCTS = [
    # Smartphones (6)
    ('iPhone 15 Pro Max 256GB', 'Smartphones', 'Apple', 'A3106', 'TZ-APL-IP15PM', 159900, 149900, 18, True, {
        'Processor': 'Apple A17 Pro (3nm)', 'RAM': '8GB', 'Storage': '256GB NVMe',
        'Display': '6.7" Super Retina XDR 120Hz', 'Battery': '4441mAh', 'Operating System': 'iOS 17',
    }),
    ('Galaxy S24 Ultra 5G', 'Smartphones', 'Samsung', 'SM-S928B', 'TZ-SAM-S24U', 129999, 119999, 22, True, {
        'Processor': 'Snapdragon 8 Gen 3', 'RAM': '12GB', 'Storage': '256GB UFS 4.0',
        'Display': '6.8" Dynamic AMOLED 2X 120Hz', 'Battery': '5000mAh', 'Operating System': 'Android 14',
    }),
    ('Pixel 8 Pro 5G', 'Smartphones', 'Google', 'GC3VE', 'TZ-GGL-PX8P', 106999, 94999, 14, False, {
        'Processor': 'Google Tensor G3', 'RAM': '12GB', 'Storage': '128GB UFS 3.1',
        'Display': '6.7" Super Actua LTPO OLED', 'Battery': '5050mAh', 'Operating System': 'Android 14',
    }),
    ('OnePlus 12 5G', 'Smartphones', 'OnePlus', 'CPH2573', 'TZ-OPL-OP12', 64999, 59999, 30, True, {
        'Processor': 'Snapdragon 8 Gen 3', 'RAM': '12GB', 'Storage': '256GB UFS 4.0',
        'Display': '6.82" 2K ProXDR AMOLED 120Hz', 'Battery': '5400mAh (100W)', 'Operating System': 'OxygenOS 14',
    }),
    ('Xiaomi 14 Ultra', 'Smartphones', 'Xiaomi', '24030PN60G', 'TZ-XIA-14U', 99999, 89999, 10, False, {
        'Processor': 'Snapdragon 8 Gen 3', 'RAM': '16GB', 'Storage': '512GB UFS 4.0',
        'Display': '6.73" WQHD+ AMOLED 120Hz', 'Battery': '5000mAh (90W)', 'Operating System': 'HyperOS',
    }),
    ('Vivo X100 Pro 5G', 'Smartphones', 'Vivo', 'V2324', 'TZ-VIV-X100P', 89999, 84999, 12, False, {
        'Processor': 'MediaTek Dimensity 9300', 'RAM': '16GB', 'Storage': '512GB UFS 4.0',
        'Display': '6.78" LTPO AMOLED 120Hz', 'Battery': '5400mAh', 'Operating System': 'Funtouch OS 14',
    }),

    # Laptops (6)
    ('MacBook Pro 14 M3 Pro', 'Laptops', 'Apple', 'MRX33HN/A', 'TZ-APL-MBP14', 199900, 184900, 12, True, {
        'Processor': 'Apple M3 Pro (11-core)', 'RAM': '18GB Unified', 'Storage': '512GB SSD',
        'Display': '14.2" Liquid Retina XDR 120Hz', 'Graphics': '14-core GPU', 'Battery': '70Wh (18 hrs)', 'Operating System': 'macOS Sonoma',
    }),
    ('XPS 15 9530 OLED', 'Laptops', 'Dell', 'XPS9530-I7', 'TZ-DEL-XPS15', 189990, 169990, 9, True, {
        'Processor': 'Intel Core i7-13700H', 'RAM': '16GB DDR5', 'Storage': '1TB PCIe 4.0 SSD',
        'Display': '15.6" 3.5K OLED Touch', 'Graphics': 'NVIDIA RTX 4060 8GB', 'Battery': '86Wh', 'Operating System': 'Windows 11 Pro',
    }),
    ('Spectre x360 14', 'Laptops', 'HP', '14-eu0000', 'TZ-HP-SPEC14', 154999, 139999, 11, False, {
        'Processor': 'Intel Core Ultra 7 155H', 'RAM': '32GB LPDDR5X', 'Storage': '1TB SSD',
        'Display': '14.0" 2.8K OLED 120Hz', 'Graphics': 'Intel Arc Graphics', 'Battery': '68Wh', 'Operating System': 'Windows 11 Home',
    }),
    ('ThinkPad X1 Carbon Gen 12', 'Laptops', 'Lenovo', '21KC001', 'TZ-LEN-X1G12', 179990, 164990, 8, False, {
        'Processor': 'Intel Core Ultra 7 155U', 'RAM': '32GB LPDDR5X', 'Storage': '1TB Gen4 SSD',
        'Display': '14.0" 2.8K OLED', 'Graphics': 'Intel Graphics', 'Battery': '57Wh', 'Operating System': 'Windows 11 Pro',
    }),
    ('ROG Zephyrus G16', 'Laptops', 'ASUS', 'GU605MV', 'TZ-ASU-ZEPG16', 209990, 189990, 7, True, {
        'Processor': 'Intel Core Ultra 9 185H', 'RAM': '32GB LPDDR5X', 'Storage': '1TB SSD',
        'Display': '16.0" 2.5K OLED 240Hz', 'Graphics': 'NVIDIA RTX 4070 8GB', 'Battery': '90Wh', 'Operating System': 'Windows 11 Home',
    }),
    ('Swift Go 14 OLED', 'Laptops', 'Acer', 'SFG14-72', 'TZ-ACE-SWG14', 84990, 74990, 20, False, {
        'Processor': 'Intel Core Ultra 5 125H', 'RAM': '16GB LPDDR5X', 'Storage': '512GB SSD',
        'Display': '14.0" 2.8K OLED 90Hz', 'Graphics': 'Intel Arc', 'Battery': '65Wh', 'Operating System': 'Windows 11 Home',
    }),

    # Desktop Computers (3)
    ('Mac Studio M2 Max', 'Desktop Computers', 'Apple', 'MQH73HN/A', 'TZ-APL-MSTUD', 209900, 198900, 6, False, {
        'Processor': 'Apple M2 Max (12-core)', 'RAM': '32GB Unified', 'Storage': '512GB SSD',
        'Graphics': '30-core GPU', 'Operating System': 'macOS',
    }),
    ('OptiPlex 7010 Micro Tower', 'Desktop Computers', 'Dell', 'OP7010-MT', 'TZ-DEL-OP7010', 68990, 61990, 15, False, {
        'Processor': 'Intel Core i5-13500', 'RAM': '16GB DDR4', 'Storage': '512GB NVMe SSD',
        'Graphics': 'Intel UHD 770', 'Operating System': 'Windows 11 Pro',
    }),
    ('MPG Infinite X2 Gaming PC', 'Desktop Computers', 'MSI', 'IX2-14NUF', 'TZ-MSI-INFX2', 224990, 204990, 4, False, {
        'Processor': 'Intel Core i7-14700KF', 'RAM': '32GB DDR5', 'Storage': '2TB NVMe SSD',
        'Graphics': 'NVIDIA RTX 4070 Ti Super 16GB', 'Operating System': 'Windows 11 Home',
    }),

    # Tablets (4)
    ('iPad Pro 11 M4', 'Tablets', 'Apple', 'MVV83HN/A', 'TZ-APL-IPPM4', 99900, 94900, 14, True, {
        'Processor': 'Apple M4', 'RAM': '8GB', 'Storage': '256GB',
        'Display': '11" Tandem OLED 120Hz', 'Battery': '31.29Wh', 'Operating System': 'iPadOS 17',
    }),
    ('Galaxy Tab S9 Ultra', 'Tablets', 'Samsung', 'SM-X910', 'TZ-SAM-TABS9U', 108999, 96999, 9, False, {
        'Processor': 'Snapdragon 8 Gen 2', 'RAM': '12GB', 'Storage': '256GB',
        'Display': '14.6" Dynamic AMOLED 2X 120Hz', 'Battery': '11200mAh', 'Operating System': 'Android 14',
    }),
    ('OnePlus Pad 2', 'Tablets', 'OnePlus', 'OPD2403', 'TZ-OPL-PAD2', 39999, 36999, 25, False, {
        'Processor': 'Snapdragon 8 Gen 3', 'RAM': '8GB', 'Storage': '128GB',
        'Display': '12.1" 3K 144Hz LCD', 'Battery': '9510mAh', 'Operating System': 'OxygenOS 14',
    }),
    ('Surface Pro 11 Copilot+ PC', 'Tablets', 'Microsoft', 'ZIA-00018', 'TZ-MSF-SP11', 116990, 109990, 8, False, {
        'Processor': 'Snapdragon X Plus', 'RAM': '16GB LPDDR5X', 'Storage': '256GB SSD',
        'Display': '13" PixelSense Flow 120Hz', 'Battery': 'Up to 14 hrs', 'Operating System': 'Windows 11 Home',
    }),

    # Smart TVs (3)
    ('OLED C4 55-inch 4K Smart TV', 'Smart TVs', 'LG', 'OLED55C4PSA', 'TZ-LG-C455', 149990, 134990, 7, True, {
        'Processor': 'alpha 9 AI Processor 4K Gen7', 'Display': '55" 4K OLED evo 120Hz',
        'Operating System': 'webOS 24', 'Connectivity': '4x HDMI 2.1, Wi-Fi 6',
    }),
    ('Bravia XR A80L 55" 4K OLED', 'Smart TVs', 'Sony', 'XR-55A80L', 'TZ-SON-A80L55', 164990, 148990, 5, False, {
        'Processor': 'Cognitive Processor XR', 'Display': '55" 4K OLED 120Hz',
        'Operating System': 'Google TV', 'Connectivity': '2x HDMI 2.1, eARC',
    }),
    ('Smart TV X Pro 55" 4K', 'Smart TVs', 'Xiaomi', 'L55M8-A2IN', 'TZ-XIA-TV55', 49999, 43999, 19, False, {
        'Processor': 'Quad-core A55', 'RAM': '2GB', 'Storage': '16GB',
        'Display': '55" 4K Dolby Vision IQ', 'Operating System': 'Google TV',
    }),

    # Smartwatches (3)
    ('Apple Watch Series 9 GPS 45mm', 'Smartwatches', 'Apple', 'MR993HN/A', 'TZ-APL-AWS9', 44900, 41900, 26, False, {
        'Processor': 'Apple S9 SiP', 'Storage': '64GB', 'Display': '45mm Always-On Retina OLED',
        'Battery': 'Up to 18 hrs', 'Operating System': 'watchOS 10',
    }),
    ('Galaxy Watch 6 Classic 47mm', 'Smartwatches', 'Samsung', 'SM-R960', 'TZ-SAM-GW6C', 39999, 32999, 20, False, {
        'Processor': 'Exynos W930', 'RAM': '2GB', 'Storage': '16GB',
        'Display': '1.5" Super AMOLED Sapphire', 'Battery': '425mAh', 'Operating System': 'Wear OS 4',
    }),
    ('Pixel Watch 2 Wi-Fi', 'Smartwatches', 'Google', 'G4TSL', 'TZ-GGL-PW2', 39900, 34900, 14, False, {
        'Processor': 'Qualcomm SW5100', 'RAM': '2GB', 'Storage': '32GB',
        'Display': '1.2" AMOLED 1000 nits', 'Battery': '306mAh (24 hrs)', 'Operating System': 'Wear OS 4',
    }),

    # Headphones (4)
    ('WH-1000XM5 Wireless ANC', 'Headphones', 'Sony', 'WH1000XM5/B', 'TZ-SON-XM5', 34990, 27990, 28, True, {
        'Processor': 'Integrated V1 + QN1', 'Battery': 'Up to 30 hrs (ANC)',
        'Connectivity': 'Bluetooth 5.2, LDAC, Multipoint',
    }),
    ('AirPods Pro (2nd Gen USB-C)', 'Headphones', 'Apple', 'MTJV3HN/A', 'TZ-APL-APP2', 24900, 21900, 40, False, {
        'Processor': 'Apple H2 Chip', 'Battery': '30 hrs with MagSafe Case',
        'Connectivity': 'Bluetooth 5.3, USB-C',
    }),
    ('Enco Air3 Pro ANC Earbuds', 'Headphones', 'Oppo', 'ETE31', 'TZ-OPP-EA3P', 5999, 4499, 45, False, {
        'Battery': '30 hrs Total', 'Connectivity': 'Bluetooth 5.3, LDAC, 49dB ANC',
    }),
    ('Buds Air 5 Pro', 'Headphones', 'Realme', 'RMA2120', 'TZ-RLM-BA5P', 5499, 4299, 38, False, {
        'Battery': '40 hrs Total', 'Connectivity': 'Bluetooth 5.3, 50dB ANC',
    }),

    # Speakers (3)
    ('Flip 6 Portable Bluetooth Speaker', 'Speakers', 'JBL', 'JBLFLIP6BLK', 'TZ-JBL-FLIP6', 11999, 9499, 35, False, {
        'Battery': 'Up to 12 hrs', 'Connectivity': 'Bluetooth 5.1, IP67 Waterproof, 30W RMS',
    }),
    ('Charge 5 Wi-Fi & Bluetooth', 'Speakers', 'JBL', 'JBLCHARGE5WIFI', 'TZ-JBL-CHG5W', 24999, 20999, 16, False, {
        'Battery': 'Up to 20 hrs (7500mAh)', 'Connectivity': 'Wi-Fi, AirPlay, Bluetooth 5.3, IP67',
    }),
    ('SRS-XE300 X-Series Speaker', 'Speakers', 'Sony', 'SRSXE300B', 'TZ-SON-XE300', 19990, 14990, 18, False, {
        'Battery': 'Up to 24 hrs', 'Connectivity': 'Bluetooth 5.2, IP67',
    }),

    # Cameras (4)
    ('Alpha 7 IV Mirrorless Body', 'Cameras', 'Sony', 'ILCE-7M4', 'TZ-SON-A7M4', 242990, 219990, 6, True, {
        'Processor': 'BIONZ XR', 'Display': '3.0" Vari-Angle Touch LCD',
        'Graphics': '33MP Full-Frame Exmor R CMOS', 'Battery': 'NP-FZ100 (580 shots)',
    }),
    ('EOS R6 Mark II Body', 'Cameras', 'Canon', '5666C002', 'TZ-CAN-R6M2', 215995, 194995, 5, False, {
        'Processor': 'DIGIC X', 'Display': '3.0" Vari-Angle LCD',
        'Graphics': '24.2MP Full-Frame CMOS', 'Battery': 'LP-E6NH',
    }),
    ('Z6 II Mirrorless Body', 'Cameras', 'Nikon', '1659', 'TZ-NIK-Z6II', 164995, 149995, 7, False, {
        'Processor': 'Dual EXPEED 6', 'Display': '3.2" Tilting Touch LCD',
        'Graphics': '24.5MP Full-Frame BSI CMOS', 'Battery': 'EN-EL15c',
    }),
    ('MX Brio 4K Ultra HD Webcam', 'Cameras', 'Logitech', '960-001547', 'TZ-LOG-MXBRIO', 21995, 19495, 22, False, {
        'Processor': 'Sony STARVIS Sensor', 'Display': '4K 30fps / 1080p 60fps',
        'Connectivity': 'USB-C 3.0',
    }),

    # Gaming Consoles (3)
    ('PlayStation 5 Slim (Disc)', 'Gaming Consoles', 'Sony', 'CFI-2008A', 'TZ-SON-PS5S', 54990, 49990, 15, True, {
        'Processor': 'AMD Ryzen Zen 2 (8-core)', 'RAM': '16GB GDDR6', 'Storage': '1TB Custom NVMe SSD',
        'Graphics': 'AMD RDNA 2 (10.28 TFLOPS)', 'Operating System': 'PlayStation OS',
    }),
    ('Xbox Series X 1TB', 'Gaming Consoles', 'Microsoft', 'RRT-00022', 'TZ-MSF-XBSX', 55990, 48990, 12, False, {
        'Processor': 'AMD Zen 2 (8-core 3.8GHz)', 'RAM': '16GB GDDR6', 'Storage': '1TB NVMe SSD',
        'Graphics': '12 TFLOPS RDNA 2', 'Operating System': 'Xbox OS',
    }),
    ('ROG Ally Z1 Extreme', 'Gaming Consoles', 'ASUS', 'RC71L-NH001W', 'TZ-ASU-ALLYZ1E', 69990, 54990, 10, False, {
        'Processor': 'AMD Ryzen Z1 Extreme', 'RAM': '16GB LPDDR5', 'Storage': '512GB PCIe 4.0 SSD',
        'Display': '7.0" FHD 120Hz IPS', 'Battery': '40Wh', 'Operating System': 'Windows 11 Home',
    }),

    # Computer Accessories (4)
    ('MX Master 3S Wireless Mouse', 'Computer Accessories', 'Logitech', '910-006561', 'TZ-LOG-MXM3S', 9995, 8495, 42, True, {
        'Battery': '500mAh (70 days)', 'Connectivity': 'Logi Bolt USB, Bluetooth, 8000 DPI',
        'Operating System': 'Windows / macOS / Linux',
    }),
    ('MX Mechanical Wireless Keyboard', 'Computer Accessories', 'Logitech', '920-010760', 'TZ-LOG-MXMECH', 16995, 14495, 24, False, {
        'Battery': 'USB-C Rechargeable', 'Connectivity': 'Logi Bolt, Bluetooth Low Energy',
        'Operating System': 'Windows / macOS / Linux',
    }),
    ('Magic Keyboard with Touch ID', 'Computer Accessories', 'Apple', 'MK293HN/A', 'TZ-APL-MGKB', 14500, None, 18, False, {
        'Battery': '1 month+ per charge', 'Connectivity': 'Bluetooth, USB-C',
        'Operating System': 'macOS (Apple Silicon)',
    }),
    ('UltraSharp U2723QE 27" 4K Hub', 'Computer Accessories', 'Dell', 'U2723QE', 'TZ-DEL-U2723QE', 62990, 56990, 14, False, {
        'Display': '27" 4K IPS Black 60Hz', 'Connectivity': 'USB-C 90W PD, RJ45, HDMI, DP',
    }),

    # Computer Components (3)
    ('GeForce RTX 4070 Super Gaming X', 'Computer Components', 'MSI', 'RTX4070S-GX', 'TZ-MSI-4070S', 66990, 61990, 9, False, {
        'Graphics': 'NVIDIA GeForce RTX 4070 Super 12GB GDDR6X', 'Connectivity': '3x DP 1.4a, 1x HDMI 2.1a',
    }),
    ('ROG Strix B650E-F Gaming WiFi', 'Computer Components', 'ASUS', '90MB1BQ0', 'TZ-ASU-B650EF', 31990, 28990, 15, False, {
        'Processor': 'AMD AM5 Socket (Ryzen 7000/8000)', 'RAM': 'DDR5 up to 128GB',
        'Connectivity': 'PCIe 5.0, Wi-Fi 6E, 2.5G LAN',
    }),
    ('TUF Gaming 850W Gold PSU', 'Computer Components', 'ASUS', 'TUF-850G', 'TZ-ASU-PSU850', 13490, 11490, 20, False, {
        'Connectivity': '80+ Gold Fully Modular, ATX 3.0 PCIe 5.0',
    }),

    # Printers (3)
    ('Smart Tank 580 All-in-One WiFi', 'Printers', 'HP', '1F3Y2A', 'TZ-HP-ST580', 18499, 15999, 21, False, {
        'Connectivity': 'Wi-Fi, USB 2.0, Bluetooth LE', 'Operating System': 'Windows / macOS / Mobile',
    }),
    ('PIXMA G3010 Wireless Ink Tank', 'Printers', 'Canon', '2315C012', 'TZ-CAN-G3010', 16995, 14495, 18, False, {
        'Connectivity': 'Wi-Fi, USB 2.0, Print/Scan/Copy',
    }),
    ('LaserJet M111w Compact Mono', 'Printers', 'HP', '7MD68A', 'TZ-HP-M111W', 14999, 12999, 16, False, {
        'Connectivity': 'Wi-Fi, USB 2.0, 20 ppm Monochrome Laser',
    }),

    # Networking Devices (3)
    ('RT-AX86U Pro Dual-Band Wi-Fi 6', 'Networking Devices', 'ASUS', '90IG07W0', 'TZ-ASU-AX86UP', 24990, 21490, 12, False, {
        'Processor': '2.0GHz Quad-Core', 'Connectivity': 'AX5700 Wi-Fi 6, 2.5G Gaming Port',
    }),
    ('Archer AX73 AX5400 Router', 'Networking Devices', 'ASUS', 'AX5400-PRO', 'TZ-ASU-AX5400', 11990, 9990, 20, False, {
        'Connectivity': 'Wi-Fi 6 Dual-Band 5400Mbps, 4x Gigabit LAN',
    }),
    ('Xiaomi Mesh System AX3000 (2-Pack)', 'Networking Devices', 'Xiaomi', 'RA82', 'TZ-XIA-MESH3K', 9999, 8499, 17, False, {
        'Connectivity': 'Wi-Fi 6 Mesh up to 4000 sq.ft',
    }),

    # Storage Devices (3)
    ('990 PRO 2TB PCIe 4.0 NVMe SSD', 'Storage Devices', 'Samsung', 'MZ-V9P2T0BW', 'TZ-SAM-990P2T', 21999, 17999, 30, True, {
        'Storage': '2TB M.2 NVMe PCIe 4.0', 'Connectivity': '7450 MB/s Read, 6900 MB/s Write',
    }),
    ('T7 Shield 1TB Portable SSD', 'Storage Devices', 'Samsung', 'MU-PE1T0S', 'TZ-SAM-T7S1T', 11499, 9499, 34, False, {
        'Storage': '1TB External USB 3.2 Gen 2', 'Connectivity': '1050 MB/s, IP65 Rugged',
    }),
    ('Gram+View 16" & SSD Bundle', 'Storage Devices', 'LG', 'LG-NVME-1TB', 'TZ-LG-SSD1T', 9990, 8490, 15, False, {
        'Storage': '1TB NVMe M.2 Gen4', 'Connectivity': 'USB-C / PCIe 4.0',
    }),
]

PALETTES = [
    ((15, 23, 42), (37, 99, 235)),
    ((10, 25, 47), (14, 165, 233)),
    ((17, 24, 39), (56, 189, 248)),
    ((20, 27, 45), (99, 102, 241)),
    ((15, 23, 42), (6, 182, 212)),
]


def _draw_category_graphic(draw, cat_name, accent):
    """Draw a distinct hardware silhouette per category so every product type looks unique."""
    cx, cy = 400, 265
    fill = (30, 41, 59)
    if cat_name in ('Smartphones', 'Tablets'):
        w, h = (95, 175) if cat_name == 'Smartphones' else (150, 195)
        draw.rounded_rectangle([cx - w, cy - h // 2, cx + w, cy + h // 2], radius=16, fill=fill, outline=accent, width=3)
        draw.rectangle([cx - w + 12, cy - h // 2 + 18, cx + w - 12, cy + h // 2 - 18], outline=(71, 85, 105), width=2)
    elif cat_name in ('Laptops', 'Smart TVs', 'Desktop Computers'):
        draw.rounded_rectangle([cx - 170, cy - 95, cx + 170, cy + 75], radius=10, fill=fill, outline=accent, width=3)
        if cat_name == 'Laptops':
            draw.polygon([(cx - 195, cy + 80), (cx + 195, cy + 80), (cx + 170, cy + 100), (cx - 170, cy + 100)], fill=(51, 65, 85), outline=accent)
        else:
            draw.rectangle([cx - 25, cy + 75, cx + 25, cy + 105], fill=(51, 65, 85))
            draw.rectangle([cx - 75, cy + 105, cx + 75, cy + 115], fill=accent)
    elif cat_name == 'Smartwatches':
        draw.rectangle([cx - 32, cy - 110, cx + 32, cy + 110], fill=(51, 65, 85))
        draw.rounded_rectangle([cx - 60, cy - 60, cx + 60, cy + 60], radius=24, fill=fill, outline=accent, width=3)
    elif cat_name == 'Headphones':
        draw.arc([cx - 95, cy - 95, cx + 95, cy + 60], start=180, end=360, fill=accent, width=6)
        draw.rounded_rectangle([cx - 110, cy - 20, cx - 65, cy + 65], radius=16, fill=fill, outline=accent, width=3)
        draw.rounded_rectangle([cx + 65, cy - 20, cx + 110, cy + 65], radius=16, fill=fill, outline=accent, width=3)
    elif cat_name == 'Cameras':
        draw.rounded_rectangle([cx - 125, cy - 75, cx + 125, cy + 75], radius=14, fill=fill, outline=accent, width=3)
        draw.ellipse([cx - 55, cy - 55, cx + 55, cy + 55], fill=(15, 23, 42), outline=accent, width=4)
        draw.ellipse([cx - 28, cy - 28, cx + 28, cy + 28], outline=(148, 163, 184), width=2)
    else:
        draw.rounded_rectangle([cx - 140, cy - 85, cx + 140, cy + 85], radius=16, fill=fill, outline=accent, width=3)
        draw.line([(cx - 110, cy), (cx + 110, cy)], fill=accent, width=2)


def generate_product_image(brand_name, product_name, category_name, slug, idx):
    bg_color, accent = PALETTES[idx % len(PALETTES)]
    img = Image.new('RGB', (800, 600), color=bg_color)
    draw = ImageDraw.Draw(img)

    draw.rectangle([20, 20, 780, 580], outline=accent, width=3)
    draw.rectangle([38, 38, 280, 74], fill=accent)
    draw.text((52, 50), category_name.upper(), fill=(255, 255, 255))

    _draw_category_graphic(draw, category_name, accent)

    draw.text((42, 465), f'{brand_name.upper()}', fill=(148, 163, 184))
    draw.text((42, 492), product_name[:48], fill=(248, 250, 252))
    draw.text((42, 535), 'TECHZONE CATALOG DEMONSTRATION IMAGE', fill=(100, 116, 139))

    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return ContentFile(buf.getvalue(), name=f'{slug}.png')


def generate_category_image(cat_name, slug, idx):
    bg_color, accent = PALETTES[idx % len(PALETTES)]
    img = Image.new('RGB', (600, 400), color=bg_color)
    draw = ImageDraw.Draw(img)
    draw.rectangle([16, 16, 584, 384], outline=accent, width=3)
    draw.text((40, 185), cat_name.upper(), fill=(248, 250, 252))
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return ContentFile(buf.getvalue(), name=f'{slug}.png')


class Command(BaseCommand):
    help = 'Safely populate TECHZONE with 15 categories, 21 brands, 55 products, images, specs, and price history.'

    def handle(self, *args, **options):
        cat_created = cat_updated = 0
        brand_created = brand_updated = 0
        prod_created = prod_updated = 0
        spec_created = img_created = hist_created = 0

        cat_map = {}
        for idx, (name, icon, desc) in enumerate(CATEGORIES):
            slug = slugify(name)
            cat, created = Category.objects.get_or_create(
                slug=slug,
                defaults={
                    'name': name,
                    'icon': icon,
                    'description': desc,
                    'is_active': True,
                },
            )
            if created:
                cat.image = generate_category_image(name, slug, idx)
                cat.save(update_fields=['image'])
                cat_created += 1
            else:
                changed = False
                if not cat.icon:
                    cat.icon = icon
                    changed = True
                if not cat.image:
                    cat.image = generate_category_image(name, slug, idx)
                    changed = True
                if changed:
                    cat.save()
                    cat_updated += 1
            cat_map[name] = cat

        brand_map = {}
        for name, website, desc in BRANDS:
            slug = slugify(name)
            brand, created = Brand.objects.get_or_create(
                name=name,
                defaults={'slug': slug, 'website': website, 'description': desc},
            )
            if created:
                brand_created += 1
            else:
                if not brand.slug or not brand.website:
                    brand.slug = brand.slug or slug
                    brand.website = brand.website or website
                    brand.save()
                    brand_updated += 1
            brand_map[name] = brand

        rng = random.Random(2026)
        now = timezone.now()

        for idx, (name, cat_name, brand_name, model_no, sku, price, discount, stock, featured, specs) in enumerate(PRODUCTS):
            slug = slugify(f'{brand_name}-{name}')
            demo_desc = (
                f'{brand_name} {name} (Model: {model_no}). Demonstration catalog entry for TECHZONE. '
                f'Displayed INR prices and stock levels are sample data, not live retailer prices.'
            )
            product = Product.objects.filter(slug=slug).first()
            if product is None:
                product = Product(
                    name=name,
                    slug=slug,
                    category=cat_map[cat_name],
                    brand=brand_map[brand_name],
                    description=demo_desc,
                    model_number=model_no,
                    sku=sku,
                    price=Decimal(str(price)),
                    discount_price=Decimal(str(discount)) if discount else None,
                    stock=stock,
                    is_active=True,
                    is_featured=featured,
                )
                product.image = generate_product_image(brand_name, name, cat_name, slug, idx)
                product.save()
                prod_created += 1
            else:
                updated_fields = []
                if not product.model_number:
                    product.model_number = model_no
                    updated_fields.append('model_number')
                if not product.sku:
                    product.sku = sku
                    updated_fields.append('sku')
                if not product.image:
                    product.image = generate_product_image(brand_name, name, cat_name, slug, idx)
                    updated_fields.append('image')
                if updated_fields:
                    product.save()
                    prod_updated += 1

            # Ensure ProductImage record is linked
            if not product.images.exists() and product.image:
                ProductImage.objects.create(
                    product=product,
                    image=product.image,
                    is_primary=True,
                )
                img_created += 1

            # Ensure specifications exist
            for spec_key, spec_val in specs.items():
                _, s_created = ProductSpecification.objects.get_or_create(
                    product=product,
                    key=spec_key,
                    defaults={'value': spec_val},
                )
                if s_created:
                    spec_created += 1

            # Seed sample price history if only initial record exists
            if product.price_history.count() <= 1:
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
                    hist_created += 1

        self.stdout.write(self.style.SUCCESS(
            f'populate_catalog complete:\n'
            f'  Categories: {cat_created} created, {cat_updated} updated (total {Category.objects.count()})\n'
            f'  Brands:     {brand_created} created, {brand_updated} updated (total {Brand.objects.count()})\n'
            f'  Products:   {prod_created} created, {prod_updated} updated (total {Product.objects.count()})\n'
            f'  Images:     {img_created} ProductImage records linked\n'
            f'  Specs:      {spec_created} specifications added\n'
            f'  History:    {hist_created} sample price history entries added'
        ))
