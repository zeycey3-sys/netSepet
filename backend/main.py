import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from services.gemini_parser import parse_shopping_list_with_gemini
from services.market_fiyati import (
    search_market_fiyati,
    get_nearby_depots,
)
from typing import Dict, List



# Market Fiyatı tek aktif ürün/fiyat sağlayıcısıdır.
# Eski canlı market servisleri dosyalarda geri dönüş için korunur
# fakat üretim akışında çağrılmaz.
MARKETS = {}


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

    # Frontend'de kullanıcının seçtiği marketler.
    # None -> eski davranış: bütün marketler
    # []   -> hiçbir market
    selected_markets: list[str] | None = None

    # Kullanıcının Market Sepetleri içinde yaptığı seçimler.
    #
    # quantity:
    #   İstenen ürünün sepet genelindeki adedi.
    #
    # market/product_id/depot_id:
    #   Kullanıcı belirli markette ürünü manuel değiştirdiyse
    #   o marketteki seçimi sabitlemek için kullanılır.
    manual_selections: list[dict] | None = None

    # Kullanıcının alışveriş kanalı tercihi:
    # store  -> mağazadan
    # online -> online
    # any    -> farketmez
    #
    # V1'de sadece taşınıyor; optimizer davranışı
    # sonraki adımda bu alana göre ayrılacak.
    shopping_mode: str = "any"

    # Fiziksel alışverişte izin verilen maksimum
    # market / şube sayısı.
    #
    # 1    -> yalnızca tek market
    # 2    -> en fazla iki market
    # None -> fark etmez
    max_markets: int | None = None

    # Online alışverişte izin verilen maksimum
    # ayrı market siparişi.
    #
    # 1    -> tek marketten online sipariş
    # 2    -> en fazla iki marketten sipariş
    # None -> fark etmez
    max_online_orders: int | None = None

    # Online market teslimat ücretleri.
    # Sadece frontend tarafından bilinen ücretler gelir.
    # Eksik market = teslimat ücreti bilinmiyor.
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

    # Çoklu paket formatları:
    # 6x200 ml
    # 6 x 200 ml
    # 6*200 ml
    # 6 × 200 ml
    #
    # İlk sayı paket içindeki adet sayısıdır.
    match = re.search(
        r"(?<!\d)(\d{1,3})\s*(?:x|\*|×)\s*\d+(?:[\.,]\d+)?\s*"
        r"(?:ml|l|lt|litre|liter|g|gr|gram|kg|kilo)\b",
        raw,
        flags=re.IGNORECASE,
    )
    if match:
        return int(match.group(1))

    # Ters yazılan market formatı:
    # 200 ml x 6 adet
    match = re.search(
        r"\d+(?:[\.,]\d+)?\s*"
        r"(?:ml|l|lt|litre|liter|g|gr|gram|kg|kilo)\s*"
        r"(?:x|\*|×)\s*(\d{1,3})(?:\s*adet)?\b",
        raw,
        flags=re.IGNORECASE,
    )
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
    "familia",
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


def extract_product_package_size(
    product_name: str,
) -> Tuple[Optional[float], Optional[str]]:
    """
    Ürünün tek satın alınabilir paketindeki toplam miktarı döndürür.

    Örnek:
      6x200 ml -> 1.2 L
      4 x 250 g -> 1 KG
      1 L -> 1 L
    """
    if not product_name:
        return None, None

    raw = str(product_name).lower().replace(",", ".")

    multipack_match = re.search(
        r"(?<!\d)(\d{1,3})\s*(?:x|\*|×)\s*"
        r"(\d+(?:\.\d+)?)\s*"
        r"(ml|l|lt|litre|liter|g|gr|gram|kg|kilo)\b",
        raw,
        flags=re.IGNORECASE,
    )

    if multipack_match:
        package_count = int(multipack_match.group(1))
        amount = multipack_match.group(2)
        unit = multipack_match.group(3)

        item_value, item_unit = extract_size_value(
            f"{amount} {unit}"
        )

        if item_value is not None and item_unit:
            return (
                float(package_count) * float(item_value),
                item_unit,
            )

    return extract_size_value(product_name)


def get_whole_package_multiplier(
    requested_value: float,
    package_value: float,
) -> Optional[float]:
    """
    İstenen miktarı karşılamak için raftan alınması gereken en az
    tam paket sayısını döndürür.

    Örnek:
      500 g istek + 400 g paket -> 2 paket
      1 L istek + 600 ml paket  -> 2 paket
      10 adet + 15'li paket     -> 1 paket
    """
    if requested_value <= 0 or package_value <= 0:
        return None

    ratio = requested_value / package_value
    whole_packages = int(ratio)

    if ratio - whole_packages > 0.000001:
        whole_packages += 1

    return float(max(1, whole_packages))


def exact_size_match(
    query: str,
    product_name: str,
) -> bool:
    requested_value, requested_unit = extract_size_value(query)

    if requested_value is None:
        return True

    product_value, product_unit = (
        extract_product_package_size(product_name)
    )

    if product_value is not None:
        if requested_unit != product_unit:
            return False

        return (
            get_whole_package_multiplier(
                requested_value,
                product_value,
            )
            is not None
        )

    # Tartılarak satılan KG ürünleri.
    raw_name = normalize_text(product_name)

    if requested_unit == "KG":
        if re.search(r"\b(?:kg|kilo)\b", raw_name):
            return requested_value > 0

    return False


def get_purchase_multiplier(
    query: str,
    product_name: str,
) -> Optional[float]:
    requested_count = extract_count_value(query)

    # Adet talebi boyut talebinden önce değerlendirilir.
    #
    # Örnek:
    #   10 adet yumurta + 6'lı paket  -> 2 paket
    #   10 adet yumurta + 15'li paket -> 1 paket
    if requested_count is not None:
        product_count = extract_count_value(product_name)

        if product_count is None or product_count <= 0:
            return None

        return get_whole_package_multiplier(
            float(requested_count),
            float(product_count),
        )

    requested_value, requested_unit = extract_size_value(query)

    if requested_value is None:
        return 1.0

    product_value, product_unit = (
        extract_product_package_size(product_name)
    )

    if product_value is not None:
        if requested_unit != product_unit:
            return None

        return get_whole_package_multiplier(
            requested_value,
            product_value,
        )

    # Tartılarak KG ile satılan ürün:
    # 500 g istek -> 0.5 kg satın alma.
    raw_name = normalize_text(product_name)

    if requested_unit == "KG":
        if re.search(r"\b(?:kg|kilo)\b", raw_name):
            return float(requested_value)

    return None


def exact_count_match(
    query: str,
    product_name: str,
) -> bool:
    requested_count = extract_count_value(query)

    if requested_count is None:
        return True

    product_count = extract_count_value(product_name)

    if product_count is None or product_count <= 0:
        return False

    return (
        get_whole_package_multiplier(
            float(requested_count),
            float(product_count),
        )
        is not None
    )


def exact_brand_match(query: str, product_name: str) -> bool:
    query_brands = detect_brand(query)

    if not query_brands:
        return True

    product_brands = detect_brand(product_name)

    return bool(
        set(query_brands).intersection(product_brands)
    )


