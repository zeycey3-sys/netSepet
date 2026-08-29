from pydantic import BaseModel
import re
import unicodedata

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware  # <-- Eklenen import

app = FastAPI()

# 🌐 CORS AYARI (Vercel frontend'inin erişebilmesi için)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Tüm sitelerden/Vercel'den gelen isteklere izin ver
    allow_credentials=True,
    allow_methods=["*"],  # GET, POST tüm metodlara izin ver
    allow_headers=["*"],
)

# ... Kodunun geri kalan kısmı (endpoints vb.)

from services.migros import search_migros
from services.sok import search_sok
from services.a101 import search_a101

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class BasketRequest(BaseModel):
    user_input: str

MARKETS = {
    "Migros": search_migros,
    "ŞOK": search_sok,
    "A101": search_a101,
}

# ============================================================
# TEXT NORMALIZATION
# ============================================================

def normalize_text(text: str) -> str:
    """
    Türkçe karakterleri ve farklı yazımları normalize eder.
    """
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
    text = "".join(
        char for char in text
        if not unicodedata.combining(char)
    )

    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()

    return text

def tokenize(text: str):
    """
    Metni anlamlı kelimelere ayırır.
    """
    text = normalize_text(text)

    tokens = [
        token
        for token in text.split()
        if len(token) >= 2
    ]

    return tokens

# ============================================================
# SIZE / UNIT EXTRACTION
# ============================================================

def extract_size_value(text: str):
    if not text:
        return None, None

    text_lower = normalize_text(text).replace(",", ".")

    # 500 ml
    m_ml = re.search(
        r"(\d+(?:\.\d+)?)\s*(ml)\b",
        text_lower
    )

    if m_ml:
        return float(m_ml.group(1)) / 1000.0, "L"

    # 1 litre / 1 l / 1 lt
    m_l = re.search(
        r"(\d+(?:\.\d+)?)\s*(l|lt|litre|liter)\b",
        text_lower
    )

    if m_l:
        return float(m_l.group(1)), "L"

    # 500 gram
    m_g = re.search(
        r"(\d+(?:\.\d+)?)\s*(g|gr|gram)\b",
        text_lower
    )

    if m_g:
        return float(m_g.group(1)) / 1000.0, "KG"

    # 1 kg
    m_kg = re.search(
        r"(\d+(?:\.\d+)?)\s*(kg|kilo)\b",
        text_lower
    )

    if m_kg:
        return float(m_kg.group(1)), "KG"

    return None, None

# ============================================================
# PRODUCT TYPE DEFINITIONS
# ============================================================

PRODUCT_TYPES = {
    "sut": {
        "required": ["sut"],
        "blocked": [
            "kefir",
            "ayran",
            "yogurt",
            "peynir",
            "krema",
            "puding",
            "milkshake",
        ],
    },
    "laktozsuz_sut": {
        "required": ["sut"],
        "must_have": ["laktozsuz"],
        "blocked": [
            "kefir",
            "ayran",
            "yogurt",
            "peynir",
            "krema",
            "puding",
            "milkshake",
        ],
    },
    "kefir": {
        "required": ["kefir"],
        "blocked": [
            "sut",
            "ayran",
        ],
    },
    "yogurt": {
        "required": ["yogurt"],
        "blocked": [
            "kefir",
            "ayran",
            "milkshake",
        ],
    },
    "labne": {
        "required": ["labne"],
        "blocked": [
            "kraker",
            "biskuvi",
            "cips",
            "atistirmalik",
            "galeta",
        ],
    },
    "salca": {
        "required": ["salca"],
        "blocked": [
            "pure",
            "corba",
            "sos",
            "harc",
            "bulyon",
            "ketcap",
        ],
    },
    "makarna": {
        "required": ["makarna"],
        "blocked": [
            "sos",
            "corba",
            "pesto",
        ],
    },
    "kabartma_tozu": {
        "required": ["kabartma", "tozu"],
        "blocked": [
            "deterjan",
            "temizlik",
        ],
    },
    "yumurta": {
        "required": ["yumurta"],
        "blocked": [
            "cikolata",
            "surpriz",
            "oyuncak",
            "makarna",
            "eriste",
            "firca",
            "yumurtalik",
        ],
    },
    "cola_zero": {
        "required": ["cola"],
        "must_have_any": ["zero", "sugar"],
        "blocked": [
            "original",
            "classic",
            "normal",
        ],
    },
    "kahve": {
        "required": ["kahve"],
        "blocked": [
            "kahve aromali",
        ],
    },
}

