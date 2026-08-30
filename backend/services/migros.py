import time
import httpx
from datetime import datetime, timezone
from urllib.parse import quote

BASE_SEARCH_URL = "https://www.migros.com.tr/rest/search/screens/products"


def extract_migros_products(data):
    try:
        products = (
            data.get("data", {})
            .get("searchInfo", {})
            .get("storeProductInfos", [])
        )

        if not isinstance(products, list):
            return []

        results = []

        for product in products:
            if not isinstance(product, dict):
                continue

            product_name = (
                product.get("name")
                or product.get("productName")
                or product.get("title")
            )

            if not product_name:
                continue

            # Migros fiyatları kuruş olarak geliyor.
            # 12995 -> 129.95 TL
            price = (
                product.get("shownPrice")
                or product.get("regularPrice")
            )

            if price is None:
                continue

            try:
                price = float(price) / 100
            except (TypeError, ValueError):
                continue

            if price <= 0:
                continue

            amount = product.get("unitAmount")
            unit = product.get("unit")

            if amount is not None:
                try:
                    amount = float(amount)
                except (TypeError, ValueError):
                    amount = None

            product_id = (
                product.get("id")
                or product.get("productId")
                or product.get("storeProductId")
            )

            pretty_name = product.get("prettyName")

            product_url = (
                f"https://www.migros.com.tr/{pretty_name}"
                if pretty_name
                else None
            )

            brand = None
            brand_data = product.get("brand")

            if isinstance(brand_data, dict):
                brand = brand_data.get("name")

            image_url = None
            images = product.get("images") or []

            if isinstance(images, list) and images:
                first_image = images[0]

                if isinstance(first_image, dict):
                    urls = first_image.get("urls") or {}

                    if isinstance(urls, dict):
                        image_url = (
                            urls.get("PRODUCT_DETAIL")
                            or urls.get("PRODUCT_LIST")
                            or urls.get("PRODUCT_HD")
                        )

            results.append(
                {
                    "product_name": product_name,
                    "name": product_name,
                    "price": round(price, 2),
                    "quantity": 1,
                    "amount": amount,
                    "unit": unit,
                    "market": "Migros",
                    "brand": brand,
                    "source": "live",
                    "product_id": product_id,
                    "url": product_url,
                    "image": image_url,
                    "fetched_at": datetime.now(
                        timezone.utc
                    ).isoformat(),
                }
            )

        return results

    except Exception as e:
        print(
            "❌ MIGROS PRODUCT PARSE HATASI:",
            repr(e),
        )
        return []


def search_migros(query: str):
    query = (query or "").strip()

    if not query:
        return {
            "success": False,
            "market": "Migros",
            "query": query,
            "results": [],
            "message": "Arama sorgusu boş.",
        }

    encoded_query = quote(query)

    reid = f"{int(time.time() * 1000)}000045"

    params = {
        "q": query,
        "reid": reid,
    }

    headers = {
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "tr",
        "Referer": (
            "https://www.migros.com.tr/arama"
            f"?q={encoded_query}"
        ),
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) "
            "Version/26.5.2 Safari/605.1.15"
        ),
        "X-Device-PWA": "true",
        "X-PWA": "true",
        "X-FORWARDED-REST": "true",
    }

    timeout = httpx.Timeout(
        connect=10.0,
        read=20.0,
        write=10.0,
        pool=10.0,
    )

    try:
        with httpx.Client(
            timeout=timeout,
            follow_redirects=True,
        ) as client:

            print(
                f"\n🟢 MIGROS ARAMASI: {query}"
            )

            response = client.get(
                BASE_SEARCH_URL,
                params=params,
                headers=headers,
            )

        print(
            "📡 MIGROS URL:",
            response.request.url,
        )

        print(
            "📥 MIGROS STATUS:",
            response.status_code,
        )

        print(
            "📦 CONTENT-TYPE:",
            response.headers.get(
                "content-type"
            ),
        )

        if response.status_code != 200:
            print(
                "❌ MIGROS RESPONSE:",
                response.text[:1000],
            )

            return {
                "success": False,
                "market": "Migros",
                "query": query,
                "results": [],
                "message": (
                    "Migros isteği başarısız: "
                    f"HTTP {response.status_code}"
                ),
            }

        try:
            data = response.json()

        except ValueError:
            print(
                "❌ MIGROS JSON DEĞİL:",
                response.text[:1000],
            )

            return {
                "success": False,
                "market": "Migros",
                "query": query,
                "results": [],
                "message": (
                    "Migros geçerli JSON döndürmedi."
                ),
            }

        print(
            "🔑 MIGROS ROOT KEYS:",
            (
                list(data.keys())
                if isinstance(data, dict)
                else type(data)
            ),
        )

        products = extract_migros_products(
            data
        )

        print(
            "✅ MIGROS HAM ÜRÜN SAYISI:",
            len(products),
        )

        if products:
            print(
                "🛒 İLK MIGROS ÜRÜNÜ:",
                products[0],
            )

        return {
            "success": True,
            "market": "Migros",
            "query": query,
            "results": products,
        }

    except httpx.TimeoutException as e:
        print(
            "⏰ MIGROS TIMEOUT:",
            repr(e),
        )

        return {
            "success": False,
            "market": "Migros",
            "query": query,
            "results": [],
            "message": (
                f"Migros zaman aşımı: {str(e)}"
            ),
        }

    except httpx.RequestError as e:
        print(
            "❌ MIGROS BAĞLANTI HATASI:",
            repr(e),
        )

        return {
            "success": False,
            "market": "Migros",
            "query": query,
            "results": [],
            "message": (
                f"Migros bağlantı hatası: {str(e)}"
            ),
        }

    except Exception as e:
        print(
            "❌ MIGROS BEKLENMEYEN HATA:",
            repr(e),
        )

        return {
            "success": False,
            "market": "Migros",
            "query": query,
            "results": [],
            "message": (
                f"Migros beklenmeyen hata: {str(e)}"
            ),
        }