# ============================================================
# PRODUCT IDENTITY GUARD V1
#
# Kullanıcının istediği temel ürün kelimesi yalnızca başka bir
# ürünün açıklaması / çeşidi / içeriği olarak geçiyorsa ürünü
# otomatik sepete alma.
#
# Örnek:
#   kıyma -> Dana Kıyma                         OK
#   kıyma -> Dana Kuzu Kıyma                    OK
#   kıyma -> Piliç Döner %60 Yaprak %40 Kıyma  RED
#   kıyma -> Kıymalı Pide                       zaten lexical guard RED
#
# Aynı mekanizma:
#   süt -> Sütlü Çikolata                       RED
#   elma -> Elmalı Kurabiye                     RED
#   tavuk -> Tavuklu Pizza                      RED
# ============================================================

PRODUCT_IDENTITY_CONFLICTS = {
    "kıyma": {
        "döner",
        "doner",
        "pide",
        "börek",
        "borek",
        "pizza",
        "mantı",
        "manti",
        "lahmacun",
        "köfte",
        "kofte",
        "harç",
        "harc",
        "çeşni",
        "cesni",
    },
    "süt": {
        "çikolata",
        "cikolata",
        "bisküvi",
        "biskuvi",
        "tatlı",
        "tatli",
        "puding",
    },
    "elma": {
        "kurabiye",
        "kek",
        "pasta",
        "turta",
        "sirke",
        "suyu",
        "meyve suyu",
    },
    "tavuk": {
        "pizza",
        "sandviç",
        "sandvic",
        "çorba",
        "corba",
        "makarna",
        "salata",
        "döner",
        "doner",
    },
}


# Kullanıcının ana/generik ürün talebinin başka bir ürünün
# aroması, içeriği veya çeşidi olarak kullanılmasını engeller.
#
# Örnek:
#   elma  -> Elma                     OK
#   elma  -> Elma Aromalı Şeker      RED
#   tavuk -> Tavuk Göğsü              OK
#   tavuk -> Tavuk Bulyon             RED
#
# Bu kelimeler tek başına yasak değildir. Yalnızca generik ana
# ürün talebinde, ürünün başka bir işlenmiş ürün olduğunu
# gösterdiklerinde identity guard tarafından kullanılır.
GENERIC_PRODUCT_CONFLICTS = {
    "kıyma": {
        "döner", "doner", "pide", "börek", "borek",
        "pizza", "mantı", "manti", "lahmacun",
        "köfte", "kofte", "harç", "harc", "çeşni", "cesni",
    },
    "süt": {
        "çikolata", "cikolata", "bisküvi", "biskuvi",
        "tatlı", "tatli", "puding", "şeker", "seker",
    },
    "elma": {
        "kurabiye", "kek", "pasta", "turta",
        "sirke", "suyu", "şeker", "seker",
        "sakız", "sakiz", "aromalı", "aromali",
        "bebek", "mama", "püre", "pure",
        "nektar", "komposto", "reçel", "recel",
        "çay", "cay",
        "içecek", "icecek",
        "gazlı", "gazli",
        "soda", "gazoz",
        "şurup", "surup",
        "çiğne", "cigne",
        "şekerleme", "sekerleme",
        "kuru meyve",
        "kurutulmuş", "kurutulmus",
        "meyve barı", "meyve bari",
        "cips",
    },
    "tavuk": {
        "pizza", "sandviç", "sandvic", "çorba", "corba",
        "makarna", "salata", "döner", "doner",
        "bulyon", "çeşni", "cesni",
        "noodle", "erişte", "eriste",
        "ciğer", "ciger",
        "salam", "sosis", "sucuk",
        "nugget", "burger",
        "şinitzel", "sinitzel", "snitzel",
    },
}


# ============================================================
# CATEGORY FAMILY IDENTITY GUARD V1
#
# Market Fiyatı kategorisi yanlış verilmiş olsa bile taze ürün
# talebine işlenmiş ürün, çiğ et talebine hazır yemek girmez.
# ============================================================

CATEGORY_FAMILY_CONFLICTS = [
    (
        {"meyve", "sebze"},
        {
            "sirke", "salça", "salca", "sos",
            "suyu", "içecek", "icecek",
            "cips", "çıtır", "citir",
            "kurutulmuş", "kurutulmus",
            "kuru meyve",
            "püre", "pure",
            "reçel", "recel", "marmelat",
            "şeker", "seker", "şekerleme", "sekerleme",
            "sakız", "sakiz",
            "kek", "pasta", "turta",
            "kurabiye", "bisküvi", "biskuvi",
            "meyve barı", "meyve bari",
        },
    ),
    (
        {"beyaz et", "kırmızı et"},
        {
            "dürüm", "durum",
            "tantuni",
            "döner", "doner",
            "pizza", "sandviç", "sandvic",
            "burger", "hamburger",
            "nugget",
            "şinitzel", "sinitzel", "snitzel",
            "bulyon",
            "çorba", "corba",
            "makarna", "noodle",
            "hazır yemek", "hazir yemek",
            "soslu", "sos",
            "buffalo", "barbekü", "barbeku",
            "marine", "marineli",
            "kaplamalı", "kaplamali",
            "pane",
            "baharatlı", "baharatli",
            "pişmiş", "pismis",
            "füme", "fume",
        },
    ),
    (
        {"balık", "deniz ürünleri"},
        {
            "kraker",
            "bisküvi", "biskuvi",
            "şeker", "seker",
            "oyuncak",
        },
    ),
]


def text_contains_conflict(
    text: str,
    conflict: str,
) -> bool:
    normalized_text = normalize_text(text)
    normalized_conflict = normalize_text(conflict)

    if not normalized_text or not normalized_conflict:
        return False

    if " " in normalized_conflict:
        return normalized_conflict in normalized_text

    return any(
        word_matches_product_word(
            normalized_conflict,
            token,
        )
        for token in tokenize(normalized_text)
    )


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

    # Önce merkezi kategori ailesi güvenlik kontrolü.
    requested_intent, allowed_categories = (
        detect_requested_category_intent(query)
    )

    normalized_allowed_categories = {
        normalize_text(category)
        for category in (allowed_categories or set())
    }

    for family_categories, conflicts in (
        CATEGORY_FAMILY_CONFLICTS
    ):
        normalized_family_categories = {
            normalize_text(category)
            for category in family_categories
        }

        if not (
            normalized_allowed_categories
            & normalized_family_categories
        ):
            continue

        # Kullanıcı bu işlenmiş ürün ailesini özellikle istediyse
        # ham ürün korumasını bu aile için tamamen devre dışı bırak.
        #
        # Örnek:
        #   tavuk        -> Tavuk Dürüm Tantuni  RED
        #   tavuk dürüm  -> Tavuk Dürüm Tantuni  OK
        explicitly_requested_processed_family = any(
            text_contains_conflict(query, conflict)
            for conflict in conflicts
        )

        if explicitly_requested_processed_family:
            continue

        for conflict in conflicts:
            if text_contains_conflict(product_name, conflict):
                return False

    # Sadece kullanıcının gerçekten istediği ana ürünler
    # için conflict kontrolü uygula.
    #
    # V2 generic guard varsa onu kullan. Eski sözlük yukarıda
    # geriye dönük güvenlik amacıyla korunuyor.
    identity_conflicts = GENERIC_PRODUCT_CONFLICTS

    for requested_product, conflicts in (
        identity_conflicts.items()
    ):
        normalized_requested = normalize_text(
            requested_product
        )

        if normalized_requested not in query_tokens:
            continue

        for conflict in conflicts:
            normalized_conflict = normalize_text(conflict)

            # Kullanıcı türev ürünü özellikle istediyse engelleme.
            #
            # Örnek:
            #   "elma"      -> Elma Suyu       RED
            #   "elma suyu" -> Elma Suyu       OK
            #   "tavuk"     -> Tavuk Döner     RED
            #   "tavuk döner" -> Tavuk Döner   OK
            if " " not in normalized_conflict:
                conflict_requested = any(
                    word_matches_product_word(
                        normalized_conflict,
                        query_token,
                    )
                    for query_token in query_tokens
                )
            else:
                conflict_requested = (
                    normalized_conflict in normalized_query
                )

            if conflict_requested:
                continue

            # Tek kelimelik conflict:
            # exact token yanında Türkçe ekli biçimleri de yakala.
            #
            # Örn:
            #   mama  -> maması
            #   sirke -> sirkesi
            if " " not in normalized_conflict:
                if any(
                    word_matches_product_word(
                        normalized_conflict,
                        product_token,
                    )
                    for product_token in product_tokens
                ):
                    return False

            # Çok kelimelik conflict
            elif normalized_conflict in normalized_product:
                return False

    return True


