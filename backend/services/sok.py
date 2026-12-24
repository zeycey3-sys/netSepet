import httpx
import re
from datetime import datetime, timezone
from urllib.parse import quote
from html import unescape


BASE_URL = "https://www.sokmarket.com.tr/arama"
SITE_URL = "https://www.sokmarket.com.tr"


# =========================================================
# FİYAT PARSE
# =========================================================

def parse_price(price_text: str):
    """
    Türkçe fiyat formatlarını güvenli şekilde float'a çevirir.

    Örnek:
        33,50       -> 33.50
        1.299,95    -> 1299.95
        33.50       -> 33.50
        1.299       -> 1299
    """

    if price_text is None:
        return None

    text = str(price_text)

    text = unescape(text)

    text = (
        text
        .replace("₺", "")
        .replace("TL", "")
        .replace("tl", "")
        .replace(" ", "")
        .replace("\xa0", "")
        .strip()
    )

    if not text:
        return None

    # Sadece sayı ve ayraçları bırak
    text = re.sub(r"[^0-9,.\-]", "", text)

    if not text:
        return None

    try:

        # Türkçe format:
        # 1.299,95
        if "," in text:

            text = text.replace(".", "")
            text = text.replace(",", ".")

            return float(text)

        # Burada önemli nokta:
        #
        # 1299.95 -> 1299.95
        # 1.299   -> 1299
        #
        # Tek bir nokta varsa ve noktadan sonra
        # tam olarak 2 basamak varsa ondalık kabul ediyoruz.

        if text.count(".") == 1:

            left, right = text.split(".")

            if len(right) == 2:

                return float(text)

            return float(
                text.replace(".", "")
            )

        # Birden fazla nokta:
        # 1.299.999 -> 1299999

        if text.count(".") > 1:

            return float(
                text.replace(".", "")
            )

        return float(text)

    except (ValueError, TypeError):

        return None


# =========================================================
# ÜRÜN MİKTARI
# =========================================================

def extract_amount_and_unit(product_name: str):

    if not product_name:
        return None, None

    text = str(product_name).lower()

    match = re.search(
        r"(\d+(?:[.,]\d+)?)\s*"
        r"(kg|kgs|g|gr|gram|grm|l|lt|"
        r"litre|liter|ml|cl)\b",
        text,
        re.IGNORECASE,
    )

    if not match:
        return None, None

    try:

        amount = float(
            match.group(1).replace(",", ".")
        )

    except (ValueError, TypeError):

        return None, None

    unit = match.group(2).lower()

    if unit in (
        "g",
        "gr",
        "gram",
        "grm",
    ):
        return amount, "GRAM"

    if unit in (
        "kg",
        "kgs",
    ):
        return amount, "KG"

    if unit == "ml":
        return amount, "ML"

    if unit == "cl":
        return amount, "CL"

    if unit in (
        "l",
        "lt",
        "litre",
        "liter",
    ):
        return amount, "LITER"

    return None, None


# =========================================================
# KG FİYATI
# =========================================================

def calculate_price_per_kg(
    price,
    amount,
    unit,
):

    if price is None or amount is None:
        return None

    try:

        if amount <= 0:
            return None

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

    except (
        ZeroDivisionError,
        TypeError,
        ValueError,
    ):

        return None

    return None


# =========================================================
# LİTRE FİYATI
# =========================================================

def calculate_price_per_liter(
    price,
    amount,
    unit,
):

    if price is None or amount is None:
        return None

    try:

        if amount <= 0:
            return None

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

    except (
        ZeroDivisionError,
        TypeError,
        ValueError,
    ):

        return None

    return None


# =========================================================
# HTML TEMİZLE
# =========================================================

def clean_html_text(value):

    if not value:
        return ""

    value = re.sub(
        r"<[^>]+>",
        " ",
        value,
    )

    value = unescape(value)

    value = value.replace(
        "\xa0",
        " ",
    )

    value = re.sub(
        r"\s+",
        " ",
        value,
    )

    return value.strip()


# =========================================================
# URL BUL
# =========================================================

def extract_url_from_html(
    html,
    title_start,
):

    # Ürün URL'si genellikle başlığın
    # hemen öncesindeki <a> içerisinde bulunuyor.
    #
    # Önce sadece başlığa yakın bölgeye bakıyoruz.
    # Böylece başka ürünün URL'sini almıyoruz.

    start = max(
        0,
        title_start - 1200,
    )

    section = html[
        start:title_start
    ]

    links = re.findall(
        r'<a[^>]+href=["\']([^"\']+)["\']',
        section,
        re.IGNORECASE,
    )

    if not links:
        return None

    # En yakın linki tercih et.
    href = unescape(
        links[-1]
    ).strip()

    if href.startswith("/"):
        return SITE_URL + href

    if href.startswith("http"):
        return href

    return None


