import json
import threading
import time

import requests


BASE_URL = "https://api.marketfiyati.org.tr/api/v2"

MARKET_FIYATI_CACHE_TTL_SECONDS = 60
MARKET_FIYATI_MAX_ATTEMPTS = 3

_RETRYABLE_STATUS_CODES = {
    429,
    500,
    502,
    503,
    504,
}

_SEARCH_CACHE = {}
_SEARCH_CACHE_LOCK = threading.Lock()


def clear_market_fiyati_cache():
    """Test ve bakım işlemleri için arama önbelleğini temizler."""
    with _SEARCH_CACHE_LOCK:
        _SEARCH_CACHE.clear()


def _build_cache_key(payload):
    return json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def _get_cached_search(cache_key):
    now = time.monotonic()

    with _SEARCH_CACHE_LOCK:
        cached = _SEARCH_CACHE.get(cache_key)

        if cached is None:
            return None

        expires_at, data = cached

        if expires_at <= now:
            _SEARCH_CACHE.pop(cache_key, None)
            return None

        return data


def _store_cached_search(cache_key, data):
    expires_at = (
        time.monotonic()
        + MARKET_FIYATI_CACHE_TTL_SECONDS
    )

    with _SEARCH_CACHE_LOCK:
        _SEARCH_CACHE[cache_key] = (
            expires_at,
            data,
        )


def _post_market_fiyati_search(
    payload,
    error_label,
):
    """
    Market Fiyatı aramasını kısa süreli cache ve kontrollü
    retry ile gerçekleştirir.

    Başarısız/bozuk cevaplar cache'e yazılmaz.
    """
    url = f"{BASE_URL}/search"
    cache_key = _build_cache_key(payload)

    cached_data = _get_cached_search(cache_key)

    if cached_data is not None:
        print(
            f"⚡ MARKET FIYATI CACHE | "
            f"{payload.get('keywords', '')}"
        )
        return cached_data

    last_error = None

    for attempt in range(
        1,
        MARKET_FIYATI_MAX_ATTEMPTS + 1,
    ):
        try:
            response = requests.post(
                url,
                json=payload,
                headers={
                    "Content-Type": "application/json",
                    "User-Agent": "Mozilla/5.0",
                },
                timeout=(5, 20),
            )

            if (
                response.status_code
                in _RETRYABLE_STATUS_CODES
            ):
                raise requests.HTTPError(
                    (
                        "Geçici Market Fiyatı HTTP hatası: "
                        f"{response.status_code}"
                    ),
                    response=response,
                )

            response.raise_for_status()
            data = response.json()

            if not isinstance(data, dict):
                raise ValueError(
                    "Market Fiyatı cevabı sözlük değil."
                )

            _store_cached_search(
                cache_key,
                data,
            )

            if attempt > 1:
                print(
                    f"✅ MARKET FIYATI RETRY BAŞARILI | "
                    f"deneme={attempt} | "
                    f"{payload.get('keywords', '')}"
                )

            return data

        except (
            requests.ConnectionError,
            requests.Timeout,
            requests.HTTPError,
            ValueError,
        ) as error:
            last_error = error

            status_code = getattr(
                getattr(error, "response", None),
                "status_code",
                None,
            )

            retryable = (
                isinstance(
                    error,
                    (
                        requests.ConnectionError,
                        requests.Timeout,
                    ),
                )
                or status_code
                in _RETRYABLE_STATUS_CODES
            )

            if (
                not retryable
                or attempt >= MARKET_FIYATI_MAX_ATTEMPTS
            ):
                break

            wait_seconds = 0.35 * attempt

            print(
                f"🔁 MARKET FIYATI RETRY | "
                f"deneme={attempt + 1}/"
                f"{MARKET_FIYATI_MAX_ATTEMPTS} | "
                f"bekleme={wait_seconds:.2f}s | "
                f"{payload.get('keywords', '')}"
            )

            time.sleep(wait_seconds)

        except requests.RequestException as error:
            last_error = error
            break

    print(
        f"❌ Market Fiyatı {error_label} hatası: "
        f"{last_error}"
    )

    return None


