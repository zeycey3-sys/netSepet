import re
from datetime import datetime, timezone
from urllib.parse import quote

import httpx


BASE_URL = "https://a101.wawlabs.com/search"

# A101'de senin yakaladığın lokasyon.
# Daha sonra bunu frontend/location sisteminden dinamik yapabiliriz.
DEFAULT_LOCATION = "VS032-SLOT"


def parse_amount_and_unit(product_name: str):
    """
    Ürün isminden miktar + birim çıkarır.

    Örnek:
        Nuh'un Ankara Spagetti Makarnası 500 G
        -> 500, GRAM

        Süt 1 L
        -> 1, LITER

        Su 1.5 L
        -> 1.5, LITER
    """

    if not product_name:
        return None, None

    text = product_name.lower()

    match = re.search(
        r"(\d+(?:[.,]\d+)?)\s*"
        r"(kg|kilo|g|gr|gram|ml|mililitre|cl|"
        r"l|lt|litre)\b",
        text,
        re.IGNORECASE,
    )

    if not match:
        return None, None

    try:
        amount = float(match.group(1).replace(",", "."))
    except ValueError:
        return None, None

    unit = match.group(2).lower()

    if unit in ("g", "gr", "gram"):
        return amount, "GRAM"

    if unit in ("kg", "kilo"):
        return amount, "KG"

    if unit in ("ml", "mililitre"):
        return amount, "ML"

    if unit == "cl":
        return amount, "CL"

    if unit in ("l", "lt", "litre"):
        return amount, "LITER"

    return None, None


def calculate_price_per_kg(price, amount, unit):
    """
    Gramaj üzerinden TL/kg hesaplar.
    """

    if price is None or amount is None:
        return None

    try:
        if unit == "GRAM" and amount > 0:
            return round((price / amount) * 1000, 2)

        if unit == "KG" and amount > 0:
            return round(price / amount, 2)

    except (TypeError, ZeroDivisionError):
        pass

    return None


def calculate_price_per_liter(price, amount, unit):
    """
    Litre üzerinden TL/L hesaplar.
    """

    if price is None or amount is None:
        return None

    try:
        if unit == "ML" and amount > 0:
            return round((price / amount) * 1000, 2)

        if unit == "CL" and amount > 0:
            return round((price / amount) * 100, 2)

        if unit == "LITER" and amount > 0:
            return round(price / amount, 2)

    except (TypeError, ZeroDivisionError):
        pass

    return None


def get_product_price(product, location=DEFAULT_LOCATION):
    """
    A101 ürününde lokasyona özel fiyat varsa onu kullanır.

    Öncelik:
        locations[].price
        ↓
        product.price
    """

    locations = product.get("locations") or []

    for location_data in locations:
        if location_data.get("location") == location:
            price = location_data.get("price")

            if isinstance(price, (int, float)):
                return float(price)

    price = product.get("price")

    if isinstance(price, (int, float)):
        return float(price)

    return None


def get_image(product):
    """
    Ürünün ilk gerçek ürün görselini döndürür.
    """

    images = product.get("image") or []

    for image in images:
        if image.get("imageType") == "product":
            url = image.get("url")

            if url:
                return url

    for image in images:
        url = image.get("url")

        if url:
            return url

    return None


def is_real_product(product):
    """
    Arama sonucu gerçekten ilgili ürün kategorisinde mi kontrol eder.

    Örneğin:
        'makarna'
    aramasında
        'Barilla Pesto Makarna Sosu'
    gibi ürünleri mümkün olduğunca elemek için kategori kontrolü yapar.
    """

    category = str(
        product.get("category_org") or ""
    ).lower()

    product_category = str(
        product.get("category") or ""
    ).lower()

    combined = f"{category} {product_category}"

    # A101 makarna kategorisi.
    if "makarna" in combined:
        return True

    # Bazı ürünlerde kategori bilgisi farklı gelebilir.
    title = str(product.get("title") or "").lower()

    if "makarna" in title:
        # Sos gibi açıkça farklı ürünleri ele.
        if "sos" in title:
            return False

        return True

    return True


