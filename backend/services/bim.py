import re

# BİM Sabit Katalog & Fiyat Veri Seti
BIM_CATALOG = [
    {"name": "Dost Yağsız Süt 1 L", "price": 34.50, "amount": 1, "unit": "LITER"},
    {"name": "Dost %3,1 Yağlı UHT Süt 1 L", "price": 36.00, "amount": 1, "unit": "LITER"},
    {"name": "Dost Yarım Yağlı UHT Süt 1 L", "price": 34.00, "amount": 1, "unit": "LITER"},
    {"name": "Dost Laktozsuz Süt 1 L", "price": 39.50, "amount": 1, "unit": "LITER"},
    {"name": "Dost İçme Sütü 200 ML", "price": 11.50, "amount": 200, "unit": "ML"},
    {"name": "Dost Kakaolu Süt 200 ML", "price": 12.50, "amount": 200, "unit": "ML"},
    {"name": "Dost Çilekli Süt 200 ML", "price": 12.50, "amount": 200, "unit": "ML"},
    {"name": "Dost Muzlu Süt 200 ML", "price": 12.50, "amount": 200, "unit": "ML"},
    {"name": "Dost Organik Süt 1 L", "price": 49.50, "amount": 1, "unit": "LITER"},
    {"name": "Dost Pastörize Günlük Süt 1 L", "price": 42.50, "amount": 1, "unit": "LITER"},
    {"name": "Efsane Un 1 KG", "price": 19.50, "amount": 1, "unit": "KG"},
    {"name": "Efsane Un 5 KG", "price": 89.50, "amount": 5, "unit": "KG"},
    {"name": "Sabah Aşkım Ton Balığı 2x160 G", "price": 85.00, "amount": 320, "unit": "GRAM"},
]

def search_bim(query: str):
    query_lower = (query or "").strip().lower()
    if not query_lower:
        return {"success": False, "market": "BİM", "query": query, "results": []}

    matched_results = []
    
    for idx, item in enumerate(BIM_CATALOG):
        item_name = item["name"].lower()
        if query_lower in item_name or any(q in item_name for q in query_lower.split()):
            matched_results.append({
                "product_id": f"bim-{idx}",
                "product_name": item["name"],
                "price": item["price"],
                "amount": item.get("amount"),
                "unit": item.get("unit"),
                "market": "BİM",
                "source": "live"
            })

    return {
        "success": True,
        "market": "BİM",
        "query": query,
        "results": matched_results,
        "total": len(matched_results)
    }