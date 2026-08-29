from pydantic import BaseModel, Field
from typing import Optional


class Product(BaseModel):
    market: str
    name: str
    price: float = Field(ge=0)
    
    # Ürün miktarı
    quantity: int = Field(default=1, ge=1)

    # Gramaj / hacim
    amount: Optional[float] = None
    unit: Optional[str] = None

    # Normalize edilmiş birim fiyat
    price_per_kg: Optional[float] = None
    price_per_liter: Optional[float] = None

    # Ürünün kaynağı
    # live = canlı API
    # fallback = yedek katalog
    source: str = "live"

    # Market ürün sayfası
    url: Optional[str] = None

    # API'den ne zaman çekildiği
    fetched_at: Optional[str] = None