# =========================================================
# FİYAT BUL
# =========================================================

def extract_price_after_title(
    html,
    title_end,
):

    """
    KRİTİK DÜZELTME:

    Eski kod ürün başlığının hem öncesine
    hem sonrasına bakıyordu.

    Bu nedenle önceki ürünün fiyatı
    yanlışlıkla alınabiliyordu.

    Artık fiyatı SADECE başlıktan SONRA
    arıyoruz.
    """

    # Bir sonraki ürün başlığına kadar bakmak
    # daha güvenli.

    next_title_match = re.search(
        r'<h2\b',
        html[title_end:],
        re.IGNORECASE,
    )

    if next_title_match:

        search_end = (
            title_end
            + next_title_match.start()
        )

    else:

        search_end = min(
            len(html),
            title_end + 2500,
        )

    section = html[
        title_end:search_end
    ]

    # -----------------------------------------------------
    # 1. İNDİRİMLİ FİYAT
    # -----------------------------------------------------

    discounted_patterns = [

        r'data-testid=["\']discountedPrice["\'][^>]*>\s*([^<]+)',

        r'data-testid=["\'][^"\']*discounted[^"\']*["\'][^>]*>\s*([^<]+)',

        r'class=["\'][^"\']*(?:discountedPrice|discounted-price|discount-price)[^"\']*["\'][^>]*>\s*([^<]+)',

    ]

    for pattern in discounted_patterns:

        match = re.search(
            pattern,
            section,
            re.IGNORECASE | re.DOTALL,
        )

        if match:

            price = parse_price(
                match.group(1)
            )

            if price is not None and price > 0:

                return price


    # -----------------------------------------------------
    # 2. NORMAL FİYAT
    # -----------------------------------------------------

    normal_patterns = [

        r'data-testid=["\']price["\'][^>]*>\s*([^<]+)',

        r'data-testid=["\'][^"\']*price[^"\']*["\'][^>]*>\s*([^<]+)',

        r'class=["\'][^"\']*(?:productPrice|product-price|price)[^"\']*["\'][^>]*>\s*([^<]+)',

    ]

    for pattern in normal_patterns:

        matches = re.findall(
            pattern,
            section,
            re.IGNORECASE | re.DOTALL,
        )

        for raw_price in matches:

            price = parse_price(
                raw_price
            )

            if price is not None and price > 0:

                return price


    # -----------------------------------------------------
    # 3. SON ÇARE: TÜRK LİRASI
    # -----------------------------------------------------

    price_matches = re.findall(
        r'(\d{1,3}(?:[.]\d{3})*(?:,\d{2})?)\s*₺',
        section,
        re.IGNORECASE,
    )

    parsed_prices = []

    for raw_price in price_matches:

        price = parse_price(
            raw_price
        )

        if price is not None and price > 0:

            parsed_prices.append(
                price
            )

    if parsed_prices:

        # Eğer iki fiyat varsa:
        #
        # 59,90₺49,90₺
        #
        # küçük olan genellikle güncel
        # indirimli fiyattır.

        return min(
            parsed_prices
        )

    return None



# =========================================================
# ŞOK ÜRÜN GÖRSELİ
# =========================================================

def extract_image_near_title(
    html: str,
    title_position: int,
):
    """
    Ürün başlığına en yakın ŞOK product-thumb görselini bulur.

    ŞOK HTML örneği:
      <img
        src="https://images.ceptesok.com/...png"
        alt="product-thumb"
      />
    """

    if not html:
        return None

    # Ürün görseli genellikle başlıktan hemen önce aynı kartın
    # içinde bulunuyor. Hem önceyi hem sonrayı kontrol ediyoruz.
    window_start = max(
        0,
        title_position - 5000,
    )

    window_end = min(
        len(html),
        title_position + 5000,
    )

    fragment = html[
        window_start:window_end
    ]

    candidates = []

    for image_match in re.finditer(
        r'<img\b[^>]*>',
        fragment,
        re.IGNORECASE | re.DOTALL,
    ):
        tag = image_match.group(0)

        # Ürün thumbnail olmayan site görsellerini alma.
        if (
            "product-thumb"
            not in tag.lower()
            and "images.ceptesok.com"
            not in tag.lower()
        ):
            continue

        src_match = re.search(
            r'\bsrc=["\']([^"\']+)["\']',
            tag,
            re.IGNORECASE,
        )

        if not src_match:
            continue

        image_url = (
            src_match
            .group(1)
            .strip()
        )

        if not image_url:
            continue

        absolute_position = (
            window_start
            + image_match.start()
        )

        distance = abs(
            absolute_position
            - title_position
        )

        candidates.append(
            (
                distance,
                image_url,
            )
        )

    if not candidates:
        return None

    candidates.sort(
        key=lambda item: item[0]
    )

    return candidates[0][1]