# ============================================================
# PRODUCT TYPE DETECTION
# ============================================================

def detect_product_type(query: str):
    q = normalize_text(query)

    # Özel durumlar önce kontrol edilmeli
    if "laktozsuz" in q and "sut" in q:
        return "laktozsuz_sut"

    if (
        "cola zero" in q
        or "coca cola zero" in q
        or "coca cola sugar" in q
    ):
        return "cola_zero"

    if "kabartma" in q and "tozu" in q:
        return "kabartma_tozu"

    for product_type, rules in PRODUCT_TYPES.items():
        required = rules.get("required", [])
        if required and all(word in q for word in required):
            return product_type

    return None

# ============================================================
# PRODUCT CATEGORY VALIDATION
# ============================================================

def is_same_product_category(query: str, product_name: str) -> bool:
    """
    Ürünün gerçekten aranan ürün kategorisine ait olup olmadığını kontrol eder.
    """
    product_type = detect_product_type(query)

    if not product_type:
        return True

    rules = PRODUCT_TYPES.get(product_type)

    if not rules:
        return True

    p = normalize_text(product_name)

    # BLOCKED WORDS
    for blocked_word in rules.get("blocked", []):
        if blocked_word in p:
            return False

    # REQUIRED WORDS
    required = rules.get("required", [])
    for required_word in required:
        if required_word not in p:
            return False

    # MUST HAVE
    for must_word in rules.get("must_have", []):
        if must_word not in p:
            return False

    # MUST HAVE ANY
    must_have_any = rules.get("must_have_any", [])
    if must_have_any:
        if not any(word in p for word in must_have_any):
            return False

    return True

# ============================================================
# BRAND DETECTION
# ============================================================

KNOWN_BRANDS = [
    "sutash",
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
]

def detect_brand(text: str):
    text = normalize_text(text)
    found_brands = []

    for brand in KNOWN_BRANDS:
        brand_normalized = normalize_text(brand)
        if brand_normalized in text:
            found_brands.append(brand)

    return found_brands

# ============================================================
# QUERY KEYWORDS
# ============================================================

STOP_WORDS = {
    "litre",
    "liter",
    "kilo",
    "gram",
    "paket",
    "adet",
    "lt",
    "ml",
    "kg",
    "gr",
    "bir",
    "ve",
    "ile",
    "orta",
    "buyuk",
    "kucuk",
}

def get_meaningful_tokens(query: str):
    tokens = tokenize(query)
    result = []

    for token in tokens:
        if token in STOP_WORDS:
            continue
        if token.isdigit():
            continue
        result.append(token)

    return result

# ============================================================
# EXACT MATCH
# ============================================================

