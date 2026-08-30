import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from services.migros import search_migros
from services.sok import search_sok
from services.a101 import search_a101
from services.macrocenter import search_macrocenter
from services.gemini_parser import parse_shopping_list_with_gemini
from typing import Dict, List



MARKETS = {
    "Migros": search_migros,
    "ŞOK": search_sok,
    "A101": search_a101,
    "Macrocenter": search_macrocenter,
}

app = FastAPI(title="netSepet API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class BasketRequest(BaseModel):
    user_input: str

class AIParseRequest(BaseModel):
    user_input: str


@app.post("/api/ai-parse")
def ai_parse(request: AIParseRequest):
    user_input = (request.user_input or "").strip()

    if not user_input:
        return {
            "status": "error",
            "message": "Alışveriş listesi boş.",
            "items": [],
        }

    try:
        items = parse_shopping_list_with_gemini(user_input)

        print("\n🤖 GEMINI AI PARSER")
        print("📥 Kullanıcı:", user_input)
        print("📦 AI ürünleri:", items)

        return {
            "status": "success",
            "original_input": user_input,
            "items": items,
        }

    except Exception as error:
        print("❌ GEMINI AI HATASI:", error)

        return {
            "status": "error",
            "message": "AI alışveriş listesini analiz edemedi.",
            "items": [],
        }


def normalize_text(text: str) -> str:
    if not text:
        return ""

    text = str(text).lower().strip()
    replacements = {
        "ı": "i",
        "ş": "s",
        "ğ": "g",
        "ü": "u",
        "ö": "o",
        "ç": "c",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)

    text = unicodedata.normalize("NFKD", text)
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def tokenize(text: str) -> List[str]:
    normalized = normalize_text(text)
    return normalized.split() if normalized else []


def extract_size_value(text: str) -> Tuple[Optional[float], Optional[str]]:
    if not text:
        return None, None

    raw = str(text).lower().strip().replace(",", ".")
    replacements = {
        "ı": "i",
        "ş": "s",
        "ğ": "g",
        "ü": "u",
        "ö": "o",
        "ç": "c",
    }
    for old, new in replacements.items():
        raw = raw.replace(old, new)

    match = re.search(r"(?<!\d)(\d+(?:\.\d+)?)\s*ml\b", raw)
    if match:
        return float(match.group(1)) / 1000.0, "L"

    match = re.search(r"(?<!\d)(\d+(?:\.\d+)?)\s*(?:l|lt|litre|liter)\b", raw)
    if match:
        return float(match.group(1)), "L"

    match = re.search(r"(?<!\d)(\d+(?:\.\d+)?)\s*(?:g|gr|gram)\b", raw)
    if match:
        return float(match.group(1)) / 1000.0, "KG"

    match = re.search(r"(?<!\d)(\d+(?:\.\d+)?)\s*(?:kg|kilo)\b", raw)
    if match:
        return float(match.group(1)), "KG"

    return None, None


def extract_count_value(text: str) -> Optional[int]:
    if not text:
        return None

    raw = str(text).lower().strip()
    replacements = {
        "ı": "i",
        "ş": "s",
        "ğ": "g",
        "ü": "u",
        "ö": "o",
        "ç": "c",
    }
    for old, new in replacements.items():
        raw = raw.replace(old, new)

    match = re.search(r"(?<!\d)(\d{1,3})\s*['’]?\s*(?:li|lu)\b", raw)
    if match:
        return int(match.group(1))

    match = re.search(r"(?<!\d)(\d{1,3})\s*adet\b", raw)
    if match:
        return int(match.group(1))

    return None


def build_market_search_query(original_item: str) -> str:
    if not original_item:
        return ""

    query = str(original_item).strip()
    query = re.sub(
        r"(?<!\d)\d{1,3}\s*['’]?\s*(?:li|lu)\b",
        " ",
        query,
        flags=re.IGNORECASE,
    )
    query = re.sub(
        r"(?<!\d)\d{1,3}\s*adet\b",
        " ",
        query,
        flags=re.IGNORECASE,
    )
    query = re.sub(
        r"(?<!\d)\d+(?:[\.,]\d+)?\s*(?:ml|l|lt|litre|liter|g|gr|gram|kg|kilo)\b",
        " ",
        query,
        flags=re.IGNORECASE,
    )
    query = re.sub(r"\s+", " ", query).strip()
    return query or original_item.strip()


PRODUCT_TYPES = {
    "laktozsuz_sut": {"required": ["laktozsuz", "sut"]},
    "sut": {"required": ["sut"]},
    "su": {"required": ["su"]},
    "yumurta": {"required": ["yumurta"]},
    "kiyma": {"required": ["kiyma"]},
    "tavuk": {"required": ["tavuk"]},
    "elma": {"required": ["elma"]},
    "kefir": {"required": ["kefir"]},
    "yogurt": {"required": ["yogurt"]},
    "labne": {"required": ["labne"]},
    "salca": {"required": ["salca"]},
    "makarna": {"required": ["makarna"]},
    "kabartma_tozu": {"required": ["kabartma", "tozu"]},
    "cola_zero": {"required": ["cola", "zero"]},
    "kahve": {"required": ["kahve"]},
}


def word_matches_product_word(requested_word: str, product_word: str) -> bool:
    requested_word = normalize_text(requested_word)
    product_word = normalize_text(product_word)

    if not requested_word or not product_word:
        return False
    if requested_word == product_word:
        return True

    allowed_suffixes = [
        "lar",
        "ler",
        "i",
        "u",
        "a",
        "e",
        "da",
        "de",
        "dan",
        "den",
        "in",
        "un",
        "nin",
        "nun",
        "si",
        "su",
        "yi",
        "yu",
    ]
    return any(product_word == requested_word + suffix for suffix in allowed_suffixes)


def detect_product_type(text: str) -> Optional[str]:
    words = tokenize(text)
    if not words:
        return None

    if "meyve" in words and any(w in {"su", "suyu"} for w in words):
        return None

    ordered_types = [
        "laktozsuz_sut",
        "kabartma_tozu",
        "cola_zero",
        "yumurta",
        "kiyma",
        "kefir",
        "yogurt",
        "labne",
        "salca",
        "makarna",
        "kahve",
        "tavuk",
        "elma",
        "sut",
        "su",
    ]

    for product_type in ordered_types:
        required = PRODUCT_TYPES[product_type]["required"]
        if all(
            any(word_matches_product_word(required_word, word) for word in words)
            for required_word in required
        ):
            return product_type
    return None


def is_same_product_category(query: str, product_name: str) -> bool:
    query_type = detect_product_type(query)
    if query_type is None:
        return True
    return query_type == detect_product_type(product_name)


KNOWN_BRANDS = [
    "sutas",
    "pinar",
    "sek",
    "icim",
    "mis",
    "migros",
    "torku",
    "danone",
    "altinkilic",
    "coca cola",
    "pepsi",
    "crown",
    "bi cola",
    "tat",
    "tukas",
    "burcu",
    "oncu",
    "cokca",
    "barilla",
    "filiz",
    "nuhun ankara",
    "piyale",
    "ulker",
    "eker",
    "yorsan",
    "aytac",
    "hamidiye",
]


def contains_phrase_words(text: str, phrase: str) -> bool:
    text_words = tokenize(text)
    phrase_words = tokenize(phrase)
    if not phrase_words:
        return False

    size = len(phrase_words)
    for i in range(len(text_words) - size + 1):
        if text_words[i : i + size] == phrase_words:
            return True
    return False


def detect_brand(text: str) -> List[str]:
    return [brand for brand in KNOWN_BRANDS if contains_phrase_words(text, brand)]


STOP_WORDS = {
    "bir",
    "iki",
    "uc",
    "dort",
    "bes",
    "adet",
    "paket",
    "paketi",
    "tane",
    "gram",
    "gr",
    "g",
    "kg",
    "kilo",
    "litre",
    "liter",
    "lt",
    "l",
    "ml",
}


def get_meaningful_tokens(text: str) -> List[str]:
    result = []
    for token in tokenize(text):
        if token in STOP_WORDS or token.isdigit():
            continue
        if re.fullmatch(r"\d+(?:li|lu)", token):
            continue
        result.append(token)
    return result


def get_required_product_words(query: str) -> List[str]:
    if not query:
        return []

    clean_query = str(query)
    clean_query = re.sub(
        r"(?<!\d)\d{1,3}\s*['’]?\s*(?:li|lu)\b",
        " ",
        clean_query,
        flags=re.IGNORECASE,
    )
    clean_query = re.sub(
        r"(?<!\d)\d{1,3}\s*adet\b",
        " ",
        clean_query,
        flags=re.IGNORECASE,
    )
    clean_query = re.sub(
        r"(?<!\d)\d+(?:[\.,]\d+)?\s*(?:ml|l|lt|litre|liter|g|gr|gram|kg|kilo)\b",
        " ",
        clean_query,
        flags=re.IGNORECASE,
    )
    return get_meaningful_tokens(clean_query)


def has_required_product_words(query: str, product_name: str) -> bool:
    required_words = get_required_product_words(query)
    product_words = tokenize(product_name)

    if not required_words:
        return True
    if not product_words:
        return False

    for requested_word in required_words:
        if not any(
            word_matches_product_word(requested_word, product_word)
            for product_word in product_words
        ):
            return False
    return True


CRITICAL_FEATURES = [
    "laktozsuz",
    "organik",
    "sekersiz",
    "suzme",
    "zero",
    "proteinli",
    "glutensiz",
    "light",
    "tam yagli",
    "yarim yagli",
]


def critical_features_match(query: str, product_name: str) -> bool:
    query_normalized = normalize_text(query)
    product_normalized = normalize_text(product_name)

    for feature in CRITICAL_FEATURES:
        normalized_feature = normalize_text(feature)
        if normalized_feature in query_normalized and normalized_feature not in product_normalized:
            return False
    return True


AROMA_WORDS = [
    "cilek",
    "muz",
    "vanilya",
    "kakao",
    "cikolata",
    "karamel",
    "kahve",
    "findik",
    "badem",
    "meyveli",
    "orman meyveli",
]


def aroma_match(query: str, product_name: str) -> bool:
    query_normalized = normalize_text(query)
    product_normalized = normalize_text(product_name)

    query_aromas = [
        normalize_text(aroma)
        for aroma in AROMA_WORDS
        if normalize_text(aroma) in query_normalized
    ]

    if not query_aromas:
        return not any(normalize_text(aroma) in product_normalized for aroma in AROMA_WORDS)

    return all(aroma in product_normalized for aroma in query_aromas)


def exact_size_match(query: str, product_name: str) -> bool:
    requested_value, requested_unit = extract_size_value(query)

    if requested_value is None:
        return True

    product_value, product_unit = extract_size_value(product_name)

    # Paketli ürün:
    # 2 L istek + 1 L ürün = 2 paket
    # 2 L istek + 500 ml ürün = 4 paket
    if product_value is not None:
        if requested_unit != product_unit:
            return False

        if product_value <= 0:
            return False

        ratio = requested_value / product_value
        rounded_ratio = round(ratio)

        return (
            rounded_ratio >= 1
            and abs(ratio - rounded_ratio) <= 0.001
        )

    # Tartılarak KG ile satılan ürün:
    # Örn. "Dana Kıymalık Kg"
    raw_name = normalize_text(product_name)

    if requested_unit == "KG":
        if re.search(r"\b(?:kg|kilo)\b", raw_name):
            return requested_value > 0

    return False


def get_purchase_multiplier(
    query: str,
    product_name: str,
) -> Optional[float]:
    requested_value, requested_unit = extract_size_value(query)

    # Kullanıcı miktar belirtmediyse 1 ürün.
    if requested_value is None:
        return 1.0

    product_value, product_unit = extract_size_value(product_name)

    # Paketli ürün.
    if product_value is not None:
        if requested_unit != product_unit:
            return None

        if product_value <= 0:
            return None

        ratio = requested_value / product_value
        rounded_ratio = round(ratio)

        if (
            rounded_ratio >= 1
            and abs(ratio - rounded_ratio) <= 0.001
        ):
            return float(rounded_ratio)

        return None

    # Tartılarak KG ile satılan ürün.
    raw_name = normalize_text(product_name)

    if requested_unit == "KG":
        if re.search(r"\b(?:kg|kilo)\b", raw_name):
            return float(requested_value)

    return None


def exact_count_match(query: str, product_name: str) -> bool:
    requested_count = extract_count_value(query)

    if requested_count is None:
        return True

    product_count = extract_count_value(product_name)

    return (
        product_count is not None
        and requested_count == product_count
    )


def exact_brand_match(query: str, product_name: str) -> bool:
    query_brands = detect_brand(query)

    if not query_brands:
        return True

    product_brands = detect_brand(product_name)

    return bool(
        set(query_brands).intersection(product_brands)
    )


def is_strict_match(query: str, product_name: str) -> bool:
    if not query or not product_name:
        return False

    if not has_required_product_words(query, product_name):
        return False

    if not is_same_product_category(query, product_name):
        return False

    if not critical_features_match(query, product_name):
        return False

    if not exact_brand_match(query, product_name):
        return False

    if not exact_size_match(query, product_name):
        return False

    if not exact_count_match(query, product_name):
        return False

    if not aroma_match(query, product_name):
        return False

    return True


def is_alternative_match(query: str, product_name: str) -> bool:
    if not query or not product_name:
        return False

    if not has_required_product_words(query, product_name):
        return False

    if not is_same_product_category(query, product_name):
        return False

    if not exact_size_match(query, product_name):
        return False

    if not exact_count_match(query, product_name):
        return False

    return True


def calculate_match_score(query: str, product_name: str) -> int:
    if not has_required_product_words(query, product_name):
        return 0

    score = 0

    query_tokens = set(get_meaningful_tokens(query))
    product_tokens = set(tokenize(product_name))

    for required_word in get_required_product_words(query):
        if any(
            word_matches_product_word(
                required_word,
                product_word,
            )
            for product_word in product_tokens
        ):
            score += 100

    if is_same_product_category(query, product_name):
        score += 50

    score += len(query_tokens & product_tokens) * 10

    query_brands = detect_brand(query)
    product_brands = detect_brand(product_name)

    if (
        query_brands
        and set(query_brands).intersection(product_brands)
    ):
        score += 30

    requested_size, _ = extract_size_value(query)

    if (
        requested_size is not None
        and exact_size_match(query, product_name)
    ):
        score += 25

    requested_count = extract_count_value(query)

    if (
        requested_count is not None
        and exact_count_match(query, product_name)
    ):
        score += 25

    if critical_features_match(query, product_name):
        score += 20

    if aroma_match(query, product_name):
        score += 10

    return score


def get_match_info(
    query: str,
    product_name: str,
    strict_match: bool,
    alternative_match: bool,
) -> Dict[str, str]:
    if strict_match:
        return {
            "label": "Tam eşleşme",
            "level": "exact",
        }

    if alternative_match:
        if (
            critical_features_match(query, product_name)
            and exact_brand_match(query, product_name)
            and aroma_match(query, product_name)
        ):
            return {
                "label": "Yakın eşleşme",
                "level": "near",
            }

        return {
            "label": "Alternatif",
            "level": "alternative",
        }

    return {
        "label": "Eşleşmiyor",
        "level": "invalid",
    }


def safe_float(value: Any) -> Optional[float]:
    if value is None:
        return None

    try:
        if isinstance(value, str):
            clean = (
                value
                .replace("₺", "")
                .replace("TL", "")
                .replace("tl", "")
                .strip()
            )

            if "." in clean and "," in clean:
                clean = clean.replace(".", "").replace(",", ".")
            else:
                clean = clean.replace(",", ".")

            return float(clean)

        return float(value)

    except (TypeError, ValueError):
        return None


def get_product_name(product: Dict) -> str:
    return str(
        product.get("product_name")
        or product.get("name")
        or product.get("title")
        or ""
    ).strip()


def get_product_price(product: Dict) -> Optional[float]:
    price = safe_float(product.get("price"))

    if price is None or price <= 0:
        return None

    return price


def build_options(
    products: List[Dict],
    market_name: str,
    original_item: str,
) -> Tuple[List[Dict], List[Dict]]:
    strict_options: List[Dict] = []
    alternative_options: List[Dict] = []

    print(
        f"\n🔍 BUILD OPTIONS | "
        f"{market_name} | Aranan: {original_item}"
    )
    print(f"📦 Gelen ürün sayısı: {len(products)}")

    for index, product in enumerate(products):
        if not isinstance(product, dict):
            continue

        product_name = get_product_name(product)

        if not product_name:
            continue

        unit_price = get_product_price(product)

        if unit_price is None:
            continue

        purchase_multiplier = get_purchase_multiplier(
            original_item,
            product_name,
        )

        strict_match = is_strict_match(
            original_item,
            product_name,
        )

        alternative_match = False

        if not strict_match:
            alternative_match = is_alternative_match(
                original_item,
                product_name,
            )

        if not strict_match and not alternative_match:
            continue

        # Boyutlu bir istek varsa ve satın alma miktarı
        # hesaplanamıyorsa ürünü sepete alma.
        requested_size, _ = extract_size_value(original_item)

        if (
            requested_size is not None
            and purchase_multiplier is None
        ):
            continue

        if purchase_multiplier is None:
            purchase_multiplier = 1.0

        total_price = unit_price * purchase_multiplier

        match_info = get_match_info(
            original_item,
            product_name,
            strict_match,
            alternative_match,
        )

        internal_score = calculate_match_score(
            original_item,
            product_name,
        )

        product_id = (
            product.get("product_id")
            or product.get("id")
        )

        item_obj = {
            "id": (
                product_id
                or f"{market_name}-{index}-{normalize_text(product_name)}"
            ),
            "product_id": product_id,
            "product_name": product_name,
            "name": product_name,

            # Tek ürün / kg fiyatı.
            "unit_price": round(unit_price, 2),

            # Kullanıcının istediği miktarın gerçek toplamı.
            "price": round(total_price, 2),

            # Örn:
            # 2 L süt + 1 L paket -> 2
            # 0.5 kg kıyma -> 0.5
            "purchase_quantity": purchase_multiplier,

            "amount": product.get("amount"),
            "quantity": product.get("quantity"),
            "unit": product.get("unit"),
            "market": market_name,
            "source": product.get("source", "live"),
            "url": product.get("url"),
            "image": (
                product.get("image")
                or product.get("image_url")
            ),
            "brand": product.get("brand"),
            "match_label": match_info["label"],
            "match_level": match_info["level"],
            "_internal_score": internal_score,
        }

        if strict_match:
            strict_options.append(item_obj)
        else:
            alternative_options.append(item_obj)

    strict_options.sort(
        key=lambda item: (
            -item["_internal_score"],
            item["price"],
        )
    )

    alternative_options.sort(
        key=lambda item: (
            -item["_internal_score"],
            item["price"],
        )
    )

    for item in strict_options + alternative_options:
        item.pop("_internal_score", None)

    print(
        f"📊 {market_name} / {original_item} -> "
        f"STRICT: {len(strict_options)} | "
        f"ALTERNATİF: {len(alternative_options)}"
    )

    if strict_options:
        best = strict_options[0]

        print(
            f"🏆 EN İYİ STRICT: "
            f"{best['product_name']} - "
            f"{best['price']} TL"
        )

    return strict_options, alternative_options

def parse_user_items(user_input: str) -> List[str]:
    if not user_input:
        return []

    text = str(user_input).strip()
    raw_items = re.split(r"[\n\r,;]+", text)
    items: List[str] = []

    for raw_item in raw_items:
        item = raw_item.strip()
        if not item:
            continue

        item = re.sub(r"^\s*[-•*]+\s*", "", item)
        item = re.sub(r"^\s*\d+\s*(?:\.(?!\d)|\))\s*", "", item)
        item = item.strip()

        if item:
            items.append(item)

    return items


def extract_market_products(result: Any) -> List[Dict]:
    if result is None:
        return []

    if isinstance(result, list):
        return [product for product in result if isinstance(product, dict)]

    if not isinstance(result, dict):
        return []

    for key in ["results", "products", "items"]:
        value = result.get(key)
        if isinstance(value, list):
            return [product for product in value if isinstance(product, dict)]

    data = result.get("data")
    if isinstance(data, list):
        return [product for product in data if isinstance(product, dict)]

    if isinstance(data, dict):
        for key in [
            "results",
            "products",
            "items",
            "storeProductInfos",
            "productInfos",
            "content",
        ]:
            value = data.get(key)
            if isinstance(value, list):
                return [product for product in value if isinstance(product, dict)]

    return []


def get_cheapest_option(options: List[Dict]) -> Optional[Dict]:
    if not options:
        return None
    return min(options, key=lambda item: item["price"])


@app.get("/")
def root():
    return {
        "status": "ok",
        "app": "netSepet",
        "markets": list(MARKETS.keys()),
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "markets": list(MARKETS.keys()),
    }


# ============================================================
# DİNAMİK ÜRÜN ÖNERİLERİ
# ============================================================

def get_product_name_from_result(product):
    if not isinstance(product, dict):
        return ""

    return str(
        product.get("product_name")
        or product.get("name")
        or product.get("title")
        or ""
    ).strip()


def get_results_from_market_response(response):
    """
    Market servislerinin farklı response formatlarını
    ortak liste formatına çevirir.
    """

    if isinstance(response, list):
        return response

    if not isinstance(response, dict):
        return []

    for key in [
        "results",
        "products",
        "items",
        "data",
    ]:
        value = response.get(key)

        if isinstance(value, list):
            return value

    return []


def clean_suggestion_name(product_name: str) -> str:
    """
    Gerçek market ürün isminden mümkün olduğunca
    ana ürün adını çıkarmaya çalışır.

    Örn:
    Pınar Tereyağı 500 G -> Tereyağı
    Sütaş Tam Yağlı Süt 1 L -> Tam Yağlı Süt
    """
    if not product_name:
        return ""

    text = str(product_name).strip()

    # --------------------------------------------------------
    # Gram / kilo / litre / ml temizle
    # --------------------------------------------------------
    text = re.sub(
        r"\b\d+(?:[.,]\d+)?\s*"
        r"(?:ml|l|lt|litre|liter|g|gr|gram|kg|kilo)\b",
        " ",
        text,
        flags=re.IGNORECASE,
    )

    # --------------------------------------------------------
    # Adet / paket sayıları
    # --------------------------------------------------------
    text = re.sub(
        r"\b\d+\s*['’]?\s*(?:li|lu|adet)\b",
        " ",
        text,
        flags=re.IGNORECASE,
    )

    # --------------------------------------------------------
    # Çarpan paketler
    # 4x200 ml gibi
    # --------------------------------------------------------
    text = re.sub(
        r"\b\d+\s*[xX]\s*\d+(?:[.,]\d+)?\s*"
        r"(?:ml|l|g|gr|kg)?\b",
        " ",
        text,
        flags=re.IGNORECASE,
    )

    # --------------------------------------------------------
    # Bilinen markayı baştan kaldır
    # Eğer KNOWN_BRANDS main.py içinde varsa onu kullanır.
    # --------------------------------------------------------
    try:
        brands = KNOWN_BRANDS
    except NameError:
        brands = []

    normalized_text = normalize_text(text)

    for brand in sorted(
        brands,
        key=lambda x: len(str(x)),
        reverse=True,
    ):
        normalized_brand = normalize_text(str(brand))

        if normalized_text.startswith(
            normalized_brand + " "
        ):
            words = text.split()

            brand_word_count = len(
                str(brand).split()
            )

            text = " ".join(
                words[brand_word_count:]
            ).strip()

            break

    # --------------------------------------------------------
    # Fazla boşluk
    # --------------------------------------------------------
    text = re.sub(r"\s+", " ", text).strip()

    # Başta/sonda tire vs.
    text = text.strip("-–— ")

    return text


def extract_suggestion_size(product_name: str):
    """
    Ürün isminden kullanıcıya gösterilecek
    gramaj / litre / adet değerini çıkarır.
    """

    if not product_name:
        return None

    text = str(product_name)

    # ml
    match = re.search(
        r"\b(\d+(?:[.,]\d+)?)\s*ml\b",
        text,
        flags=re.IGNORECASE,
    )
    if match:
        return f"{match.group(1)} ml"

    # litre
    match = re.search(
        r"\b(\d+(?:[.,]\d+)?)\s*"
        r"(?:l|lt|litre|liter)\b",
        text,
        flags=re.IGNORECASE,
    )
    if match:
        return f"{match.group(1)} L"

    # gram
    match = re.search(
        r"\b(\d+(?:[.,]\d+)?)\s*"
        r"(?:g|gr|gram)\b",
        text,
        flags=re.IGNORECASE,
    )
    if match:
        return f"{match.group(1)} g"

    # kg
    match = re.search(
        r"\b(\d+(?:[.,]\d+)?)\s*"
        r"(?:kg|kilo)\b",
        text,
        flags=re.IGNORECASE,
    )
    if match:
        return f"{match.group(1)} kg"

    # adet
    match = re.search(
        r"\b(\d+)\s*['’]?\s*(?:li|lu|adet)\b",
        text,
        flags=re.IGNORECASE,
    )
    if match:
        return f"{match.group(1)} adet"

    return None


def extract_suggestion_brand(product_name: str):
    if not product_name:
        return None

    try:
        brands = KNOWN_BRANDS
    except NameError:
        return None

    normalized_name = normalize_text(product_name)

    for brand in sorted(
        brands,
        key=lambda x: len(str(x)),
        reverse=True,
    ):
        normalized_brand = normalize_text(str(brand))

        if (
            normalized_name == normalized_brand
            or normalized_name.startswith(
                normalized_brand + " "
            )
        ):
            return str(brand).title()

    return None


@app.get("/api/product-suggestions")
def product_suggestions(q: str = ""):
    query = str(q or "").strip()

    # 2 karakterden önce marketleri boşuna çağırma
    if len(query) < 2:
        return {
            "status": "success",
            "query": query,
            "suggestions": [],
        }

    grouped = {}

    # ========================================================
    # TÜM MARKETLERİ ARA
    # ========================================================
    for market_name, search_function in MARKETS.items():
        try:
            response = search_function(query)

            products = get_results_from_market_response(
                response
            )

            # Her marketten ilk 20 yeterli.
            # Autocomplete için 100 ürün çekmeye gerek yok.
            for product in products[:20]:
                product_name = (
                    get_product_name_from_result(
                        product
                    )
                )

                if not product_name:
                    continue

                # Kullanıcının yazdığı kelime gerçekten
                # ürün isminde bulunuyor mu?
                normalized_query = normalize_text(query)
                normalized_product = normalize_text(
                    product_name
                )

                if (
                    normalized_query
                    not in normalized_product
                ):
                    continue

                base_name = clean_suggestion_name(
                    product_name
                )

                if not base_name:
                    continue

                key = normalize_text(base_name)

                if not key:
                    continue

                if key not in grouped:
                    grouped[key] = {
                        "name": base_name,
                        "brands": set(),
                        "sizes": set(),
                        "markets": set(),
                        "examples": [],
                    }

                brand = extract_suggestion_brand(
                    product_name
                )

                size = extract_suggestion_size(
                    product_name
                )

                if brand:
                    grouped[key]["brands"].add(
                        brand
                    )

                if size:
                    grouped[key]["sizes"].add(
                        size
                    )

                grouped[key]["markets"].add(
                    market_name
                )

                if (
                    len(
                        grouped[key]["examples"]
                    )
                    < 3
                ):
                    grouped[key]["examples"].append(
                        product_name
                    )

        except Exception as exc:
            print(
                f"⚠️ ÖNERİ HATASI | "
                f"{market_name} | {query} | {exc}"
            )

    # ========================================================
    # SONUÇLARI FRONTEND İÇİN HAZIRLA
    # ========================================================
    suggestions = []

    normalized_query = normalize_text(query)

    for item in grouped.values():
        normalized_name = normalize_text(
            item["name"]
        )

        # Başlangıç eşleşmesi daha üstte çıksın
        starts = normalized_name.startswith(
            normalized_query
        )

        suggestions.append({
            "name": item["name"],
            "brands": sorted(
                list(item["brands"])
            ),
            "sizes": sorted(
                list(item["sizes"])
            ),
            "markets": sorted(
                list(item["markets"])
            ),
            "examples": item["examples"],
            "_starts": starts,
        })

    suggestions.sort(
        key=lambda x: (
            not x["_starts"],
            len(x["name"]),
            x["name"],
        )
    )

    suggestions = suggestions[:8]

    for item in suggestions:
        item.pop("_starts", None)

    return {
        "status": "success",
        "query": query,
        "suggestions": suggestions,
    }


@app.post("/api/optimize-basket")
def optimize_basket(request: BasketRequest):
    user_input = (request.user_input or "").strip()

    if not user_input:
        return {
            "status": "error",
            "message": "Alışveriş listesi boş.",
            "analysis": {
                "requested_items": [],
                "single_market_options": {},
                "markets": list(MARKETS.keys()),
            },
        }

    items = parse_user_items(user_input)

    print("\n==============================================")
    print("🛒 NETSEPET SEPET OPTİMİZASYONU")
    print("==============================================")
    print("📥 GELEN HAM METİN:")
    print(repr(user_input))
    print("📋 AYRILAN ÜRÜNLER:", items)
    print("🔢 ÜRÜN SAYISI:", len(items))

    market_data: Dict[str, Dict[str, Dict[str, List[Dict]]]] = {
        market_name: {} for market_name in MARKETS
    }

    for original_item in items:
        search_query = build_market_search_query(original_item)
        print(f"\n🔎 ORİJİNAL ARAMA: {original_item} -> MARKET SORGUSU: {search_query}")

        for market_name, search_function in MARKETS.items():
            try:
                print(f"🏪 {market_name} aranıyor...")
                result = search_function(search_query)
                products = extract_market_products(result)
                strict_options, alternative_options = build_options(
                    products,
                    market_name,
                    original_item,
                )
                market_data[market_name][original_item] = {
                    "options": strict_options,
                    "alternatives": alternative_options,
                }
            except Exception as error:
                print(f"❌ {market_name} ARAMA HATASI: {error}")
                market_data[market_name][original_item] = {
                    "options": [],
                    "alternatives": [],
                }

    # ========================================================
    # SINGLE MARKET OPTIONS
    # ========================================================
    single_market_options: Dict[str, Dict[str, Any]] = {}

    for market_name in MARKETS:
        basket_items: List[Dict] = []
        selected_items: List[Dict] = []
        missing_items: List[str] = []
        total = 0.0

        for original_item in items:
            item_data = market_data.get(market_name, {}).get(
                original_item,
                {"options": [], "alternatives": []},
            )
            strict_options = item_data.get("options", [])
            alternative_options = item_data.get("alternatives", [])

            # Ürün karşılaştırma: her istek ayrı bir kayıt olarak korunur.
            basket_items.append(
                {
                    "item": original_item,
                    "item_name": original_item,
                    "original_item": original_item,
                    "requested_item": original_item,
                    "options": strict_options,
                    "alternatives": alternative_options,
                }
            )

            # Tek market sepetine yalnızca strict ürün otomatik girer.
            cheapest = get_cheapest_option(strict_options)
            if cheapest is None:
                missing_items.append(original_item)
                continue

            selected_item = dict(cheapest)
            selected_item["item"] = original_item
            selected_item["item_name"] = original_item
            selected_item["original_item"] = original_item
            selected_item["requested_item"] = original_item
            selected_items.append(selected_item)
            total += float(selected_item["price"])

        # Bu blok original_item döngüsünün DIŞINDA,
        # market_name döngüsünün İÇİNDE olmalı.
        single_market_options[market_name] = {
            "items": basket_items,
            "cheapest_items": selected_items,
            "total": round(total, 2),
            "missing_items": missing_items,
            "complete": len(missing_items) == 0,
        }

        print(f"\n🛒 {market_name} SEPETİ")
        print(f"📦 İstenen ürün sayısı: {len(items)}")
        print(f"✅ Sepete eklenen: {len(selected_items)}")
        print(f"❌ Bulunamayan: {len(missing_items)}")
        print(f"💰 Toplam: {round(total, 2)} TL")

    # ========================================================
    # KARMA SEPET
    # ========================================================
    mixed_items: List[Dict] = []
    mixed_missing_items: List[str] = []
    mixed_total = 0.0

    for original_item in items:
        all_strict_options: List[Dict] = []

        for market_name in MARKETS:
            item_data = market_data.get(market_name, {}).get(original_item, {})
            all_strict_options.extend(item_data.get("options", []))

        cheapest = get_cheapest_option(all_strict_options)
        if cheapest is None:
            mixed_missing_items.append(original_item)
            continue

        selected = dict(cheapest)
        selected["item"] = original_item
        selected["item_name"] = original_item
        selected["original_item"] = original_item
        selected["requested_item"] = original_item
        mixed_items.append(selected)
        mixed_total += float(selected["price"])

    mixed_market_option = {
        "items": mixed_items,
        "cheapest_items": mixed_items,
        "total": round(mixed_total, 2),
        "missing_items": mixed_missing_items,
        "complete": len(mixed_missing_items) == 0,
    }

    # ========================================================
    # EN FAZLA 2 MARKET OPTİMİZASYONU
    # ========================================================
    from itertools import combinations

    two_market_options: List[Dict] = []

    market_names = list(MARKETS.keys())

    for market_pair in combinations(market_names, 2):
        pair_items: List[Dict] = []
        pair_missing_items: List[str] = []
        pair_total = 0.0

        for original_item in items:
            pair_strict_options: List[Dict] = []

            for market_name in market_pair:
                item_data = market_data.get(
                    market_name,
                    {},
                ).get(
                    original_item,
                    {},
                )

                pair_strict_options.extend(
                    item_data.get("options", [])
                )

            cheapest = get_cheapest_option(
                pair_strict_options
            )

            if cheapest is None:
                pair_missing_items.append(
                    original_item
                )
                continue

            selected = dict(cheapest)
            selected["item"] = original_item
            selected["item_name"] = original_item
            selected["original_item"] = original_item
            selected["requested_item"] = original_item

            pair_items.append(selected)
            pair_total += float(
                selected["price"]
            )

        used_markets = sorted({
            str(product.get("market"))
            for product in pair_items
            if product.get("market")
        })

        two_market_options.append({
            "allowed_markets": list(market_pair),
            "used_markets": used_markets,
            "market_count": len(used_markets),
            "items": pair_items,
            "cheapest_items": pair_items,
            "total": round(pair_total, 2),
            "missing_items": pair_missing_items,
            "complete": len(pair_missing_items) == 0,
        })

    # Yalnızca bütün istenen ürünleri bulabilen
    # kombinasyonlar "en iyi 2 market" yarışına girer.
    complete_two_market_options = [
        option
        for option in two_market_options
        if option.get("complete")
    ]

    best_two_market_option = (
        min(
            complete_two_market_options,
            key=lambda option: option["total"],
        )
        if complete_two_market_options
        else None
    )

    print("\n🎯 EN FAZLA 2 MARKET OPTİMİZASYONU")

    if best_two_market_option:
        print(
            "🏪 İzin verilen marketler:",
            best_two_market_option["allowed_markets"],
        )
        print(
            "🛒 Gerçekte kullanılan marketler:",
            best_two_market_option["used_markets"],
        )
        print(
            "💰 Toplam:",
            best_two_market_option["total"],
            "TL",
        )
    else:
        print(
            "❌ Tüm ürünleri tamamlayan "
            "2-market kombinasyonu bulunamadı."
        )


    # ========================================================
    # NETSEPET KARAR / TASARRUF ÖZETİ
    # ========================================================

    # -----------------------------
    # En ucuz eksiksiz tek market
    # -----------------------------
    complete_single_market_options = [
        {
            "market": market_name,
            **market_option,
        }
        for market_name, market_option
        in single_market_options.items()
        if market_option.get("complete")
    ]

    best_single_market_option = (
        min(
            complete_single_market_options,
            key=lambda option: option["total"],
        )
        if complete_single_market_options
        else None
    )

    # -----------------------------
    # Karşılaştırma değerleri
    # -----------------------------
    single_total = (
        float(best_single_market_option["total"])
        if best_single_market_option
        else None
    )

    two_total = (
        float(best_two_market_option["total"])
        if best_two_market_option
        else None
    )

    mixed_total_value = (
        float(mixed_market_option["total"])
        if mixed_market_option.get("complete")
        else None
    )

    single_to_two_saving = (
        round(single_total - two_total, 2)
        if single_total is not None
        and two_total is not None
        else None
    )

    two_to_mixed_saving = (
        round(two_total - mixed_total_value, 2)
        if two_total is not None
        and mixed_total_value is not None
        else None
    )

    single_to_mixed_saving = (
        round(single_total - mixed_total_value, 2)
        if single_total is not None
        and mixed_total_value is not None
        else None
    )

    # -----------------------------
    # Karma sepette kaç market var?
    # -----------------------------
    mixed_used_markets = sorted({
        str(product.get("market"))
        for product in mixed_market_option.get("items", [])
        if product.get("market")
    })

    mixed_market_count = len(mixed_used_markets)

    # ========================================================
    # ÖNERİ MOTORU
    # ========================================================
    #
    # Başlangıç kuralımız:
    #
    # 1) Fiyat aynıysa daha az market.
    # 2) 3.+ market yalnızca anlamlı tasarruf varsa önerilir.
    #
    # "Anlamlı" için ilk ürün kuralı:
    # en az 25 TL VE en az %2 ek tasarruf.
    #
    # Bu değerleri daha sonra kullanıcı testlerine göre
    # rahatça değiştirebiliriz.
    # ========================================================

    EXTRA_MARKET_MIN_SAVINGS_TL = 25.0
    EXTRA_MARKET_MIN_SAVINGS_PERCENT = 2.0

    recommendation_type = None
    recommendation_title = None
    recommendation_message = None
    recommended_total = None
    recommended_markets = []
    recommended_market_count = 0

    # Önce tek market seçeneğiyle başla.
    if best_single_market_option:
        recommendation_type = "single_market"
        recommendation_title = "Tek market yeterli"
        recommended_total = single_total
        recommended_markets = [
            best_single_market_option["market"]
        ]
        recommended_market_count = 1

        recommendation_message = (
            f"En uygun tek market "
            f"{best_single_market_option['market']} "
            f"ve sepet toplamı {single_total:.2f} TL."
        )

    # --------------------------------------------------------
    # 1 market -> 2 market geçişine gerçekten değer mi?
    # --------------------------------------------------------
    single_to_two_saving_percent = (
        round(
            (
                single_to_two_saving
                / single_total
            ) * 100,
            2,
        )
        if (
            single_total is not None
            and single_total > 0
            and single_to_two_saving is not None
        )
        else 0.0
    )

    two_worth_it = (
        best_two_market_option is not None
        and two_total is not None
        and single_to_two_saving is not None
        and single_to_two_saving
            >= EXTRA_MARKET_MIN_SAVINGS_TL
        and single_to_two_saving_percent
            >= EXTRA_MARKET_MIN_SAVINGS_PERCENT
    )

    # Yalnızca ek markete gitmeye değiyorsa
    # 2-market seçeneğini öner.
    if two_worth_it:
        recommendation_type = "two_markets"
        recommendation_title = "2 market en mantıklı"
        recommended_total = two_total
        recommended_markets = (
            best_two_market_option.get("used_markets")
            or best_two_market_option.get("allowed_markets")
            or []
        )
        recommended_market_count = len(
            recommended_markets
        )

        recommendation_message = (
            f"Tek market yerine "
            f"{' + '.join(recommended_markets)} "
            f"seçerek {single_to_two_saving:.2f} TL "
            f"tasarruf edebilirsin."
        )

    elif (
        best_single_market_option
        and best_two_market_option
        and single_to_two_saving is not None
        and single_to_two_saving > 0
    ):
        recommendation_type = "single_market"
        recommendation_title = "Tek market daha mantıklı"
        recommended_total = single_total
        recommended_markets = [
            best_single_market_option["market"]
        ]
        recommended_market_count = 1

        recommendation_message = (
            f"{best_single_market_option['market']} "
            f"tek başına {single_total:.2f} TL. "
            f"İkinci markete giderek yalnızca "
            f"{single_to_two_saving:.2f} TL "
            f"tasarruf ediyorsun; "
            f"bu yüzden tek marketi öneriyoruz."
        )

    # Tam karma sepet 3+ market kullanıyorsa,
    # fazladan markete gitmeye gerçekten değiyor mu?
    if (
        mixed_total_value is not None
        and mixed_market_count > 2
        and recommended_total is not None
        and mixed_total_value < recommended_total
    ):
        extra_saving = round(
            recommended_total - mixed_total_value,
            2,
        )

        extra_saving_percent = (
            round(
                (
                    extra_saving
                    / recommended_total
                ) * 100,
                2,
            )
            if recommended_total > 0
            else 0.0
        )

        worth_extra_market = (
            extra_saving
            >= EXTRA_MARKET_MIN_SAVINGS_TL
            and extra_saving_percent
            >= EXTRA_MARKET_MIN_SAVINGS_PERCENT
        )

        if worth_extra_market:
            recommendation_type = "mixed"
            recommendation_title = "En ucuz karma sepet"
            recommended_total = mixed_total_value
            recommended_markets = mixed_used_markets
            recommended_market_count = mixed_market_count

            recommendation_message = (
                f"{mixed_market_count} market kullanarak "
                f"2 market seçeneğine göre "
                f"{extra_saving:.2f} TL daha "
                f"tasarruf edebilirsin."
            )
        else:
            recommendation_message = (
                f"{recommendation_message} "
                f"{mixed_market_count}. market seçeneği "
                f"yalnızca {extra_saving:.2f} TL "
                f"ek tasarruf sağlıyor; "
                f"bu yüzden fazladan markete "
                f"gitmeni önermiyoruz."
            )

    # Eğer karma sepet ile 2 market aynı fiyatsa
    # özellikle daha az marketi tercih et.
    if (
        two_total is not None
        and mixed_total_value is not None
        and abs(two_total - mixed_total_value) < 0.01
        and best_two_market_option
        and two_worth_it
    ):
        recommended_markets = (
            best_two_market_option.get("used_markets")
            or best_two_market_option.get("allowed_markets")
            or []
        )

        recommendation_type = "two_markets"
        recommendation_title = "2 market yeterli"
        recommended_total = two_total
        recommended_market_count = len(
            recommended_markets
        )

        recommendation_message = (
            f"{' + '.join(recommended_markets)} ile "
            f"{two_total:.2f} TL'ye en düşük sepet "
            f"fiyatına zaten ulaşıyorsun. "
            f"Daha fazla markete gitmek "
            f"ek tasarruf sağlamıyor."
        )

    shopping_recommendation = {
        "recommended_type": recommendation_type,
        "title": recommendation_title,
        "message": recommendation_message,
        "recommended_total": (
            round(recommended_total, 2)
            if recommended_total is not None
            else None
        ),
        "recommended_markets": recommended_markets,
        "recommended_market_count": recommended_market_count,

        "comparison": {
            "best_single_market": (
                {
                    "market":
                        best_single_market_option["market"],
                    "total":
                        round(single_total, 2),
                }
                if best_single_market_option
                else None
            ),

            "best_two_markets": (
                {
                    "markets":
                        best_two_market_option.get(
                            "used_markets"
                        )
                        or best_two_market_option.get(
                            "allowed_markets"
                        ),
                    "total":
                        round(two_total, 2),
                }
                if best_two_market_option
                else None
            ),

            "mixed": (
                {
                    "markets": mixed_used_markets,
                    "market_count": mixed_market_count,
                    "total":
                        round(mixed_total_value, 2),
                }
                if mixed_total_value is not None
                else None
            ),
        },

        "savings": {
            "single_to_two":
                single_to_two_saving,
            "two_to_mixed":
                two_to_mixed_saving,
            "single_to_mixed":
                single_to_mixed_saving,
        },

        "decision_rules": {
            "extra_market_min_savings_tl":
                EXTRA_MARKET_MIN_SAVINGS_TL,
            "extra_market_min_savings_percent":
                EXTRA_MARKET_MIN_SAVINGS_PERCENT,
        },
    }

    print("\n🧠 NETSEPET ÖNERİSİ")
    print("📌", recommendation_title)
    print("💬", recommendation_message)
    print(
        "🏪 Marketler:",
        recommended_markets,
    )
    print(
        "💰 Önerilen toplam:",
        recommended_total,
        "TL",
    )

    response = {
        "status": "success",
        "analysis": {
            "requested_items": items,
            "markets": list(MARKETS.keys()),
            "single_market_options": single_market_options,
            "two_market_options": two_market_options,
            "best_two_market_option": best_two_market_option,
            "mixed_market_option": mixed_market_option,
            "shopping_recommendation": shopping_recommendation,
        },
    }

    print("\n✅ OPTİMİZASYON TAMAMLANDI")
    print("==============================================\n")
    return response

def ai_items_to_search_strings(ai_items: List[Dict]) -> List[str]:
    result = []

    for item in ai_items:
        if not isinstance(item, dict):
            continue

        product = str(item.get("product") or "").strip()
        if not product:
            continue

        brand = str(item.get("brand") or "").strip()

        features = item.get("features") or []
        if not isinstance(features, list):
            features = []

        features = [
            str(feature).strip()
            for feature in features
            if str(feature).strip()
        ]

        quantity = item.get("quantity")
        unit = str(item.get("unit") or "").strip().lower()

        name_parts = []

        if brand:
            name_parts.append(brand)

        name_parts.extend(features)
        name_parts.append(product)

        product_text = " ".join(name_parts).strip()

        if unit in {"adet", "ad"} and quantity is not None:
            try:
                count = int(float(quantity))
                result.append(f"{count}li {product_text}")
                continue
            except (TypeError, ValueError):
                pass

        if unit in {"l", "lt", "litre", "liter"} and quantity is not None:
            result.append(f"{quantity} litre {product_text}")
            continue

        if unit in {"kg", "kilo"} and quantity is not None:
            result.append(f"{quantity} kg {product_text}")
            continue

        if unit in {"g", "gr", "gram"} and quantity is not None:
            result.append(f"{quantity} gram {product_text}")
            continue

        if unit == "ml" and quantity is not None:
            result.append(f"{quantity} ml {product_text}")
            continue

        result.append(product_text)

    return result



# ============================================================
# HYBRID AI / LOCAL PARSER
# ============================================================

def normalize_local_shopping_input(user_input: str) -> str:
    """
    Basit alışveriş listelerini Gemini kullanmadan matcher formatına çevirir.

    Örnek:
    yarım kilo kıyma -> 0.5 kg kıyma
    15 yumurta -> 15li yumurta
    2 litre süt -> 2 litre süt
    """
    import re

    text = str(user_input or "").strip()

    if not text:
        return ""

    # Ondalık virgül korunmalı: 0,5 kg -> 0.5 kg
    text = re.sub(
        r"(?<=\d),(?=\d)",
        ".",
        text,
    )

    parts = re.split(
        r"[,;\n]+",
        text,
    )

    result = []

    for raw_part in parts:
        part = raw_part.strip()

        if not part:
            continue

        # Liste numarası:
        # 1. süt
        # 2) yumurta
        part = re.sub(
            r"^\s*\d+\s*(?:\.(?!\d)|\))\s*",
            "",
            part,
        )

        # "bir de süt" gibi başlangıçlar
        part = re.sub(
            r"^\s*(?:bir\s+de|ve|bir)\s+",
            "",
            part,
            flags=re.IGNORECASE,
        )

        # Türkçe yarım miktarlar
        part = re.sub(
            r"\byarım\s+(?:kilo|kg)\b",
            "0.5 kg",
            part,
            flags=re.IGNORECASE,
        )

        part = re.sub(
            r"\byarım\s+(?:litre|liter|lt|l)\b",
            "0.5 litre",
            part,
            flags=re.IGNORECASE,
        )

        # 15 yumurta / 15 tane yumurta / 15 adet yumurta
        # -> 15li yumurta
        part = re.sub(
            r"\b(\d{1,3})\s*(?:tane|adet)?\s+yumurta\b",
            r"\1li yumurta",
            part,
            flags=re.IGNORECASE,
        )

        # Basit konuşma eklerini temizle
        part = re.sub(
            r"\s+(?:lazım|lazim|olsun|istiyorum|isterim|alacağım|alacagim|al)\s*$",
            "",
            part,
            flags=re.IGNORECASE,
        )

        part = re.sub(
            r"\s+",
            " ",
            part,
        ).strip()

        if part:
            result.append(part)

    return ", ".join(result)


def should_use_gemini(user_input: str) -> bool:
    """
    Gemini'yi yalnızca gerçekten doğal/karmaşık cümlelerde kullan.
    Virgül / satır ile ayrılmış alışveriş listelerinde kullanma.
    """
    import re

    text = str(user_input or "").strip()

    if not text:
        return False

    # Kullanıcı ürünleri zaten liste halinde ayırmışsa AI gereksiz.
    parts = [
        p.strip()
        for p in re.split(r"[,;\n]+", text)
        if p.strip()
    ]

    if len(parts) >= 2:
        return False

    words = text.split()

    # Tek ve kısa ürün girişi:
    # "yarım kilo kıyma"
    # "15 yumurta"
    # "2 litre süt"
    # "makarna lazım"
    if len(words) <= 5:
        return False

    # Uzun tek cümle ise AI yararlı.
    return True


@app.post("/api/ai-optimize")
def ai_optimize_basket(request: BasketRequest):
    user_input = (request.user_input or "").strip()

    if not user_input:
        return {
            "status": "error",
            "message": "Alışveriş listesi boş.",
        }

    # ========================================================
    # 1) BASİT LİSTE -> GEMINI YOK
    # ========================================================

    if not should_use_gemini(user_input):
        normalized_input = normalize_local_shopping_input(
            user_input
        )

        print("\n==============================================")
        print("⚡ NETSEPET LOCAL PARSER")
        print("==============================================")
        print("📥 Kullanıcı:", user_input)
        print("🔄 Matcher formatı:", normalized_input)
        print("🤖 Gemini çağrılmadı -> kota kullanılmadı")

        result = optimize_basket(
            BasketRequest(
                user_input=normalized_input
            )
        )

        if isinstance(result, dict):
            result["ai"] = {
                "mode": "local",
                "gemini_used": False,
                "original_input": user_input,
                "search_input": normalized_input,
            }

        return result

    # ========================================================
    # 2) KARMAŞIK CÜMLE -> GEMINI DENE
    # ========================================================

    try:
        ai_items = parse_shopping_list_with_gemini(
            user_input
        )

        parsed_items = ai_items_to_search_strings(
            ai_items
        )

        if not parsed_items:
            raise ValueError(
                "Gemini herhangi bir ürün algılayamadı."
            )

        print("\n==============================================")
        print("🤖 NETSEPET GEMINI PARSER")
        print("==============================================")
        print("📥 Kullanıcı:", user_input)
        print("🧠 Gemini:", ai_items)
        print("🔄 Matcher formatı:", parsed_items)

        normalized_input = ", ".join(
            parsed_items
        )

        result = optimize_basket(
            BasketRequest(
                user_input=normalized_input
            )
        )

        if isinstance(result, dict):
            result["ai"] = {
                "mode": "gemini",
                "gemini_used": True,
                "original_input": user_input,
                "parsed_items": ai_items,
                "search_items": parsed_items,
            }

        return result

    # ========================================================
    # 3) GEMINI HATA / 429 -> LOCAL FALLBACK
    # ========================================================

    except Exception as error:
        print("⚠️ GEMINI KULLANILAMADI:", error)
        print("↪️ Local parser'a geçiliyor...")

        normalized_input = normalize_local_shopping_input(
            user_input
        )

        result = optimize_basket(
            BasketRequest(
                user_input=normalized_input
            )
        )

        if isinstance(result, dict):
            result["ai"] = {
                "mode": "fallback",
                "gemini_used": False,
                "original_input": user_input,
                "search_input": normalized_input,
                "fallback_reason": type(error).__name__,
            }

        return result

