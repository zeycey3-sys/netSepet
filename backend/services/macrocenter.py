import time
import httpx

from datetime import datetime, timezone
from urllib.parse import quote


BASE_SEARCH_URL = (
    "https://www.macrocenter.com.tr/rest/products/search"
)


def extract_macrocenter_products(data):
    """
    Macrocenter API cevabındaki ürünleri
    NetSepet formatına dönüştürür.
    """

    results = []

    try:
        products = []

        # --------------------------------------------------
        # RESPONSE İÇİNDE ÜRÜN LİSTESİNİ BUL
        # --------------------------------------------------

        if isinstance(data, dict):
            root_data = data.get("data")

            if isinstance(root_data, list):
                products = root_data

            elif isinstance(root_data, dict):
                products = (
                    root_data.get("products")
                    or root_data.get("productInfos")
                    or root_data.get("storeProductInfos")
                    or root_data.get("content")
                    or root_data.get("results")
                    or []
                )

            if not products:
                products = (
                    data.get("products")
                    or data.get("productInfos")
                    or data.get("content")
                    or data.get("results")
                    or []
                )

        print(
            "📦 MACROCENTER HAM ÜRÜN SAYISI:",
            len(products),
        )

        # --------------------------------------------------
        # ÜRÜNLERİ PARSE ET
        # --------------------------------------------------

        for product in products:
            if not isinstance(product, dict):
                continue

            # --------------------------------------------------
            # ÜRÜN ADI
            # --------------------------------------------------

            product_name = (
                product.get("name")
                or product.get("productName")
                or product.get("title")
                or ""
            ).strip()

            if not product_name:
                continue

            # --------------------------------------------------
            # FİYAT
            # --------------------------------------------------

            raw_price = (
                product.get("shownPrice")
                or product.get("price")
                or product.get("regularPrice")
            )

            if raw_price is None:
                continue

            try:
                price = float(raw_price)
            except (TypeError, ValueError):
                continue

            # Macrocenter API fiyatları kuruş cinsinden geliyor.
            #
            # Örnek:
            # 3650  -> 36.50 TL
            # 10195 -> 101.95 TL
            #
            # Bu yüzden direkt 100'e bölüyoruz.
            price = price / 100.0

            if price <= 0:
                continue

            # --------------------------------------------------
            # PRODUCT ID
            # --------------------------------------------------

            product_id = (
                product.get("id")
                or product.get("productId")
                or product.get("product_id")
            )

            # --------------------------------------------------
            # MARKA
            # --------------------------------------------------

            brand = (
                product.get("brand")
                or product.get("brandName")
            )

            if isinstance(brand, dict):
                brand = (
                    brand.get("name")
                    or brand.get("title")
                )

            # --------------------------------------------------
            # URL
            # --------------------------------------------------

            product_url = (
                product.get("url")
                or product.get("seoUrl")
                or product.get("productUrl")
            )

            if product_url:
                product_url = str(product_url)

                if product_url.startswith("/"):
                    product_url = (
                        "https://www.macrocenter.com.tr"
                        + product_url
                    )

            # --------------------------------------------------
            # GÖRSEL
            # --------------------------------------------------

            image_url = (
                product.get("image")
                or product.get("imageUrl")
                or product.get("imageURL")
            )

            if isinstance(image_url, dict):
                image_url = (
                    image_url.get("url")
                    or image_url.get("src")
                    or image_url.get("imageUrl")
                )

            if image_url:
                image_url = str(image_url)

                if image_url.startswith("/"):
                    image_url = (
                        "https://www.macrocenter.com.tr"
                        + image_url
                    )

            # --------------------------------------------------
            # AMOUNT / UNIT
            # --------------------------------------------------

            amount = (
                product.get("amount")
                or product.get("quantity")
            )

            unit = (
                product.get("unit")
                or product.get("measureUnit")
            )

            # --------------------------------------------------
            # NETSEPET FORMAT
            # --------------------------------------------------

            results.append(
                {
                    "product_name": product_name,
                    "name": product_name,
                    "price": round(price, 2),
                    "quantity": 1,
                    "amount": amount,
                    "unit": unit,
                    "market": "Macrocenter",
                    "brand": brand,
                    "source": "live",
                    "product_id": product_id,
                    "id": product_id,
                    "url": product_url,
                    "image": image_url,
                    "fetched_at": datetime.now(
                        timezone.utc
                    ).isoformat(),
                }
            )

        print(
            "✅ MACROCENTER PARSE EDİLEN ÜRÜN SAYISI:",
            len(results),
        )

        if results:
            print(
                "🛒 İLK MACROCENTER ÜRÜNÜ:",
                results[0],
            )

        return results

    except Exception as e:
        print(
            "❌ MACROCENTER PRODUCT PARSE HATASI:",
            repr(e),
        )

        return []