def normalize_product(product, location=DEFAULT_LOCATION):
    """
    A101 ürününü netSepet'in ortak ürün formatına dönüştürür.
    """

    name = str(
        product.get("title")
        or product.get("title_org")
        or ""
    ).strip()

    if not name:
        return None

    price = get_product_price(
        product,
        location=location,
    )

    if price is None:
        return None

    available = product.get("available", True)

    amount, unit = parse_amount_and_unit(name)

    price_per_kg = calculate_price_per_kg(
        price,
        amount,
        unit,
    )

    price_per_liter = calculate_price_per_liter(
        price,
        amount,
        unit,
    )

    product_id = product.get("id")

    url = (
        product.get("seoUrl")
        or product.get("link")
    )

    image = get_image(product)

    old_price = product.get("old_price")

    try:
        old_price = (
            float(old_price)
            if old_price is not None
            else None
        )
    except (TypeError, ValueError):
        old_price = None

    return {
        "market": "A101",
        "name": name,
        "price": round(price, 2),
        "quantity": 1,
        "amount": amount,
        "unit": unit,
        "price_per_kg": price_per_kg,
        "price_per_liter": price_per_liter,
        "old_price": old_price,
        "available": bool(available),
        "source": "live",
        "url": url,
        "image": image,
        "product_id": product_id,
        "location": location,
        "fetched_at": datetime.now(
            timezone.utc
        ).isoformat(),
    }


def extract_products(data, location=DEFAULT_LOCATION):
    """
    A101 API JSON cevabından ürünleri çıkarır.
    """

    results = []

    response_items = data.get("res") or []

    if not response_items:
        return results

    first_result = response_items[0]

    products = first_result.get(
        "page_content"
    ) or []

    for product in products:

        if not isinstance(product, dict):
            continue

        # Stokta olmayan ürünleri alma.
        if product.get("available") is False:
            continue

        if not is_real_product(product):
            continue

        normalized = normalize_product(
            product,
            location=location,
        )

        if normalized is None:
            continue

        results.append(normalized)

    # Ucuzdan pahalıya.
    results.sort(
        key=lambda item: item.get(
            "price",
            float("inf"),
        )
    )

    # Aynı ID iki kere gelirse temizle.
    unique = []
    seen = set()

    for product in results:

        product_id = product.get("product_id")

        if product_id:
            key = f"id:{product_id}"
        else:
            key = (
                f"{product.get('name', '').lower()}|"
                f"{product.get('price')}"
            )

        if key in seen:
            continue

        seen.add(key)
        unique.append(product)

    return unique


def search_a101(
    query: str,
    location=DEFAULT_LOCATION,
    page=1,
    rpp=50,
):
    """
    A101'de gerçek ürün araması yapar.

    Örnek:

        search_a101("makarna")
        search_a101("süt")
        search_a101("kahve")
    """

    query = (query or "").strip()

    if not query:
        return {
            "success": False,
            "market": "A101",
            "query": query,
            "results": [],
            "message": "Arama sorgusu boş.",
        }

    try:

        params = {
            "q": query,
            "pn": page,
            "rpp": rpp,
            "facet": "category_org->cat[category_id->id]",
            "filter": [
                "available:true",
                f"locations^location:{location}",
            ],
        }

        headers = {
            "Accept": "application/json",
            "Origin": "https://www.a101.com.tr",
            "Referer": "https://www.a101.com.tr/",
            "Accept-Language": "tr-TR,tr;q=0.9",
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/605.1.15 (KHTML, like Gecko) "
                "Version/26.5.2 Safari/605.1.15"
            ),
        }

        with httpx.Client(
            timeout=30,
            follow_redirects=True,
        ) as client:

            response = client.get(
                BASE_URL,
                params=params,
                headers=headers,
            )

        if response.status_code != 200:
            return {
                "success": False,
                "market": "A101",
                "query": query,
                "results": [],
                "message": (
                    "A101 API HTTP hatası: "
                    f"{response.status_code}"
                ),
            }

        data = response.json()

        results = extract_products(
            data,
            location=location,
        )

        total_count = 0

        if data.get("res"):
            total_count = (
                data["res"][0]
                .get("total_item_count", 0)
            )

        return {
            "success": True,
            "market": "A101",
            "query": query,
            "results": results,
            "total": total_count,
            "page": page,
            "rpp": rpp,
            "location": location,
        }

    except httpx.RequestError as e:

        return {
            "success": False,
            "market": "A101",
            "query": query,
            "results": [],
            "message": f"A101 bağlantı hatası: {str(e)}",
        }

    except ValueError as e:

        return {
            "success": False,
            "market": "A101",
            "query": query,
            "results": [],
            "message": f"A101 JSON hatası: {str(e)}",
        }

    except Exception as e:

        return {
            "success": False,
            "market": "A101",
            "query": query,
            "results": [],
            "message": f"A101 beklenmeyen hata: {str(e)}",
        }


if __name__ == "__main__":

    result = search_a101("makarna")

    print(
        f"A101 sonuç sayısı: "
        f"{len(result.get('results', []))}"
    )

    for product in result.get("results", []):

        print(
            product["name"],
            "->",
            product["price"],
            "TL",
            "|",
            product.get("amount"),
            product.get("unit"),
            "|",
            product.get("price_per_kg"),
            "TL/kg",
        )