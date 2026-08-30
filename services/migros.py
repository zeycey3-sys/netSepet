import time
from datetime import datetime, timezone
from curl_cffi import requests

BASE_RECOMMENDATION_URL = "https://www.migros.com.tr/rest/recommendations/products"

def search_migros(query: str, product_id: int = 20000011011520):
    print(f"\n🟢 MIGROS TAVSİYE ARAMASI BAŞLADI: {query} (ProductID: {product_id})")

    reid = f"{int(time.time() * 1000)}000106"
    params = {"reid": reid}

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Accept-Language": "tr",
        "Origin": "https://www.migros.com.tr",
        "Referer": "https://www.migros.com.tr/",
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) "
            "Version/26.5.2 Safari/605.1.15"
        ),
        "X-Device-PWA": "true",
        "X-PWA": "true",
        "X-FORWARDED-REST": "true",
    }

    cookies = {
        "CLIENT_SESSION_ID": "c434e220-a7de-44bc-9fb1-4761260ba720",
        "rnid": "02a2acfe-095d-4864-bbd5-ab248677b52f",
        "VSTR_ID": "8a841176-2928-49d9-a729-2a0836aa0a3f",
    }

    payload = {
        "context": "CROSS_PRODUCT",
        "source": "REGULAR",
        "productId": product_id
    }

    try:
        print("📡 Migros REST API (POST) isteği gönderiliyor...")

        response = requests.post(
            BASE_RECOMMENDATION_URL,
            params=params,
            headers=headers,
            cookies=cookies,
            json=payload,
            impersonate="chrome120",
            timeout=15,
        )

        print(f"📥 MIGROS HTTP STATUS: {response.status_code}")

        if response.status_code != 200:
            return {
                "success": False,
                "market": "Migros",
                "message": f"Migros isteği başarısız: HTTP {response.status_code}",
                "query": query,
                "results": [],
            }

        raw_data = response.json()
        raw_products = []

        # 🛠️ İç içe listeleri (nested lists) temizleyen recursive fonksiyon
        def flatten_items(item):
            if isinstance(item, list):
                for sub in item:
                    flatten_items(sub)
            elif isinstance(item, dict):
                raw_products.append(item)

        flatten_items(raw_data)

        print(f"🛒 MIGROS BULUNAN HAM ÜRÜN SAYISI: {len(raw_products)}")

        results = []

        for product in raw_products:
            # Artık 'product'ın kesinlikle dict olduğundan eminiz
            product_name = (
                product.get("name")
                or product.get("productName")
                or product.get("title")
            )

            if not product_name:
                continue

            price = (
                product.get("shownPrice")
                or product.get("salePrice")
                or product.get("price")
            )

            if price is None:
                continue

            try:
                price = float(price)
                if price > 1000:
                    price = price / 100
            except (TypeError, ValueError):
                continue

            if price <= 0:
                continue

            amount = product.get("unitAmount") or product.get("amount")
            unit = product.get("unit") or product.get("unitType")

            if amount is not None:
                try:
                    amount = float(amount)
                except (TypeError, ValueError):
                    pass

            price_per_kg = None
            price_per_liter = None
            unit_upper = str(unit or "").upper()

            if amount and unit_upper in ["GRAM", "G", "GR"]:
                price_per_kg = round(price / float(amount) * 1000, 2)
            elif amount and unit_upper in ["KG", "KILOGRAM"]:
                price_per_kg = round(price / float(amount), 2)
            elif amount and unit_upper in ["ML", "MILLILITER"]:
                price_per_liter = round(price / float(amount) * 1000, 2)
            elif amount and unit_upper in ["L", "LT", "LITER", "LITRE"]:
                price_per_liter = round(price / float(amount), 2)

            pretty_name = product.get("prettyName")
            product_url = f"https://www.migros.com.tr/{pretty_name}" if pretty_name else None

            results.append({
                "product_name": product_name,
                "name": product_name,
                "price": round(price, 2),
                "quantity": 1,
                "amount": amount,
                "unit": unit,
                "market": "Migros",
                "price_per_kg": price_per_kg,
                "price_per_liter": price_per_liter,
                "source": "live",
                "product_id": (
                    product.get("productId")
                    or product.get("id")
                    or product.get("storeProductId")
                ),
                "url": product_url,
                "fetched_at": datetime.now(timezone.utc).isoformat(),
            })

        print(f"✅ MIGROS GEÇERLİ ÜRÜN SAYISI: {len(results)}")

        return {
            "success": True,
            "market": "Migros",
            "query": query,
            "results": results,
        }

    except Exception as e:
        print("❌ MIGROS BEKLENMEYEN HATA:", repr(e))
        return {
            "success": False,
            "market": "Migros",
            "message": f"Beklenmeyen hata: {str(e)}",
            "query": query,
            "results": [],
        }