def search_macrocenter(query: str):
    """
    Macrocenter canlı ürün araması.
    """

    query = (
        query
        or ""
    ).strip()

    if not query:
        return {
            "success": False,
            "market": "Macrocenter",
            "query": query,
            "results": [],
            "message": "Boş arama sorgusu.",
        }

    encoded_query = quote(query)

    # Macrocenter tarafındaki reid yapısına benzer
    # dinamik bir değer üretiyoruz.
    reid = f"{int(time.time() * 1000)}000032"

    params = {
        "q": query,
        "page-size": 30,
        "reid": reid,
    }

    headers = {
        "Accept":
            "application/json, text/plain, */*",

        "Accept-Language":
            "tr",

        "Referer":
            (
                "https://www.macrocenter.com.tr/"
                f"arama?q={encoded_query}"
            ),

        "User-Agent":
            (
                "Mozilla/5.0 "
                "(Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/605.1.15 "
                "(KHTML, like Gecko) "
                "Version/26.5.2 Safari/605.1.15"
            ),

        "X-Device-PWA":
            "true",

        "X-PWA":
            "true",

        "X-FORWARDED-REST":
            "true",
    }

    timeout = httpx.Timeout(
        connect=10.0,
        read=20.0,
        write=10.0,
        pool=10.0,
    )

    try:
        print(
            f"\n🟣 MACROCENTER ARAMASI: {query}"
        )

        with httpx.Client(
            timeout=timeout,
            follow_redirects=True,
        ) as client:
            response = client.get(
                BASE_SEARCH_URL,
                params=params,
                headers=headers,
            )

        print(
            "📡 MACROCENTER URL:",
            response.url,
        )

        print(
            "📥 MACROCENTER STATUS:",
            response.status_code,
        )

        print(
            "📦 CONTENT-TYPE:",
            response.headers.get(
                "content-type"
            ),
        )

        # --------------------------------------------------
        # HTTP HATASI
        # --------------------------------------------------

        if response.status_code != 200:
            print(
                "❌ MACROCENTER RESPONSE:",
                response.text[:500],
            )

            return {
                "success": False,
                "market": "Macrocenter",
                "query": query,
                "results": [],
                "message":
                    f"HTTP {response.status_code}",
            }

        # --------------------------------------------------
        # JSON
        # --------------------------------------------------

        try:
            data = response.json()

        except Exception as e:
            print(
                "❌ MACROCENTER JSON HATASI:",
                repr(e),
            )

            print(
                response.text[:500]
            )

            return {
                "success": False,
                "market": "Macrocenter",
                "query": query,
                "results": [],
                "message":
                    "JSON parse hatası.",
            }

        # --------------------------------------------------
        # DEBUG
        # --------------------------------------------------

        if isinstance(data, dict):
            print(
                "🔑 MACROCENTER ROOT KEYS:",
                list(data.keys()),
            )

            if isinstance(
                data.get("data"),
                dict,
            ):
                print(
                    "🔑 MACROCENTER DATA KEYS:",
                    list(
                        data["data"].keys()
                    ),
                )

        # --------------------------------------------------
        # PARSE
        # --------------------------------------------------

        products = (
            extract_macrocenter_products(
                data
            )
        )

        return {
            "success": True,
            "market": "Macrocenter",
            "query": query,
            "results": products,
        }

    except httpx.TimeoutException as e:
        print(
            "❌ MACROCENTER TIMEOUT:",
            repr(e),
        )

        return {
            "success": False,
            "market": "Macrocenter",
            "query": query,
            "results": [],
            "message": "Timeout",
        }

    except Exception as e:
        print(
            "❌ MACROCENTER HATASI:",
            repr(e),
        )

        return {
            "success": False,
            "market": "Macrocenter",
            "query": query,
            "results": [],
            "message": str(e),
        }