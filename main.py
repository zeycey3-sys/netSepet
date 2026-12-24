import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple, set
from concurrent.futures import ThreadPoolExecutor, as_completed
from itertools import combinations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from services.migros import search_migros
from services.sok import search_sok
from services.a101 import search_a101
from services.gemini_parser import parse_shopping_list_with_gemini
from services.market_fiyati import (
    search_market_fiyati,
    get_nearby_depots,
)


MARKETS = {
    "Migros": search_migros,
    "ŞOK": search_sok,
    "A101": search_a101,
}


# ============================================================
# MARKET FIYATI PROVIDER V1
# ============================================================

MARKET_FIYATI_MARKET_MAP = {
    "a101": "A101",
    "bim": "BİM",
    "sok": "ŞOK",
    "migros": "Migros",
    "carrefour": "CarrefourSA",
    "tarim_kredi": "Tarım Kredi",
}

MARKET_FIYATI_MARKETS = list(MARKET_FIYATI_MARKET_MAP.values())

# ============================================================
# NETSEPET ONLINE MARKETLER V1
# Online optimizer bu listenin dışındaki marketleri kullanamaz.
# Frontend filtresinden bağımsız backend güvenlik katmanıdır.
# ============================================================

ONLINE_MARKETS = {
    "Migros",
    "ŞOK",
    "A101",
    "CarrefourSA",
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
    latitude: float | None = None
    longitude: float | None = None
    distance: int = 1

    selected_markets: list[str] | None = None
    manual_selections: list[dict] | None = None

    shopping_mode: str = "any"
    max_markets: int | None = None
    max_online_orders: int | None = None
    delivery_fees: dict[str, float] | None = None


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

    match = re.search(r"(? Optional[int]:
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

    match = re.search(r"(? str:
    if not original_item:
        return ""

    query = str(original_item).strip()
    query = re.sub(
        r"(? bool:
    requested_word = normalize_text(requested_word)
    product_word = normalize_text(product_word)

    if not requested_word or not product_word:
        return False
    if requested_word == product_word:
        return True

    allowed_suffixes = [
        "lar", "ler", "i", "u", "a", "e", "da", "de", "dan", "den",
        "in", "un", "nin", "nun", "si", "su", "yi", "yu",
    ]
    return any(product_word == requested_word + suffix for suffix in allowed_suffixes)


def detect_product_type(text: str) -> Optional[str]:
    words = tokenize(text)
    if not words:
        return None

    if "meyve" in words and any(w in {"su", "suyu"} for w in words):
        return None

    ordered_types = [
        "laktozsuz_sut", "kabartma_tozu", "cola_zero", "yumurta",
        "kiyma", "kefir", "yogurt", "labne", "salca", "makarna",
        "kahve", "tavuk", "elma", "sut", "su",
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
    "sutas", "pinar", "sek", "icim", "mis", "migros", "torku",
    "danone", "altinkilic", "coca cola", "pepsi", "crown", "bi cola",
    "tat", "tukas", "burcu", "oncu", "cokca", "barilla", "filiz",
    "nuhun ankara", "piyale", "ulker", "eker", "yorsan", "aytac",
    "hamidiye", "familia",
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
    "bir", "iki", "uc", "dort", "bes", "adet", "paket", "paketi",
    "tane", "gram", "gr", "g", "kg", "kilo", "litre", "liter",
    "lt", "l", "ml",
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
        r"(? bool:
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
    "laktozsuz", "organik", "sekersiz", "suzme", "zero",
    "proteinli", "glutensiz", "light", "tam yagli", "yarim yagli",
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
    "cilek", "muz", "vanilya", "kakao", "cikolata", "karamel",
    "kahve", "findik", "badem", "meyveli", "orman meyveli",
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

    if requested_value is None:
        return 1.0

    product_value, product_unit = extract_size_value(product_name)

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


PRODUCT_IDENTITY_CONFLICTS = {
    "kıyma": {
        "döner", "doner", "pide", "börek", "borek", "pizza",
        "mantı", "manti", "lahmacun", "köfte", "kofte", "harç",
        "harc", "çeşni", "cesni",
    },
    "süt": {
        "çikolata", "cikolata", "bisküvi", "biskuvi", "tatlı",
        "tatli", "puding",
    },
    "elma": {
        "kurabiye", "kek", "pasta", "turta", "sirke", "suyu",
        "meyve suyu",
    },
    "tavuk": {
        "pizza", "sandviç", "sandvic", "çorba", "corba", "makarna",
        "salata", "döner", "doner",
    },
}


def product_identity_match(
    query: str,
    product_name: str,
) -> bool:
    if not query or not product_name:
        return False

    normalized_query = normalize_text(query)
    normalized_product = normalize_text(product_name)

    query_tokens = set(tokenize(normalized_query))
    product_tokens = set(tokenize(normalized_product))

    for requested_product, conflicts in (
        PRODUCT_IDENTITY_CONFLICTS.items()
    ):
        normalized_requested = normalize_text(requested_product)

        if normalized_requested not in query_tokens:
            continue

        for conflict in conflicts:
            normalized_conflict = normalize_text(conflict)

            if " " not in normalized_conflict:
                if normalized_conflict in product_tokens:
                    return False
            elif normalized_conflict in normalized_product:
                return False

    return True


def is_strict_match(query: str, product_name: str) -> bool:
    if not query or not product_name:
        return False

    if not has_required_product_words(query, product_name):
        return False

    if not is_same_product_category(query, product_name):
        return False

    if not product_identity_match(query, product_name):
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

    if not product_identity_match(query, product_name):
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
            "unit_price": round(unit_price, 2),
            "price": round(total_price, 2),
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
            "depot_id": (
                product.get("depot_id")
                or product.get("depotId")
            ),
            "depot_name": (
                product.get("depot_name")
                or product.get("depotName")
            ),
            "latitude": product.get("latitude"),
            "longitude": product.get("longitude"),
            "index_time": (
                product.get("index_time")
                or product.get("indexTime")
            ),
            "discount": product.get("discount"),
            "discountless_price": (
                product.get("discountless_price")
                or product.get("discountlessPrice")
            ),
            "promotion_text": (
                product.get("promotion_text")
                or product.get("promotionText")
            ),
            "match_label": match_info["label"],
            "match_level": match_info["level"],
            "_exact_package": (
                1
                if (
                    requested_size is not None
                    and extract_size_value(product_name)[0] is not None
                    and extract_size_value(product_name)[1]
                    == extract_size_value(original_item)[1]
                    and abs(
                        float(extract_size_value(product_name)[0])
                        - float(requested_size)
                    ) < 0.000001
                )
                else 0
            ),
            "_internal_score": internal_score,
        }

        if strict_match:
            strict_options.append(item_obj)
        else:
            alternative_options.append(item_obj)

    strict_options.sort(
        key=lambda item: (
            -item["_exact_package"],
            item["price"],
            -item["_internal_score"],
        )
    )

    alternative_options.sort(
        key=lambda item: (
            -item["_exact_package"],
            item["price"],
            -item["_internal_score"],
        )
    )

    for item in strict_options + alternative_options:
        item.pop("_internal_score", None)
        item.pop("_exact_package", None)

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

    return options[0]


def build_branch_baskets(
    market_name: str,
    requested_items: List[str],
    market_data: Dict[str, Dict[str, Dict[str, List[Dict]]]],
) -> List[Dict]:
    depot_ids = set()

    for original_item in requested_items:
        item_data = (
            market_data
            .get(market_name, {})
            .get(original_item, {})
        )

        for option in item_data.get("options", []):
            if option.get("source") != "marketfiyati":
                continue

            depot_id = option.get("depot_id")

            if depot_id:
                depot_ids.add(str(depot_id))

    branch_baskets: List[Dict] = []

    for depot_id in sorted(depot_ids):
        selected_items: List[Dict] = []
        missing_items: List[str] = []
        total = 0.0

        depot_name = None
        latitude = None
        longitude = None

        for original_item in requested_items:
            item_data = (
                market_data
                .get(market_name, {})
                .get(original_item, {})
            )

            strict_options = item_data.get(
                "options",
                [],
            )

            branch_options = [
                option
                for option in strict_options
                if (
                    option.get("source") == "marketfiyati"
                    and str(option.get("depot_id") or "")
                    == depot_id
                )
            ]

            cheapest = get_cheapest_option(
                branch_options
            )

            if cheapest is None:
                missing_items.append(
                    original_item
                )
                continue

            selected = dict(cheapest)

            selected["item"] = original_item
            selected["item_name"] = original_item
            selected["original_item"] = original_item
            selected["requested_item"] = original_item

            selected_items.append(selected)

            total += float(
                selected["price"]
            )

            if depot_name is None:
                depot_name = selected.get(
                    "depot_name"
                )

            if latitude is None:
                latitude = selected.get(
                    "latitude"
                )

            if longitude is None:
                longitude = selected.get(
                    "longitude"
                )

        branch_baskets.append({
            "market": market_name,
            "depot_id": depot_id,
            "depot_name": depot_name,
            "latitude": latitude,
            "longitude": longitude,
            "items": selected_items,
            "cheapest_items": selected_items,
            "total": round(total, 2),
            "missing_items": missing_items,
            "complete": (
                len(missing_items) == 0
            ),
        })

    branch_baskets.sort(
        key=lambda basket: (
            not basket.get("complete"),
            len(
                basket.get(
                    "missing_items",
                    [],
                )
            ),
            basket.get("total", 0),
        )
    )

    return branch_baskets


@app.get("/")
def root():
    return {
        "status": "ok",
        "app": "netSepet",
        "markets": list(MARKETS.keys()) + MARKET_FIYATI_MARKETS,
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "markets": list(MARKETS.keys()) + MARKET_FIYATI_MARKETS,
    }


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
    if not product_name:
        return ""

    text = str(product_name).strip()

    text = re.sub(
        r"\b\d+(?:[.,]\d+)?\s*"
        r"(?:ml|l|lt|litre|liter|g|gr|gram|kg|kilo)\b",
        " ",
        text,
        flags=re.IGNORECASE,
    )

    text = re.sub(
        r"\b\d+\s*['’]?\s*(?:li|lu|adet)\b",
        " ",
        text,
        flags=re.IGNORECASE,
    )

    text = re.sub(
        r"\b\d+\s*[xX]\s*\d+(?:[.,]\d+)?\s*"
        r"(?:ml|l|g|gr|kg)?\b",
        " ",
        text,
        flags=re.IGNORECASE,
    )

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

    text = re.sub(r"\s+", " ", text).strip()
    text = text.strip("-–— ")

    return text


def extract_suggestion_size(product_name: str):
    if not product_name:
        return None

    text = str(product_name)

    match = re.search(
        r"\b(\d+(?:[.,]\d+)?)\s*ml\b",
        text,
        flags=re.IGNORECASE,
    )
    if match:
        return f"{match.group(1)} ml"

    match = re.search(
        r"\b(\d+(?:[.,]\d+)?)\s*"
        r"(?:l|lt|litre|liter)\b",
        text,
        flags=re.IGNORECASE,
    )
    if match:
        return f"{match.group(1)} L"

    match = re.search(
        r"\b(\d+(?:[.,]\d+)?)\s*"
        r"(?:g|gr|gram)\b",
        text,
        flags=re.IGNORECASE,
    )
    if match:
        return f"{match.group(1)} g"

    match = re.search(
        r"\b(\d+(?:[.,]\d+)?)\s*"
        r"(?:kg|kilo)\b",
        text,
        flags=re.IGNORECASE,
    )
    if match:
        return f"{match.group(1)} kg"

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

    if len(query) < 2:
        return {
            "status": "success",
            "query": query,
            "suggestions": [],
        }

    grouped = {}

    normalized_query = normalize_text(query)
    search_query = query

    try:
        matching_brands = []

        for brand in KNOWN_BRANDS:
            normalized_brand = normalize_text(str(brand))

            if (
                normalized_query
                and len(normalized_query) >= 2
                and normalized_brand.startswith(normalized_query)
            ):
                matching_brands.append(str(brand))

        if matching_brands:
            matching_brands.sort(
                key=lambda brand: (
                    len(normalize_text(brand)),
                    normalize_text(brand),
                )
            )

            search_query = matching_brands[0]

    except NameError:
        pass

    def _suggestion_market_search(
        market_name,
        search_function,
    ):
        try:
            response = search_function(search_query)

            return (
                market_name,
                get_results_from_market_response(response),
                None,
            )

        except Exception as exc:
            return market_name, [], exc

    market_results = []

    with ThreadPoolExecutor(
        max_workers=min(8, max(1, len(MARKETS)))
    ) as executor:

        futures = [
            executor.submit(
                _suggestion_market_search,
                market_name,
                search_function,
            )
            for market_name, search_function
            in MARKETS.items()
        ]

        for future in as_completed(futures):
            market_results.append(
                future.result()
            )

    market_results.sort(
        key=lambda result: result[0]
    )

    for (
        market_name,
        products,
        market_error,
    ) in market_results:

        if market_error is not None:
            print(
                f"⚠️ ÖNERİ HATASI | "
                f"{market_name} | {search_query} | "
                f"{market_error}"
            )
            continue

        try:
            for product in products:
                product_name = (
                    get_product_name_from_result(
                        product
                    )
                )

                if not product_name:
                    continue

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

                product_image = (
                    product.get("image")
                    or product.get("image_url")
                    or product.get("imageUrl")
                )

                example_exists = any(
                    (
                        isinstance(example, dict)
                        and normalize_text(
                            example.get("name", "")
                        )
                        == normalize_text(product_name)
                        and example.get("market")
                        == market_name
                    )
                    for example
                    in grouped[key]["examples"]
                )

                if not example_exists:
                    grouped[key]["examples"].append({
                        "name": product_name,
                        "image": product_image,
                        "market": market_name,
                    })

        except Exception as exc:
            print(
                f"⚠️ ÖNERİ İŞLEME HATASI | "
                f"{market_name} | {search_query} | {exc}"
            )

    suggestions = []
    normalized_query = normalize_text(query)

    for item in grouped.values():
        normalized_name = normalize_text(
            item["name"]
        )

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

    suggestions = suggestions[:50]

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

    request_latitude = request.latitude
    request_longitude = request.longitude
    request_distance = max(1, int(request.distance or 1))

    requested_markets = request.selected_markets
    manual_selections = request.manual_selections or []

    nearby_depot_ids = None
    location_filter_active = False

    available_market_names = list(
        dict.fromkeys(
            list(MARKETS.keys()) +
            MARKET_FIYATI_MARKETS
        )
    )

    if (
        request_latitude is not None
        and request_longitude is not None
    ):
        print(
            f"\n📍 KONUM ALINDI: "
            f"{request_latitude}, {request_longitude} "
            f"| mesafe={request_distance}"
        )

        nearby_depot_ids = get_nearby_depots(
            latitude=request_latitude,
            longitude=request_longitude,
            distance=request_distance,
        )

        if nearby_depot_ids:
            location_filter_active = True

            print(
                f"🏪 YAKIN DEPOT SAYISI: "
                f"{len(nearby_depot_ids)}"
            )
        else:
            print(
                "⚠️ Konum için depot bulunamadı. "
                "Market Fiyatı konum filtresi uygulanmayacak."
            )

    if not user_input:
        return {
            "status": "error",
            "message": "Alışveriş listesi boş.",
            "analysis": {
                "requested_items": [],
                "single_market_options": {},
                "markets": available_market_names,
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

    if requested_markets is None:
        all_market_names = available_market_names
    else:
        requested_market_set = {
            str(name).strip()
            for name in requested_markets
            if str(name).strip()
        }

        all_market_names = [
            market_name
            for market_name in available_market_names
            if market_name in requested_market_set
        ]

    if request.shopping_mode == "online":
        all_market_names = [
            market_name
            for market_name in all_market_names
            if market_name in ONLINE_MARKETS
        ]

    print(
        "🏪 OPTİMİZASYONA DAHİL MARKETLER:",
        all_market_names,
    )

    if not all_market_names:
        return {
            "status": "error",
            "message": "Karşılaştırmak için en az bir market seçmelisin.",
            "analysis": {
                "requested_items": items,
                "single_market_options": {},
                "markets": [],
            },
        }

    market_data: Dict[str, Dict[str, Dict[str, List[Dict]]]] = {
        market_name: {} for market_name in all_market_names
    }

    for original_item in items:
        search_query = build_market_search_query(original_item)
        print(f"\n🔎 ORİJİNAL ARAMA: {original_item} -> MARKET SORGUSU: {search_query}")

        try:
            print(f"🇹🇷 Market Fiyatı aranıyor: {search_query}")

            mf_search_kwargs = {
                "size": 100,
            }

            if location_filter_active:
                mf_search_kwargs.update(
                    {
                        "latitude": request_latitude,
                        "longitude": request_longitude,
                        "distance": request_distance,
                        "depots": nearby_depot_ids,
                    }
                )

            mf_products = search_market_fiyati(
                search_query,
                **mf_search_kwargs,
            )

            selected_mf_markets = [
                market_name
                for market_name in MARKET_FIYATI_MARKETS
                if market_name in all_market_names
            ]

            mf_grouped = {
                market_name: []
                for market_name in selected_mf_markets
            }

            for mf_product in mf_products:
                if not isinstance(mf_product, dict):
                    continue

                raw_market = str(
                    mf_product.get("market")
                    or mf_product.get("market_name")
                    or ""
                ).strip().lower()

                normalized_market = MARKET_FIYATI_MARKET_MAP.get(
                    raw_market
                )

                if not normalized_market:
                    continue

                if normalized_market not in all_market_names:
                    continue

                mf_grouped[normalized_market].append(
                    mf_product
                )

            for mf_market_name in selected_mf_markets:
                mf_market_products = mf_grouped.get(
                    mf_market_name,
                    [],
                )

                strict_options, alternative_options = build_options(
                    mf_market_products,
                    mf_market_name,
                    original_item,
                )

                market_data[mf_market_name][original_item] = {
                    "options": strict_options,
                    "alternatives": alternative_options,
                }

        except Exception as error:
            print(
                f"❌ MARKET FIYATI ARAMA HATASI "
                f"({original_item}): {error}"
            )

            for mf_market_name in selected_mf_markets:
                market_data[mf_market_name][original_item] = {
                    "options": [],
                    "alternatives": [],
                }

        for market_name, search_function in MARKETS.items():
            if market_name not in all_market_names:
                continue

            try:
                print(f"🏪 {market_name} aranıyor...")
                result = search_function(search_query)
                products = extract_market_products(result)
                strict_options, alternative_options = build_options(
                    products,
                    market_name,
                    original_item,
                )

                existing_data = market_data.get(
                    market_name,
                    {}
                ).get(
                    original_item,
                    {
                        "options": [],
                        "alternatives": [],
                    },
                )

                existing_strict = existing_data.get(
                    "options",
                    [],
                )

                existing_alternatives = existing_data.get(
                    "alternatives",
                    [],
                )

                def merge_provider_options(*option_groups):
                    merged = []
                    seen = set()

                    for group in option_groups:
                        for option in group or []:
                            if not isinstance(option, dict):
                                continue

                            product_name = normalize_text(
                                option.get("product_name")
                                or option.get("name")
                                or ""
                            )

                            try:
                                option_price = round(
                                    float(option.get("price")),
                                    2,
                                )
                            except (TypeError, ValueError):
                                continue

                            key = (
                                market_name,
                                product_name,
                                option_price,
                            )

                            if key in seen:
                                continue

                            seen.add(key)
                            merged.append(option)

                    merged.sort(
                        key=lambda item: float(
                            item.get("price") or 0
                        )
                    )

                    return merged

                market_data[market_name][original_item] = {
                    "options": merge_provider_options(
                        existing_strict,
                        strict_options,
                    ),
                    "alternatives": merge_provider_options(
                        existing_alternatives,
                        alternative_options,
                    ),
                }

                print(
                    f"🔗 PROVIDER MERGE | "
                    f"{market_name} | "
                    f"{original_item} | "
                    f"STRICT: "
                    f"{len(market_data[market_name][original_item]['options'])}"
                )

            except Exception as error:
                print(
                    f"❌ {market_name} ARAMA HATASI: {error}"
                )

                if (
                    original_item
                    not in market_data.get(market_name, {})
                ):
                    market_data[market_name][original_item] = {
                        "options": [],
                        "alternatives": [],
                    }

    if manual_selections:
        print("\n✋ MANUEL SEPET SEÇİMLERİ:", manual_selections)

        def _manual_text(value):
            return normalize_text(str(value or "").strip())

        manual_quantity_by_item = {}

        for manual in manual_selections:
            if not isinstance(manual, dict):
                continue

            requested_item = str(
                manual.get("requested_item")
                or manual.get("item")
                or ""
            ).strip()

            if not requested_item:
                continue

            try:
                quantity = max(
                    1,
                    int(float(manual.get("quantity") or 1))
                )
            except (TypeError, ValueError):
                quantity = 1

            key = _manual_text(requested_item)

            manual_quantity_by_item[key] = max(
                quantity,
                manual_quantity_by_item.get(key, 1),
            )

        for market_name in all_market_names:
            for original_item in items:
                quantity = manual_quantity_by_item.get(
                    _manual_text(original_item),
                    1,
                )

                if quantity <= 1:
                    continue

                item_data = (
                    market_data
                    .get(market_name, {})
                    .get(original_item, {})
                )

                for group_name in ("options", "alternatives"):
                    for option in item_data.get(group_name, []):
                        try:
                            base_price = float(
                                option.get("price") or 0
                            )
                        except (TypeError, ValueError):
                            continue

                        option["base_basket_price"] = base_price
                        option["basket_quantity"] = quantity
                        option["_basket_quantity"] = quantity
                        option["price"] = round(
                            base_price * quantity,
                            2,
                        )

        for manual in manual_selections:
            if not isinstance(manual, dict):
                continue

            requested_item = str(
                manual.get("requested_item")
                or manual.get("item")
                or ""
            ).strip()

            market_name = str(
                manual.get("market") or ""
            ).strip()

            if not manual.get("pin_product"):
                continue

            if (
                not requested_item
                or not market_name
                or market_name not in market_data
            ):
                continue

            matching_original_item = next(
                (
                    original_item
                    for original_item in items
                    if _manual_text(original_item)
                    == _manual_text(requested_item)
                ),
                None,
            )

            if not matching_original_item:
                continue

            item_data = (
                market_data
                .get(market_name, {})
                .get(matching_original_item, {})
            )

            options = item_data.get("options", [])

            manual_product_id = manual.get(
                "product_id",
                manual.get("id"),
            )

            manual_depot_id = manual.get("depot_id")

            manual_product_name = _manual_text(
                manual.get("product_name")
                or manual.get("name")
            )

            def option_product_id(option):
                return option.get(
                    "product_id",
                    option.get("id"),
                )

            def same_id(option):
                option_id = option_product_id(option)

                return (
                    manual_product_id is not None
                    and option_id is not None
                    and str(option_id)
                    == str(manual_product_id)
                )

            def same_depot(option):
                if manual_depot_id is None:
                    return True

                return (
                    str(option.get("depot_id") or "")
                    == str(manual_depot_id)
                )

            def same_name(option):
                if not manual_product_name:
                    return False

                option_name = _manual_text(
                    option.get("product_name")
                    or option.get("name")
                )

                return option_name == manual_product_name

            pinned = [
                option
                for option in options
                if same_id(option) and same_depot(option)
            ]

            if not pinned:
                pinned = [
                    option
                    for option in options
                    if same_id(option)
                ]

            if not pinned:
                pinned = [
                    option
                    for option in options
                    if same_name(option) and same_depot(option)
                ]

            if not pinned:
                pinned = [
                    option
                    for option in options
                    if same_name(option)
                ]

            if pinned:
                pinned.sort(
                    key=lambda option: float(
                        option.get("price") or 0
                    )
                )

                chosen = pinned[0]
                chosen_depot_id = chosen.get("depot_id")

                if chosen_depot_id is not None:
                    pinned = [
                        option
                        for option in pinned
                        if str(option.get("depot_id") or "")
                        == str(chosen_depot_id)
                    ] or [chosen]

                item_data["options"] = pinned

                print(
                    "📌 MANUEL ÜRÜN PIN:",
                    market_name,
                    "|",
                    matching_original_item,
                    "->",
                    chosen.get("product_name")
                    or chosen.get("name"),
                    "| adet=",
                    chosen.get("_basket_quantity", 1),
                    "| depot=",
                    chosen.get("depot_id"),
                )
            else:
                print(
                    "⚠️ MANUEL ÜRÜN BULUNAMADI:",
                    market_name,
                    "|",
                    matching_original_item,
                    "|",
                    manual_product_name,
                )

    branch_safe_single_shadow: Dict[str, Dict[str, Any]] = {}

    for shadow_market_name in all_market_names:
        depot_ids = set()

        for shadow_original_item in items:
            shadow_item_data = market_data.get(
                shadow_market_name,
                {},
            ).get(
                shadow_original_item,
                {"options": []},
            )

            for option in shadow_item_data.get("options", []):
                if option.get("source") != "marketfiyati":
                    continue

                depot_id = option.get("depot_id")

                if depot_id:
                    depot_ids.add(str(depot_id))

        branch_candidates = []

        for depot_id in sorted(depot_ids):
            selected_items = []
            missing_items = []
            total = 0.0

            depot_name = None
            depot_latitude = None
            depot_longitude = None

            for shadow_original_item in items:
                shadow_item_data = market_data.get(
                    shadow_market_name,
                    {},
                ).get(
                    shadow_original_item,
                    {"options": []},
                )

                strict_options = shadow_item_data.get(
                    "options",
                    [],
                )

                same_depot_options = [
                    option
                    for option in strict_options
                    if (
                        option.get("source") == "marketfiyati"
                        and str(option.get("depot_id") or "")
                        == depot_id
                    )
                ]

                requested_value, requested_unit = extract_size_value(
                    shadow_original_item
                )

                exact_package_options = []

                if requested_value is not None:
                    for option in same_depot_options:
                        option_name = (
                            option.get("product_name")
                            or option.get("name")
                            or ""
                        )

                        product_value, product_unit = extract_size_value(
                            option_name
                        )

                        if (
                            product_value is not None
                            and product_unit == requested_unit
                            and abs(
                                float(product_value)
                                - float(requested_value)
                            ) <= 0.001
                        ):
                            exact_package_options.append(option)

                if exact_package_options:
                    cheapest = min(
                        exact_package_options,
                        key=lambda option: float(
                            option.get("price", 0)
                        ),
                    )
                else:
                    cheapest = get_cheapest_option(
                        same_depot_options
                    )

                if cheapest is None:
                    missing_items.append(
                        shadow_original_item
                    )
                    continue

                selected = dict(cheapest)

                selected["item"] = shadow_original_item
                selected["item_name"] = shadow_original_item
                selected["original_item"] = shadow_original_item
                selected["requested_item"] = shadow_original_item

                selected_items.append(selected)

                total += float(selected["price"])

                if depot_name is None:
                    depot_name = selected.get(
                        "depot_name"
                    )

                if depot_latitude is None:
                    depot_latitude = selected.get(
                        "latitude"
                    )

                if depot_longitude is None:
                    depot_longitude = selected.get(
                        "longitude"
                    )

            branch_candidates.append(
                {
                    "market": shadow_market_name,
                    "depot_id": depot_id,
                    "depot_name": depot_name,
                    "latitude": depot_latitude,
                    "longitude": depot_longitude,
                    "cheapest_items": selected_items,
                    "missing_items": missing_items,
                    "total": round(total, 2),
                    "complete": len(missing_items) == 0,
                }
            )

        def branch_exact_size_count(basket):
            exact_count = 0

            for selected_item in basket.get("cheapest_items", []):
                requested_item = (
                    selected_item.get("item")
                    or selected_item.get("original_item")
                    or selected_item.get("requested_item")
                    or selected_item.get("item_name")
                )

                product_name = (
                    selected_item.get("product_name")
                    or selected_item.get("name")
                    or ""
                )

                if not requested_item or not product_name:
                    continue

                requested_value, requested_unit = extract_size_value(
                    requested_item
                )

                if requested_value is None:
                    continue

                product_value, product_unit = extract_size_value(
                    product_name
                )

                if (
                    product_value is not None
                    and product_unit == requested_unit
                    and abs(
                        float(product_value) - float(requested_value)
                    ) <= 0.001
                ):
                    exact_count += 1

            return exact_count

        branch_candidates.sort(
            key=lambda basket: (
                0 if basket["complete"] else 1,
                len(basket["missing_items"]),
                -branch_exact_size_count(basket),
                basket["total"],
            )
        )

        complete_candidates = [
            basket
            for basket in branch_candidates
            if basket["complete"]
        ]

        branch_safe_single_shadow[
            shadow_market_name
        ] = {
            "best_complete_branch": (
                complete_candidates[0]
                if complete_candidates
                else None
            ),
            "complete_branch_count": len(
                complete_candidates
            ),
            "branch_count": len(
                branch_candidates
            ),
            "branches": branch_candidates,
        }

    branch_safe_single_market_options: Dict[str, Dict[str, Any]] = {}

    if location_filter_active:
        for branch_market_name in all_market_names:
            shadow_info = branch_safe_single_shadow.get(
                branch_market_name,
                {},
            )

            best_branch = shadow_info.get(
                "best_complete_branch"
            )

            if best_branch:
                branch_safe_single_market_options[
                    branch_market_name
                ] = {
                    "market": branch_market_name,
                    "branch_verified": True,
                    "complete": True,
                    "depot_id": best_branch.get(
                        "depot_id"
                    ),
                    "depot_name": best_branch.get(
                        "depot_name"
                    ),
                    "latitude": best_branch.get(
                        "latitude"
                    ),
                    "longitude": best_branch.get(
                        "longitude"
                    ),
                    "cheapest_items": best_branch.get(
                        "cheapest_items",
                        [],
                    ),
                    "missing_items": [],
                    "total": best_branch.get(
                        "total",
                        0.0,
                    ),
                }

            else:
                branches = shadow_info.get(
                    "branches",
                    [],
                )

                nearest_candidate = (
                    branches[0]
                    if branches
                    else None
                )

                branch_safe_single_market_options[
                    branch_market_name
                ] = {
                    "market": branch_market_name,
                    "branch_verified": True,
                    "complete": False,
                    "depot_id": (
                        nearest_candidate.get(
                            "depot_id"
                        )
                        if nearest_candidate
                        else None
                    ),
                    "depot_name": (
                        nearest_candidate.get(
                            "depot_name"
                        )
                        if nearest_candidate
                        else None
                    ),
                    "latitude": (
                        nearest_candidate.get(
                            "latitude"
                        )
                        if nearest_candidate
                        else None
                    ),
                    "longitude": (
                        nearest_candidate.get(
                            "longitude"
                        )
                        if nearest_candidate
                        else None
                    ),
                    "cheapest_items": (
                        nearest_candidate.get(
                            "cheapest_items",
                            [],
                        )
                        if nearest_candidate
                        else []
                    ),
                    "missing_items": (
                        nearest_candidate.get(
                            "missing_items",
                            list(items),
                        )
                        if nearest_candidate
                        else list(items)
                    ),
                    "total": (
                        nearest_candidate.get(
                            "total",
                            0.0,
                        )
                        if nearest_candidate
                        else 0.0
                    ),
                }

    single_market_options: Dict[str, Dict[str, Any]] = {}

    for market_name in all_market_names:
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

    if location_filter_active:
        legacy_single_market_options = single_market_options

        branch_safe_single_output: Dict[
            str,
            Dict[str, Any],
        ] = {}

        for market_name in all_market_names:
            legacy_basket = legacy_single_market_options.get(
                market_name,
                {},
            )

            branch_basket = (
                branch_safe_single_market_options.get(
                    market_name,
                    {},
                )
            )

            shadow_info = branch_safe_single_shadow.get(
                market_name,
                {},
            )

            has_real_branch_candidates = bool(
                shadow_info.get("branches")
            )

            if (
                legacy_basket.get("complete") is True
                and not branch_basket.get("complete")
            ):
                branch_basket = {
                    "market": market_name,
                    "cheapest_items": legacy_basket.get(
                        "cheapest_items",
                        [],
                    ),
                    "missing_items": [],
                    "total": legacy_basket.get(
                        "total",
                        0.0,
                    ),
                    "complete": True,
                    "branch_verified": False,
                    "depot_id": None,
                    "depot_name": None,
                    "latitude": None,
                    "longitude": None,
                }

            branch_safe_single_output[market_name] = {
                "items": legacy_basket.get(
                    "items",
                    [],
                ),
                "cheapest_items": branch_basket.get(
                    "cheapest_items",
                    [],
                ),
                "total": round(
                    float(
                        branch_basket.get(
                            "total",
                            0.0,
                        )
                        or 0.0
                    ),
                    2,
                ),
                "missing_items": branch_basket.get(
                    "missing_items",
                    list(items),
                ),
                "complete": bool(
                    branch_basket.get(
                        "complete",
                        False,
                    )
                ),
                "branch_verified": bool(
                    branch_basket.get(
                        "depot_id"
                    )
                ),
                "depot_id": branch_basket.get(
                    "depot_id"
                ),
                "depot_name": branch_basket.get(
                    "depot_name"
                ),
                "latitude": branch_basket.get(
                    "latitude"
                ),
                "longitude": branch_basket.get(
                    "longitude"
                ),
                "legacy_chain_total": legacy_basket.get(
                    "total"
                ),
                "legacy_chain_complete": legacy_basket.get(
                    "complete",
                    False,
                ),
            }

        single_market_options = branch_safe_single_output

        print("\n📍 BRANCH-SAFE TEK MARKET AKTİF")

        for (
            branch_market_name,
            branch_basket,
        ) in single_market_options.items():

            if branch_basket.get("complete"):
                print(
                    f"✅ {branch_market_name}: "
                    f"{branch_basket.get('depot_name')} "
                    f"| {branch_basket.get('depot_id')} "
                    f"| {branch_basket.get('total')} TL"
                )

    mixed_items: List[Dict] = []
    mixed_missing_items: List[str] = []
    mixed_total = 0.0

    for original_item in items:
        all_strict_options: List[Dict] = []

        for market_name in all_market_names:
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

    if location_filter_active:

        branch_mixed_items: List[Dict] = []
        branch_mixed_missing_items: List[str] = []
        branch_mixed_total = 0.0

        for original_item in items:

            branch_strict_options: List[Dict] = []

            for market_name in all_market_names:

                item_data = market_data.get(
                    market_name,
                    {},
                ).get(
                    original_item,
                    {},
                )

                for option in item_data.get(
                    "options",
                    [],
                ):

                    if (
                        str(
                            option.get(
                                "source",
                                "",
                            )
                        ).lower()
                        != "marketfiyati"
                    ):
                        continue

                    if not option.get("depot_id"):
                        continue

                    branch_strict_options.append(
                        option
                    )

            cheapest = get_cheapest_option(
                branch_strict_options
            )

            if cheapest is None:
                branch_mixed_missing_items.append(
                    original_item
                )
                continue

            selected = dict(cheapest)

            selected["item"] = original_item
            selected["item_name"] = original_item
            selected["original_item"] = original_item
            selected["requested_item"] = original_item

            branch_mixed_items.append(selected)

            branch_mixed_total += float(
                selected["price"]
            )

        branch_mixed_store_map: Dict[
            tuple,
            Dict[str, Any],
        ] = {}

        for product in branch_mixed_items:

            product_market = product.get(
                "market"
            )

            product_depot_id = product.get(
                "depot_id"
            )

            if (
                not product_market
                or not product_depot_id
            ):
                continue

            store_key = (
                str(product_market),
                str(product_depot_id),
            )

            branch_mixed_store_map[store_key] = {
                "market": product_market,
                "depot_id": product_depot_id,
                "depot_name": product.get(
                    "depot_name"
                ),
                "latitude": product.get(
                    "latitude"
                ),
                "longitude": product.get(
                    "longitude"
                ),
            }

        branch_mixed_used_stores = list(
            branch_mixed_store_map.values()
        )

        branch_mixed_used_markets = sorted({
            str(store.get("market"))
            for store in branch_mixed_used_stores
            if store.get("market")
        })

        mixed_market_option = {
            "items": branch_mixed_items,
            "cheapest_items": branch_mixed_items,
            "total": round(
                branch_mixed_total,
                2,
            ),
            "missing_items": (
                branch_mixed_missing_items
            ),
            "complete": (
                len(
                    branch_mixed_missing_items
                )
                == 0
            ),
            "used_stores": (
                branch_mixed_used_stores
            ),
            "used_markets": (
                branch_mixed_used_markets
            ),
            "stop_count": len(
                branch_mixed_used_stores
            ),
            "market_count": len(
                branch_mixed_used_markets
            ),
            "branch_verified": True,
        }

        print(
            "\n📍 BRANCH-SAFE KARMA SEPET AKTİF"
        )

        print(
            "💰 Toplam:",
            mixed_market_option.get(
                "total"
            ),
            "TL",
        )

        print(
            "🏪 Gerçek durak sayısı:",
            mixed_market_option.get(
                "stop_count"
            ),
        )

        print(
            "📍 Kullanılan şubeler:",
            [
                (
                    store.get("market"),
                    store.get("depot_name"),
                    store.get("depot_id"),
                )
                for store
                in mixed_market_option.get(
                    "used_stores",
                    [],
                )
            ],
        )

    branch_safe_two_market_options: List[Dict] = []
    best_branch_safe_two_market_option = None

    if location_filter_active:

        branch_option_index: Dict[
            tuple,
            Dict[str, List[Dict]],
        ] = {}

        branch_metadata: Dict[
            tuple,
            Dict[str, Any],
        ] = {}

        for branch_market_name in all_market_names:

            for original_item in items:

                item_data = market_data.get(
                    branch_market_name,
                    {},
                ).get(
                    original_item,
                    {},
                )

                strict_options = item_data.get(
                    "options",
                    [],
                )

                for option in strict_options:

                    if (
                        str(
                            option.get(
                                "source",
                                "",
                            )
                        ).lower()
                        != "marketfiyati"
                    ):
                        continue

                    depot_id = option.get(
                        "depot_id"
                    )

                    if not depot_id:
                        continue

                    store_key = (
                        branch_market_name,
                        str(depot_id),
                    )

                    branch_option_index.setdefault(
                        store_key,
                        {},
                    ).setdefault(
                        original_item,
                        [],
                    ).append(option)

                    if store_key not in branch_metadata:
                        branch_metadata[store_key] = {
                            "market": branch_market_name,
                            "depot_id": depot_id,
                            "depot_name": option.get(
                                "depot_name"
                            ),
                            "latitude": option.get(
                                "latitude"
                            ),
                            "longitude": option.get(
                                "longitude"
                            ),
                        }

        verified_store_keys = list(
            branch_option_index.keys()
        )

        for (
            first_store_key,
            second_store_key,
        ) in combinations(
            verified_store_keys,
            2,
        ):

            first_market = first_store_key[0]
            second_market = second_store_key[0]

            if first_market == second_market:
                continue

            allowed_store_keys = {
                first_store_key,
                second_store_key,
            }

            pair_items: List[Dict] = []
            pair_missing_items: List[str] = []
            pair_total = 0.0

            for original_item in items:

                pair_strict_options: List[
                    Dict
                ] = []

                for store_key in allowed_store_keys:
                    pair_strict_options.extend(
                        branch_option_index.get(
                            store_key,
                            {},
                        ).get(
                            original_item,
                            [],
                        )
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
                selected[
                    "original_item"
                ] = original_item
                selected[
                    "requested_item"
                ] = original_item

                pair_items.append(selected)

                pair_total += float(
                    selected["price"]
                )

            used_store_map: Dict[
                tuple,
                Dict[str, Any],
            ] = {}

            for product in pair_items:

                product_market = product.get(
                    "market"
                )

                product_depot_id = product.get(
                    "depot_id"
                )

                if (
                    not product_market
                    or not product_depot_id
                ):
                    continue

                used_key = (
                    str(product_market),
                    str(product_depot_id),
                )

                used_store_map[used_key] = {
                    "market": product_market,
                    "depot_id": product_depot_id,
                    "depot_name": product.get(
                        "depot_name"
                    ),
                    "latitude": product.get(
                        "latitude"
                    ),
                    "longitude": product.get(
                        "longitude"
                    ),
                }

            used_stores = list(
                used_store_map.values()
            )

            used_markets = sorted({
                str(store.get("market"))
                for store in used_stores
                if store.get("market")
            })

            allowed_stores = [
                branch_metadata[
                    first_store_key
                ],
                branch_metadata[
                    second_store_key
                ],
            ]

            branch_safe_two_market_options.append(
                {
                    "allowed_stores": allowed_stores,
                    "allowed_markets": sorted(
                        {
                            first_market,
                            second_market,
                        }
                    ),
                    "used_stores": used_stores,
                    "used_markets": used_markets,
                    "market_count": len(
                        used_markets
                    ),
                    "stop_count": len(
                        used_stores
                    ),
                    "items": pair_items,
                    "cheapest_items": pair_items,
                    "total": round(
                        pair_total,
                        2,
                    ),
                    "missing_items": (
                        pair_missing_items
                    ),
                    "complete": (
                        len(
                            pair_missing_items
                        )
                        == 0
                    ),
                    "branch_verified": True,
                }
            )

        usable_branch_safe_two = [
            option
            for option
            in branch_safe_two_market_options
            if option.get("cheapest_items")
        ]

        if usable_branch_safe_two:
            best_branch_safe_two_market_option = min(
                usable_branch_safe_two,
                key=lambda option: (
                    len(
                        option.get(
                            "missing_items",
                            [],
                        )
                    ),
                    float(
                        option.get(
                            "total",
                            float("inf"),
                        )
                    ),
                    int(
                        option.get(
                            "stop_count",
                            999,
                        )
                    ),
                ),
            )

        branch_safe_two_market_options.sort(
            key=lambda option: (
                not option.get(
                    "complete",
                    False,
                ),
                len(
                    option.get(
                        "missing_items",
                        [],
                    )
                ),
                option.get(
                    "total",
                    0.0,
                ),
            )
        )

        print(
            "\n📍 BRANCH-SAFE 2 MARKET SHADOW"
        )

        if best_branch_safe_two_market_option:

            print(
                "✅ Toplam:",
                best_branch_safe_two_market_option[
                    "total"
                ],
                "TL",
            )

            print(
                "🏪 Kullanılan gerçek şubeler:",
                [
                    (
                        store.get("market"),
                        store.get("depot_name"),
                        store.get("depot_id"),
                    )
                    for store
                    in best_branch_safe_two_market_option.get(
                        "used_stores",
                        [],
                    )
                ],
            )

        else:
            print(
                "❌ Sepeti tamamlayan "
                "2 gerçek şube kombinasyonu yok."
            )

    two_market_options: List[Dict] = []
    market_names = list(all_market_names)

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

    usable_two_market_options = [
        option
        for option in two_market_options
        if option.get("cheapest_items")
    ]

    best_two_market_option = (
        min(
            usable_two_market_options,
            key=lambda option: (
                len(
                    option.get(
                        "missing_items",
                        [],
                    )
                ),
                float(
                    option.get(
                        "total",
                        float("inf"),
                    )
                ),
            ),
        )
        if usable_two_market_options
        else None
    )

    if location_filter_active:

        branch_safe_two_candidates: List[Dict] = []

        for (
            branch_market_name,
            branch_basket,
        ) in single_market_options.items():

            if not branch_basket.get(
                "cheapest_items"
            ):
                continue

            depot_id = branch_basket.get(
                "depot_id"
            )

            if not depot_id:
                continue

            used_store = {
                "market": branch_market_name,
                "depot_id": depot_id,
                "depot_name": branch_basket.get(
                    "depot_name"
                ),
                "latitude": branch_basket.get(
                    "latitude"
                ),
                "longitude": branch_basket.get(
                    "longitude"
                ),
            }

            one_store_candidate = {
                "allowed_stores": [
                    used_store
                ],
                "allowed_markets": [
                    branch_market_name
                ],
                "used_stores": [
                    used_store
                ],
                "used_markets": [
                    branch_market_name
                ],
                "market_count": 1,
                "stop_count": 1,
                "items": branch_basket.get(
                    "cheapest_items",
                    [],
                ),
                "cheapest_items": (
                    branch_basket.get(
                        "cheapest_items",
                        [],
                    )
                ),
                "total": round(
                    float(
                        branch_basket.get(
                            "total",
                            0.0,
                        )
                    ),
                    2,
                ),
                "missing_items": (
                    branch_basket.get(
                        "missing_items",
                        [],
                    )
                ),
                "complete": bool(
                    branch_basket.get(
                        "complete",
                        False,
                    )
                ),
                "branch_verified": True,
            }

            branch_safe_two_candidates.append(
                one_store_candidate
            )

        branch_safe_two_candidates.extend(
            [
                option
                for option
                in branch_safe_two_market_options
                if option.get("cheapest_items")
            ]
        )

        two_market_options = (
            branch_safe_two_candidates
        )

        best_two_market_option = (
            min(
                branch_safe_two_candidates,
                key=lambda option: (
                    len(
                        option.get(
                            "missing_items",
                            [],
                        )
                    ),
                    float(
                        option.get(
                            "total",
                            float("inf"),
                        )
                    ),
                    int(
                        option.get(
                            "stop_count",
                            999,
                        )
                    ),
                ),
            )
            if branch_safe_two_candidates
            else None
        )

        print(
            "\n📍 BRANCH-SAFE EN FAZLA "
            "2 MARKET PRODUCTION AKTİF"
        )

        if best_two_market_option:
            print(
                "🏪 Gerçek durak:",
                best_two_market_option.get(
                    "stop_count"
                ),
            )

            print(
                "💰 Gerçek toplam:",
                best_two_market_option.get(
                    "total"
                ),
                "TL",
            )

            print(
                "📍 Şubeler:",
                [
                    (
                        store.get("market"),
                        store.get("depot_name"),
                        store.get("depot_id"),
                    )
                    for store
                    in best_two_market_option.get(
                        "used_stores",
                        [],
                    )
                ],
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

    usable_single_market_options = [
        {
            "market": market_name,
            **market_option,
        }
        for market_name, market_option
        in single_market_options.items()
        if market_option.get("cheapest_items")
    ]

    best_single_market_option = (
        min(
            usable_single_market_options,
            key=lambda option: (
                len(
                    option.get(
                        "missing_items",
                        [],
                    )
                ),
                float(
                    option.get(
                        "total",
                        float("inf"),
                    )
                ),
            ),
        )
        if usable_single_market_options
        else None
    )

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
        if (
            isinstance(mixed_market_option, dict)
            and mixed_market_option.get(
                "cheapest_items"
            )
        )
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

    mixed_used_markets = sorted({
        str(product.get("market"))
        for product in mixed_market_option.get("items", [])
        if product.get("market")
    })

    mixed_market_count = len(mixed_used_markets)

    EXTRA_MARKET_MIN_SAVINGS_TL = 25.0
    EXTRA_MARKET_MIN_SAVINGS_PERCENT = 2.0

    recommendation_type = None
    recommendation_title = None
    recommendation_message = None
    recommended_total = None
    recommended_markets = []
    recommended_market_count = 0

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

    mixed_comparison_count = (
        int(
            mixed_market_option.get(
                "stop_count",
                mixed_market_count,
            )
            or mixed_market_count
        )
        if location_filter_active
        else mixed_market_count
    )

    if (
        mixed_total_value is not None
        and mixed_comparison_count > 2
        and recommended_total is not None
    ):

        extra_market_baseline_total = (
            two_total
            if two_total is not None
            else recommended_total
        )

        extra_saving = max(
            0.0,
            round(
                extra_market_baseline_total
                - mixed_total_value,
                2,
            ),
        )

        extra_saving_percent = (
            round(
                (
                    extra_saving
                    / extra_market_baseline_total
                ) * 100,
                2,
            )
            if extra_market_baseline_total > 0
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
            recommendation_title = (
                "Karma sepet daha avantajlı"
            )
            recommended_total = mixed_total_value

            recommended_markets = (
                mixed_market_option.get(
                    "used_markets"
                )
                or mixed_used_markets
            )

            recommended_market_count = (
                mixed_comparison_count
            )

            if location_filter_active:
                recommendation_message = (
                    f"{mixed_comparison_count} gerçek şube "
                    f"kullanarak en fazla 2 şubeli "
                    f"seçeneğe göre "
                    f"{extra_saving:.2f} TL daha "
                    f"tasarruf edebilirsin."
                )
            else:
                recommendation_message = (
                    f"{mixed_comparison_count} market "
                    f"kullanarak 2 market seçeneğine göre "
                    f"{extra_saving:.2f} TL daha "
                    f"tasarruf edebilirsin."
                )

        else:
            if location_filter_active:
                if extra_saving <= 0.01:
                    extra_message = (
                        f"{mixed_comparison_count}. şubeye "
                        f"gitmek ek tasarruf sağlamıyor; "
                        f"bu yüzden fazladan şubeye "
                        f"gitmeni önermiyoruz."
                    )
                else:
                    extra_message = (
                        f"{mixed_comparison_count}. şube "
                        f"yalnızca {extra_saving:.2f} TL "
                        f"ek tasarruf sağlıyor; "
                        f"bu yüzden fazladan şubeye "
                        f"gitmeni önermiyoruz."
                    )
            else:
                if extra_saving <= 0.01:
                    extra_message = (
                        f"{mixed_comparison_count}. markete "
                        f"gitmek ek tasarruf sağlamıyor; "
                        f"bu yüzden fazladan markete "
                        f"gitmeni önermiyoruz."
                    )
                else:
                    extra_message = (
                        f"{mixed_comparison_count}. market "
                        f"seçeneği yalnızca "
                        f"{extra_saving:.2f} TL "
                        f"ek tasarruf sağlıyor; "
                        f"bu yüzden fazladan markete "
                        f"gitmeni önermiyoruz."
                    )

            recommendation_message = (
                f"{recommendation_message} "
                f"{extra_message}"
            )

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
                    "depot_id":
                        best_single_market_option.get(
                            "depot_id"
                        ),
                    "depot_name":
                        best_single_market_option.get(
                            "depot_name"
                        ),
                    "latitude":
                        best_single_market_option.get(
                            "latitude"
                        ),
                    "longitude":
                        best_single_market_option.get(
                            "longitude"
                        ),
                    "branch_verified":
                        bool(
                            best_single_market_option.get(
                                "branch_verified"
                            )
                        ),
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
                    "used_stores":
                        best_two_market_option.get(
                            "used_stores"
                        )
                        or [],
                    "stop_count":
                        best_two_market_option.get(
                            "stop_count"
                        ),
                    "branch_verified":
                        bool(
                            best_two_market_option.get(
                                "branch_verified"
                            )
                        ),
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
                    "used_stores":
                        (
                            mixed_market_option.get(
                                "used_stores"
                            )
                            if mixed_market_option
                            else []
                        )
                        or [],
                    "stop_count":
                        (
                            mixed_market_option.get(
                                "stop_count"
                            )
                            if mixed_market_option
                            else None
                        ),
                    "branch_verified":
                        bool(
                            mixed_market_option
                            and mixed_market_option.get(
                                "branch_verified"
                            )
                        ),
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

    active_max_markets = (
        request.max_markets
        if request.shopping_mode == "store"
        else (
            request.max_online_orders
            if request.shopping_mode == "online"
            else None
        )
    )

    if active_max_markets == 1:
        best_two_market_option = None
        best_branch_safe_two_market_option = None
        two_market_options = []
        branch_safe_two_market_options = []
        mixed_market_option = None

        if isinstance(
            shopping_recommendation,
            dict,
        ):
            comparison = (
                shopping_recommendation
                .get("comparison")
            )

            if isinstance(comparison, dict):
                comparison["best_two_markets"] = None
                comparison["mixed"] = None

    elif active_max_markets == 2:
        mixed_market_option = None

        if isinstance(
            shopping_recommendation,
            dict,
        ):
            comparison = (
                shopping_recommendation
                .get("comparison")
            )

            if isinstance(comparison, dict):
                comparison["mixed"] = None

    delivery_fee_map = (
        request.delivery_fees
        if isinstance(request.delivery_fees, dict)
        else {}
    )

    def attach_online_cost(plan):
        if not isinstance(plan, dict):
            return plan

        product_total = float(
            plan.get("total") or 0
        )

        used_markets = (
            plan.get("used_markets")
            or plan.get("allowed_markets")
            or []
        )

        if not used_markets:
            market = plan.get("market")
            if market:
                used_markets = [market]

        if not used_markets:
            items_for_markets = (
                plan.get("items")
                or plan.get("cheapest_items")
                or []
            )

            used_markets = sorted({
                str(item.get("market"))
                for item in items_for_markets
                if isinstance(item, dict)
                and item.get("market")
            })

        known_delivery_total = 0.0
        unknown_delivery_markets = []
        minimum_cart_failures = []

        for market_name in used_markets:
            market_product_total = 0.0

            items_for_market_total = (
                plan.get("items")
                or plan.get("cheapest_items")
                or []
            )

            for item in items_for_market_total:
                if (
                    isinstance(item, dict)
                    and str(item.get("market")) == str(market_name)
                ):
                    try:
                        market_product_total += float(
                            item.get("price") or 0
                        )
                    except (TypeError, ValueError):
                        pass

            if (
                len(used_markets) == 1
                and market_product_total <= 0
            ):
                market_product_total = product_total

            if market_name == "ŞOK":
                if market_product_total < 375:
                    minimum_cart_failures.append(
                        {
                            "market": "ŞOK",
                            "minimum": 375.0,
                            "current": round(
                                market_product_total,
                                2,
                            ),
                        }
                    )
                    continue

                if market_product_total < 750:
                    known_delivery_total += 79.0
                elif market_product_total < 1500:
                    known_delivery_total += 49.0
                else:
                    known_delivery_total += 0.0

                continue

            if market_name == "A101":
                if market_product_total < 1250:
                    known_delivery_total += 49.0
                else:
                    known_delivery_total += 0.0

                continue

            if market_name == "CarrefourSA":
                if market_product_total < 500:
                    minimum_cart_failures.append(
                        {
                            "market": "CarrefourSA",
                            "minimum": 500.0,
                            "current": round(
                                market_product_total,
                                2,
                            ),
                        }
                    )
                    continue

                known_delivery_total += 0.0
                continue

            if market_name in delivery_fee_map:
                known_delivery_total += float(
                    delivery_fee_map[market_name]
                )
            else:
                unknown_delivery_markets.append(
                    market_name
                )

        delivery_complete = (
            len(unknown_delivery_markets) == 0
            and len(minimum_cart_failures) == 0
        )

        plan["product_total"] = round(
            product_total,
            2,
        )

        plan["delivery_total"] = round(
            known_delivery_total,
            2,
        )

        plan["unknown_delivery_markets"] = (
            unknown_delivery_markets
        )

        plan["minimum_cart_failures"] = (
            minimum_cart_failures
        )

        plan["delivery_complete"] = (
            delivery_complete
        )

        plan["online_total"] = (
            round(
                product_total
                + known_delivery_total,
                2,
            )
            if delivery_complete
            else None
        )

        return plan

    if request.shopping_mode == "online":

        for market_name, plan in (
            single_market_options.items()
        ):
            if isinstance(plan, dict):
                plan.setdefault(
                    "market",
                    market_name,
                )
                attach_online_cost(plan)

        for plan in two_market_options:
            attach_online_cost(plan)

        attach_online_cost(
            best_two_market_option
        )

        attach_online_cost(
            mixed_market_option
        )

        online_single_candidates = []

        for market_name, plan in (
            single_market_options.items()
        ):
            if (
                isinstance(plan, dict)
                and plan.get("cheapest_items")
                and plan.get("online_total")
                is not None
            ):
                online_single_candidates.append(
                    {
                        "market": market_name,
                        **plan,
                    }
                )

        if online_single_candidates:
            best_single_market_option = min(
                online_single_candidates,
                key=lambda option: (
                    len(
                        option.get(
                            "missing_items",
                            [],
                        )
                    ),
                    float(
                        option["online_total"]
                    ),
                    1,
                ),
            )

            single_total = float(
                best_single_market_option[
                    "online_total"
                ]
            )

        online_two_candidates = []

        for plan in two_market_options:

            if (
                not isinstance(plan, dict)
                or not plan.get("cheapest_items")
                or plan.get("online_total")
                is not None
            ):
                continue

            used_markets = (
                plan.get("used_markets")
                or []
            )

            if not used_markets:
                plan_items = (
                    plan.get("items")
                    or plan.get(
                        "cheapest_items"
                    )
                    or []
                )

                used_markets = sorted({
                    str(
                        item.get("market")
                    )
                    for item in plan_items
                    if isinstance(item, dict)
                    and item.get("market")
                })

            distinct_markets = {
                str(market_name)
                for market_name in used_markets
                if market_name
            }

            if len(distinct_markets) != 2:
                continue

            online_two_candidates.append(
                plan
            )

        if online_two_candidates:
            best_two_market_option = min(
                online_two_candidates,
                key=lambda option: (
                    len(
                        option.get(
                            "missing_items",
                            [],
                        )
                    ),
                    float(
                        option["online_total"]
                    ),
                    int(
                        option.get(
                            "stop_count",
                            2,
                        )
                    ),
                ),
            )

            two_total = float(
                best_two_market_option[
                    "online_total"
                ]
            )

        else:
            best_two_market_option = None
            two_total = None

        if (
            isinstance(
                mixed_market_option,
                dict,
            )
            and mixed_market_option.get(
                "online_total"
            )
            is not None
        ):
            mixed_total_value = float(
                mixed_market_option[
                    "online_total"
                ]
            )

    if (
        request.shopping_mode == "online"
        and isinstance(
            shopping_recommendation,
            dict,
        )
    ):
        comparison = (
            shopping_recommendation.get(
                "comparison"
            )
        )

        if isinstance(comparison, dict):

            if isinstance(
                best_single_market_option,
                dict,
            ):
                comparison[
                    "best_single_market"
                ] = {
                    "market":
                        best_single_market_option.get(
                            "market"
                        ),
                    "total":
                        round(
                            float(
                                best_single_market_option.get(
                                    "online_total"
                                )
                                if best_single_market_option.get(
                                    "online_total"
                                )
                                is not None
                                else best_single_market_option.get(
                                    "total",
                                    0,
                                )
                            ),
                            2,
                        ),

                    "product_total":
                        best_single_market_option.get(
                            "product_total"
                        ),

                    "delivery_total":
                        best_single_market_option.get(
                            "delivery_total"
                        ),

                    "online_total":
                        best_single_market_option.get(
                            "online_total"
                        ),

                    "delivery_complete":
                        best_single_market_option.get(
                            "delivery_complete"
                        ),

                    "unknown_delivery_markets":
                        best_single_market_option.get(
                            "unknown_delivery_markets",
                            [],
                        ),

                    "depot_id":
                        best_single_market_option.get(
                            "depot_id"
                        ),

                    "depot_name":
                        best_single_market_option.get(
                            "depot_name"
                        ),

                    "latitude":
                        best_single_market_option.get(
                            "latitude"
                        ),

                    "longitude":
                        best_single_market_option.get(
                            "longitude"
                        ),

                    "branch_verified":
                        bool(
                            best_single_market_option.get(
                                "branch_verified"
                            )
                        ),
                }

            if isinstance(
                best_two_market_option,
                dict,
            ):
                comparison[
                    "best_two_markets"
                ] = {
                    "markets":
                        best_two_market_option.get(
                            "used_markets"
                        )
                        or best_two_market_option.get(
                            "allowed_markets"
                        )
                        or [],

                    "total":
                        round(
                            float(
                                best_two_market_option.get(
                                    "online_total"
                                )
                                if best_two_market_option.get(
                                    "online_total"
                                )
                                is not None
                                else best_two_market_option.get(
                                    "total",
                                    0,
                                )
                            ),
                            2,
                        ),

                    "product_total":
                        best_two_market_option.get(
                            "product_total"
                        ),

                    "delivery_total":
                        best_two_market_option.get(
                            "delivery_total"
                        ),

                    "online_total":
                        best_two_market_option.get(
                            "online_total"
                        ),

                    "delivery_complete":
                        best_two_market_option.get(
                            "delivery_complete"
                        ),

                    "unknown_delivery_markets":
                        best_two_market_option.get(
                            "unknown_delivery_markets",
                            [],
                        ),

                    "used_stores":
                        best_two_market_option.get(
                            "used_stores",
                            [],
                        ),

                    "stop_count":
                        best_two_market_option.get(
                            "stop_count"
                        ),

                    "items":
                        best_two_market_option.get(
                            "items"
                        )
                        or best_two_market_option.get(
                            "cheapest_items"
                        )
                        or [],
                }

            if request.max_online_orders is None:

                online_any_candidates = []

                if (
                    isinstance(
                        best_single_market_option,
                        dict,
                    )
                    and best_single_market_option.get(
                        "online_total"
                    )
                    is not None
                ):
                    online_any_candidates.append(
                        best_single_market_option
                    )

                if (
                    isinstance(
                        best_two_market_option,
                        dict,
                    )
                    and best_two_market_option.get(
                        "online_total"
                    )
                    is not None
                ):
                    online_any_candidates.append(
                        best_two_market_option
                    )

                if (
                    isinstance(
                        mixed_market_option,
                        dict,
                    )
                    and mixed_market_option.get(
                        "online_total"
                    )
                    is not None
                ):
                    online_any_candidates.append(
                        mixed_market_option
                    )

                if online_any_candidates:

                    def _online_plan_market_count(plan):
                        used_markets = (
                            plan.get("used_markets")
                            or []
                        )

                        if not used_markets:
                            plan_items = (
                                plan.get("items")
                                or plan.get(
                                    "cheapest_items"
                                )
                                or []
                            )

                            used_markets = [
                                item.get("market")
                                for item in plan_items
                                if isinstance(
                                    item,
                                    dict,
                                )
                                and item.get(
                                    "market"
                                )
                            ]

                        return len({
                            str(market_name)
                            for market_name
                            in used_markets
                            if market_name
                        })

                    online_cheapest_plan = min(
                        online_any_candidates,
                        key=lambda plan: (
                            len(
                                plan.get(
                                    "missing_items",
                                    [],
                                )
                            ),
                            float(
                                plan[
                                    "online_total"
                                ]
                            ),
                            _online_plan_market_count(
                                plan
                            ),
                        ),
                    )

                    cheapest_items = (
                        online_cheapest_plan.get(
                            "items"
                        )
                        or online_cheapest_plan.get(
                            "cheapest_items"
                        )
                        or []
                    )

                    cheapest_markets = sorted({
                        str(
                            item.get(
                                "market"
                            )
                        )
                        for item in cheapest_items
                        if isinstance(
                            item,
                            dict,
                        )
                        and item.get(
                            "market"
                        )
                    })

                    if not cheapest_markets:
                        cheapest_markets = list(
                            online_cheapest_plan.get(
                                "used_markets"
                            )
                            or []
                        )

                    if (
                        not cheapest_markets
                        and online_cheapest_plan.get(
                            "market"
                        )
                    ):
                        cheapest_markets = [
                            str(
                                online_cheapest_plan.get(
                                    "market"
                                )
                            )
                        ]

                    comparison["mixed"] = {
                        **online_cheapest_plan,
                        "markets":
                            cheapest_markets,
                        "used_markets":
                            cheapest_markets,
                        "market_count":
                            len(
                                cheapest_markets
                            ),
                        "items":
                            cheapest_items,
                        "cheapest_items":
                            cheapest_items,
                        "total":
                            round(
                                float(
                                    online_cheapest_plan[
                                        "online_total"
                                    ]
                                ),
                                2,
                            ),
                    }

                else:
                    comparison["mixed"] = None

            elif isinstance(
                mixed_market_option,
                dict,
            ):
                comparison["mixed"] = {
                    **mixed_market_option,
                    "total":
                        round(
                            float(
                                mixed_market_option.get(
                                    "online_total"
                                )
                                if mixed_market_option.get(
                                    "online_total"
                                )
                                is not None
                                else mixed_market_option.get(
                                    "total",
                                    0,
                                )
                            ),
                            2,
                        ),
                }

    def attach_coverage_metadata(plan):
        if not isinstance(plan, dict):
            return plan

        missing = list(
            plan.get("missing_items")
            or []
        )

        plan["missing_items"] = missing
        plan["requested_count"] = len(items)
        plan["found_count"] = max(
            0,
            len(items) - len(missing),
        )
        plan["complete"] = (
            len(missing) == 0
        )

        return plan

    for market_name, plan in (
        single_market_options.items()
    ):
        if isinstance(plan, dict):
            plan.setdefault(
                "market",
                market_name,
            )
            attach_coverage_metadata(plan)

    for plan in two_market_options:
        attach_coverage_metadata(plan)

    for plan in branch_safe_two_market_options:
        attach_coverage_metadata(plan)

    attach_coverage_metadata(
        best_single_market_option
    )
    attach_coverage_metadata(
        best_two_market_option
    )
    attach_coverage_metadata(
        best_branch_safe_two_market_option
    )
    attach_coverage_metadata(
        mixed_market_option
    )

    if isinstance(
        shopping_recommendation,
        dict,
    ):
        comparison = (
            shopping_recommendation.get(
                "comparison"
            )
        )

        if isinstance(comparison, dict):
            comparison_plan_map = {
                "best_single_market":
                    best_single_market_option,
                "best_two_markets":
                    best_two_market_option,
                "mixed":
                    mixed_market_option,
            }

            for key, source_plan in (
                comparison_plan_map.items()
            ):
                target = comparison.get(key)

                if (
                    isinstance(target, dict)
                    and isinstance(
                        source_plan,
                        dict,
                    )
                ):
                    missing = list(
                        source_plan.get(
                            "missing_items"
                        )
                        or []
                    )

                    target["missing_items"] = missing
                    target["requested_count"] = len(
                        items
                    )
                    target["found_count"] = max(
                        0,
                        len(items) - len(missing),
                    )
                    target["complete"] = (
                        len(missing) == 0
                    )

    response = {
        "status": "success",
        "analysis": {
            "requested_items": items,
            "markets": all_market_names,
            "single_market_options": single_market_options,
            "branch_safe_single_shadow": branch_safe_single_shadow,
            "branch_safe_single_market_options": branch_safe_single_market_options,
            "location_filter_active": location_filter_active,
            "two_market_options": two_market_options,
            "best_two_market_option": best_two_market_option,
            "branch_safe_two_market_options": branch_safe_two_market_options,
            "best_branch_safe_two_market_option": best_branch_safe_two_market_option,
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
    text = str(user_input or "").strip()

    if not text:
        return ""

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

        part = re.sub(
            r"^\s*\d+\s*(?:\.(?!\d)|\))\s*",
            "",
            part,
        )

        part = re.sub(
            r"^\s*(?:bir\s+de|ve|bir)\s+",
            "",
            part,
            flags=re.IGNORECASE,
        )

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

        part = re.sub(
            r"\b(\d{1,3})\s*(?:tane|adet)?\s+yumurta\b",
            r"\1li yumurta",
            part,
            flags=re.IGNORECASE,
        )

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
    text = str(user_input or "").strip()

    if not text:
        return False

    parts = [
        p.strip()
        for p in re.split(r"[,;\n]+", text)
        if p.strip()
    ]

    if len(parts) >= 2:
        return False

    words = text.split()

    if len(words) <= 5:
        return False

    return True


@app.post("/api/ai-optimize")
def ai_optimize_basket(request: BasketRequest):
    user_input = (request.user_input or "").strip()

    if not user_input:
        return {
            "status": "error",
            "message": "Alışveriş listesi boş.",
            "analysis": {
                "requested_items": [],
                "single_market_options": {},
                "markets": [],
            },
        }

    parsed_input = user_input

    if should_use_gemini(user_input):
        try:
            ai_items = parse_shopping_list_with_gemini(user_input)
            search_strings = ai_items_to_search_strings(ai_items)
            if search_strings:
                parsed_input = ", ".join(search_strings)
        except Exception as error:
            print("⚠️ AI OPTIMIZE GEMINI FALLBACK:", error)
            parsed_input = normalize_local_shopping_input(user_input)
    else:
        parsed_input = normalize_local_shopping_input(user_input)

    request.user_input = parsed_input
    return optimize_basket(request)