def search_market_fiyati(
    query: str,
    latitude: float = 42.0267,
    longitude: float = 35.1511,
    distance: int = 10,
    size: int = 24,
    depots=None,
):
    url = f"{BASE_URL}/search"

    payload = {
        "keywords": query,
        "pages": 0,
        "size": size,
        "latitude": latitude,
        "longitude": longitude,
        "distance": distance,
    }

    # Şube filtresi verilmezse eski davranış aynen korunur.
    if depots:
        payload["depots"] = list(dict.fromkeys(depots))

    data = _post_market_fiyati_search(
        payload,
        "API",
    )

    if data is None:
        return []

    products = []

    for item in data.get("content", []):
        title = item.get("title")
        brand = item.get("brand")
        image_url = item.get("imageUrl")
        size_text = item.get("refinedVolumeOrWeight")
        product_id = item.get("id")

        # Market Fiyatı kategori metadata'sını matcher'a kadar koru.
        main_category = item.get("main_category")
        menu_category = item.get("menu_category")
        categories = item.get("categories") or []

        for depot in item.get("productDepotInfoList", []):
            price = depot.get("price")

            if not title or price is None:
                continue

            products.append(
                {
                    "name": title,
                    "title": title,
                    "brand": brand,
                    "price": float(price),
                    "market": depot.get("marketAdi"),
                    "market_name": depot.get("marketAdi"),
                    "depot_id": depot.get("depotId"),
                    "depot_name": depot.get("depotName"),
                    "latitude": depot.get("latitude"),
                    "longitude": depot.get("longitude"),
                    "unit_price": depot.get("unitPriceValue"),
                    "unit_price_text": depot.get("unitPrice"),
                    "size": size_text,
                    "image": image_url,
                    "image_url": image_url,
                    "product_id": product_id,
                    "main_category": main_category,
                    "menu_category": menu_category,
                    "categories": categories,
                    "index_time": depot.get("indexTime"),
                    "discount": depot.get("discount"),
                    "discountless_price": depot.get("discountlessPrice"),
                    "promotion_text": depot.get("promotionText"),
                    "source": "marketfiyati",
                }
            )

    return products


def get_nearby_depots(
    latitude: float,
    longitude: float,
    distance: int = 1,
    probe_query: str = "elma",
    size: int = 24,
):
    """
    Market Fiyatı facetMap.offer_depot üzerinden,
    verilen koordinata göre görünen yakın depot ID'lerini döndürür.

    Bu fonksiyon ürün stok doğrulaması yapmaz.
    Sadece konum için aday şube/depot listesini üretir.
    """

    url = f"{BASE_URL}/search"

    payload = {
        "keywords": probe_query,
        "pages": 0,
        "size": size,
        "latitude": latitude,
        "longitude": longitude,
        "distance": distance,
    }

    data = _post_market_fiyati_search(
        payload,
        "yakın şube",
    )

    if data is None:
        return []

    facet_map = data.get("facetMap") or {}
    offer_depot = facet_map.get("offer_depot") or []

    depot_ids = []

    for depot in offer_depot:
        if not isinstance(depot, dict):
            continue

        depot_id = depot.get("name")

        if not depot_id:
            continue

        depot_ids.append(str(depot_id))

    # Sıra korunarak tekrarları temizle.
    return list(dict.fromkeys(depot_ids))


if __name__ == "__main__":
    results = search_market_fiyati("süt")

    print(f"\n✅ {len(results)} market/ürün sonucu bulundu\n")

    for product in results[:20]:
        print(
            f"{product['market']} | "
            f"{product['name']} | "
            f"{product['price']} TL | "
            f"{product['size']} | "
            f"{product['depot_name']}"
        )