# =========================================================
# ÜRÜNLERİ ÇIKAR
# =========================================================

def extract_products(html: str):

    results = []

    if not html:
        return results

    # -----------------------------------------------------
    # Ürün başlıklarını bul
    # -----------------------------------------------------

    title_pattern = re.compile(
        r'<h2\b[^>]*>'
        r'(.*?)'
        r'</h2>',
        re.IGNORECASE | re.DOTALL,
    )

    title_matches = list(
        title_pattern.finditer(html)
    )

    for match in title_matches:

        raw_name = match.group(1)

        name = clean_html_text(
            raw_name
        )

        if not name:
            continue

        # -------------------------------------------------
        # Fiyatı BAŞLIKTAN SONRA ara
        # -------------------------------------------------

        price = extract_price_after_title(
            html,
            match.end(),
        )

        if price is None:
            continue

        if price <= 0:
            continue

        # -------------------------------------------------
        # URL
        # -------------------------------------------------

        url = extract_url_from_html(
            html,
            match.start(),
        )

        # -------------------------------------------------
        # Ürün görseli
        # -------------------------------------------------

        image = extract_image_near_title(
            html,
            match.start(),
        )

        # -------------------------------------------------
        # Miktar
        # -------------------------------------------------

        amount, unit = (
            extract_amount_and_unit(
                name
            )
        )

        # -------------------------------------------------
        # Birim fiyatlar
        # -------------------------------------------------

        price_per_kg = (
            calculate_price_per_kg(
                price,
                amount,
                unit,
            )
        )

        price_per_liter = (
            calculate_price_per_liter(
                price,
                amount,
                unit,
            )
        )

        results.append({

            "market":
                "ŞOK",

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

            "image":
                image,

            "fetched_at":
                datetime.now(
                    timezone.utc
                ).isoformat(),
        })


    # =====================================================
    # DUPLICATE TEMİZLEME
    # =====================================================

    unique_results = []

    seen = set()

    for product in results:

        name_key = re.sub(
            r"\s+",
            " ",
            product["name"]
            .lower()
            .strip(),
        )

        price_key = round(
            float(
                product["price"]
            ),
            2,
        )

        key = (
            name_key,
            price_key,
        )

        if key in seen:
            continue

        seen.add(key)

        unique_results.append(
            product
        )

    return unique_results


# =========================================================
# ŞOK ARAMA
# =========================================================

def search_sok(query: str):

    try:

        query = (
            query
            .strip()
        )

        if not query:

            return {
                "success": False,
                "market": "ŞOK",
                "message":
                    "Arama sorgusu boş.",
                "query": query,
                "results": [],
            }

        params = {
            "q": query,
        }

        headers = {

            "Accept": (
                "text/html,"
                "application/xhtml+xml,"
                "application/xml;q=0.9,"
                "*/*;q=0.8"
            ),

            "Accept-Language":
                "tr-TR,tr;q=0.9",

            "User-Agent": (
                "Mozilla/5.0 "
                "(Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/605.1.15 "
                "(KHTML, like Gecko) "
                "Version/26.5.2 Safari/605.1.15"
            ),

            "Referer":
                "https://www.sokmarket.com.tr/",

            "Sec-Fetch-Site":
                "same-origin",

            "Sec-Fetch-Mode":
                "navigate",

            "Sec-Fetch-Dest":
                "document",
        }

        # -------------------------------------------------
        # HTTP
        # -------------------------------------------------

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

                "market":
                    "ŞOK",

                "message":
                    (
                        "ŞOK arama isteği başarısız: "
                        f"HTTP {response.status_code}"
                    ),

                "query":
                    query,

                "results":
                    [],
            }

        # -------------------------------------------------
        # Encoding
        # -------------------------------------------------

        response.encoding = "utf-8"

        html = response.text

        # -------------------------------------------------
        # Ürünleri çıkar
        # -------------------------------------------------

        results = extract_products(
            html
        )

        return {

            "success":
                True,

            "market":
                "ŞOK",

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
                "ŞOK",

            "message":
                f"Bağlantı hatası: {str(e)}",

            "query":
                query,

            "results":
                [],
        }


    except Exception as e:

        return {

            "success":
                False,

            "market":
                "ŞOK",

            "message":
                f"Beklenmeyen hata: {str(e)}",

            "query":
                query,

            "results":
                [],
        }