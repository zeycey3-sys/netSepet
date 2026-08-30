import os
import json
from dotenv import load_dotenv
from google import genai

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")

if not API_KEY:
    raise ValueError("GEMINI_API_KEY .env dosyasında bulunamadı.")

client = genai.Client(api_key=API_KEY)


def parse_shopping_list_with_gemini(user_input: str):
    prompt = f"""
Sen netSepet uygulamasının alışveriş listesi ayrıştırıcısısın.

Kullanıcının Türkçe alışveriş isteğini analiz et.

SADECE geçerli JSON döndür.

Format tam olarak şu olsun:

{{
  "items": [
    {{
      "product": "ürün adı",
      "quantity": 1,
      "unit": null,
      "brand": null,
      "features": []
    }}
  ]
}}

Kurallar:

- Kullanıcının istemediği ürünü ekleme.
- "kıyma" yazıyorsa kıymalı pide gibi ürünlere dönüştürme.
- "süt" yazıyorsa sütlü ürün yapma.
- "elma" yazıyorsa elmalı ürün yapma.
- "tavuk" yazıyorsa tavuklu ürün yapma.
- yarım kilo = 0.5 kg
- yarım litre = 0.5 L
- 15 yumurta = 15 adet yumurta
- Marka belirtilmediyse brand null olsun.
- zero, laktozsuz, şekersiz, organik, süzme gibi özellikleri features içine koy.
- "lazım", "istiyorum", "alacağım", "bir de", "ve" gibi kelimeleri ürün adı yapma.
- Ürün uydurma.
- JSON dışında hiçbir açıklama yazma.

Kullanıcı isteği:
{user_input}
"""

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
    )

    text = response.text.strip()

    if text.startswith("```"):
        text = text.replace("```json", "").replace("```", "").strip()

    data = json.loads(text)

    return data.get("items", [])