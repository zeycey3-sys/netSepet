import os
import re
import httpx
from datetime import datetime, timezone
from urllib.parse import quote


GETIR_SEARCH_URL = (
    "https://locals-web-api-gateway.artisan.getirapi.com/v2/search"
)


# =========================================================
# YARDIMCI FONKSİYONLAR
# =========================================================

def parse_price(value):
    """
    Getir'den gelen farklı fiyat formatlarını float'a çevirir.

    Örnek:
        33.50
        "33.50"
        "33,50"
        "₺33,50"
    """

    if value is None:
        return None

    if isinstance(value, (int, float)):
        try:
            price = float(value)

            if price > 0:
                return price

        except (TypeError, ValueError):
            return None

        return None

    text = str(value)

    text = (
        text
        .replace("₺", "")
        .replace("TL", "")
        .replace("tl", "")
        .replace(" ", "")
        .strip()
    )

    if not text:
        return None

    try:

        if "," in text:
            text = text.replace(".", "")
            text = text.replace(",", ".")

        return float(text)

    except (TypeError, ValueError):

        return None


def extract_amount_and_unit(name):
    """
    Ürün adından gramajı çıkartır.

    Örnek:
        Süt 1 L
        -> 1, LITER

        Makarna 500 g
        -> 500, GRAM
    """

    if not name:
        return None, None

    match = re.search(
        r"(\d+(?:[.,]\d+)?)\s*"
        r"(kg|g|gr|gram|ml|cl|l|lt|litre)\b",
        name.lower(),
    )

    if not match:
        return None, None

    amount = float(
        match.group(1).replace(",", ".")
    )

    unit = match.group(2)

    if unit in ("g", "gr", "gram"):
        return amount, "GRAM"

    if unit == "kg":
        return amount, "KG"

    if unit == "ml":
        return amount, "ML"

    if unit == "cl":
        return amount, "CL"

    if unit in ("l", "lt", "litre"):
        return amount, "LITER"

    return None, None


def calculate_price_per_kg(price, amount, unit):

    if price is None or amount is None:
        return None

    try:

        if unit == "GRAM":
            return round(
                (price / amount) * 1000,
                2,
            )

        if unit == "KG":
            return round(
                price / amount,
                2,
            )

    except (ZeroDivisionError, TypeError):

        return None

    return None


def calculate_price_per_liter(price, amount, unit):

    if price is None or amount is None:
        return None

    try:

        if unit == "ML":
            return round(
                (price / amount) * 1000,
                2,
            )

        if unit == "CL":
            return round(
                (price / amount) * 100,
                2,
            )

        if unit == "LITER":
            return round(
                price / amount,
                2,
            )

    except (ZeroDivisionError, TypeError):

        return None

    return None


def find_value(data, possible_keys):
    """
    Getir API response'unda alan adı değişirse
    farklı isimleri denemek için kullanılır.
    """

    if not isinstance(data, dict):
        return None

    for key in possible_keys:

        if key in data and data[key] is not None:
            return data[key]

    return None


def recursively_find_products(data):
    """
    Getir response yapısı değişse bile ürün listesine
    ulaşmaya çalışır.
    """

    if isinstance(data, list):

        # Direkt ürün listesi olabilir.
        if data and all(
            isinstance(item, dict)
            for item in data[:10]
        ):
            return data

        for item in data:

            result = recursively_find_products(item)

            if result:
                return result

        return []

    if not isinstance(data, dict):
        return []

    # Muhtemel ürün listesi alanları
    for key in (
        "products",
        "items",
        "results",
        "data",
        "productList",
        "productResults",
    ):

        value = data.get(key)

        if isinstance(value, list):

            if value:
                return value

        elif isinstance(value, dict):

            result = recursively_find_products(value)

            if result:
                return result

    # Nested yapı
    for value in data.values():

        if isinstance(value, (dict, list)):

            result = recursively_find_products(value)

            if result:
                return result

    return []