def is_strict_match(query: str, product_name: str) -> bool:
    """
    TAM EŞLEŞME
    """
    q = normalize_text(query)
    p = normalize_text(product_name)

    # 1. CATEGORY CHECK
    if not is_same_product_category(q, p):
        return False

    # 2. CRITICAL FEATURES
    critical_features = [
        "laktozsuz",
        "organik",
        "sekersiz",
        "suzme",
        "zero",
        "proteinli",
        "glutensiz",
    ]

    for feature in critical_features:
        query_has = feature in q
        product_has = feature in p
        if query_has and not product_has:
            return False

    # 3. BRAND CHECK
    query_brands = detect_brand(q)
    if query_brands:
        product_brands = detect_brand(p)
        if not any(
            normalize_text(brand) in [
                normalize_text(product_brand)
                for product_brand in product_brands
            ]
            for brand in query_brands
        ):
            return False

    # 4. IMPORTANT TOKENS
    query_tokens = get_meaningful_tokens(q)
    product_type = detect_product_type(q)
    category_words = set()

    if product_type:
        rules = PRODUCT_TYPES.get(product_type, {})
        category_words.update(rules.get("required", []))
        category_words.update(rules.get("must_have", []))

    important_tokens = []
    for token in query_tokens:
        if token in category_words:
            continue
        if len(token) >= 3:
            important_tokens.append(token)

    for token in important_tokens:
        if token not in p:
            synonyms = {
                "coca": ["coca"],
                "cola": ["cola"],
                "salca": ["salca"],
                "yogurt": ["yogurt"],
            }
            allowed = synonyms.get(token)
            if allowed:
                if not any(word in p for word in allowed):
                    return False
            else:
                return False

    # 5. SIZE CHECK
    req_val, req_unit = extract_size_value(q)
    prod_val, prod_unit = extract_size_value(p)

    if req_val is not None and req_unit is not None:
        if prod_val is None:
            return False
        if prod_unit != req_unit:
            return False
        # %10 tolerans
        tolerance = req_val * 0.10
        if abs(req_val - prod_val) > tolerance:
            return False

    # 6. AROMA CHECK
    aromas = [
        "kavun",
        "cilek",
        "muz",
        "kakao",
        "cikolata",
        "findik",
        "vanilya",
        "ananas",
        "portakal",
        "seftali",
        "karadut",
    ]

    for aroma in aromas:
        if aroma in p and aroma not in q:
            return False

    return True

# ============================================================
# ALTERNATIVE / SUBSTITUTE MATCH
# ============================================================

def is_alternative_match(query: str, product_name: str) -> bool:
    """
    MUADİL ÜRÜN
    """
    q = normalize_text(query)
    p = normalize_text(product_name)

    # 1. SAME CATEGORY IS MANDATORY
    if not is_same_product_category(q, p):
        return False

    # 2. CRITICAL FEATURES MUST NOT CHANGE
    critical_features = [
        "laktozsuz",
        "glutensiz",
        "sekersiz",
        "zero",
    ]

    for feature in critical_features:
        if feature in q and feature not in p:
            return False

    # 3. COLA ZERO SPECIAL PROTECTION
    product_type = detect_product_type(q)
    if product_type == "cola_zero":
        if "zero" not in p and "sugar" not in p:
            return False

    # 4. SALCA SPECIAL PROTECTION
    if product_type == "salca":
        blocked = [
            "pure",
            "sos",
            "corba",
            "harc",
        ]
        if any(word in p for word in blocked):
            return False

    return True

# ============================================================
# MATCH SCORE
# ============================================================

def calculate_match_score(query: str, product_name: str):
    """
    Sonuçları benzerliğe göre sıralamak için skor üretir.
    """
    q = normalize_text(query)
    p = normalize_text(product_name)

    score = 0

    # Aynı kategori
    if is_same_product_category(q, p):
        score += 50

    # Ortak kelimeler
    query_tokens = set(get_meaningful_tokens(q))
    product_tokens = set(tokenize(p))
    common_tokens = query_tokens.intersection(product_tokens)
    score += len(common_tokens) * 10

    # Aynı marka
    query_brands = detect_brand(q)
    product_brands = detect_brand(p)

    if query_brands and product_brands:
        if set(query_brands).intersection(set(product_brands)):
            score += 30

    # Aynı boyut
    req_val, req_unit = extract_size_value(q)
    prod_val, prod_unit = extract_size_value(p)

    if (
        req_val is not None
        and prod_val is not None
        and req_unit == prod_unit
    ):
        difference = abs(req_val - prod_val)
        if difference < 0.01:
            score += 25
        elif difference <= req_val * 0.20:
            score += 10

    return score

# ============================================================
# BUILD OPTIONS
# ============================================================