def egg_subtype_match(
    query: str,
    product_name: str,
) -> bool:
    """
    Normal 'yumurta' isteğinde bıldırcın yumurtasını otomatik
    seçmez. Kullanıcı özellikle bıldırcın yumurtası isterse kabul
    edilir.
    """
    query_normalized = normalize_text(query)
    product_normalized = normalize_text(product_name)

    query_tokens = set(tokenize(query_normalized))

    if "yumurta" not in query_tokens:
        return True

    quail_requested = any(
        word_matches_product_word(
            "bildircin",
            query_token,
        )
        for query_token in query_tokens
    )

    product_is_quail = any(
        word_matches_product_word(
            "bildircin",
            product_token,
        )
        for product_token in tokenize(product_normalized)
    )

    if product_is_quail and not quail_requested:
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

    if not egg_subtype_match(query, product_name):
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

    if not egg_subtype_match(query, product_name):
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


# ============================================================
# CENTRAL PRODUCT CATEGORY ENGINE V1
#
# Kurallar önem sırasına göre değerlendirilir.
# İşlenmiş/özel ürün türleri temel üründen önce gelir:
#
#   domates salçası -> Salça
#   domates         -> Sebze
#   patates cipsi   -> Cips
#   patates         -> Sebze
# ============================================================

PRODUCT_CATEGORY_INTENTS = [
    # İşlenmiş ve özel ürünler
    ("bebek maması", {"bebek mamaları"}),
    ("meyve suyu", {"meyve suyu"}),
    ("kuru meyve", {"kuru meyve", "kuruyemiş"}),
    ("domates salçası", {"salça"}),
    ("biber salçası", {"salça"}),
    ("salça", {"salça"}),
    ("sirke", {"ketçap mayonez sos ve sirkeler"}),
    ("cips", {"cips"}),
    ("kraker", {"bisküvi ve kraker"}),
    ("bisküvi", {"bisküvi ve kraker"}),
    ("çikolata", {"çikolata"}),
    ("sakız", {"sakız", "şekerleme"}),
    ("şekerleme", {"şekerleme"}),
    ("noodle", {"hazır yemekler", "mantı makarna ve erişte"}),
    ("hazır yemek", {"hazır yemekler"}),
    ("ciğer", {"sakatat"}),
    ("sakatat", {"sakatat"}),
    ("sucuk", {"şarküteri"}),
    ("salam", {"şarküteri"}),
    ("sosis", {"şarküteri"}),
    ("meyveli içecek", {"meyve suyu"}),
    ("nektar", {"meyve suyu"}),

    # Süt ürünleri ve kahvaltılık
    ("süt", {"süt"}),
    ("yoğurt", {"yoğurt"}),
    ("peynir", {"peynir"}),
    ("yumurta", {"yumurta"}),
    ("tereyağı", {"tereyağı", "tereyağı ve margarin"}),
    ("margarin", {"margarin", "tereyağı ve margarin"}),

    # Et, tavuk ve balık
    ("kıyma", {"kırmızı et"}),
    ("kuşbaşı", {"kırmızı et"}),
    ("dana", {"kırmızı et"}),
    ("kuzu", {"kırmızı et"}),
    ("tavuk", {"beyaz et"}),
    ("piliç", {"beyaz et"}),
    ("hindi", {"beyaz et"}),
    ("balık", {"balık", "deniz ürünleri"}),

    # Bakliyat ve temel gıda
    ("pirinç", {"bakliyat"}),
    ("bulgur", {"bakliyat"}),
    ("mercimek", {"bakliyat"}),
    ("nohut", {"bakliyat"}),
    ("fasulye", {"bakliyat"}),
    ("makarna", {"mantı makarna ve erişte"}),
    ("erişte", {"mantı makarna ve erişte"}),
    ("mantı", {"mantı makarna ve erişte"}),
    ("un", {"un ve irmik"}),
    ("irmik", {"un ve irmik"}),

    # İçecek
    ("meyve suyu", {"meyve suyu"}),
    ("maden suyu", {"maden suyu", "soda"}),
    ("soda", {"maden suyu", "soda"}),
    ("su", {"su"}),
    ("kola", {"gazlı içecek"}),
    ("gazoz", {"gazlı içecek"}),
    ("çay", {"çay"}),
    ("kahve", {"kahve"}),

    # Temizlik ve kişisel bakım
    ("deterjan", {
        "çamaşır temizlik ürünleri",
        "bulaşık temizlik ürünleri",
    }),
    ("şampuan", {"saç bakım"}),
    ("saç kremi", {"saç bakım"}),
    ("diş macunu", {"ağız bakım"}),
    ("sabun", {"banyo ve vücut bakım"}),

    # Meyveler
    ("elma", {"meyve"}),
    ("armut", {"meyve"}),
    ("muz", {"meyve"}),
    ("portakal", {"meyve"}),
    ("mandalina", {"meyve"}),
    ("limon", {"meyve"}),
    ("çilek", {"meyve"}),
    ("kiraz", {"meyve"}),
    ("vişne", {"meyve"}),
    ("üzüm", {"meyve"}),
    ("şeftali", {"meyve"}),
    ("kayısı", {"meyve"}),
    ("erik", {"meyve"}),
    ("kivi", {"meyve"}),
    ("nar", {"meyve"}),
    ("karpuz", {"meyve"}),
    ("kavun", {"meyve"}),

    # Sebzeler
    ("domates", {"sebze"}),
    ("patates", {"sebze"}),
    ("soğan", {"sebze"}),
    ("sarımsak", {"sebze"}),
    ("salatalık", {"sebze"}),
    ("biber", {"sebze"}),
    ("patlıcan", {"sebze"}),
    ("kabak", {"sebze"}),
    ("havuç", {"sebze"}),
    ("ıspanak", {"sebze"}),
    ("marul", {"sebze"}),
    ("lahana", {"sebze"}),
    ("brokoli", {"sebze"}),
    ("karnabahar", {"sebze"}),
    ("pırasa", {"sebze"}),
]


def query_contains_category_intent(
    query: str,
    intent: str,
) -> bool:
    query_tokens = tokenize(query)
    intent_tokens = tokenize(intent)

    if not query_tokens or not intent_tokens:
        return False

    return all(
        any(
            word_matches_product_word(
                intent_token,
                query_token,
            )
            for query_token in query_tokens
        )
        for intent_token in intent_tokens
    )


