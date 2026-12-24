import pytest

import main


# ============================================================
# VARSAYILAN KARŞILAŞTIRMA MİKTARLARI
# ============================================================

@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("elma", "1 kg elma"),
        ("pirinç", "1 kg pirinç"),
        ("makarna", "500 g makarna"),
        ("süt", "1 L süt"),
        ("meyve suyu", "1 L meyve suyu"),
        ("maden suyu", "1 L maden suyu"),
        ("sucuk", "500 g sucuk"),
        ("kıyma", "500 g kıyma"),
        ("yumurta", "10 adet yumurta"),
        ("şampuan", "500 ml şampuan"),
        ("deterjan", "3 kg toz deterjan"),
    ],
)
def test_default_comparison_quantities(query, expected):
    assert (
        main.apply_default_comparison_quantity(query)
        == expected
    )


@pytest.mark.parametrize(
    "query",
    [
        "2 kg elma",
        "500 g pirinç",
        "15 adet yumurta",
        "750 ml şampuan",
    ],
)
def test_explicit_quantity_is_preserved(query):
    assert (
        main.apply_default_comparison_quantity(query)
        == query
    )


# ============================================================
# ÇOKLU PAKET VE BOYUT HESABI
# ============================================================

@pytest.mark.parametrize(
    ("product_name", "expected_value", "expected_unit"),
    [
        ("Meyve Suyu 6x200 Ml", 1.2, "L"),
        ("Yoğurt 4 x 250 G", 1.0, "KG"),
        ("Süt 1 L", 1.0, "L"),
        ("Kıyma 400 Gr", 0.4, "KG"),
    ],
)
def test_product_package_size(
    product_name,
    expected_value,
    expected_unit,
):
    value, unit = main.extract_product_package_size(
        product_name
    )

    assert value == pytest.approx(expected_value)
    assert unit == expected_unit


@pytest.mark.parametrize(
    ("query", "product_name", "expected_multiplier"),
    [
        ("500 g sucuk", "Piliç Sucuk 400 Gr", 2.0),
        ("500 g kıyma", "Dana Kıyma 500 Gr", 1.0),
        ("1 L meyve suyu", "Meyve Suyu 6x200 Ml", 1.0),
        ("1 L maden suyu", "Maden Suyu 200 Ml", 5.0),
        ("500 ml şampuan", "Şampuan 400 Ml", 2.0),
        ("3 kg toz deterjan", "Toz Deterjan 1.5 Kg", 2.0),
        ("10 adet yumurta", "Yumurta 6 Adet", 2.0),
        ("10 adet yumurta", "Yumurta 15 Adet", 1.0),
    ],
)
def test_purchase_multiplier(
    query,
    product_name,
    expected_multiplier,
):
    multiplier = main.get_purchase_multiplier(
        query,
        product_name,
    )

    assert multiplier == pytest.approx(
        expected_multiplier
    )


# ============================================================
# ÜRÜN KİMLİĞİ
# ============================================================

@pytest.mark.parametrize(
    ("query", "product_name"),
    [
        ("elma", "Ekonomik Elma 1 Kg"),
        ("tavuk", "Poşetli Bütün Tavuk 1 Adet"),
        ("tavuk dürüm", "Aytaç Tavuk Dürüm Tantuni 165 Gr"),
        ("elma sirkesi", "Elma Sirkesi 750 Ml"),
        ("balık kraker", "Eti Balık Kraker 70 Gr"),
        ("patates cipsi", "Patates Cipsi 150 Gr"),
    ],
)
def test_valid_product_identity(query, product_name):
    assert main.is_strict_match(query, product_name)


@pytest.mark.parametrize(
    ("query", "product_name"),
    [
        ("elma", "Elmalı Sakız 20 Gr"),
        ("elma", "Elmalı Gazlı İçecek 250 Ml"),
        ("elma", "Elma Sirkesi 750 Ml"),
        ("tavuk", "Tavuk Dürüm Tantuni 165 Gr"),
        ("tavuk", "Tavuk Bulyon 120 Gr"),
        ("balık", "Eti Balık Kraker 70 Gr"),
        ("patates", "Patates Cipsi 150 Gr"),
    ],
)
def test_processed_products_rejected_for_generic_query(
    query,
    product_name,
):
    assert not main.is_strict_match(
        query,
        product_name,
    )