def build_options(products, market_name, original_item):
    strict_options = []
    alternative_options = []

    if not isinstance(products, list):
        return [], []

    seen_products = set()

    for index, product in enumerate(products):
        if not isinstance(product, dict):
            continue

        product_name = (
            product.get("product_name")
            or product.get("name")
            or product.get("title")
            or ""
        ).strip()

        if not product_name:
            continue

        try:
            price = float(product.get("price") or 0)
        except (TypeError, ValueError):
            continue

        if price <= 0:
            continue

        # Duplicate engelleme
        duplicate_key = (
            normalize_text(product_name),
            round(price, 2),
            market_name,
        )

        if duplicate_key in seen_products:
            continue

        seen_products.add(duplicate_key)

        item_obj = {
            "id": f"{market_name}-{original_item}-{index}",
            "product_name": product_name,
            "price": round(price, 2),
            "amount": product.get("amount"),
            "unit": product.get("unit"),
            "market": market_name,
            "source": product.get("source", "live"),
            "product_id": product.get("product_id"),
            "match_score": calculate_match_score(
                original_item,
                product_name,
            ),
        }

        # EXACT MATCH
        if is_strict_match(original_item, product_name):
            item_obj["match_type"] = "exact"
            strict_options.append(item_obj)
            continue

        # ALTERNATIVE MATCH
        if is_alternative_match(original_item, product_name):
            item_obj["match_type"] = "alternative"
            alternative_options.append(item_obj)

    strict_options.sort(
        key=lambda x: (
            -x["match_score"],
            x["price"],
        )
    )

    alternative_options.sort(
        key=lambda x: (
            -x["match_score"],
            x["price"],
        )
    )

    return strict_options, alternative_options

# ============================================================
# OPTIMIZE BASKET
# ============================================================

@app.post("/api/optimize-basket")
def optimize_basket(request: BasketRequest):
    items = [
        item.strip()
        for item in request.user_input.split(",")
        if item.strip()
    ]

    if not items:
        return {
            "status": "error",
            "message": "En az bir ürün yazmalısınız.",
        }

    market_data = {
        market_name: []
        for market_name in MARKETS
    }

    # SEARCH PRODUCTS
    for original_item in items:
        for market_name, search_function in MARKETS.items():
            try:
                result = search_function(original_item)
            except Exception as e:
                result = {
                    "success": False,
                    "market": market_name,
                    "query": original_item,
                    "results": [],
                    "message": str(e),
                }

            products = (
                result.get("results", [])
                if isinstance(result, dict)
                else []
            )

            strict_opts, alt_opts = build_options(
                products,
                market_name,
                original_item,
            )

            market_data[market_name].append({
                "item": original_item,
                "options": strict_opts,
                "alternatives": alt_opts,
                "cheapest": (
                    min(strict_opts, key=lambda x: x["price"])
                    if strict_opts
                    else None
                ),
            })

    # SINGLE MARKET BASKETS
    single_market_options = {}

    for market_name, basket_items in market_data.items():
        total = 0
        selected_items = []
        missing_items = []

        for basket_item in basket_items:
            cheapest = basket_item.get("cheapest")

            if not cheapest:
                missing_items.append(
                    basket_item["item"]
                )
                continue

            price = float(
                cheapest.get("price") or 0
            )

            total += price

            selected_items.append({
                "item": basket_item["item"],
                "product_name": cheapest.get(
                    "product_name"
                ),
                "price": round(price, 2),
                "market": market_name,
                "match_type": "exact",
            })

        single_market_options[market_name] = {
            "items": basket_items,
            "cheapest_items": selected_items,
            "total": round(total, 2),
            "missing_items": missing_items,
            "complete": len(missing_items) == 0,
        }

    # RESPONSE
    return {
        "status": "success",
        "analysis": {
            "single_market_options": single_market_options,
            "markets": list(MARKETS.keys()),
        },
    }

@app.get("/")
def root():
    return {
        "status": "ok",
        "message": "NetSepet API çalışıyor.",
        "markets": list(MARKETS.keys()),
    }