def category_name_matches(
    actual_category: str,
    allowed_category: str,
) -> bool:
    actual = normalize_text(actual_category)
    allowed = normalize_text(allowed_category)

    if not actual or not allowed:
        return False

    if actual == allowed:
        return True

    actual_tokens = tokenize(actual)
    allowed_tokens = tokenize(allowed)

    return all(
        any(
            word_matches_product_word(
                allowed_token,
                actual_token,
            )
            for actual_token in actual_tokens
        )
        for allowed_token in allowed_tokens
    )


def detect_requested_category_intent(
    query: str,
):
    for intent, allowed_categories in (
        PRODUCT_CATEGORY_INTENTS
    ):
        if query_contains_category_intent(
            query,
            intent,
        ):
            return intent, allowed_categories

    return None, None


def product_category_match(
    query: str,
    product: Dict,
) -> bool:
    """
    Market Fiyatı ürününün ana kategorisini kullanıcının istediği
    gerçek ürün türüyle karşılaştırır.

    Tanımlı bir ürün niyeti yoksa mevcut metin eşleştirmesi korunur.
    """
    if not query or not isinstance(product, dict):
        return True

    requested_intent, allowed_categories = (
        detect_requested_category_intent(query)
    )

    if not requested_intent:
        return True

    main_category = product.get("main_category")

    # Kategori metadata'sı yoksa diğer eşleştirme katmanları çalışır.
    if not main_category:
        return True

    return any(
        category_name_matches(
            main_category,
            allowed_category,
        )
        for allowed_category in allowed_categories
    )


# ============================================================
# DEFAULT COMPARISON QUANTITIES V1
#
# Kullanıcı miktar yazmadığında farklı büyüklükteki paketlerin
# yalnız etiket fiyatına göre karşılaştırılmasını engeller.
# ============================================================

def apply_default_comparison_quantity(
    query: str,
) -> str:
    if not query:
        return query

    requested_size, _ = extract_size_value(query)
    requested_count = extract_count_value(query)

    # Kullanıcı miktarı kendisi belirlediyse aynen koru.
    if (
        requested_size is not None
        or requested_count is not None
    ):
        return query

    requested_intent, allowed_categories = (
        detect_requested_category_intent(query)
    )

    normalized_intent = normalize_text(
        requested_intent or ""
    )

    normalized_categories = {
        normalize_text(category)
        for category in (allowed_categories or set())
    }

    # Ürün türüne özel ortak karşılaştırma miktarları.
    intent_defaults = {
        "sucuk": ("500 g", query),
        "kiyma": ("500 g", query),
        "sampuan": ("500 ml", query),
        "yumurta": ("10 adet", query),
        "maden suyu": ("1 L", query),

        # Belirsiz 'deterjan' isteğinde bulaşık deterjanı ile
        # sıvı/toz çamaşır deterjanını aynı havuza koyma.
        # Ortak ürün: 3 kg toz çamaşır deterjanı.
        "deterjan": ("3 kg", f"toz {query}"),
    }

    default_data = intent_defaults.get(normalized_intent)

    if default_data:
        quantity_text, comparison_query = default_data
        return f"{quantity_text} {comparison_query}"

    one_kg_categories = {
        "meyve",
        "sebze",
        "yogurt",
        "bakliyat",
        "un ve irmik",
    }

    five_hundred_gram_categories = {
        "manti makarna ve eriste",
    }

    one_litre_categories = {
        "sut",
        "meyve suyu",
    }

    if normalized_categories & one_kg_categories:
        return f"1 kg {query}"

    if normalized_categories & five_hundred_gram_categories:
        return f"500 g {query}"

    if normalized_categories & one_litre_categories:
        return f"1 L {query}"

    if "su" in normalized_categories:
        return f"1.5 L {query}"

    return query


def build_options(
    products: List[Dict],
    market_name: str,
    original_item: str,
) -> Tuple[List[Dict], List[Dict]]:
    requested_item = original_item

    explicit_requested_size, _ = extract_size_value(
        requested_item
    )
    explicit_requested_count = extract_count_value(
        requested_item
    )
    has_explicit_quantity = (
        explicit_requested_size is not None
        or explicit_requested_count is not None
    )

    original_item = apply_default_comparison_quantity(
        original_item
    )

    if original_item != requested_item:
        print(
            f"⚖️ VARSAYILAN KARŞILAŞTIRMA: "
            f"{requested_item} -> {original_item}"
        )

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

        # Market Fiyatı kategori metadata'sı varsa generic ana ürünün
        # gerçekten doğru ürün kategorisinde olduğunu doğrula.
        if not product_category_match(
            original_item,
            product,
        ):
            continue

        unit_price = get_product_price(product)

        if unit_price is None:
            continue

        # Kullanıcı miktarı açıkça yazdıysa gereken tam paket
        # sayısını hesapla.
        #
        # Miktar yazmadıysa varsayılan değer yalnız adil birim
        # fiyat karşılaştırması içindir; sepete tek paket girer.
        if has_explicit_quantity:
            purchase_multiplier = get_purchase_multiplier(
                original_item,
                product_name,
            )
        else:
            purchase_multiplier = 1.0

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
        requested_count = extract_count_value(original_item)

        if (
            (
                requested_size is not None
                or requested_count is not None
            )
            and purchase_multiplier is None
        ):
            continue

        if purchase_multiplier is None:
            purchase_multiplier = 1.0

        total_price = unit_price * purchase_multiplier

        product_package_value, product_package_unit = (
            extract_product_package_size(product_name)
        )
        product_package_count = extract_count_value(
            product_name
        )

        # Miktarsız sorgularda sıralama kilogram/litre/adet
        # fiyatına göre yapılır. Sepetteki price ise tek paketin
        # gerçek kasa fiyatı olarak kalır.
        comparison_unit_price = unit_price
        comparison_unit = None

        if (
            not has_explicit_quantity
            and requested_size is not None
            and product_package_value is not None
            and product_package_value > 0
            and product_package_unit
            == extract_size_value(original_item)[1]
        ):
            comparison_unit_price = (
                unit_price / product_package_value
            )
            comparison_unit = product_package_unit

        elif (
            not has_explicit_quantity
            and requested_count is not None
            and product_package_count is not None
            and product_package_count > 0
        ):
            comparison_unit_price = (
                unit_price / product_package_count
            )
            comparison_unit = "ADET"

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

            # Satın alınan paketlerin toplam miktarı.
            "purchased_size": (
                round(
                    float(
                        extract_product_package_size(
                            product_name
                        )[0]
                    ) * float(purchase_multiplier),
                    4,
                )
                if (
                    requested_size is not None
                    and extract_product_package_size(
                        product_name
                    )[0] is not None
                )
                else None
            ),
            "purchased_unit": (
                extract_product_package_size(
                    product_name
                )[1]
                if requested_size is not None
                else None
            ),
            "purchased_count": (
                int(
                    extract_count_value(product_name)
                    * purchase_multiplier
                )
                if (
                    requested_count is not None
                    and extract_count_value(
                        product_name
                    ) is not None
                )
                else None
            ),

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
            "main_category": product.get("main_category"),
            "menu_category": product.get("menu_category"),
            "categories": product.get("categories") or [],

            # ====================================================
            # MARKET FIYATI / ŞUBE METADATA
            # ====================================================
            # Market Fiyatı ürünleri şube bazlıdır.
            # Bu bilgiler ileride aynı market zincirinin farklı
            # şubelerini yanlışlıkla tek sepette birleştirmememiz
            # için optimizer'a kadar korunur.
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

            # Kullanıcı doğrudan o ambalaj boyutunu istediyse
            # tek paket birebir eşleşmeyi kombinasyonların önüne al.
            #
            # Örnek:
            # 5 L su:
            #   5 L x 1      -> exact package
            #   500 ML x 10 -> fallback
            #
            # 2 L süt:
            #   2 L x 1 -> exact package
            #   1 L x 2 -> fallback
            "_exact_package": (
                1
                if (
                    has_explicit_quantity
                    and requested_size is not None
                    and extract_product_package_size(product_name)[0] is not None
                    and extract_product_package_size(product_name)[1]
                    == extract_size_value(original_item)[1]
                    and abs(
                        float(extract_product_package_size(product_name)[0])
                        - float(requested_size)
                    ) < 0.000001
                )
                else 0
            ),

            # Miktarsız aramalarda seçeneklerin adil
            # kilogram/litre/adet fiyatı.
            "_comparison_unit_price": round(
                float(comparison_unit_price),
                6,
            ),
            "_comparison_unit": comparison_unit,
            "_default_comparison": (
                not has_explicit_quantity
            ),

            "_internal_score": internal_score,
        }

        if strict_match:
            strict_options.append(item_obj)
        else:
            alternative_options.append(item_obj)

    def option_sort_key(item):
        # Kullanıcı miktar yazmadı:
        # önce kg/litre/adet fiyatı, sonra paket fiyatı.
        if item.get("_default_comparison"):
            return (
                0,
                float(
                    item.get(
                        "_comparison_unit_price",
                        item.get("price", 0),
                    )
                ),
                float(item.get("price", 0)),
                -int(item.get("_internal_score", 0)),
            )

        # Kullanıcı açık miktar yazdı:
        # birebir paket, ardından gerçek ödeme toplamı.
        return (
            -int(bool(item.get("_exact_package", 0))),
            float(item.get("price", 0)),
            0.0,
            -int(item.get("_internal_score", 0)),
        )

    strict_options.sort(
        key=option_sort_key
    )

    alternative_options.sort(
        key=option_sort_key
    )

    for item in strict_options + alternative_options:
        item.pop("_internal_score", None)

        # _exact_package şube ve optimizer seçimlerine kadar
        # korunur. Böylece açıkça istenen tek paket boyutu,
        # daha ucuz fakat çok paketli kombinasyonun önünde kalır.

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