def normalize_product(raw_product):
    """
    Getir ürününü NetSepet formatına çevirir.
    """

    if not isinstance(raw_product, dict):
        return None

    name = find_value(
        raw_product,
        [
            "name",
            "productName",
            "title",
            "shortName",
            "displayName",
        ],
    )

    if not name:
        return None

    name = str(name).strip()

    if not name:
        return None

    # -----------------------------------------------------
    # Fiyat
    # -----------------------------------------------------

    price_value = find_value(
        raw_product,
        [
            "price",
            "sellingPrice",
            "discountedPrice",
            "finalPrice",
            "currentPrice",
        ],
    )

    # Nested price objesi
    if isinstance(price_value, dict):

        price_value = find_value(
            price_value,
            [
                "amount",
                "value",
                "price",
            ],
        )

    price = parse_price(price_value)

    # -----------------------------------------------------
    # Miktar
    # -----------------------------------------------------

    amount = find_value(
        raw_product,
        [
            "amount",
            "quantity",
            "size",
            "weight",
        ],
    )

    unit = find_value(
        raw_product,
        [
            "unit",
            "unitType",
            "measureUnit",
        ],
    )

    if amount is not None:

        try:
            amount = float(amount)

        except (TypeError, ValueError):

            amount = None

    if unit:

        unit_text = str(unit).lower()

        if unit_text in ("g", "gr", "gram"):
            unit = "GRAM"

        elif unit_text == "kg":
            unit = "KG"

        elif unit_text == "ml":
            unit = "ML"

        elif unit_text == "cl":
            unit = "CL"

        elif unit_text in ("l", "lt", "litre"):
            unit = "LITER"

    # Ürün adından çıkart
    if amount is None or unit is None:

        parsed_amount, parsed_unit = (
            extract_amount_and_unit(name)
        )

        if amount is None:
            amount = parsed_amount

        if unit is None:
            unit = parsed_unit

    # -----------------------------------------------------
    # URL
    # -----------------------------------------------------

    url = find_value(
        raw_product,
        [
            "url",
            "productUrl",
            "deepLink",
            "webUrl",
        ],
    )

    # -----------------------------------------------------
    # ID
    # -----------------------------------------------------

    product_id = find_value(
        raw_product,
        [
            "id",
            "productId",
            "product_id",
        ],
    )

    # -----------------------------------------------------
    # Birim fiyat
    # -----------------------------------------------------

    price_per_kg = find_value(
        raw_product,
        [
            "pricePerKg",
            "price_per_kg",
        ],
    )

    price_per_liter = find_value(
        raw_product,
        [
            "pricePerLiter",
            "price_per_liter",
        ],
    )

    price_per_kg = parse_price(
        price_per_kg
    )

    price_per_liter = parse_price(
        price_per_liter
    )

    # Hesapla
    if price_per_kg is None:

        price_per_kg = calculate_price_per_kg(
            price,
            amount,
            unit,
        )

    if price_per_liter is None:

        price_per_liter = (
            calculate_price_per_liter(
                price,
                amount,
                unit,
            )
        )

    if price is None or price <= 0:
        return None

    return {

        "market":
            "Getir",

        "name":
            name,

        "price":
            round(price, 2),

        "quantity":
            1,

        "amount":
            amount,

        "unit":
            unit,

        "price_per_kg":
            price_per_kg,

        "price_per_liter":
            price_per_liter,

        "source":
            "live",

        "url":
            url,

        "product_id":
            product_id,

        "fetched_at":
            datetime.now(
                timezone.utc
            ).isoformat(),
    }


# =========================================================
# GETIR SEARCH
# =========================================================

def search_getir(query: str):

    query = (query or "").strip()

    if not query:

        return {
            "success": False,
            "market": "Getir",
            "query": query,
            "results": [],
            "message":
                "Arama sorgusu boş.",
        }

    # -----------------------------------------------------
    # Token
    # -----------------------------------------------------

    token = os.getenv(
        "GETIR_ACCESS_TOKEN"
    )

    if not token:

        return {
            "success": False,
            "market": "Getir",
            "query": query,
            "results": [],
            "message":
                (
                    "GETIR_ACCESS_TOKEN "
                    "tanımlı değil."
                ),
            "requires_token":
                True,
        }

    # -----------------------------------------------------
    # Headers
    # -----------------------------------------------------

    headers = {

        "Accept":
            "application/json",

        "Content-Type":
            "application/json",

        "User-Agent":
            (
                "Mozilla/5.0 "
                "(Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/605.1.15 "
                "(KHTML, like Gecko) "
                "Version/26.5 Safari/605.1.15"
            ),

        "X_access_token":
            token,

        "Origin":
            "https://getir.com",

        "Referer":
            "https://getir.com/",
    }

    # -----------------------------------------------------
    # Arama body
    # -----------------------------------------------------
    #
    # Getir'in web arama endpoint'i için temel sorgu.
    # Endpoint'in response yapısı değişirse normalize_product
    # mümkün olduğunca farklı alanları tolere eder.
    #

    payload = {

        "query":
            query,

        "searchQuery":
            query,

        "language":
            "tr",

        "countryCode":
            "TR",
    }

    try:

        with httpx.Client(
            timeout=30,
            follow_redirects=True,
        ) as client:

            response = client.post(
                GETIR_SEARCH_URL,
                json=payload,
                headers=headers,
            )

        if response.status_code != 200:

            return {
                "success": False,
                "market": "Getir",
                "query": query,
                "results": [],
                "message":
                    (
                        "Getir araması başarısız: "
                        f"HTTP "
                        f"{response.status_code}"
                    ),
            }

        try:

            data = response.json()

        except ValueError:

            return {
                "success": False,
                "market": "Getir",
                "query": query,
                "results": [],
                "message":
                    "Getir geçerli JSON döndürmedi.",
            }

        raw_products = (
            recursively_find_products(
                data
            )
        )

        results = []

        seen = set()

        for raw_product in raw_products:

            product = normalize_product(
                raw_product
            )

            if not product:
                continue

            key = (
                product["name"]
                .lower()
                .strip(),
                product["price"],
                product.get(
                    "product_id"
                ),
            )

            if key in seen:
                continue

            seen.add(key)

            results.append(product)

        # Ucuzdan pahalıya
        results.sort(
            key=lambda product:
                float(
                    product.get(
                        "price",
                        999999,
                    )
                )
        )

        return {

            "success":
                True,

            "market":
                "Getir",

            "query":
                query,

            "results":
                results,

        }

    except httpx.RequestError as e:

        return {

            "success":
                False,

            "market":
                "Getir",

            "query":
                query,

            "results":
                [],

            "message":
                f"Getir bağlantı hatası: {e}",

        }

    except Exception as e:

        return {

            "success":
                False,

            "market":
                "Getir",

            "query":
                query,

            "results":
                [],

            "message":
                f"Getir beklenmeyen hata: {e}",

        }