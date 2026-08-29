def calculate_price_per_kg(
    price: float,
    amount: float | None,
    unit: str | None
) -> float | None:
    """
    Ürünün fiyatını TL/kg olarak hesaplar.

    Örnek:
    100 TL / 500 g = 200 TL/kg
    """

    if not amount or not unit:
        return None

    unit = unit.lower().strip()

    if unit in ["g", "gram", "gr"]:
        if amount <= 0:
            return None

        return round(price / amount * 1000, 2)

    if unit in ["kg", "kilogram"]:
        if amount <= 0:
            return None

        return round(price / amount, 2)

    return None


def calculate_price_per_liter(
    price: float,
    amount: float | None,
    unit: str | None
) -> float | None:
    """
    Ürünün fiyatını TL/L olarak hesaplar.

    Örnek:
    50 TL / 500 ml = 100 TL/L
    """

    if not amount or not unit:
        return None

    unit = unit.lower().strip()

    if unit in ["ml", "millilitre"]:
        if amount <= 0:
            return None

        return round(price / amount * 1000, 2)

    if unit in ["l", "lt", "litre", "liter"]:
        if amount <= 0:
            return None

        return round(price / amount, 2)

    return None