def get_cheapest_option(
    options: List[Dict],
) -> Optional[Dict]:
    """
    Seçeneklerin geliş sırasına güvenmeden doğru ürünü seçer.

    Miktarsız sorgu:
      kg/litre/adet fiyatı -> paket fiyatı

    Açık miktarlı sorgu:
      birebir paket -> gerçek ödeme toplamı
    """
    valid_options = [
        option
        for option in options
        if (
            isinstance(option, dict)
            and safe_float(option.get("price")) is not None
            and float(option.get("price")) > 0
        )
    ]

    if not valid_options:
        return None

    def selection_key(option):
        if option.get("_default_comparison"):
            return (
                0,
                float(
                    option.get(
                        "_comparison_unit_price",
                        option.get("price", 0),
                    )
                ),
                float(option.get("price", 0)),
            )

        return (
            -int(
                bool(
                    option.get(
                        "_exact_package",
                        0,
                    )
                )
            ),
            float(option.get("price", 0)),
            0.0,
        )

    return min(
        valid_options,
        key=selection_key,
    )


# ============================================================
# MARKET FIYATI ŞUBE SEPET MOTORU V1
# ============================================================

def build_branch_baskets(
    market_name: str,
    requested_items: List[str],
    market_data: Dict[str, Dict[str, Dict[str, List[Dict]]]],
) -> List[Dict]:
    """
    Aynı market zincirinin farklı Market Fiyatı şubelerini
    birbirine karıştırmadan gerçek şube sepetleri üretir.

    Bu fonksiyon mevcut optimizer'ı henüz değiştirmez.
    Önce test / doğrulama amacıyla kullanılır.
    """

    depot_ids = set()

    # --------------------------------------------------------
    # 1) Bu market için görülen gerçek Market Fiyatı şubeleri
    # --------------------------------------------------------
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

    # --------------------------------------------------------
    # 2) Her gerçek şubeyi ayrı bir sepet olarak hesapla
    # --------------------------------------------------------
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

            # Bu şubeye ait Market Fiyatı ürünleri.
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
@app.get("/api/health")
def health():
    return {
        "status": "healthy",
        "markets": list(MARKETS.keys()) + MARKET_FIYATI_MARKETS,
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
    # AUTOCOMPLETE ARAMA TERİMİ
    #
    # Kullanıcı markanın başlangıcını yazdıysa:
    #   fam  -> Familia
    #   bey  -> Beypazarı
    #   sel  -> Selpak
    #
    # Marka hardcode edilmez; KNOWN_BRANDS kullanılır.
    # ========================================================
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

    # ========================================================
    # MARKET FIYATI TEK KAYNAK AUTOCOMPLETE
    #
    # Tek arama çağrısından gelen ürünler marketlerine ayrılır.
    # Migros / ŞOK / A101 canlı servisleri çağrılmaz.
    # ========================================================
    try:
        suggestion_products = search_market_fiyati(
            search_query,
            size=100,
        )
        suggestion_error = None
    except Exception as exc:
        suggestion_products = []
        suggestion_error = exc

    grouped_market_products = {
        market_name: []
        for market_name in MARKET_FIYATI_MARKETS
    }

    for product in suggestion_products:
        if not isinstance(product, dict):
            continue

        raw_market = str(
            product.get("market")
            or product.get("market_name")
            or ""
        ).strip().lower()

        market_name = MARKET_FIYATI_MARKET_MAP.get(
            raw_market
        )

        if not market_name:
            continue

        grouped_market_products[market_name].append(
            product
        )

    market_results = [
        (
            market_name,
            grouped_market_products.get(market_name, []),
            suggestion_error,
        )
        for market_name in MARKET_FIYATI_MARKETS
    ]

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
            # Marka/prefix autocomplete:
            # market servisinin döndürdüğü bütün sonuçları işle.
            # Böylece "fam" -> Familia'nın bulunan tüm ürünleri
            # öneri listesine girebilir.
            for product in products:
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

                # ====================================================
                # AUTOCOMPLETE GERÇEK ÜRÜN + GÖRSEL V1
                # ====================================================
                # Eskiden examples yalnızca ürün adı string'i tutuyordu.
                # Artık frontend gerçek ürün görselini ve marketini de
                # gösterebilsin diye küçük bir ürün objesi saklıyoruz.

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

    # Marka/prefix aramasında sonuçları 8 ürünle kesme.
    # Frontend gerçek ürün örneklerini ayrıca tekilleştirir.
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

    if (
        request_latitude is not None
        and request_longitude is not None
    ):
        print(
            f"\\n📍 KONUM ALINDI: "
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
                "markets": all_market_names,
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

    available_market_names = list(
        dict.fromkeys(
            list(MARKETS.keys()) +
            MARKET_FIYATI_MARKETS
        )
    )

    # Kullanıcı frontend'de market seçtiyse optimizer yalnızca
    # bu marketleri kullanabilir.
    #
    # Örn:
    # selected_markets = ["Migros", "ŞOK", "A101"]
    # -> BİM single/two/mixed planların hiçbirine giremez.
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

    # ========================================================
    # ONLINE MARKET GUARD V1
    # Online modda online sipariş desteği olmayan marketler.
    # optimizer'a hiçbir şekilde giremez.
    # ========================================================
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

        # ----------------------------------------------------
        # MARKET FIYATI
        # Tek API çağrısı -> seçili marketlere dağıt
        # ----------------------------------------------------
        selected_mf_markets = [
            market_name
            for market_name in MARKET_FIYATI_MARKETS
            if market_name in all_market_names
        ]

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
                # ====================================================
                # PROVIDER MERGE V1
                #
                # Migros / ŞOK / A101:
                #   Market Fiyatı + mevcut canlı servis birlikte.
                #
                # Diğer marketler:
                #   mevcut servis.
                #
                # Aynı ürün aynı fiyatla iki kaynaktan gelirse
                # duplicate olarak yalnızca bir kez tutulur.
                # ====================================================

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

                            # Aynı market + aynı ürün adı + aynı efektif
                            # fiyat = aynı teklif kabul edilir.
                            key = (
                                market_name,
                                product_name,
                                option_price,
                            )

                            if key in seen:
                                continue

                            seen.add(key)
                            merged.append(option)

                    # Mevcut seçim mantığı fiyat üzerinden çalışıyor.
                    # Burada da en ucuz adayları öne getiriyoruz.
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

                # ÖNEMLİ:
                # Eski servis çökerse Market Fiyatı'ndan daha önce
                # gelen sonuçları SİLME.
                if (
                    original_item
                    not in market_data.get(market_name, {})
                ):
                    market_data[market_name][original_item] = {
                        "options": [],
                        "alternatives": [],
                    }

    # ========================================================
    # MANUAL BASKET SELECTIONS V1
    #
    # Kullanıcının +/- ile değiştirdiği adet bütün marketlere
    # uygulanır. Böylece optimizer marketleri yeni miktar
    # üzerinden yeniden karşılaştırır.
    #
    # Kullanıcının belirli markette seçtiği ürün ise yalnızca
    # o markette pinlenir.
    # ========================================================

    if manual_selections:
        print("\\n✋ MANUEL SEPET SEÇİMLERİ:", manual_selections)

        def _manual_text(value):
            return normalize_text(str(value or "").strip())

        # ----------------------------------------------------
        # A) Her requested item için sepet adedini belirle.
        # ----------------------------------------------------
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

        # ----------------------------------------------------
        # B) Adedi TÜM market seçeneklerine uygula.
        #
        # option["price"] zaten istenen paket miktarını
        # tamamlamak için gereken efektif fiyat.
        # Buradaki quantity bunun üstündeki sepet adedidir.
        # ----------------------------------------------------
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

        # ----------------------------------------------------
        # C) Kullanıcının değiştirdiği ürünü ilgili markette
        # pinle.
        #
        # Öncelik:
        # product_id/id + depot_id
        # product_id/id
        # ürün adı + depot_id
        # ürün adı
        # ----------------------------------------------------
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

            # +/- yalnızca adedi değiştirir.
            # Gerçek ürün/market sabitleme yalnızca kullanıcı
            # "Değiştir" ile ürün seçtiğinde yapılır.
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
                # Birden fazla duplicate varsa en ucuz aynı
                # gerçek seçimi tut.
                pinned.sort(
                    key=lambda option: float(
                        option.get("price") or 0
                    )
                )

                chosen = pinned[0]

                # Şube bilgisi varsa kaybetme.
                chosen_depot_id = chosen.get("depot_id")

                if chosen_depot_id is not None:
                    pinned = [
                        option
                        for option in pinned
                        if str(option.get("depot_id") or "")
                        == str(chosen_depot_id)
                    ] or [chosen]

                item_data["options"] = pinned

                # Manuel ürün yalnızca seçildiği markette sabitlenir.
                # Diğer marketlerin aynı requested item seçenekleri
                # korunur; optimizer onları karşılaştırmaya devam eder.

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

    # ========================================================
    # BRANCH-SAFE SINGLE MARKET — SHADOW MODE V1
    #
    # Henüz mevcut single_market_options sonucunu değiştirmez.
    # Sadece Market Fiyatı seçeneklerinden aynı gerçek depot_id
    # içinde tamamlanabilen sepetleri hesaplar.
    # ========================================================

    branch_safe_single_shadow: Dict[str, Dict[str, Any]] = {}

    for shadow_market_name in all_market_names:
        depot_ids = set()

        # Önce bu market için görülen gerçek Market Fiyatı
        # şubelerini bul.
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

        # Her gerçek şubeyi ayrı bir tek-market sepeti olarak dene.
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

                # ============================================
                # EXACT PACKAGE FIRST
                #
                # Örnek:
                # 5 L su isteniyorsa aynı şubede gerçek 5 L varsa
                # 10 x 500 ML yerine 5 L paketi seç.
                # Gerçek 5 L yoksa mevcut kombinasyon mantığına dön.
                # ============================================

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

                        product_value, product_unit = extract_product_package_size(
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

        # ====================================================
        # EXACT SIZE ŞUBE ÖNCELİĞİ
        #
        # Kullanıcı açıkça paket boyutu yazdıysa:
        #   5 L su
        #   2 L süt
        #   1 KG peynir
        #
        # Önce bu boyutu birebir sağlayan şubeleri tercih et.
        # Ancak hiçbir şubede birebir paket yoksa kombinasyonlu
        # seçeneklere düşülebilir.
        # ====================================================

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

                # Kullanıcı boyut belirtmediyse puanlamaya dahil etme.
                if requested_value is None:
                    continue

                product_value, product_unit = extract_product_package_size(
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

    # ========================================================
    # BRANCH-SAFE SINGLE MARKET OPTIONS V1
    #
    # Konum aktifse gerçek Market Fiyatı depot_id bazında
    # tek fiziksel şubede tamamlanan sepetleri üretir.
    #
    # Eski single_market_options şimdilik korunur.
    # ========================================================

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

    # ========================================================
    # SINGLE MARKET OPTIONS
    # ========================================================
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
    # BRANCH-SAFE SINGLE MARKET — PRODUCTION SWITCH V2
    #
    # Konum varsa:
    # - tek market = tek gerçek fiziksel depot
    # - Market Fiyatı şubesi doğrulanmamış sonuç eksiksiz
    #   tek-market olarak gösterilmez
    #
    # Konum yoksa:
    # - eski davranış aynen korunur
    #
    # "items" alanı eski market_data yapısından korunur;
    # böylece frontend ürün karşılaştırmasını kaybetmez.
    # ========================================================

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

            # ====================================================
            # LIVE MARKET / DEPOT-SIZ FALLBACK V2
            #
            # Branch-safe shadow yalnızca gerçek depot_id taşıyan
            # Market Fiyatı seçeneklerini doğrulayabilir.
            #
            # Migros gibi kendi canlı servisinden gelen sonuçlarda
            # ürün gerçek ve complete olabilir fakat depot_id
            # bulunmayabilir.
            #
            # Böyle bir market için hiç gerçek branch adayı
            # üretilememişse normal complete sepeti koruyoruz.
            #
            # ÖNEMLİ:
            # - Sahte depot üretmiyoruz.
            # - branch_verified False kalıyor.
            # - Gerçek branch adayı varsa fallback yapmıyoruz.
            # ====================================================

            shadow_info = branch_safe_single_shadow.get(
                market_name,
                {},
            )

            has_real_branch_candidates = bool(
                shadow_info.get("branches")
            )

            # Gerçek şube sepeti TAMAMSA onu kullan.
            #
            # Ama branch-safe sepet eksik olduğu halde
            # chain/live sonuç bütün ürünleri bulabiliyorsa,
            # ürünü tamamen kaybetmeyelim.
            #
            # Bu fallback fiziksel şube doğrulaması değildir:
            # depot_id/depot_name boş ve branch_verified=False kalır.
            # Market Fiyatı tek kaynak modunda depot_id olmayan
            # zincir sepeti gerçek tek-şube sepeti kabul edilmez.
            # Yalnız aynı depot_id içinde tamamlanan branch_basket
            # production tek-market sonucu olabilir.

            branch_safe_single_output[market_name] = {
                # Frontend ürün seçeneklerini görmeye devam etsin.
                "items": legacy_basket.get(
                    "items",
                    [],
                ),

                # Sepete otomatik seçilen ürünler artık
                # yalnızca aynı gerçek şubeden gelir.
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

                # Gerçek şube bilgisi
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

                # Debug / karşılaştırma için eski zincir
                # sonucunu kaybetmiyoruz.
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

    # ========================================================
    # KARMA SEPET
    # ========================================================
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

    # ========================================================
    # BRANCH-SAFE KARMA SEPET — PRODUCTION V1
    #
    # Konum aktifken:
    # - yalnızca Market Fiyatı gerçek depot seçenekleri
    # - her ürün için en ucuz strict seçenek
    # - her farklı depot_id = bir gerçek fiziksel durak
    #
    # Konum yoksa legacy karma davranışı korunur.
    # ========================================================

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

        # ----------------------------------------------------
        # Kullanılan gerçek fiziksel şubeleri çıkar.
        # Aynı depot'tan 3 ürün alınsa bile tek duraktır.
        # ----------------------------------------------------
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

    # ========================================================
    # EN FAZLA 2 MARKET OPTİMİZASYONU
    # ========================================================
    from itertools import combinations

    # ========================================================
    # BRANCH-SAFE 2 MARKET — SHADOW V1
    #
    # Konum aktifken:
    # - yalnızca Market Fiyatı gerçek depot seçenekleri
    # - en fazla 2 gerçek fiziksel şube
    # - aynı market zincirinden iki farklı şube bir çift
    #   olarak kullanılmaz
    #
    # Henüz mevcut two_market_options / recommendation
    # değiştirilmez.
    # ========================================================

    branch_safe_two_market_options: List[Dict] = []
    best_branch_safe_two_market_option = None

    if location_filter_active:

        # ----------------------------------------------------
        # Her gerçek şube için:
        # requested_item -> strict MF options
        # ----------------------------------------------------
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

        # ----------------------------------------------------
        # İki GERÇEK şube kombinasyonu
        # ----------------------------------------------------
        for (
            first_store_key,
            second_store_key,
        ) in combinations(
            verified_store_keys,
            2,
        ):

            first_market = first_store_key[0]
            second_market = second_store_key[0]

            # Aynı zincirin iki farklı şubesini
            # "2 market" olarak göstermiyoruz.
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

            # ------------------------------------------------
            # Gerçekte hangi fiziksel şubeler kullanıldı?
            # ------------------------------------------------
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

        complete_branch_safe_two = [
            option
            for option
            in branch_safe_two_market_options
            if option.get("complete")
        ]

        if complete_branch_safe_two:
            best_branch_safe_two_market_option = min(
                complete_branch_safe_two,
                key=lambda option: (
                    option["total"],
                    option.get(
                        "stop_count",
                        999,
                    ),
                ),
            )

        # Debug için okunabilir sırala.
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

    # Market Fiyatı dahil bütün aktif marketler
    # 2-market optimizasyonuna katılmalı.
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

    # ========================================================
    # BRANCH-SAFE 2 MARKET — PRODUCTION V1
    #
    # "En fazla 2 market" = 1 veya 2 gerçek fiziksel durak.
    #
    # Konum aktifken legacy zincir bazlı sonuç production
    # sonucunda kullanılmaz.
    # ========================================================

    if location_filter_active:

        branch_safe_two_candidates: List[Dict] = []

        # ----------------------------------------------------
        # 1 gerçek şubeli adaylar
        # ----------------------------------------------------
        for (
            branch_market_name,
            branch_basket,
        ) in single_market_options.items():

            if not branch_basket.get("complete"):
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
                "missing_items": [],
                "complete": True,
                "branch_verified": True,
            }

            branch_safe_two_candidates.append(
                one_store_candidate
            )

        # ----------------------------------------------------
        # 2 gerçek şubeli adaylar
        # ----------------------------------------------------
        branch_safe_two_candidates.extend(
            [
                option
                for option
                in branch_safe_two_market_options
                if option.get("complete")
            ]
        )

        # Production listesi artık gerçek fiziksel
        # 1 veya 2 durak adaylarıdır.
        two_market_options = (
            branch_safe_two_candidates
        )

        best_two_market_option = (
            min(
                branch_safe_two_candidates,
                key=lambda option: (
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

    # ========================================================
    # 3+ DURAK / KARMA SEPET KARARI — BRANCH-SAFE FINAL
    #
    # 3. ve sonraki fiziksel durağın ek faydası,
    # tek-market planına göre değil EN FAZLA 2 DURAK
    # planına göre ölçülür.
    # ========================================================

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

        # 3.+ durağın gerçek ek faydası için baz:
        # mümkünse en iyi 2-durak planı.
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

    # ========================================================
    # ÖNERİ FALLBACK — TEK MARKET YOK, GEÇERLİ PLAN VAR
    #
    # Eksiksiz tek-market sepeti bulunamadığında fakat gerçek
    # 1 veya 2 duraklı plan bulunduğunda öneriyi None bırakma.
    # ========================================================
    if (
        recommendation_type is None
        and isinstance(best_two_market_option, dict)
        and best_two_market_option.get("complete")
        and two_total is not None
    ):
        recommended_markets = list(
            best_two_market_option.get("used_markets")
            or best_two_market_option.get("allowed_markets")
            or []
        )

        fallback_stop_count = int(
            best_two_market_option.get("stop_count")
            or len(
                best_two_market_option.get(
                    "used_stores",
                    [],
                )
            )
            or len(recommended_markets)
            or 1
        )

        recommended_total = two_total
        recommended_market_count = fallback_stop_count

        market_text = " + ".join(recommended_markets)

        if fallback_stop_count <= 1:
            recommendation_type = "single_market"
            recommendation_title = "Tek market yeterli"

            recommendation_message = (
                f"{market_text} ile sepetinin tamamını "
                f"{two_total:.2f} TL'ye alabilirsin."
            )
        else:
            recommendation_type = "two_markets"
            recommendation_title = "2 market gerekli"

            if location_filter_active:
                recommendation_message = (
                    f"Sepetin tek bir gerçek şubede tamamlanamıyor. "
                    f"{market_text} şubelerini kullanarak "
                    f"{two_total:.2f} TL'ye tamamlayabilirsin."
                )
            else:
                recommendation_message = (
                    f"Sepetin tek markette tamamlanamıyor. "
                    f"{market_text} ile "
                    f"{two_total:.2f} TL'ye tamamlayabilirsin."
                )

    # ========================================================
    # ÖNERİ FALLBACK — TEK MARKET YOK, GEÇERLİ PLAN VAR
    #
    # Eksiksiz tek-market sepeti bulunamadığında fakat gerçek
    # 1 veya 2 duraklı plan bulunduğunda öneriyi None bırakma.
    # ========================================================
    if (
        recommendation_type is None
        and isinstance(best_two_market_option, dict)
        and best_two_market_option.get("complete")
        and two_total is not None
    ):
        recommended_markets = list(
            best_two_market_option.get("used_markets")
            or best_two_market_option.get("allowed_markets")
            or []
        )

        fallback_stop_count = int(
            best_two_market_option.get("stop_count")
            or len(
                best_two_market_option.get(
                    "used_stores",
                    [],
                )
            )
            or len(recommended_markets)
            or 1
        )

        recommended_total = two_total
        recommended_market_count = fallback_stop_count

        market_text = " + ".join(recommended_markets)

        if fallback_stop_count <= 1:
            recommendation_type = "single_market"
            recommendation_title = "Tek market yeterli"

            recommendation_message = (
                f"{market_text} ile sepetinin tamamını "
                f"{two_total:.2f} TL'ye alabilirsin."
            )
        else:
            recommendation_type = "two_markets"
            recommendation_title = "2 market gerekli"

            if location_filter_active:
                recommendation_message = (
                    f"Sepetin tek bir gerçek şubede tamamlanamıyor. "
                    f"{market_text} şubelerini kullanarak "
                    f"{two_total:.2f} TL'ye tamamlayabilirsin."
                )
            else:
                recommendation_message = (
                    f"Sepetin tek markette tamamlanamıyor. "
                    f"{market_text} ile "
                    f"{two_total:.2f} TL'ye tamamlayabilirsin."
                )

    # ========================================================
    # ÖNERİ FALLBACK — 1/2 DURAKTA TAMAMLANMIYOR, KARMA TAMAM
    # ========================================================
    if (
        recommendation_type is None
        and isinstance(mixed_market_option, dict)
        and mixed_market_option.get("complete")
        and mixed_total_value is not None
    ):
        recommended_markets = list(
            mixed_market_option.get("used_markets")
            or mixed_used_markets
            or []
        )

        mixed_fallback_stop_count = int(
            mixed_market_option.get("stop_count")
            or len(
                mixed_market_option.get(
                    "used_stores",
                    [],
                )
            )
            or len(recommended_markets)
            or 1
        )

        recommendation_type = "mixed"
        recommendation_title = "Karma sepet gerekli"
        recommended_total = mixed_total_value
        recommended_market_count = mixed_fallback_stop_count

        market_text = " + ".join(recommended_markets)

        if location_filter_active:
            recommendation_message = (
                f"Sepetin 1 veya 2 gerçek şubede tamamlanamıyor. "
                f"{mixed_fallback_stop_count} gerçek şubeli "
                f"{market_text} planıyla "
                f"{mixed_total_value:.2f} TL'ye tamamlayabilirsin."
            )
        else:
            recommendation_message = (
                f"Sepetin 1 veya 2 markette tamamlanamıyor. "
                f"{mixed_fallback_stop_count} market kullanarak "
                f"{mixed_total_value:.2f} TL'ye tamamlayabilirsin."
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

                    # FRONTEND BRANCH METADATA V1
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

                    # FRONTEND BRANCH METADATA V1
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

                    # FRONTEND BRANCH METADATA V1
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

    # ========================================================
    # KULLANICI MARKET SAYISI FİLTRESİ
    # ========================================================
    # Bu kısıt yalnızca fiziksel "Mağazadan" modunda aktiftir.
    #
    # 1 -> 2 market ve karma planları gösterme
    # 2 -> 3+ karma planı gösterme
    # None -> bütün planları koru
    # ========================================================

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

    # ========================================================
    # ONLINE GERÇEK MALİYET V1
    # ========================================================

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

            # =================================================
            # ONLINE TESLİMAT KURALLARI V1
            # =================================================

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

            # Migros ve diğer değişken ücretli marketlerde
            # mevcut manuel/bilinmeyen ücret davranışını koru.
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

        # -----------------------------------------------
        # ONLINE SINGLE:
        # yalnızca teslimatı bilinen planlar arasında
        # gerçek toplamı karşılaştır.
        # -----------------------------------------------

        online_single_candidates = []

        for market_name, plan in (
            single_market_options.items()
        ):
            if (
                isinstance(plan, dict)
                and plan.get("complete")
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

        # -----------------------------------------------
        # ONLINE GERÇEK 2 SİPARİŞ V2
        #
        # 1 Sipariş zaten ayrı planda gösteriliyor.
        # Bu yarışa yalnızca gerçekten 2 farklı market
        # kullanan planlar girer.
        # -----------------------------------------------

        online_two_candidates = []

        for plan in two_market_options:

            if (
                not isinstance(plan, dict)
                or not plan.get("complete")
                or plan.get("online_total")
                is None
            ):
                continue

            used_markets = (
                plan.get("used_markets")
                or []
            )

            # Metadata yoksa gerçekten kullanılan marketleri
            # ürünlerden çıkar.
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

            # 2 Sipariş kartında yalnızca gerçekten
            # iki farklı market kullanan planlar olsun.
            if len(distinct_markets) != 2:
                continue

            online_two_candidates.append(
                plan
            )

        if online_two_candidates:
            best_two_market_option = min(
                online_two_candidates,
                key=lambda option: (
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

        # Karma planın ürün + teslimat toplamını
        # metadata olarak taşı.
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

    # ========================================================
    # ONLINE RECOMMENDATION SYNC V1
    #
    # shopping_recommendation yukarıda ürün fiyatlarına göre
    # oluşturulduğu için Online modda yeniden seçilen planları
    # frontend comparison alanına senkronla.
    # ========================================================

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

            # -----------------------------------------------
            # 1 SİPARİŞ
            # -----------------------------------------------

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

            # -----------------------------------------------
            # EN FAZLA 2 SİPARİŞ
            # -----------------------------------------------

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

            # -----------------------------------------------
            # ONLINE FARK ETMEZ — GERÇEK EN UCUZ V1
            #
            # max_online_orders=None olduğunda:
            # teslimat dahil geçerli 1 sipariş, 2 sipariş
            # ve karma planları karşılaştır.
            #
            # "En Ucuz" kartı gerçekten minimum toplamı
            # göstermeli.
            # -----------------------------------------------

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

                    # Tek sipariş planlarında market bilgisi
                    # "market" alanında tutuluyor.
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

            # Online'da sipariş sayısı sınırı varsa eski
            # karma metadata davranışını koru.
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
                user_input=normalized_input,
                latitude=request.latitude,
                longitude=request.longitude,
                distance=request.distance,
                selected_markets=request.selected_markets,
                manual_selections=request.manual_selections,
                shopping_mode=request.shopping_mode,
                max_markets=request.max_markets,
                max_online_orders=request.max_online_orders,
                delivery_fees=request.delivery_fees,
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
                user_input=normalized_input,
                latitude=request.latitude,
                longitude=request.longitude,
                distance=request.distance,
                selected_markets=request.selected_markets,
                manual_selections=request.manual_selections,
                shopping_mode=request.shopping_mode,
                max_markets=request.max_markets,
                max_online_orders=request.max_online_orders,
                delivery_fees=request.delivery_fees,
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
                user_input=normalized_input,
                latitude=request.latitude,
                longitude=request.longitude,
                distance=request.distance,
                selected_markets=request.selected_markets,
                manual_selections=request.manual_selections,
                shopping_mode=request.shopping_mode,
                max_markets=request.max_markets,
                max_online_orders=request.max_online_orders,
                delivery_fees=request.delivery_fees,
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

