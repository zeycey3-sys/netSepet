import httpx
from datetime import datetime, timezone


BASE_URL = "https://www.migros.com.tr/rest/search/screens/products"


def search_migros(query: str):
    """
    Migros Sanal Market'te gerçek ürün araması yapar.
    """

    try:
        params = {
            "q": query,
        }

        headers = {
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "tr",
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/605.1.15 (KHTML, like Gecko) "
                "Version/26.5.2 Safari/605.1.15"
            ),
            "Referer": "https://www.migros.com.tr/",
            "X-Device-PWA": "true",
            "X-PWA": "true",
            "X-FORWARDED-REST": "true",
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
                "market": "Migros",
                "message": f"Migros arama isteği başarısız: HTTP {response.status_code}",
                "query": query,
                "results": [],
            }

        response.encoding = "utf-8"
        data = response.json()

        store_product_infos = (
            data
            .get("data", {})
            .get("searchInfo", {})
            .get("storeProductInfos", [])
        )

        results = []

        for product in store_product_infos:

            price = product.get("shownPrice")

            if price is None:
                continue

            # Migros API fiyatları kuruş olarak döndürüyor.
            price = price / 100

            amount = product.get("unitAmount")
            unit = product.get("unit")

            # Gram / kg dönüşümü
            price_per_kg = None

            if unit == "GRAM" and amount:
                price_per_kg = round(price / amount * 1000, 2)

            elif unit == "KG" and amount:
                price_per_kg = round(price / amount, 2)

            # Ürün URL'si
            pretty_name = product.get("prettyName")

            url = None

            if pretty_name:
                url = f"https://www.migros.com.tr/{pretty_name}"

            results.append({
                "market": "Migros",
                "name": product.get("name"),
                "price": price,
                "quantity": 1,
                "amount": amount,
                "unit": unit,
                "price_per_kg": price_per_kg,
                "price_per_liter": None,
                "source": "live",
                "url": url,
                "fetched_at": datetime.now(timezone.utc).isoformat(),
            })

        return {
            "success": True,
            "market": "Migros",
            "query": query,
            "results": results,
        }

    except httpx.RequestError as e:

        return {
            "success": False,
            "market": "Migros",
            "message": f"Bağlantı hatası: {str(e)}",
            "query": query,
            "results": [],
        }

    except Exception as e:

        return {
            "success": False,
            "market": "Migros",
            "message": f"Beklenmeyen hata: {str(e)}",
            "query": query,
            "results": [],
        }