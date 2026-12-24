from services.gemini_parser import parse_shopping_list_with_gemini

text = "2 litre süt, 15 yumurta, yarım kilo kıyma, makarna ve kola zero lazım"

items = parse_shopping_list_with_gemini(text)

print(items)