# ============================================================
# YUMURTA ALT TÜRÜ
# ============================================================

def test_regular_egg_rejects_quail_egg():
    assert not main.egg_subtype_match(
        "yumurta",
        "Güres Bıldırcın Yumurta 12 Adet",
    )


def test_explicit_quail_egg_is_allowed():
    assert main.egg_subtype_match(
        "bıldırcın yumurtası",
        "Güres Bıldırcın Yumurta 12 Adet",
    )


def test_regular_chicken_egg_is_allowed():
    assert main.egg_subtype_match(
        "yumurta",
        "Gezen Tavuk Yumurta 10 Adet",
    )


# ============================================================
# MARKET FİYATI KATEGORİ KORUMASI
# ============================================================

def test_fresh_apple_category_is_allowed():
    product = {
        "name": "Golden Elma 1 Kg",
        "main_category": "Meyve",
    }

    assert main.product_category_match(
        "elma",
        product,
    )


def test_apple_drink_category_is_rejected():
    product = {
        "name": "Elmalı Gazlı İçecek 250 Ml",
        "main_category": "Gazlı İçecek",
    }

    assert not main.product_category_match(
        "elma",
        product,
    )


# ============================================================
# BUILD OPTIONS — GERÇEK ÖDEME TUTARI
# ============================================================

def make_product(name, price):
    return {
        "id": name,
        "name": name,
        "price": price,
        "market": "Test Market",
        "source": "marketfiyati",
    }


def test_default_sucuk_buys_one_package():
    products = [
        make_product("Test Piliç Sucuk 400 Gr", 60),
        make_product("Test Piliç Sucuk 500 Gr", 140),
    ]

    strict, alternatives = main.build_options(
        products,
        "Test Market",
        "sucuk",
    )

    assert alternatives == []
    assert strict[0]["product_name"] == (
        "Test Piliç Sucuk 400 Gr"
    )
    assert strict[0]["purchase_quantity"] == 1.0
    assert strict[0]["price"] == 60.0
    assert strict[0]["purchased_size"] == pytest.approx(
        0.4
    )
    assert strict[0]["purchased_unit"] == "KG"
    assert strict[0]["_comparison_unit_price"] == pytest.approx(
        150.0
    )


def test_explicit_size_prefers_exact_package():
    products = [
        make_product("Test Piliç Sucuk 400 Gr", 60),
        make_product("Test Piliç Sucuk 500 Gr", 140),
    ]

    strict, _ = main.build_options(
        products,
        "Test Market",
        "500 g sucuk",
    )

    assert strict[0]["product_name"] == (
        "Test Piliç Sucuk 500 Gr"
    )
    assert strict[0]["purchase_quantity"] == 1.0
    assert strict[0]["price"] == 140.0


def test_generic_egg_does_not_include_quail():
    products = [
        make_product(
            "Güres Bıldırcın Yumurta 12 Adet",
            40,
        ),
        make_product(
            "Gezen Tavuk Yumurta 10 Adet",
            70,
        ),
    ]

    strict, _ = main.build_options(
        products,
        "Test Market",
        "yumurta",
    )

    names = {
        item["product_name"]
        for item in strict
    }

    assert "Güres Bıldırcın Yumurta 12 Adet" not in names
    assert "Gezen Tavuk Yumurta 10 Adet" in names
    assert strict[0]["purchased_count"] == 10



def test_default_query_ranks_by_unit_price():
    products = [
        make_product("Ucuz Paket Sucuk 250 Gr", 100),
        make_product("Uygun Kg Sucuk 500 Gr", 150),
    ]

    strict, _ = main.build_options(
        products,
        "Test Market",
        "sucuk",
    )

    # 250 g / 100 TL = 400 TL/kg
    # 500 g / 150 TL = 300 TL/kg
    assert strict[0]["product_name"] == (
        "Uygun Kg Sucuk 500 Gr"
    )
    assert strict[0]["price"] == 150.0
    assert strict[0]["purchase_quantity"] == 1.0
    assert strict[0]["_comparison_unit_price"] == pytest.approx(
        300.0
    )
