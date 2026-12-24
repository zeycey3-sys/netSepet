import main


def make_option(
    name,
    price,
    depot_id,
    depot_name,
    market="A101",
):
    return {
        "id": f"{depot_id}-{name}",
        "product_id": f"{depot_id}-{name}",
        "product_name": name,
        "name": name,
        "price": float(price),
        "unit_price": float(price),
        "purchase_quantity": 1.0,
        "market": market,
        "source": "marketfiyati",
        "depot_id": depot_id,
        "depot_name": depot_name,
        "latitude": 42.0,
        "longitude": 35.0,
    }


def test_different_depots_do_not_form_single_basket():
    market_data = {
        "A101": {
            "elma": {
                "options": [
                    make_option(
                        "Golden Elma 1 Kg",
                        50,
                        "a101-A",
                        "A101 Şube A",
                    ),
                ],
                "alternatives": [],
            },
            "süt": {
                "options": [
                    make_option(
                        "Süt 1 L",
                        40,
                        "a101-B",
                        "A101 Şube B",
                    ),
                ],
                "alternatives": [],
            },
        }
    }

    baskets = main.build_branch_baskets(
        "A101",
        ["elma", "süt"],
        market_data,
    )

    assert len(baskets) == 2
    assert not any(
        basket["complete"]
        for basket in baskets
    )

    for basket in baskets:
        assert len(basket["items"]) == 1
        assert len(basket["missing_items"]) == 1


def test_same_depot_forms_complete_single_basket():
    market_data = {
        "A101": {
            "elma": {
                "options": [
                    make_option(
                        "Golden Elma 1 Kg",
                        50,
                        "a101-A",
                        "A101 Şube A",
                    ),
                ],
                "alternatives": [],
            },
            "süt": {
                "options": [
                    make_option(
                        "Süt 1 L",
                        40,
                        "a101-A",
                        "A101 Şube A",
                    ),
                ],
                "alternatives": [],
            },
        }
    }

    baskets = main.build_branch_baskets(
        "A101",
        ["elma", "süt"],
        market_data,
    )

    complete = [
        basket
        for basket in baskets
        if basket["complete"]
    ]

    assert len(complete) == 1
    assert complete[0]["depot_id"] == "a101-A"
    assert complete[0]["depot_name"] == "A101 Şube A"
    assert complete[0]["total"] == 90.0
    assert complete[0]["missing_items"] == []
    assert len(complete[0]["items"]) == 2


def test_branch_uses_cheapest_option_inside_same_depot():
    market_data = {
        "A101": {
            "elma": {
                "options": [
                    make_option(
                        "Pahalı Elma 1 Kg",
                        70,
                        "a101-A",
                        "A101 Şube A",
                    ),
                    make_option(
                        "Ucuz Elma 1 Kg",
                        50,
                        "a101-A",
                        "A101 Şube A",
                    ),
                ],
                "alternatives": [],
            },
        }
    }

    baskets = main.build_branch_baskets(
        "A101",
        ["elma"],
        market_data,
    )

    assert len(baskets) == 1
    assert baskets[0]["complete"] is True
    assert baskets[0]["total"] == 50.0
    assert (
        baskets[0]["items"][0]["product_name"]
        == "Ucuz Elma 1 Kg"
    )


def test_branch_total_preserves_real_package_price():
    product = make_option(
        "Piliç Sucuk 400 Gr",
        250,
        "a101-A",
        "A101 Şube A",
    )

    product["unit_price"] = 125.0
    product["purchase_quantity"] = 2.0
    product["purchased_size"] = 0.8
    product["purchased_unit"] = "KG"

    market_data = {
        "A101": {
            "sucuk": {
                "options": [product],
                "alternatives": [],
            },
        }
    }

    baskets = main.build_branch_baskets(
        "A101",
        ["sucuk"],
        market_data,
    )

    assert baskets[0]["complete"] is True
    assert baskets[0]["total"] == 250.0
    assert (
        baskets[0]["items"][0]["purchase_quantity"]
        == 2.0
    )


def test_branch_baskets_are_sorted_complete_first():
    market_data = {
        "A101": {
            "elma": {
                "options": [
                    make_option(
                        "Elma 1 Kg",
                        50,
                        "a101-A",
                        "Tam Şube",
                    ),
                    make_option(
                        "Elma 1 Kg",
                        45,
                        "a101-B",
                        "Eksik Şube",
                    ),
                ],
                "alternatives": [],
            },
            "süt": {
                "options": [
                    make_option(
                        "Süt 1 L",
                        40,
                        "a101-A",
                        "Tam Şube",
                    ),
                ],
                "alternatives": [],
            },
        }
    }

    baskets = main.build_branch_baskets(
        "A101",
        ["elma", "süt"],
        market_data,
    )

    assert baskets[0]["complete"] is True
    assert baskets[0]["depot_id"] == "a101-A"
    assert baskets[1]["complete"] is False
    assert baskets[1]["depot_id"] == "a101-B"
