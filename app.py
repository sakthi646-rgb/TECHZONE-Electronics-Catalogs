import streamlit as st
import requests
from urllib.parse import urljoin

st.set_page_config(
    page_title="TECHZONE Electronics",
    page_icon="📱",
    layout="wide"
)

BASE_URL = "https://sakthi78.pythonanywhere.com"
API_URL = BASE_URL + "/api/products/"

st.title("TECHZONE Electronics")
st.subheader("Smart Electronics Product Catalog")


@st.cache_data(ttl=300)
def load_products():
    products = []
    url = API_URL

    while url:
        response = requests.get(
            url,
            headers={"Accept": "application/json"},
            timeout=30
        )
        response.raise_for_status()
        data = response.json()

        if isinstance(data, list):
            products.extend(data)
            break

        products.extend(data.get("results", []))
        next_url = data.get("next")
        url = urljoin(url, next_url) if next_url else None

    return products


try:
    products = load_products()
    st.success("Django backend connected successfully!")
except requests.RequestException as e:
    st.error(f"Connection failed: {e}")
    st.stop()

st.metric("Total Products", len(products))

search = st.text_input(
    "Search Products",
    placeholder="Search mobiles, laptops, watches..."
)

filtered = [
    p for p in products
    if search.lower() in str(p.get("name", "")).lower()
]

st.write(f"Showing {len(filtered)} products")

columns = st.columns(3)

for i, product in enumerate(filtered):

    with columns[i % 3]:
        with st.container(border=True):

            image = product.get("image")

            if isinstance(image, str) and image:
                st.image(
                    urljoin(BASE_URL, image),
                    use_container_width=True
                )

            st.subheader(product.get("name", "Product"))

            brand = product.get("brand_name", "")
            category = product.get("category_name", "")

            if brand:
                st.write("Brand:", brand)

            if category:
                st.write("Category:", category)

            price = product.get(
                "effective_price",
                product.get("price", "N/A")
            )

            st.markdown(f"**Price: ₹{price}**")

            with st.expander("Product Details"):
                st.json(product)
