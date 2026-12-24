'use client';

import { useEffect, useMemo, useState } from 'react';
import Image from 'next/image';

// ======================================================
// YARDIMCI FONKSİYONLAR
// ======================================================

function money(value) {
  return Number(value || 0).toLocaleString('tr-TR', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

function productNameOrName(product) {
  return (
    product?.product_name ||
    product?.name ||
    product?.title ||
    'Ürün'
  );
}

function toTrLower(text) {
  return String(text || '').toLocaleLowerCase('tr-TR');
}

// ======================================================
// AKILLI ÜRÜN ÖNERİLERİ
// ======================================================

function getActiveSearchPart(value) {
  const parts = String(value || '').split(/[,\n]/);
  return (parts[parts.length - 1] || '').trim();
}

// ======================================================
// ÜRÜN MARKASI
// ======================================================

function extractBrand(productName) {
  const words = String(productName || '')
    .trim()
    .split(/\s+/);

  if (!words.length) {
    return 'Diğer';
  }

  return words[0];
}

// ======================================================
// ÜRÜN BOYUTU
// ======================================================

function extractSize(product) {
  const name = productNameOrName(product);

  const match = String(name).match(
    /(\d+(?:[.,]\d+)?)\s*(l|lt|litre|liter|ml|g|gr|gram|kg|kilo)\b/i
  );

  if (match) {
    let value = match[1].replace(',', '.');
    let unit = match[2].toLowerCase();

    if (value === '1000' && unit === 'ml') {
      return '1 L';
    }

    if (
      value === '1000' &&
      ['g', 'gr', 'gram'].includes(unit)
    ) {
      return '1 KG';
    }

    if (
      ['l', 'lt', 'litre', 'liter'].includes(unit)
    ) {
      unit = 'L';
    } else if (
      ['kg', 'kilo'].includes(unit)
    ) {
      unit = 'KG';
    } else if (
      ['g', 'gr', 'gram'].includes(unit)
    ) {
      unit = 'G';
    } else if (unit === 'ml') {
      unit = 'ML';
    }

    return `${value} ${unit}`;
  }

  if (product?.amount && product?.unit) {
    let amount = Number(product.amount);
    let unit = String(product.unit).toUpperCase();

    if (amount === 1000 && unit === 'ML') {
      return '1 L';
    }

    if (
      amount === 1000 &&
      ['G', 'GRAM', 'GR'].includes(unit)
    ) {
      return '1 KG';
    }

    if (
      ['LITER', 'LİTRE', 'LT', 'L'].includes(unit)
    ) {
      unit = 'L';
    }

    if (
      ['GRAM', 'GR', 'G'].includes(unit)
    ) {
      unit = 'G';
    }

    if (
      ['KG', 'KILO'].includes(unit)
    ) {
      unit = 'KG';
    }

    return `${amount} ${unit}`;
  }

  return 'Diğer';
}

function normalizeSizeForCompare(size) {
  let value = String(size || '')
    .replace(/\s+/g, '')
    .replace(',', '.')
    .toUpperCase();

  if (
    value === '1000ML' ||
    value === '1LITER' ||
    value === '1LİTRE' ||
    value === '1LT'
  ) {
    return '1L';
  }

  if (
    value === '1000G' ||
    value === '1000GRAM' ||
    value === '1000GR'
  ) {
    return '1KG';
  }

  return value;
}

// ======================================================
// ANA COMPONENT
// ======================================================


function getBasketLineTotal(
  product,
  basketQuantity = 1
) {
  const quantity = Math.max(
    1,
    Number(basketQuantity || 1)
  );

  // Backend manuel adet uyguladıysa price toplam değerdir,
  // base_basket_price ise tek sepet satırının taban fiyatıdır.
  //
  // Backend henüz yeniden hesaplanmadıysa base_basket_price
  // bulunmaz; bu durumda mevcut ürün fiyatı taban alınır.
  const basePrice = Number(
    product?.base_basket_price ??
    product?.price ??
    0
  );

  return basePrice * quantity;
}


function getPurchaseDisplay(product) {
  // Bu değer kullanıcının ayrıca seçtiği sepet adedini içermez.
  // Yalnız ürünün karşılaştırmaya esas gerçek ödeme tutarıdır.
  const comparisonTotal = Number(
    product?.base_basket_price ??
    product?.price ??
    0
  );

  const purchasedSize = Number(
    product?.purchased_size ?? 0
  );

  const purchasedUnit = String(
    product?.purchased_unit || ''
  ).toUpperCase();

  const purchasedCount = Number(
    product?.purchased_count ?? 0
  );

  if (
    comparisonTotal > 0 &&
    purchasedSize > 0 &&
    purchasedUnit === 'KG'
  ) {
    return (
      `${money(
        comparisonTotal / purchasedSize
      )} TL/kg`
    );
  }

  if (
    comparisonTotal > 0 &&
    purchasedSize > 0 &&
    purchasedUnit === 'L'
  ) {
    return (
      `${money(
        comparisonTotal / purchasedSize
      )} TL/litre`
    );
  }

  if (
    comparisonTotal > 0 &&
    purchasedCount > 0
  ) {
    return (
      `${money(
        comparisonTotal / purchasedCount
      )} TL/adet`
    );
  }

  // Tartılarak KG fiyatıyla satılan ve ürün isminde sayısal
  // paket miktarı bulunmayan ürünler.
  const rawUnit = String(
    product?.unit || ''
  ).toUpperCase();

  const productName = String(
    productNameOrName(product)
  ).toLocaleLowerCase('tr-TR');

  const isKgPricedProduct =
    ['GRAM', 'GR', 'G', 'KG'].includes(rawUnit) &&
    /\b(kg|kilo)\b/i.test(productName);

  const listedUnitPrice = Number(
    product?.unit_price ?? 0
  );

  if (
    isKgPricedProduct &&
    listedUnitPrice > 0
  ) {
    return `${money(listedUnitPrice)} TL/kg`;
  }

  return null;
}

export default function Home() {
  // ====================================================
  // STATE
  // ====================================================

  // Market sepetindeki ürünü manuel değiştirme
  const [marketBasketOverrides, setMarketBasketOverrides] = useState({});
  const [openBasketProduct, setOpenBasketProduct] = useState(null);

  // PREMIUM UI V9 — sonuç kartı sepet detayı
  const [openPlanBasket, setOpenPlanBasket] = useState(null);

  const [userInput, setUserInput] = useState('');

  // SEARCH_INPUT_SEPARATION_V2
  // Arama kutusunun değeri.
  // userInput ise backend optimizer sepetidir.
  const [searchInput, setSearchInput] =
    useState('');

  const [loading, setLoading] = useState(false);
  const [priceDataUnavailable, setPriceDataUnavailable] = useState(false);
  const [data, setData] = useState(null);

  // Kullanıcının açıkça izin vererek seçtiği konum
  const [userLocation, setUserLocation] = useState(null);
  const [locationStatus, setLocationStatus] = useState('idle');

  // NETSEPET ALIŞVERİŞ KANALI
  // store  -> mağazadan
  // online -> online sipariş
  // any    -> farketmez
  // PREMIUM UI V14
  // V1 fiziksel market karşılaştırmasına odaklı.
  // Online altyapı korunuyor, UI'da şimdilik kapalı.
  const [shoppingMode, setShoppingMode] =
    useState('store');

  // Kullanıcının optimizasyon önceliği.
  // shoppingMode'dan AYRIDIR:
  // practical -> mümkün olduğunca pratik
  // cheapest  -> gerçek en düşük toplam
  const [shoppingPriority, setShoppingPriority] =
    useState('practical');

  // Mağazadan alışveriş filtreleri
  // null -> market sayısı fark etmez
  const [storeMaxMarkets, setStoreMaxMarkets] =
    useState(null);

  // Kullanıcının fiziksel mağaza arama yarıçapı
  const [storeDistance, setStoreDistance] =
    useState(3);

  // Online alışverişte izin verilen maksimum
  // ayrı market siparişi.
  // null -> sipariş sayısı fark etmez
  const [onlineMaxOrders, setOnlineMaxOrders] =
    useState(null);

  // Akıllı ürün arama
  const [smartProduct, setSmartProduct] =
    useState(null);

  const [smartSize, setSmartSize] =
    useState('');

  const [smartBrand, setSmartBrand] =
    useState('Farketmez');

  const [smartFeature, setSmartFeature] =
    useState('Farketmez');

  const [
    smartSuggestions,
    setSmartSuggestions,
  ] = useState([]);

  // Autocomplete'ten özellikle seçilmiş gerçek ürünler.
  // true = kullanıcı bu ürünü özellikle sabitledi.
  const [
    fixedBasketProducts,
    setFixedBasketProducts,
  ] = useState({});

  // REAL_BASKET_STATE_V1
  // Arama kutusundan bağımsız gerçek kullanıcı sepeti.
  const [
    basketItems,
    setBasketItems,
  ] = useState([]);

  const [
    editingBasketIndex,
    setEditingBasketIndex,
  ] = useState(null);


  const [
    smartSuggestionLoading,
    setSmartSuggestionLoading,
  ] = useState(false);

  // Ürün karşılaştırma
  const [
    selectedProducts,
    setSelectedProducts,
  ] = useState({});

  const [openItems, setOpenItems] =
    useState({});

  const [
    selectedBrands,
    setSelectedBrands,
  ] = useState({});

  const [
    selectedSizes,
    setSelectedSizes,
  ] = useState({});

  // Tema
  const [darkMode, setDarkMode] =
    useState(false);

  // Kayıtlı listeler
  const [savedLists, setSavedLists] =
    useState({
      'Protein & Fitness':
        '1kg tavuk göğsü, ton balığı, 30lu yumurta, lor peyniri',

      'Haftalık Ev':
        '5 litre su, 1 litre laktozsuz süt, domates salçası, süzme peynir',
    });

  const [
    newListName,
    setNewListName,
  ] = useState('');

  // ====================================================
  // MARKETLER
  // ====================================================

  const marketNames = [
    'Migros',
    'ŞOK',
    'A101',
    'BİM',
    'CarrefourSA',
    'Tarım Kredi',

  ];

  // ====================================================
  // NETSEPET ONLINE MARKETLER V1
  // Online sipariş kanalı bulunan marketler.
  // ====================================================
  const onlineMarketNames = [
    'Migros',
    'ŞOK',
    'A101',
    'CarrefourSA',
  ];

  // Kullanıcının karşılaştırmaya dahil etmek istediği marketler
  const [selectedMarkets, setSelectedMarkets] =
    useState([]);

  // Online modda backend'e yalnızca gerçek online
  // alışveriş kanalı bulunan marketleri gönder.
  const effectiveSelectedMarkets =
    shoppingMode === 'online'
      ? selectedMarkets.filter((marketName) =>
          onlineMarketNames.includes(marketName)
        )
      : selectedMarkets;

  // Boş string = teslimat ücreti bilinmiyor.
  const [deliveryFees, setDeliveryFees] =
    useState({
      Migros: '',
      ŞOK: '',
      A101: '',
      BİM: '',
      CarrefourSA: '',
      'Tarım Kredi': '',
    });

  const toggleMarket = (marketName) => {
    setSelectedMarkets((prev) => {
      if (prev.includes(marketName)) {


        return prev.filter(
          (name) => name !== marketName
        );
      }

      return [...prev, marketName];
    });
  };

  const handleDeliveryFeeChange = (
    marketName,
    value
  ) => {
    // Boş bırakmak "bilinmiyor" anlamına gelir.
    if (value === '') {
      setDeliveryFees((prev) => ({
        ...prev,
        [marketName]: '',
      }));
      return;
    }

    const numericValue = Math.max(
      0,
      Number(value) || 0
    );

    setDeliveryFees((prev) => ({
      ...prev,
      [marketName]: String(numericValue),
    }));
  };

  // ====================================================
  // AKTİF ARAMA PARÇASI
  // ====================================================

  const activeSearchPart = useMemo(
    () => getActiveSearchPart(userInput),
    [userInput]
  );

  // Ürün önerileri yalnızca kullanıcı alışveriş
  // listesi alanıyla aktif olarak ilgilenirken gösterilir.
  const [isSuggestionOpen, setIsSuggestionOpen] =
    useState(false);

  // ====================================================
  // ÖNERİLEN ÜRÜNÜ SEÇ
  // ====================================================

  const handleSmartProductClick = (
    product
  ) => {
    setSmartProduct(product);

    setSmartSize('');
    setSmartBrand('Farketmez');
    setSmartFeature('Farketmez');

    setSmartSuggestions([]);
  };

  // ====================================================
  // SEÇİLEN ÜRÜNÜ LİSTEYE EKLE
  // ====================================================

  // ====================================================
  // ANA SEPET CANLI ÜRÜN ÖNERİLERİ
  // ====================================================

  useEffect(() => {
    const activeQuery =
      String(searchInput || '').trim();

    // 2 karakterden önce marketleri gereksiz yere sorgulama.
    // State güncellemesini effect gövdesinde senkron yapmak
    // yerine zamanlanmış callback içinde gerçekleştir.
    if (activeQuery.length < 2) {
      const clearTimer = setTimeout(() => {
        setSmartSuggestions([]);
        setSmartSuggestionLoading(false);
        setIsSuggestionOpen(false);
      }, 0);

      return () => {
        clearTimeout(clearTimer);
      };
    }

    const controller = new AbortController();

    const timer = setTimeout(async () => {
      try {
        setSmartSuggestionLoading(true);

        const response = await fetch(
          `/backend-api/product-suggestions?q=${encodeURIComponent(
            activeQuery
          )}`,
          {
            signal: controller.signal,
          }
        );

        if (!response.ok) {
          throw new Error(
            `Suggestion HTTP ${response.status}`
          );
        }

        const payload = await response.json();

        const rawSuggestions = Array.isArray(
          payload?.suggestions
        )
          ? payload.suggestions
          : [];

        // Backend her suggestion içinde examples döndürüyor.
        // Kullanıcıya genel kategori adı yerine gerçek ürün adlarını
        // gösteriyoruz:
        // Familia Kağıt Havlu 6'lı, 12'li vb.
        const flattened = [];

        for (const suggestion of rawSuggestions) {
          const examples =
            Array.isArray(suggestion?.examples) &&
            suggestion.examples.length > 0
              ? suggestion.examples
              : [suggestion?.name];

          for (const example of examples) {
            // PRODUCT_IMAGES_FRONTEND_V1
            //
            // Eski backend:
            //   example = "Familia ..."
            //
            // Yeni backend:
            //   example = {
            //     name,
            //     image,
            //     market
            //   }
            //
            // İki formatı da destekliyoruz.
            const exampleIsObject =
              example &&
              typeof example === 'object';

            const name = String(
              exampleIsObject
                ? example?.name || ''
                : example || ''
            ).trim();

            if (!name) {
              continue;
            }

            flattened.push({
              ...suggestion,
              name,
              image:
                (
                  exampleIsObject
                    ? example?.image
                    : null
                ) ||
                suggestion?.image ||
                null,
              market:
                (
                  exampleIsObject
                    ? example?.market
                    : null
                ) ||
                null,
              suggestion_name:
                suggestion?.name || name,
            });
          }
        }

        // Aynı ürün farklı marketlerden gelirse listede
        // tekrar tekrar göstermeyelim.
        const seen = new Set();

        const uniqueSuggestions = flattened
          .filter((item) => {
            const key = String(
              item?.name || ''
            ).toLocaleLowerCase('tr-TR');

            if (!key || seen.has(key)) {
              return false;
            }

            seen.add(key);
            return true;
          });

        setSmartSuggestions(
          uniqueSuggestions
        );
        setIsSuggestionOpen(true);
      } catch (error) {
        if (error?.name !== 'AbortError') {
          console.error(
            'Ürün önerisi alınamadı:',
            error
          );
          setSmartSuggestions([]);
        }
      } finally {
        if (!controller.signal.aborted) {
          setSmartSuggestionLoading(false);
        }
      }
    }, 350);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [searchInput]);

  // ====================================================
  // GENEL ÜRÜN -> EN UYGUNUNU BUL
  //
  // Örnek:
  // "süt" seçilirse marka/paket sabitlenmez.
  // Backend mevcut strict matcher ile marketlerdeki uygun
  // gerçek ürünleri karşılaştırmaya devam eder.
  // ====================================================

  // ====================================================
  // NETSEPET SEPET KARTLARI V1
  // ====================================================

  const normalizeBasketKey = (value) =>
    String(value || '')
      .trim()
      .toLocaleLowerCase('tr-TR');

  // Artık sepet userInput'tan türetilmiyor.
  // Sadece gerçekten seçilmiş ürünler burada bulunur.
  const committedBasketItems =
    basketItems;

  const syncBasketToOptimizerInput = (
    nextItems
  ) => {
    setUserInput(
      nextItems
        .flatMap((item) =>
          Array.from(
            {
              length: Math.max(
                1,
                Number(item?.quantity || 1)
              ),
            },
            () => item.name
          )
        )
        .join('\n')
    );
  };

  const addBasketItem = (
    name,
    mode,
    productData = null
  ) => {
    const cleanName =
      String(name || '').trim();

    if (!cleanName) {
      return;
    }

    setBasketItems((current) => {
      let next;

      if (
        editingBasketIndex !== null &&
        current[editingBasketIndex]
      ) {
        next = current.map(
          (item, index) =>
            index === editingBasketIndex
              ? {
                  ...item,
                  name: cleanName,
                  mode,
                  image:
                    mode === 'fixed'
                      ? productData?.image || null
                      : null,
                  market:
                    mode === 'fixed'
                      ? productData?.market || null
                      : null,
                }
              : item
        );
      } else {
        next = [
          ...current,
          {
            id:
              `${Date.now()}-${Math.random()}`,
            name: cleanName,
            mode,
            quantity: 1,

            image:
              mode === 'fixed'
                ? productData?.image || null
                : null,

            market:
              mode === 'fixed'
                ? productData?.market || null
                : null,
          },
        ];
      }

      syncBasketToOptimizerInput(next);

      return next;
    });

    setEditingBasketIndex(null);
  };

  const handleBasketQuantityChange = (
    itemIndex,
    change
  ) => {
    setBasketItems((current) => {
      const next = current.map(
        (item, index) => {
          if (index !== itemIndex) {
            return item;
          }

          const currentQuantity =
            Math.max(
              1,
              Number(item?.quantity || 1)
            );

          return {
            ...item,
            quantity: Math.max(
              1,
              currentQuantity + change
            ),
          };
        }
      );

      syncBasketToOptimizerInput(next);

      return next;
    });
  };

  const handleEditBasketItem = (
    itemIndex
  ) => {
    const item =
      basketItems[itemIndex];

    if (!item) {
      return;
    }

    setEditingBasketIndex(itemIndex);
    setSearchInput(item.name || '');
    setSmartProduct(null);
    setSmartSuggestions([]);
    setIsSuggestionOpen(true);

    window.scrollTo({
      top: 0,
      behavior: 'smooth',
    });
  };

  const handleRemoveBasketItem = (
    removeIndex
  ) => {
    setBasketItems((current) => {
      const next =
        current.filter(
          (_, index) =>
            index !== removeIndex
        );

      syncBasketToOptimizerInput(next);

      return next;
    });
  };

  const handleGenericBasketItemClick = () => {
    const activePart =
      String(searchInput || '').trim();

    if (!activePart) {
      return;
    }

    addBasketItem(
      activePart,
      'generic'
    );

    // Yeni ürün için yalnızca arama kutusunu temizle.
    setSearchInput('');
    setSmartProduct(null);
    setSmartSuggestions([]);
    setIsSuggestionOpen(false);
  };

  const handleBasketSuggestionClick = (
    product
  ) => {
    const selectedName =
      String(
        product?.name || ''
      ).trim();

    if (!selectedName) {
      return;
    }

    addBasketItem(
      selectedName,
      'fixed',
      product
    );

    setFixedBasketProducts(
      (current) => ({
        ...current,
        [normalizeBasketKey(
          selectedName
        )]: true,
      })
    );

    // Seçim tamamlandı.
    // userInput sepet olarak kalır;
    // yalnızca arama kutusu temizlenir.
    setSearchInput('');
    setSmartProduct(null);
    setSmartSuggestions([]);
    setIsSuggestionOpen(false);
  };

  const handleAddSmartProduct = () => {
    if (!smartProduct) {
      return;
    }

    const parts = [];

    if (smartSize) {
      parts.push(smartSize);
    }

    if (
      smartBrand &&
      smartBrand !== 'Farketmez'
    ) {
      parts.push(smartBrand);
    }

    if (
      smartFeature &&
      smartFeature !==
        'Farketmez' &&
      smartFeature !== 'Normal'
    ) {
      parts.push(smartFeature);
    }

    parts.push(
      smartProduct.name
    );

    const finalItem =
      parts.join(' ');

    setUserInput((prev) => {
      const value = String(
        prev || ''
      );

      const lastComma =
        value.lastIndexOf(',');

      const lastNewLine =
        value.lastIndexOf('\n');

      const splitAt = Math.max(
        lastComma,
        lastNewLine
      );

      if (splitAt === -1) {
        return finalItem;
      }

      const prefix = value
        .slice(
          0,
          splitAt + 1
        )
        .trimEnd();

      return `${prefix} ${finalItem}`;
    });

    setSmartProduct(null);
    setSmartSize('');
    setSmartBrand('Farketmez');
    setSmartFeature('Farketmez');
    setSmartSuggestions([]);
  };

  // ====================================================
  // MARKET STİLLERİ
  // ====================================================

  const marketStyle = {
    Migros: {
      title:
        'text-emerald-700 bg-emerald-50 border-emerald-100 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-900',

      price:
        'text-emerald-700 dark:text-emerald-400',

      selected:
        'border-emerald-500 bg-emerald-50 dark:bg-emerald-950/50 ring-1 ring-emerald-300 dark:ring-emerald-700',

      label: '🟢 MİGROS',
    },

    ŞOK: {
      title:
        'text-blue-700 bg-blue-50 border-blue-100 dark:bg-blue-950/50 dark:text-blue-300 dark:border-blue-900',

      price:
        'text-blue-700 dark:text-blue-400',

      selected:
        'border-blue-500 bg-blue-50 dark:bg-blue-950/50 ring-1 ring-blue-300 dark:ring-blue-700',

      label: '🔵 ŞOK',
    },

    A101: {
      title:
        'text-cyan-700 bg-cyan-50 border-cyan-100 dark:bg-cyan-950/50 dark:text-cyan-300 dark:border-cyan-900',

      price:
        'text-cyan-700 dark:text-cyan-400',

      selected:
        'border-cyan-500 bg-cyan-50 dark:bg-cyan-950/50 ring-1 ring-cyan-300 dark:ring-cyan-700',

      label: '🔹 A101',
    },
        BİM: {
      title:
        'text-red-700 bg-red-50 border-red-100 dark:bg-red-950/50 dark:text-red-300 dark:border-red-900',
      price:
        'text-red-700 dark:text-red-400',
      selected:
        'border-red-500 bg-red-50 dark:bg-red-950/50 ring-1 ring-red-300 dark:ring-red-700',
      label: '🔴 BİM',
    },

    CarrefourSA: {
      title:
        'text-orange-700 bg-orange-50 border-orange-100 dark:bg-orange-950/50 dark:text-orange-300 dark:border-orange-900',
      price:
        'text-orange-700 dark:text-orange-400',
      selected:
        'border-orange-500 bg-orange-50 dark:bg-orange-950/50 ring-1 ring-orange-300 dark:ring-orange-700',
      label: '🟠 CARREFOURSA',
    },

     'Tarım Kredi': {
      title:
        'text-teal-700 bg-teal-50 border-teal-100 dark:bg-teal-950/50 dark:text-teal-300 dark:border-teal-900',
      price:
        'text-teal-700 dark:text-teal-400',
      selected:
        'border-teal-500 bg-teal-50 dark:bg-teal-950/50 ring-1 ring-teal-300 dark:ring-teal-700',
      label: '🌾 TARIM KREDİ',
    },

  };

  // ====================================================
  // DARK MODE
  // ====================================================

  useEffect(() => {

    const isDark =
      localStorage.getItem('theme') === 'dark' ||
      (
        !('theme' in localStorage) &&
        window.matchMedia(
          '(prefers-color-scheme: dark)'
        ).matches
      );

    // DOM sınıfı dış sistem senkronizasyonu olduğu için
    // effect içinde kalır.
    if (isDark) {
      document.documentElement.classList.add(
        'dark'
      );
    } else {
      document.documentElement.classList.remove(
        'dark'
      );
    }

    // React state güncellemesini effect gövdesinden çıkar.
    const darkModeTimer = setTimeout(() => {
      setDarkMode(isDark);
    }, 0);

    return () => {
      clearTimeout(darkModeTimer);
    };
  }, []);

  const toggleDarkMode = () => {
    if (darkMode) {
      document.documentElement.classList.remove(
        'dark'
      );

      localStorage.setItem(
        'theme',
        'light'
      );

      setDarkMode(false);
    } else {
      document.documentElement.classList.add(
        'dark'
      );

      localStorage.setItem(
        'theme',
        'dark'
      );

      setDarkMode(true);
    }
  };

  // ====================================================
  // ŞABLONLAR
  // ====================================================

  const handleLoadList = (content) => {
    setUserInput(content);

    setSmartProduct(null);
    setSmartSuggestions([]);
  };

  const handleSaveCurrentList = () => {
    if (
      !newListName.trim() ||
      !userInput.trim()
    ) {
      return;
    }

    setSavedLists((prev) => ({
      ...prev,
      [newListName.trim()]:
        userInput,
    }));

    setNewListName('');
  };

  const handleDeleteList = (name) => {
    setSavedLists((prev) => {
      const copy = {
        ...prev,
      };

      delete copy[name];

      return copy;
    });
  };

  // ====================================================
  // BACKEND
  // ====================================================

  // ====================================================
  // MANUEL SEPET DEĞİŞİKLİĞİ -> GERÇEK BACKEND REOPTIMIZE
  // ====================================================

  const reOptimizeWithOverrides = async (nextOverrides) => {
    if (!userInput.trim()) {
      return;
    }

    try {
      setLoading(true);

      let userLocation = null;

      if (
        typeof navigator !== 'undefined' &&
        navigator.geolocation
      ) {
        try {
          userLocation = await new Promise((resolve) => {
            navigator.geolocation.getCurrentPosition(
              (position) => {
                resolve({
                  latitude: position.coords.latitude,
                  longitude: position.coords.longitude,
                });
              },
              () => resolve(null),
              {
                enableHighAccuracy: false,
                timeout: 8000,
                maximumAge: 300000,
              }
            );
          });
        } catch {
          userLocation = null;
        }
      }

      // ----------------------------------------------------
      // Override state -> backend manual_selections
      // ----------------------------------------------------

      const manualSelections = Object.values(
        nextOverrides || {}
      )
        .filter(Boolean)
        .map((item) => ({
          requested_item:
            item?.requested_item ||
            item?.original_item ||
            item?.item_name ||
            item?.item ||
            '',

          market:
            item?.market || '',

          product_id:
            item?.product_id ??
            item?.id ??
            null,

          product_name:
            item?.product_name ||
            item?.name ||
            '',

          depot_id:
            item?.depot_id ??
            null,

          quantity:
            Math.max(
              1,
              Number(
                item?._basket_quantity ||
                1
              )
            ),

          // Sadece kullanıcı gerçekten "Değiştir" ile
          // başka ürün seçtiyse market + ürün sabitlensin.
          pin_product:
            item?._manual_product_selected === true,
        }))
        .filter(
          (item) =>
            item.requested_item &&
            item.market
        );

      const requestBody = {
        user_input: userInput,
        // Market seçimi artık ana ekranda yapılmıyor.
// Mağaza modunda tüm marketler otomatik taranır.
// Online modda yalnızca online destekli marketler taranır.
selected_markets:
  shoppingMode === 'online'
    ? marketNames.filter((marketName) =>
        onlineMarketNames.includes(marketName)
      )
    : marketNames,
        shopping_mode: shoppingMode,
        // V14: market sayısı önceden sınırlandırılmaz.
        max_markets: null,
        max_online_orders:
          shoppingMode === 'online'
            ? onlineMaxOrders
            : null,
        delivery_fees:
          shoppingMode === 'online'
            ? Object.fromEntries(
                Object.entries(
                  deliveryFees
                )
                  .filter(
                    ([marketName]) =>
                      effectiveSelectedMarkets.includes(
                        marketName
                      )
                  )
                  .filter(
                    ([, fee]) =>
                      fee !== '' &&
                      fee !== null &&
                      fee !== undefined
                  )
                  .map(
                    ([marketName, fee]) => [
                      marketName,
                      Number(fee),
                    ]
                  )
              )
            : {},
        manual_selections: manualSelections,
      };

      if (userLocation) {
        requestBody.latitude =
          userLocation.latitude;

        requestBody.longitude =
          userLocation.longitude;

        requestBody.distance =
          shoppingMode === 'store'
            ? storeDistance
            : 3;
      }

      console.log(
        '🔄 MANUEL SEPET REOPTIMIZE:',
        manualSelections
      );

      const response = await fetch(
        '/backend-api/ai-optimize',
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify(requestBody),
        }
      );

      if (!response.ok) {
        throw new Error(
          `Backend HTTP ${response.status}`
        );
      }

      const json = await response.json();

      if (json.status !== 'success') {
        throw new Error(
          json.message ||
          'Sepet yeniden hesaplanamadı.'
        );
      }

      setData(json.analysis || json);

      console.log(
        '✅ SEPET YENİDEN OPTİMİZE EDİLDİ'
      );
    } catch (error) {
      console.error(
        '❌ Sepet yeniden optimizasyon hatası:',
        error
      );
    } finally {
      setLoading(false);
    }
  };

  const handleUseLocation = () => {
    if (
      typeof navigator === 'undefined' ||
      !navigator.geolocation
    ) {
      setLocationStatus('unsupported');
      alert('Bu tarayıcı konum özelliğini desteklemiyor.');
      return;
    }

    setLocationStatus('loading');

    navigator.geolocation.getCurrentPosition(
      (position) => {
        const nextLocation = {
          latitude: position.coords.latitude,
          longitude: position.coords.longitude,
        };

        setUserLocation(nextLocation);
        setLocationStatus('success');

        console.log(
          '📍 KONUM ALINDI:',
          nextLocation
        );
      },

      (error) => {
        console.warn(
          '📍 KONUM ALINAMADI:',
          error.code,
          error.message
        );

        setUserLocation(null);

        if (error.code === 1) {
          setLocationStatus('denied');
          alert(
            'Konum izni verilmedi. Tarayıcı ayarlarından bu site için konum iznini açıp tekrar dene.'
          );
        } else if (error.code === 2) {
          setLocationStatus('unavailable');
          alert(
            'Telefon şu anda konumunu belirleyemedi. GPS / Konum Servislerini kontrol edip tekrar dene.'
          );
        } else if (error.code === 3) {
          setLocationStatus('timeout');
          alert(
            'Konum alınması zaman aşımına uğradı. Tekrar dene.'
          );
        } else {
          setLocationStatus('error');
          alert(
            'Konum alınamadı. Lütfen tekrar dene.'
          );
        }
      },

      {
        enableHighAccuracy: true,
        timeout: 15000,
        maximumAge: 0,
      }
    );
  };

  const handleOptimize = async () => {
    if (!userInput.trim()) {
      alert(
        'Lütfen en az bir ürün yaz.'
      );

      return;
    }

    (true);

    try {
  // ================================================
  // NETSEPET GEOLOCATION V1
  // ================================================

  if (
    shoppingMode === 'store' &&
    !userLocation
  ) {
    alert(
      'Yakındaki gerçek market şubelerini gösterebilmem için önce “Konumumu kullan” butonuna bas.'
    );
    return;
  }

  setLoading(true);
  setPriceDataUnavailable(false);

      const requestBody = {
        user_input:
          userInput,

        // Kullanıcının gerçekten seçtiği marketler.
        // Backend single / two / mixed planları yalnızca
        // bu marketlerden hesaplayacak.
        // Market seçimi artık ana ekranda yapılmıyor.
// Mağaza modunda tüm marketler otomatik taranır.
// Online modda yalnızca online destekli marketler taranır.
selected_markets:
  shoppingMode === 'online'
    ? marketNames.filter((marketName) =>
        onlineMarketNames.includes(marketName)
      )
    : marketNames,

        // Kullanıcının alışveriş kanalı tercihi.
        shopping_mode:
          shoppingMode,

        // Yalnızca mağazadan alışverişte fiziksel
        // market sayısı sınırı uygulanır.
        // V14: market sayısı önceden sınırlandırılmaz.
        max_markets: null,

        // Online alışverişte kaç ayrı marketten
        // sipariş verilebileceği.
        max_online_orders:
          shoppingMode === 'online'
            ? onlineMaxOrders
            : null,

        delivery_fees:
          shoppingMode === 'online'
            ? Object.fromEntries(
                Object.entries(
                  deliveryFees
                )
                  .filter(
                    ([marketName]) =>
                      effectiveSelectedMarkets.includes(
                        marketName
                      )
                  )
                  .filter(
                    ([, fee]) =>
                      fee !== '' &&
                      fee !== null &&
                      fee !== undefined
                  )
                  .map(
                    ([marketName, fee]) => [
                      marketName,
                      Number(fee),
                    ]
                  )
              )
            : {},
      };

      if (userLocation) {
        requestBody.latitude =
          userLocation.latitude;

        requestBody.longitude =
          userLocation.longitude;

        requestBody.distance =
          shoppingMode === 'store'
            ? storeDistance
            : 3;

        console.log(
          '📍 Konumlu optimizasyon:',
          userLocation
        );
      } else {
        console.log(
          '📍 Konum yok — legacy optimizasysetLoadingon'
        );
      }

      const response = await fetch(
        '/backend-api/ai-optimize',
        {
          method: 'POST',

          headers: {
            'Content-Type':
              'application/json',
          },

          body: JSON.stringify(
            requestBody
          ),
        }
      );

      if (!response.ok) {
        throw new Error(
          `Backend HTTP ${response.status}`
        );
      }

      const json =
        await response.json();

      console.log(
        'BACKEND RESPONSE:',
        json
      );

      if (
        json.status !==
        'success'
      ) {
        throw new Error(
          json.message ||
            'Market taraması başarısız.'
        );
      }
setPriceDataUnavailable(false);
      setData(
        json.analysis || json
      );

      setSelectedProducts(
        {}
      );

      setSelectedBrands(
        {}
      );

      setSelectedSizes(
        {}
      );

      setOpenItems(
        {}
      );

      setSmartProduct(null);
      setSmartSuggestions([]);
    } catch (error) {
  console.error(
    '❌ Market taraması başarısız:',
    error
  );

  setPriceDataUnavailable(true);
} finally {
  setLoading(false);
}
  };

  // ====================================================
  // BACKEND DATA
  // ====================================================

  const singleMarketData =
    data?.single_market_options ||
    {};

  // ====================================================
  // NETSEPET KARAR MOTORU
  // ====================================================

  const shoppingRecommendation =
    data?.shopping_recommendation ||
    null;

  const recommendationComparison =
    shoppingRecommendation?.comparison ||
    {};

    const requestedBasketCount =
    Array.isArray(committedBasketItems) &&
    committedBasketItems.length > 0
      ? committedBasketItems.length
      : String(userInput || '')
          .split(/[,\n]/)
          .map((item) => item.trim())
          .filter(Boolean).length;

  const getPlanMissingItems = (plan) =>
    Array.isArray(plan?.missing_items)
      ? plan.missing_items
      : [];

  const getPlanFoundCount = (plan) => {
    if (!plan) {
      return 0;
    }

    if (
      plan?.found_count !== null &&
      plan?.found_count !== undefined &&
      Number.isFinite(Number(plan.found_count))
    ) {
      return Number(plan.found_count);
    }

    const missingCount =
      getPlanMissingItems(plan).length;

    if (requestedBasketCount > 0) {
      return Math.max(
        0,
        requestedBasketCount - missingCount
      );
    }

    const planItems =
      plan?.items ||
      plan?.cheapest_items ||
      [];

    return Array.isArray(planItems)
      ? planItems.length
      : 0;
  };

  const pickBestPartialPlan = (plans = []) => {
    const usablePlans = plans
      .filter((plan) => {
        if (!plan || typeof plan !== 'object') {
          return false;
        }

        const items =
          plan?.cheapest_items ||
          plan?.items ||
          [];

        return (
          getPlanFoundCount(plan) > 0 ||
          (Array.isArray(items) && items.length > 0)
        );
      })
      .sort((a, b) => {
        const foundDifference =
          getPlanFoundCount(b) -
          getPlanFoundCount(a);

        if (foundDifference !== 0) {
          return foundDifference;
        }

        return (
          Number(a?.total ?? Infinity) -
          Number(b?.total ?? Infinity)
        );
      });

    return usablePlans[0] || null;
  };

  const fallbackSinglePlan =
    pickBestPartialPlan(
      Object.entries(singleMarketData || {}).map(
        ([market, plan]) => ({
          market,
          ...plan,
        })
      )
    );

  const backendTwoPlan =
    data?.best_two_market_option ||
    null;

  const fallbackTwoPlan =
    backendTwoPlan ||
    pickBestPartialPlan(
      data?.branch_safe_two_market_options ||
      data?.two_market_options ||
      []
    );

  const fallbackMixedPlan =
    data?.mixed_market_option ||
    null;

const bestSinglePlan =
    recommendationComparison?.best_single_market ||
    fallbackSinglePlan ||
    null;

  const bestTwoPlan =
    recommendationComparison?.best_two_markets ||
    fallbackTwoPlan ||
    null;

  const mixedPlan =
    recommendationComparison?.mixed ||
    fallbackMixedPlan ||
    null;

  const recommendationSavings =
    shoppingRecommendation?.savings ||
    {};

  // ====================================================
  // NETSEPET PLAN ÜRÜN DAĞILIMI V2
  // ====================================================

  const getPlanRequestedName = (item) =>
    item?.item ||
    item?.original_item ||
    item?.requested_item ||
    item?.item_name ||
    productNameOrName(item);

  const applyBasketEditsToPlan = (
    rawItems = [],
    fallbackMarket = null
  ) => {
    return (
      Array.isArray(rawItems)
        ? rawItems
        : []
    ).map((originalItem) => {
      const requestedName =
        getPlanRequestedName(originalItem);

      const marketName =
        originalItem?.market ||
        fallbackMarket;

      const overrideKey =
        marketName && requestedName
          ? `${marketName}|||${requestedName}`
          : null;

      const override =
        overrideKey
          ? marketBasketOverrides[overrideKey]
          : null;

      const chosenItem =
        override
          ? {
              ...originalItem,
              ...override,
            }
          : {
              ...originalItem,
            };

      const basketQuantity =
        Math.max(
          1,
          Number(
            override?._basket_quantity ||
            chosenItem?._basket_quantity ||
            1
          )
        );

      const basePrice = Number(
        chosenItem?.base_basket_price ??
        chosenItem?.price ??
        0
      );

      return {
        ...chosenItem,

        item: requestedName,
        item_name: requestedName,
        original_item: requestedName,
        requested_item: requestedName,

        market:
          marketName ||
          chosenItem?.market,

        _basket_quantity:
          basketQuantity,

        _ui_unit_price:
          basePrice,

        // Paket çarpanı product.price içinde, kullanıcının
        // sepet adedi ise burada yalnızca bir kez uygulanır.
        price: getBasketLineTotal(
          chosenItem,
          basketQuantity
        ),
      };
    });
  };

  const rawSinglePlanItems =
    bestSinglePlan?.market
      ? (
          singleMarketData?.[
            bestSinglePlan.market
          ]?.cheapest_items ||
          bestSinglePlan?.items ||
          []
        )
      : [];

  const rawTwoPlanItems =
    data?.best_two_market_option?.items ||
    data?.best_two_market_option?.cheapest_items ||
    bestTwoPlan?.items ||
    bestTwoPlan?.cheapest_items ||
    [];

  const rawMixedPlanItems =
    data?.mixed_market_option?.items ||
    data?.mixed_market_option?.cheapest_items ||
    mixedPlan?.items ||
    mixedPlan?.cheapest_items ||
    [];

  const singlePlanItems =
    applyBasketEditsToPlan(
      rawSinglePlanItems,
      bestSinglePlan?.market
    );

  const twoPlanItems =
    applyBasketEditsToPlan(
      rawTwoPlanItems
    );

  const mixedPlanItems =
    applyBasketEditsToPlan(
      rawMixedPlanItems
    );

  const groupPlanItemsByStore = (items = []) => {
    const groups = {};

    (
      Array.isArray(items)
        ? items
        : []
    ).forEach((item, index) => {
      if (!item) return;

      const market =
        item?.market ||
        'Market';

      const depotName =
        item?.depot_name ||
        item?.depotName ||
        '';

      const depotId =
        item?.depot_id ||
        item?.depotId ||
        '';

      const key = [
        market,
        depotId ||
          depotName ||
          'default',
      ].join('__');

      if (!groups[key]) {
        groups[key] = {
          key,
          market,
          depotName,
          depotId,
          items: [],
        };
      }

      groups[key].items.push({
        ...item,
        _planIndex: index,
      });
    });

    return Object.values(groups);
  };


  // ====================================================
  // NETSEPET MOD + TASARRUF HESAPLAMA
  // ====================================================

  const getEditedPlanTotal = (
    planItems,
    fallbackTotal
  ) => {
    if (
      Array.isArray(planItems) &&
      planItems.length > 0
    ) {
      return planItems.reduce(
        (sum, item) =>
          sum +
          Number(item?.price || 0),
        0
      );
    }

    return Number(fallbackTotal);
  };

  const singlePlanTotal =
    getEditedPlanTotal(
      singlePlanItems,
      bestSinglePlan?.total
    );

  const twoPlanTotal =
    getEditedPlanTotal(
      twoPlanItems,
      bestTwoPlan?.total
    );

  const mixedPlanTotal =
    getEditedPlanTotal(
      mixedPlanItems,
      mixedPlan?.total
    );

  const hasSinglePlan =
    Number.isFinite(singlePlanTotal);

  const hasTwoMarketSaving =
    hasSinglePlan &&
    Number.isFinite(twoPlanTotal) &&
    Array.isArray(bestTwoPlan?.markets) &&
    bestTwoPlan.markets.length > 1 &&
    twoPlanTotal < singlePlanTotal - 0.01;

  const cheapestBeforeMixed =
    hasTwoMarketSaving
      ? Math.min(
          singlePlanTotal,
          twoPlanTotal
        )
      : singlePlanTotal;

  const hasMixedSaving =
    hasSinglePlan &&
    Number.isFinite(mixedPlanTotal) &&
    mixedPlanTotal <
      cheapestBeforeMixed - 0.01;

  const effectiveShoppingPriority =
    shoppingPriority === 'cheapest' &&
    (hasTwoMarketSaving || hasMixedSaving)
      ? 'cheapest'
      : 'practical';

  // ====================================================
  // NETSEPET CHANNEL-AWARE CHEAPEST V1
  // Mağazadan -> ürün toplamları
  // Online    -> ürün + teslimat gerçek online toplamları
  // ====================================================

  const singleCandidateTotal =
    shoppingMode === 'online'
      ? bestSinglePlan?.online_total != null
        ? Number(bestSinglePlan.online_total)
        : null
      : Number.isFinite(singlePlanTotal)
        ? singlePlanTotal
        : null;

  const twoCandidateTotal =
    shoppingMode === 'online'
      ? bestTwoPlan?.online_total != null
        ? Number(bestTwoPlan.online_total)
        : null
      : Number.isFinite(twoPlanTotal)
        ? twoPlanTotal
        : null;

  const mixedCandidateTotal =
    shoppingMode === 'online'
      ? mixedPlan?.online_total != null
        ? Number(mixedPlan.online_total)
        : null
      : Number.isFinite(mixedPlanTotal)
        ? mixedPlanTotal
        : null;

      const cheapestPlanCandidates = [
    bestSinglePlan &&
    Number.isFinite(singleCandidateTotal)
      ? {
          type: 'single',
          total: singleCandidateTotal,
          markets: bestSinglePlan?.market
            ? [bestSinglePlan.market]
            : [],
          marketCount: 1,
          foundCount: getPlanFoundCount(bestSinglePlan),
          missingItems: getPlanMissingItems(bestSinglePlan),
        }
      : null,

    bestTwoPlan &&
    Number.isFinite(twoCandidateTotal)
      ? {
          type: 'two',
          total: twoCandidateTotal,
          markets:
            Array.isArray(bestTwoPlan?.markets) &&
            bestTwoPlan.markets.length > 0
              ? bestTwoPlan.markets
              : bestTwoPlan?.market
                ? [bestTwoPlan.market]
                : [],
          marketCount:
            Array.isArray(bestTwoPlan?.markets) &&
            bestTwoPlan.markets.length > 0
              ? bestTwoPlan.markets.length
              : 1,
          foundCount: getPlanFoundCount(bestTwoPlan),
          missingItems: getPlanMissingItems(bestTwoPlan),
        }
      : null,

    mixedPlan &&
    Number.isFinite(mixedCandidateTotal)
      ? {
          type: 'mixed',
          total: mixedCandidateTotal,
          markets:
            mixedPlan?.markets ||
            mixedPlan?.used_markets ||
            [],
          marketCount:
            mixedPlan?.market_count ||
            mixedPlan?.markets?.length ||
            mixedPlan?.used_markets?.length ||
            0,
          foundCount: getPlanFoundCount(mixedPlan),
          missingItems: getPlanMissingItems(mixedPlan),
        }
      : null,
  ].filter(
    (plan) =>
      plan &&
      Number(plan.foundCount || 0) > 0
  );

  const realCheapestPlan =
    cheapestPlanCandidates.length > 0
      ? [...cheapestPlanCandidates].sort(
          (a, b) => {
            const foundDifference =
              Number(b.foundCount || 0) -
              Number(a.foundCount || 0);

            if (foundDifference !== 0) {
              return foundDifference;
            }

            const totalDifference =
              Number(a.total) -
              Number(b.total);

            if (totalDifference !== 0) {
              return totalDifference;
            }

            return (
              Number(a.marketCount || 0) -
              Number(b.marketCount || 0)
            );
          }
        )[0]
      : null;

  const otherMarketComparisons =
    Object.entries(singleMarketData || {})
      .map(([market, plan]) => {
        const items =
          plan?.cheapest_items ||
          plan?.items ||
          [];

        const total =
          Number(
            plan?.total ??
            (Array.isArray(items)
              ? items.reduce(
                  (sum, item) =>
                    sum + Number(item?.price || 0),
                  0
                )
              : 0)
          );

        return {
          market,
          plan,
          items:
            Array.isArray(items)
              ? items
              : [],
          total,
          foundCount: getPlanFoundCount(plan),
          missingItems: getPlanMissingItems(plan),
        };
      })
      .filter(
        (entry) =>
          entry.foundCount > 0 &&
          Number.isFinite(entry.total)
      )
      .sort((a, b) => {
        const foundDifference =
          b.foundCount - a.foundCount;

        if (foundDifference !== 0) {
          return foundDifference;
        }

        return a.total - b.total;
      });

  const activeShoppingPlan =
    effectiveShoppingPriority === 'cheapest' &&
    realCheapestPlan
      ? {
          ...realCheapestPlan,
          type: 'cheapest',
          label: 'En Ucuz',
          icon: '⚡',
        }
      : bestSinglePlan
        ? {
            type: 'single',
            label: 'En Pratik',
            icon: '🏪',
            total:
              shoppingMode === 'online'
                ? bestSinglePlan.online_total != null
                  ? Number(bestSinglePlan.online_total)
                  : Number(bestSinglePlan.total)
                : Number(bestSinglePlan.total),
            markets: bestSinglePlan?.market
              ? [bestSinglePlan.market]
              : [],
            marketCount: 1,
          }
        : null;

  const activeSaving =
    activeShoppingPlan &&
    Number.isFinite(singleCandidateTotal)
      ? Math.max(
          0,
          Number(singleCandidateTotal) -
            Number(activeShoppingPlan.total)
        )
      : 0;

  const activeSavingPercent =
    activeSaving > 0 &&
    singlePlanTotal > 0
      ? (
          (activeSaving /
            singlePlanTotal) *
          100
        )
      : 0;

  // NETSEPET COMPACT DECISION UX V1
  // Gerçek bir alternatif yoksa kullanıcıya seçim yaptırma.
  const hasShoppingAlternatives =
    hasTwoMarketSaving ||
    hasMixedSaving;

  // Ayrı tasarruf kartını yalnızca gerçekten
  // tasarruf edilen bir plan seçildiyse göster.
  const shouldShowSavingSummary =
    hasShoppingAlternatives &&
    activeSaving > 0.01;

  // ====================================================
  // NETSEPET PLAN SADELESTIRME
  // Aynı veya anlamsız derecede yakın planları gizler.
  // Backend karar eşikleri kullanılır.
  // ====================================================

  const decisionRules =
    shoppingRecommendation?.decision_rules ||
    {};

  const extraMarketMinSavingsTL =
    Number(
      decisionRules?.extra_market_min_savings_tl ??
        25
    );

  const extraMarketMinSavingsPercent =
    Number(
      decisionRules?.extra_market_min_savings_percent ??
        2
    );

  const isMeaningfulSaving = (
    oldTotal,
    newTotal
  ) => {
    const oldValue = Number(oldTotal);
    const newValue = Number(newTotal);

    if (
      !Number.isFinite(oldValue) ||
      !Number.isFinite(newValue) ||
      oldValue <= 0 ||
      newValue >= oldValue
    ) {
      return false;
    }

    const saving =
      oldValue - newValue;

    const savingPercent =
      (saving / oldValue) * 100;

    return (
      saving >=
        extraMarketMinSavingsTL &&
      savingPercent >=
        extraMarketMinSavingsPercent
    );
  };

  // ====================================================
  // NETSEPET PLAN GÖRÜNÜRLÜĞÜ V2
  // ====================================================
  // Kullanıcı adına "bu tasarrufa değmez" kararı verme.
  // Backend hangi planları döndürüyorsa onları göster.
  //
  // 1 Sipariş / Market -> bestSinglePlan
  // En fazla 2         -> bestTwoPlan
  // Fark etmez         -> mixedPlan
  // ====================================================

  const twoPlanMarketNames = Array.from(
    new Set(
      (
        bestTwoPlan?.markets ||
        bestTwoPlan?.used_markets ||
        bestTwoPlan?.used_stores?.map(
          (store) => store?.market
        ) ||
        []
      ).filter(Boolean)
    )
  );

  const showTwoPlan =
    Boolean(bestTwoPlan) &&
    (
      shoppingMode !== 'online' ||
      twoPlanMarketNames.length >= 2
    );

  const mixedComparisonBase =
    showTwoPlan && bestTwoPlan
      ? bestTwoPlan?.total
      : bestSinglePlan?.total;

  // PREMIUM UI V10
  // "En Ucuz" kartını yalnızca ekrandaki diğer planlardan
  // gerçekten farklı bir plan gösteriyorsa ayrıca göster.
  //
  // realCheapestPlan single ise -> zaten En Pratik kartında var.
  // realCheapestPlan two ise    -> 2 Market / 2 Sipariş kartında var.
  // realCheapestPlan mixed ise  -> ayrı ve anlamlı bir üçüncü plan.
  const showCheapestPlan =
    Boolean(realCheapestPlan) &&
    (
      realCheapestPlan.type === 'mixed' ||
      (
        realCheapestPlan.type === 'two' &&
        !showTwoPlan
      )
    );

  const showMixedPlan =
  Boolean(realCheapestPlan);

  const visiblePlanCount =
    1 +
    (showTwoPlan ? 1 : 0) +
    (showCheapestPlan ? 1 : 0);

  // ====================================================
  // İSTENEN ÜRÜNLER
  // ====================================================

  const requestedItems =
    useMemo(() => {
      const items = [];

      Object.values(
        singleMarketData
      ).forEach((market) => {
        (
          market?.items || []
        ).forEach((item) => {
          const requestedName =
            item?.item ||
            item?.item_name ||
            item?.original_item ||
            item?.requested_item;

          if (
            requestedName &&
            !items.includes(
              requestedName
            )
          ) {
            items.push(
              requestedName
            );
          }
        });
      });

      return items;
    }, [singleMarketData]);

  // ====================================================
  // MARKETTE ÜRÜN BUL
  // ====================================================

  const getItemData = (
    itemName,
    marketName
  ) => {
    const market =
      singleMarketData[
        marketName
      ];

    if (
      !market ||
      !Array.isArray(
        market.items
      )
    ) {
      return {
        options: [],
        alternatives: [],
      };
    }

    const found =
      market.items.find(
        (item) => {
          const requestedName =
            item?.item ||
            item?.item_name ||
            item?.original_item ||
            item?.requested_item;

          return (
            toTrLower(
              requestedName
            ) ===
            toTrLower(
              itemName
            )
          );
        }
      );

    return {
      options:
        found?.options ||
        [],

      alternatives:
        found?.alternatives ||
        [],
    };
  };

  // ====================================================
  // FRONTEND FİLTRE
  // ====================================================

  const getFilteredProducts = (
    itemName,
    products
  ) => {
    const currentBrand =
      selectedBrands[
        itemName
      ] || 'HEPSİ';

    const currentSize =
      selectedSizes[
        itemName
      ] || 'HEPSİ';

    return [
      ...products,
    ]
      .filter((product) => {
        const brand =
          product?.brand ||
          extractBrand(
            productNameOrName(
              product
            )
          );

        const size =
          extractSize(
            product
          );

        const brandMatch =
          currentBrand ===
            'HEPSİ' ||
          toTrLower(
            brand
          ) ===
            toTrLower(
              currentBrand
            );

        const sizeMatch =
          currentSize ===
            'HEPSİ' ||
          normalizeSizeForCompare(
            size
          ) ===
            normalizeSizeForCompare(
              currentSize
            );

        return (
          brandMatch &&
          sizeMatch
        );
      })
      .sort(
        (a, b) =>
          Number(
            a.price || 0
          ) -
          Number(
            b.price || 0
          )
      );
  };

  // ====================================================
  // ÜRÜN SEÇME
  // ====================================================

  const handleSelect = (
    itemName,
    product,
    marketName
  ) => {
    setSelectedProducts(
      (prev) => {
        const existing =
          prev[itemName];

        const existingKey =
          existing?.product_id ||
          existing?.id;

        const productKey =
          product?.product_id ||
          product?.id;

        if (
          existing &&
          existingKey &&
          productKey &&
          existingKey ===
            productKey &&
          existing.market ===
            marketName
        ) {
          const copy = {
            ...prev,
          };

          delete copy[
            itemName
          ];

          return copy;
        }

        return {
          ...prev,

          [itemName]: {
            ...product,

            market:
              marketName,

            quantity:
              existing?.quantity ||
              1,
          },
        };
      }
    );

    setOpenItems(
      (prev) => ({
        ...prev,
        [itemName]: false,
      })
    );
  };

  // ====================================================
  // MİKTAR
  // ====================================================

  const handleQuantityChange = (
    itemName,
    delta
  ) => {
    setSelectedProducts(
      (prev) => {
        const existing =
          prev[itemName];

        if (!existing) {
          return prev;
        }

        const newQuantity =
          (
            existing.quantity ||
            1
          ) + delta;

        if (
          newQuantity <= 0
        ) {
          const copy = {
            ...prev,
          };

          delete copy[
            itemName
          ];

          return copy;
        }

        return {
          ...prev,

          [itemName]: {
            ...existing,

            quantity:
              newQuantity,
          },
        };
      }
    );
  };

  // ====================================================
  // KARMA SEPET
  // ====================================================

  const handleAutoSelectKarmaBasket =
    () => {




      // Seçili marketlerin tüm kombinasyonlarını dene.
      // Bilinen teslimat ücretleri hesaba katılır.
      // Bilinmeyen teslimat ücretleri 0 sayılmaz;
      // yalnızca karşılaştırma skoruna eklenmez ve
      // kullanıcıya ayrıca "bilinmiyor" diye gösterilir.
      const combinations = [];
      const totalMasks =
        1 << selectedMarkets.length;

      for (
        let mask = 1;
        mask < totalMasks;
        mask++
      ) {
        const combination = [];

        selectedMarkets.forEach(
          (marketName, index) => {
            if (mask & (1 << index)) {
              combination.push(
                marketName
              );
            }
          }
        );

        combinations.push(
          combination
        );
      }

      let bestBasket = null;

      combinations.forEach(
        (allowedMarkets) => {
          const basket = {};
          const usedMarkets =
            new Set();
          let productTotal = 0;
          let valid = true;

          requestedItems.forEach(
            (itemName) => {
              if (!valid) {
                return;
              }

              const candidates = [];

              allowedMarkets.forEach(
                (marketName) => {
                  const itemData =
                    getItemData(
                      itemName,
                      marketName
                    );

                  const products =
                    itemData.options ||
                    [];

                  if (
                    products.length ===
                    0
                  ) {
                    return;
                  }

                  const cheapest =
                    [...products].sort(
                      (a, b) =>
                        Number(
                          a.price || 0
                        ) -
                        Number(
                          b.price || 0
                        )
                    )[0];

                  candidates.push({
                    ...cheapest,
                    market:
                      marketName,
                  });
                }
              );

              if (
                candidates.length ===
                0
              ) {
                valid = false;
                return;
              }

              candidates.sort(
                (a, b) =>
                  Number(
                    a.price || 0
                  ) -
                  Number(
                    b.price || 0
                  )
              );

              const cheapest =
                candidates[0];

              const quantity =
                selectedProducts[
                  itemName
                ]?.quantity || 1;

              basket[itemName] = {
                ...cheapest,
                quantity,
              };

              productTotal +=
                Number(
                  cheapest.price || 0
                ) * quantity;

              usedMarkets.add(
                cheapest.market
              );
            }
          );

          if (!valid) {
            return;
          }

          const usedMarketList =
            Array.from(
              usedMarkets
            );

          const knownDeliveryTotal =
            usedMarketList.reduce(
              (sum, marketName) => {
                const fee =
                  deliveryFees[
                    marketName
                  ];

                if (
                  fee === '' ||
                  fee === null ||
                  fee === undefined
                ) {
                  return sum;
                }

                return (
                  sum +
                  Number(fee || 0)
                );
              },
              0
            );

          const unknownDeliveryMarkets =
            usedMarketList.filter(
              (marketName) =>
                deliveryFees[
                  marketName
                ] === '' ||
                deliveryFees[
                  marketName
                ] === null ||
                deliveryFees[
                  marketName
                ] === undefined
            );

          const comparisonTotal =
            productTotal +
            knownDeliveryTotal;

          if (
            !bestBasket ||
            comparisonTotal <
              bestBasket.comparisonTotal
          ) {
            bestBasket = {
              basket,
              comparisonTotal,
              productTotal,
              knownDeliveryTotal,
              unknownDeliveryMarkets,
            };
          }
        }
      );

      if (!bestBasket) {
        alert(
          'Seçtiğin marketlerde tüm ürünleri tamamlayan bir sepet bulunamadı.'
        );
        return;
      }

      setSelectedProducts(
        bestBasket.basket
      );

      const closedItems = {};

      requestedItems.forEach(
        (itemName) => {
          closedItems[itemName] =
            false;
        }
      );

      setOpenItems(
        closedItems
      );
    };

  // ====================================================
  // TOPLAMLAR
  // ====================================================

  const selectedItems =
    Object.values(
      selectedProducts
    );

  const selectedTotal =
    selectedItems.reduce(
      (sum, product) =>
        sum +
        Number(
          product.price || 0
        ) *
          (
            product.quantity ||
            1
          ),
      0
    );

  const usedMarkets = [
    ...new Set(
      selectedItems
        .map(
          (product) =>
            product.market
        )
        .filter(Boolean)
    ),
  ];

  const knownDeliveryTotal =
    usedMarkets.reduce(
      (sum, marketName) => {
        const fee =
          deliveryFees[
            marketName
          ];

        if (
          fee === '' ||
          fee === null ||
          fee === undefined
        ) {
          return sum;
        }

        return (
          sum +
          Number(fee || 0)
        );
      },
      0
    );

  const unknownDeliveryMarkets =
    usedMarkets.filter(
      (marketName) =>
        deliveryFees[
          marketName
        ] === '' ||
        deliveryFees[
          marketName
        ] === null ||
        deliveryFees[
          marketName
        ] === undefined
    );

  const selectedGrandTotal =
    selectedTotal +
    knownDeliveryTotal;

  const singleMarketTotals =
    selectedMarkets
      .map((marketName) => {
        const market =
          singleMarketData[
            marketName
          ] || {};

        return {
          name:
            marketName,

          total:
            Number(
              market.total ||
              0
            ) +
            (
              deliveryFees[
                marketName
              ] === '' ||
              deliveryFees[
                marketName
              ] === null ||
              deliveryFees[
                marketName
              ] === undefined
                ? 0
                : Number(
                    deliveryFees[
                      marketName
                    ] || 0
                  )
            ),

          deliveryKnown:
            !(
              deliveryFees[
                marketName
              ] === '' ||
              deliveryFees[
                marketName
              ] === null ||
              deliveryFees[
                marketName
              ] === undefined
            ),

          isComplete:
            market.complete ===
            true,
        };
      })
      .filter(
        (market) =>
          market.isComplete
      )
      .sort(
        (a, b) =>
          a.total -
          b.total
      );

  const cheapestSingle =
    singleMarketTotals[0];

  const savings =
    cheapestSingle &&
    cheapestSingle.deliveryKnown &&
    unknownDeliveryMarkets.length === 0 &&
    selectedGrandTotal > 0 &&
    cheapestSingle.total >
      selectedGrandTotal
      ? cheapestSingle.total -
        selectedGrandTotal
      : 0;

  // ====================================================
  // AÇ / KAPAT
  // ====================================================

  const toggleItem = (
    itemName
  ) => {
    setOpenItems(
      (prev) => ({
        ...prev,

        [itemName]:
          prev[itemName] ===
          false
            ? true
            : false,
      })
    );
  };

  // ====================================================
  // UI
  // ====================================================

  return (
    <main className="min-h-screen bg-[#f6f7f5] dark:bg-slate-950 text-slate-900 dark:text-slate-100 pb-24 text-xs font-sans transition-colors">

      {/* =============================================== */}
      {/* HEADER */}
      {/* =============================================== */}

      <header className="bg-white/90 dark:bg-slate-950/90 backdrop-blur-xl border-b border-slate-200/80 dark:border-slate-800 sticky top-0 z-30">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-3.5 sm:py-4 flex justify-between items-center">

          <div className="flex items-center">
            <Image
              src="/netsepet-logo.png"
              alt="netSepet"
              width={226}
              height={64}
              priority
              className="h-8 sm:h-10 w-auto object-contain"
            />
          </div>



        </div>
      </header>

      {/* V31A — netSepet premium tema zemini */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-0 top-[56px] h-[400px] sm:top-[60px] sm:h-[485px] overflow-hidden"
      >
        {/* Ana koyu yeşil / petrol atmosfer */}
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_52%_12%,rgba(52,211,153,0.16),transparent_24%),radial-gradient(circle_at_88%_30%,rgba(153,246,228,0.10),transparent_27%),linear-gradient(125deg,#022c27_0%,#064e43_43%,#155e57_72%,#eef3ef_100%)]" />

        {/* Alt tarafa yumuşak geçiş */}
        <div className="absolute inset-x-0 bottom-0 h-[220px] bg-[linear-gradient(to_bottom,transparent_0%,rgba(246,247,245,0.28)_32%,rgba(246,247,245,0.78)_70%,#f6f7f5_100%)]" />

        {/* Çok hafif marka ışıkları */}
        <div className="absolute -top-20 left-[10%] h-64 w-64 rounded-full bg-emerald-300/10 blur-3xl" />
        <div className="absolute top-10 right-[13%] h-72 w-72 rounded-full bg-teal-200/10 blur-3xl" />
        <div className="absolute top-40 left-[48%] h-48 w-48 rounded-full bg-emerald-100/10 blur-3xl" />

        {/* Çok ince ışık çizgisi */}
        <div className="absolute inset-x-[12%] top-0 h-px bg-gradient-to-r from-transparent via-emerald-200/25 to-transparent" />
      </div>

      <div
        className={`relative z-10 max-w-[1380px] mx-auto px-3 sm:px-6 lg:px-8 mt-4 sm:mt-6 ${
          data
            ? 'lg:grid lg:grid-cols-[minmax(390px,0.88fr)_minmax(0,1.12fr)] lg:gap-5 lg:items-start'
            : 'space-y-6'
        }`}
      >

        {/* ============================================= */}
        {/* ARAMA */}
        {/* ============================================= */}

        <section className={`${
          data
            ? 'w-full min-w-0 self-start space-y-5'
            : 'w-full max-w-[980px] mx-auto space-y-5'
        }`}>

          {/* V21 — KISA ÜRÜN TANITIMI */}
          <div
            className={`pb-1 ${
              data
                ? 'max-w-2xl'
                : 'max-w-3xl mx-auto text-center pt-3 sm:pt-5 pb-3'
            }`}
          >
            <div
              className={`font-semibold tracking-[-0.03em] ${
                data
                  ? 'text-[17px] text-white'
                  : 'text-[28px] sm:text-[36px] leading-[1.08] text-white'
              }`}
            >
              Düşünme, netSepet’le.
            </div>

            <p
              className={`leading-relaxed ${
                data
                  ? 'mt-1 text-[11.5px] text-emerald-50/75'
                  : 'mt-2 text-[12px] sm:text-[13px] text-emerald-50/75'
              }`}
            >
              Alışveriş listeni yaz, en uygun sepeti oluşturalım.
            </p>
          </div>

          <div className="rounded-[20px] sm:rounded-[24px] border border-white/70 bg-white/95 backdrop-blur-xl p-3.5 sm:p-5 shadow-[0_18px_42px_rgba(2,44,39,0.11)] sm:shadow-[0_22px_55px_rgba(2,44,39,0.13)] ring-1 ring-slate-900/[0.02] space-y-4 sm:space-y-5">

            <div>
              <label className="block font-semibold text-[13px] tracking-tight text-slate-900">
                Sepetinde neler var?
              </label>

              <p className="mt-1 text-[10.5px] text-slate-400">
                Ürünleri virgülle ayırarak veya yan yana yazarak ekleyebilirsin.
              </p>
            </div>

          {/* =========================================== */}
          {/* AKILLI ARAMA TEXTAREA */}
          {/* =========================================== */}

          <div className="relative">

            <textarea
              rows={1}
              value={searchInput}
              onChange={(e) => {
                setSearchInput(
                  e.target.value
                );

                if (
                  smartProduct
                ) {
                  setSmartProduct(
                    null
                  );
                }
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault();

                  const activePart = String(
                    searchInput || ''
                  ).trim();

                  if (!activePart) {
                    return;
                  }

                  // Enter = genel ürün / en uygununu bul
                  handleGenericBasketItemClick();
                }
              }}
              onFocus={() => {
                setIsSuggestionOpen(true);
              }}
              onBlur={() => {
                // Öneri butonunun click olayının önce
                // çalışabilmesi için çok kısa bekletiyoruz.
                setTimeout(() => {
                  setIsSuggestionOpen(false);
                }, 150);
              }}
              placeholder="Ne almak istiyorsun? Örn. süt, yoğurt, 1 kg kıyma..."
              className="w-full min-h-[52px] border border-slate-200 dark:border-slate-800 rounded-2xl px-4 py-3.5 text-[14px] leading-relaxed outline-none focus:border-emerald-500 focus:ring-4 focus:ring-emerald-500/10 resize-none bg-white dark:bg-slate-950 text-slate-900 dark:text-slate-100 placeholder:text-slate-400 transition"
            />

            {/* ARANIYOR */}

            {smartSuggestionLoading && (
              <div className="absolute right-2 top-2 text-[10px] text-slate-400 bg-white/90 dark:bg-slate-800/90 px-2 py-1 rounded-md">
                🔎 Aranıyor...
              </div>
            )}

            {/* ÜRÜN ÖNERİLERİ */}

            {isSuggestionOpen &&
              smartSuggestions.length >
                0 && (
              <div className="absolute left-0 right-0 top-full mt-1 bg-white dark:bg-slate-800 border border-slate-200/80 dark:border-slate-800 rounded-xl shadow-xl z-50 overflow-y-auto max-h-[360px]">

                <div className="px-3 py-2 text-[10px] font-bold text-slate-400 uppercase tracking-wide border-b border-slate-100 dark:border-slate-700">
                  Ürün önerileri
                </div>

                {/* GENEL ÜRÜN / MARKA SERBEST */}
                {String(
                  searchInput || ''
                )
                  .split(/[\n,;]+/)
                  .pop()
                  ?.trim() && (
                  <button
                    type="button"
                    onMouseDown={(e) =>
                      e.preventDefault()
                    }
                    onClick={
                      handleGenericBasketItemClick
                    }
                    className="w-full flex items-center gap-3 px-3 py-3 text-left bg-blue-50/80 dark:bg-blue-950/30 hover:bg-blue-100 dark:hover:bg-blue-950/50 border-b border-blue-100 dark:border-blue-900 transition"
                  >
                    <div className="w-9 h-9 rounded-xl bg-blue-600 text-white flex items-center justify-center font-bold shrink-0">
                      ✦
                    </div>

                    <div className="min-w-0 flex-1">
                      <div className="text-[11px] font-bold text-blue-600 dark:text-blue-400">
                        EN UYGUNUNU BUL
                      </div>

                      <div className="font-semibold text-sm text-slate-900 dark:text-white truncate">
                        {String(
                          searchInput || ''
                        )
                          .split(/[\n,;]+/)
                          .pop()
                          ?.trim()}
                      </div>

                      <div className="text-[10px] text-slate-500 dark:text-slate-400 mt-0.5">
                        Marka fark etmez · uygun gerçek ürünü netSepet seçsin
                      </div>
                    </div>

                    <span className="text-blue-600 text-lg font-bold">
                      +
                    </span>
                  </button>
                )}

                <div className="px-3 py-1.5 text-[10px] font-bold text-slate-400 uppercase tracking-wide bg-slate-50 dark:bg-slate-900/50">
                  Ya da net ürünü seç
                </div>

                {smartSuggestions.map(
                  (
                    product,
                    index
                  ) => (
                    <button
                      key={
                        product.name ||
                        index
                      }
                      type="button"
                      onClick={() =>
                        handleBasketSuggestionClick(
                          product
                        )
                      }
                      className="w-full flex items-center justify-between px-3 py-2.5 text-left hover:bg-emerald-50 dark:hover:bg-emerald-950/40 border-b last:border-b-0 border-slate-100 dark:border-slate-700 transition"
                    >

                      <div className="flex items-center gap-3 min-w-0 flex-1">

                        {product?.image ? (
                          <div className="w-12 h-12 shrink-0 rounded-xl border border-slate-200 dark:border-slate-700 bg-white overflow-hidden flex items-center justify-center">
                            <img
                              src={product.image}
                              alt={product.name}
                              className="w-full h-full object-contain p-1"
                              loading="lazy"
                            />
                          </div>
                        ) : (
                          <div className="w-12 h-12 shrink-0 rounded-xl bg-slate-100 dark:bg-slate-700 flex items-center justify-center text-lg">
                            🛒
                          </div>
                        )}

                        <div className="min-w-0 flex-1">
                          <div className="font-semibold text-xs text-slate-800 dark:text-slate-100">
                            {product.name}
                          </div>

                          <div className="text-[10px] text-slate-400 mt-0.5">
                            {product?.market
                              ? product.market
                              : product.markets?.length > 0
                                ? `${product.markets.length} markette bulundu`
                                : 'Net ürün'}
                          </div>
                        </div>

                      </div>

                      <span className="text-emerald-600 dark:text-emerald-400 font-bold shrink-0 ml-2">
                        ›
                      </span>

                    </button>
                  )
                )}

              </div>
            )}

          </div>


          {/* =========================================== */}
          {/* NETSEPET SEPET KARTLARI V1 */}
          {/* =========================================== */}

          {committedBasketItems.length > 0 && (
            <div className="mt-5 space-y-3">

              <div className="flex items-end justify-between px-0.5">

                <div>
                  <div className="text-[10px] font-bold text-slate-400 uppercase tracking-[0.16em]">
                    Sepetim
                  </div>

                  <div className="mt-0.5 text-sm font-bold text-slate-900 dark:text-white">
                    {committedBasketItems.length} ürün
                  </div>
                </div>

                <div className="text-[10px] text-slate-400">
                  Ürün eklemeye devam edebilirsin
                </div>

              </div>

              <div className="space-y-2">

                {committedBasketItems.map(
                  (
                    basketEntry,
                    basketIndex
                  ) => {

                    const basketItem =
                      basketEntry?.name || '';

                    const itemKey =
                      normalizeBasketKey(
                        basketItem
                      );

                    const isFixedProduct =
                      basketEntry?.mode ===
                      'fixed';

                    return (
                      <div
                        key={basketEntry?.id || `${itemKey}-${basketIndex}`}
                        className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950 p-3 sm:p-3.5 shadow-sm"
                      >

                        {/* ÜST SATIR: görsel + ürün bilgisi + sil */}
                        <div className="flex items-start gap-2.5">

                          {isFixedProduct &&
                          basketEntry?.image ? (
                            <div className="w-11 h-11 sm:w-12 sm:h-12 rounded-xl border border-slate-200 dark:border-slate-700 bg-white overflow-hidden flex items-center justify-center shrink-0">
                              <img
                                src={basketEntry.image}
                                alt={basketItem}
                                className="w-full h-full object-contain p-1"
                                loading="lazy"
                              />
                            </div>
                          ) : (
                            <div
                              className={`w-11 h-11 sm:w-10 sm:h-10 rounded-xl flex items-center justify-center shrink-0 font-bold ${
                                isFixedProduct
                                  ? 'bg-emerald-50 text-emerald-600 dark:bg-emerald-950/40 dark:text-emerald-400'
                                  : 'bg-blue-50 text-blue-600 dark:bg-blue-950/40 dark:text-blue-400'
                              }`}
                            >
                              {isFixedProduct
                                ? '✓'
                                : '✦'}
                            </div>
                          )}

                          <div className="min-w-0 flex-1">

                            <div className="font-bold text-[12px] sm:text-[13px] leading-snug text-slate-900 dark:text-white break-words">
                              {basketItem}
                            </div>

                            {isFixedProduct ? (
                              <div className="mt-1 flex items-center gap-1.5 text-[9px] sm:text-[10px] font-semibold text-emerald-600 dark:text-emerald-400">
                                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 shrink-0" />
                                <span>Net ürün · sabit</span>
                              </div>
                            ) : (
                              <div className="mt-1 flex items-center gap-1.5 text-[9px] sm:text-[10px] font-semibold text-blue-600 dark:text-blue-400">
                                <span className="w-1.5 h-1.5 rounded-full bg-blue-500 shrink-0" />
                                <span>En uygun marka seçilecek</span>
                              </div>
                            )}

                          </div>

                          <button
                            type="button"
                            onClick={() =>
                              handleRemoveBasketItem(
                                basketIndex
                              )
                            }
                            className="shrink-0 px-1 py-0.5 text-[10px] sm:text-[11px] font-semibold text-slate-400 hover:text-red-500 transition"
                          >
                            Sil
                          </button>

                        </div>

                        {/* ALT SATIR: adet + değiştir */}
                        <div className="mt-3 flex items-center gap-2 sm:pl-[58px]">

                          <div className="flex flex-1 sm:flex-none items-center rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 overflow-hidden">

                            <button
                              type="button"
                              onClick={() =>
                                handleBasketQuantityChange(
                                  basketIndex,
                                  -1
                                )
                              }
                              disabled={
                                Number(
                                  basketEntry?.quantity || 1
                                ) <= 1
                              }
                              className="w-9 h-8 flex items-center justify-center text-[13px] font-black text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 disabled:opacity-30 disabled:cursor-not-allowed transition"
                              aria-label="Adedi azalt"
                            >
                              −
                            </button>

                            <div className="flex-1 sm:flex-none sm:min-w-10 px-2 text-center text-[11px] font-black text-slate-900 dark:text-white">
                              ×{Math.max(
                                1,
                                Number(
                                  basketEntry?.quantity || 1
                                )
                              )}
                            </div>

                            <button
                              type="button"
                              onClick={() =>
                                handleBasketQuantityChange(
                                  basketIndex,
                                  1
                                )
                              }
                              className="w-9 h-8 flex items-center justify-center text-[13px] font-black text-emerald-600 hover:bg-emerald-50 dark:hover:bg-emerald-950/30 transition"
                              aria-label="Adedi artır"
                            >
                              +
                            </button>

                          </div>

                          <button
                            type="button"
                            onClick={() =>
                              handleEditBasketItem(
                                basketIndex
                              )
                            }
                            className="shrink-0 px-3.5 h-8 rounded-lg border border-slate-200 dark:border-slate-700 text-[10px] sm:text-[11px] font-bold text-slate-600 dark:text-slate-300 hover:border-emerald-400 hover:text-emerald-600 transition"
                          >
                            Değiştir
                          </button>

                        </div>

                      </div>
                    );
                  }
                )}

              </div>

            </div>
          )}

          {/* =========================================== */}
          {/* PREMIUM UI V14 — SADE AKIŞ */}
          {/* Kanal / market sayısı / mesafe ana formdan kaldırıldı */}
          {/* =========================================== */}

          {/* =========================================== */}
          {/* KONUM */}
          {/* =========================================== */}

          {shoppingMode === 'store' && (
            <div className="mt-1 pt-4 border-t border-slate-100 dark:border-slate-800">
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={handleUseLocation}
                  disabled={locationStatus === 'loading'}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-[11px] font-semibold text-emerald-700 transition hover:bg-emerald-100 disabled:opacity-60 dark:border-emerald-900/50 dark:bg-emerald-950/30 dark:text-emerald-300"
                >
                  📍
                  {locationStatus === 'loading'
                    ? 'Konum alınıyor...'
                    : userLocation
                      ? 'Konum alındı'
                      : 'Konumumu kullan'}
                </button>

                {userLocation && (
                  <span className="text-[10.5px] font-medium text-emerald-600 dark:text-emerald-400">
                    ✓ Yakındaki şubeler kullanılacak
                  </span>
                )}

                {locationStatus === 'denied' && (
                  <span className="text-[10.5px] font-medium text-amber-600">
                    Konum izni kapalı
                  </span>
                )}
              </div>
            </div>
          )}

          {/* =========================================== */}
          {/* LİSTE KAYDET + KARŞILAŞTIR */}
          {/* =========================================== */}

          <div className={`mt-1 pt-4 border-t border-slate-100 dark:border-slate-800 flex gap-4 ${
            data
              ? 'flex-col'
              : 'flex-col sm:flex-row sm:items-end sm:justify-between'
          }`}>

            <div>
              <div className="text-[10px] font-medium text-slate-400 dark:text-slate-500 mb-1.5">
                Bu listeyi kaydet
              </div>

              <div className="flex items-center gap-1.5">

              <input
                type="text"
                placeholder="Listeye isim ver"
                value={
                  newListName
                }
                onChange={(e) =>
                  setNewListName(
                    e.target.value
                  )
                }
                className={`${data ? 'flex-1 min-w-0' : 'w-36 sm:w-44'} border border-slate-200 dark:border-slate-800 rounded-lg px-3 py-2 text-[11px] bg-white dark:bg-slate-950 outline-none focus:border-emerald-500 transition`}
              />

              <button
                type="button"
                onClick={
                  handleSaveCurrentList
                }
                className="bg-white hover:bg-slate-50 dark:bg-slate-900 dark:hover:bg-slate-800 px-3 py-2 rounded-lg text-[10.5px] font-semibold text-slate-500 dark:text-slate-400 border border-slate-200 dark:border-slate-800 transition"
              >
                Listeyi Kaydet
              </button>

              </div>
            </div>

            <button
              type="button"
              onClick={
                handleOptimize
              }
              disabled={
                loading
              }
              className={`${data ? 'w-full' : 'w-full sm:w-auto sm:min-w-[230px]'} bg-emerald-600 hover:bg-emerald-700 active:scale-[0.99] disabled:bg-emerald-300 text-white font-semibold text-[12px] px-7 py-3.5 rounded-xl shadow-[0_1px_2px_rgba(15,23,42,0.08)] transition-all`}
            >
              {loading
                ? 'Marketler Taranıyor...'
                : 'Karşılaştırmaya Devam Et →'}
            </button>

          </div>

          </div>

        </section>

        {/* ============================================= */}
        {/* SONUÇLAR */}
        {/* ============================================= */}



        {priceDataUnavailable && !loading && (
          <div className="w-full rounded-2xl border border-amber-200 bg-amber-50 px-5 py-6 text-center dark:border-amber-900/50 dark:bg-amber-950/20">
            <div className="mb-2 text-2xl">⚠️</div>

            <h3 className="text-sm font-semibold text-slate-800 dark:text-slate-100">
              Fiyat verileri şu anda kullanılamıyor
            </h3>

            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              Market fiyatı servisine şu anda erişilemiyor.
              Lütfen biraz sonra tekrar deneyin.
            </p>
          </div>
        )}

        {data && (
          <div className="min-w-0 space-y-5 lg:contents">

            {/* =========================================== */}
            {/* NETSEPET AKILLI KARAR KARTLARI */}
            {/* =========================================== */}

            {shoppingRecommendation && (
              <section className="space-y-3 rounded-[20px] sm:rounded-[24px] border border-white/70 bg-white/95 backdrop-blur-xl p-3 sm:p-5 shadow-[0_18px_42px_rgba(2,44,39,0.11)] sm:shadow-[0_22px_55px_rgba(2,44,39,0.13)] ring-1 ring-slate-900/[0.02] lg:col-start-2 lg:row-start-1">

                {/* ======================================= */}
                {/* ALIŞVERİŞ MODU */}
                {/* ======================================= */}



                {shouldShowSavingSummary && activeShoppingPlan && (
                  <div className="rounded-xl border border-emerald-200/80 dark:border-emerald-900 bg-emerald-50/40 dark:bg-emerald-950/15 p-4 shadow-[0_1px_2px_rgba(15,23,42,0.03)]">

                    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">

                      <div>

                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="text-lg">
                            💰
                          </span>

                          <span className="font-black text-sm">
                            Tasarruf Özeti
                          </span>

                          <span className="text-[9px] font-black bg-slate-100 dark:bg-slate-700 px-2 py-1 rounded-xl">
                            {activeShoppingPlan.icon}{' '}
                            {activeShoppingPlan.label}
                          </span>
                        </div>

                        <div className="mt-3 flex gap-1.5 flex-wrap">
                          {activeShoppingPlan.markets.map(
                            (marketName) => (
                              <span
                                key={marketName}
                                className="border border-slate-200/80 dark:border-slate-800 rounded-lg px-2 py-1 text-[10px] font-bold"
                              >
                                🏪 {marketName}
                              </span>
                            )
                          )}
                        </div>

                        {activeSaving > 0 ? (
                          <div className="mt-3 text-[11px] text-slate-600 dark:text-slate-300">
                            Tek markete göre{' '}
                            <span className="font-black text-emerald-600 dark:text-emerald-400">
                              {money(
                                activeSaving
                              )}{' '}
                              TL
                            </span>{' '}
                            tasarruf ediyorsun.
                          </div>
                        ) : (
                          <div className="mt-3 text-[11px] text-slate-500">
                            Seçilen plan tek market seçeneğiyle aynı toplamda.
                          </div>
                        )}

                      </div>

                      <div className="sm:text-right">

                        <div className="text-[10px] text-slate-500">
                          Plan toplamı
                        </div>

                        <div className="text-2xl font-black">
                          {money(
                            activeShoppingPlan.total
                          )}{' '}
                          TL
                        </div>

                        {activeSaving > 0 && (
                          <div className="mt-1 inline-block bg-emerald-100 dark:bg-emerald-950 text-emerald-700 dark:text-emerald-300 px-2 py-1 rounded-lg text-[10px] font-black">
                            ↓ %{activeSavingPercent.toFixed(
                              1
                            )} ·{' '}
                            {money(activeSaving)} TL
                            kazanç
                          </div>
                        )}

                        <div className="mt-1 text-[9px] text-slate-400">
                          {
                            activeShoppingPlan.marketCount
                          }{' '}
                          market
                        </div>

                      </div>

                    </div>

                  </div>
                )}

                <div className="hidden rounded-2xl border border-emerald-300 dark:border-emerald-800 bg-emerald-50 dark:bg-emerald-950/40 p-4 shadow-sm">

                  <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">

                    <div>
                      <div className="flex items-center gap-2 flex-wrap">

                        <span className="text-lg">
                          🧠
                        </span>

                        <span className="font-black text-sm">
                          netSepet Önerisi
                        </span>

                        <span className="text-[9px] bg-emerald-600 text-white font-black px-2 py-0.5 rounded-xl">
                          EN MANTIKLI
                        </span>

                      </div>

                      <div className="mt-2 text-lg font-black text-emerald-700 dark:text-emerald-300">
                        {
                          shoppingRecommendation.title
                        }
                      </div>

                      <p className="mt-1 text-[11px] text-slate-600 dark:text-slate-300">
                        {
                          shoppingRecommendation.message
                        }
                      </p>

                      <div className="mt-2 flex gap-1 flex-wrap">
                        {(
                          shoppingRecommendation.recommended_markets ||
                          []
                        ).map(
                          (marketName) => (
                            <span
                              key={marketName}
                              className="bg-white dark:bg-slate-900 border border-emerald-200 dark:border-emerald-800 px-2 py-1 rounded-lg text-[10px] font-bold"
                            >
                              🏪 {marketName}
                            </span>
                          )
                        )}
                      </div>
                    </div>

                    <div className="sm:text-right">

                      <div className="text-[10px] text-slate-500">
                        Önerilen toplam
                      </div>

                      <div className="text-2xl font-black text-emerald-700 dark:text-emerald-300">
                        {money(
                          shoppingRecommendation.recommended_total
                        )}{' '}
                        TL
                      </div>

                      <div className="text-[10px] text-slate-500">
                        {
                          shoppingRecommendation.recommended_market_count
                        }{' '}
                        market
                      </div>

                    </div>

                  </div>

                </div>
               {/* NETSEPET COMPACT PLAN SELECTOR */}
<div className="grid grid-cols-1 sm:grid-cols-3 gap-2 sm:gap-3 mb-4">

  {/* EN KÂRLI */}
  <button
    type="button"
    disabled={!realCheapestPlan}
    onClick={() =>
      setOpenPlanBasket(
        realCheapestPlan?.type === 'two'
          ? 'two'
          : realCheapestPlan?.type === 'mixed'
            ? 'mixed'
            : 'single'
      )
    }
    className="rounded-2xl border-2 border-emerald-500 bg-emerald-50/70 dark:bg-emerald-950/20 px-3.5 py-3 sm:px-4 sm:py-4 text-left transition hover:shadow-md disabled:opacity-40"
  >
    <div className="text-[10px] font-black uppercase tracking-wide text-emerald-600">
      ⚡ En Kârlı
    </div>

    <div className="mt-1 text-[20px] sm:text-[24px] font-black tracking-tight text-slate-950 dark:text-white">
      {realCheapestPlan
        ? `${money(realCheapestPlan.total)} TL`
        : '—'}
    </div>

    <div className="mt-1 text-[9px] sm:text-[10px] text-slate-500">
      {realCheapestPlan
  ? 'En düşük toplam'
  : 'Plan bulunamadı'}
    </div>
  </button>

  {/* EN FAZLA 2 MARKET */}
  <button
    type="button"
    disabled={!bestTwoPlan}
    onClick={() =>
      setOpenPlanBasket('two')
    }
    className="rounded-2xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-800 px-3.5 py-3 sm:px-4 sm:py-4 text-left transition hover:border-emerald-400 hover:shadow-md disabled:opacity-40"
  >
    <div className="text-[10px] font-black uppercase tracking-wide text-slate-500">
      🛍️ En Fazla 2 Market
    </div>

    <div className="mt-1 text-[20px] sm:text-[24px] font-black tracking-tight text-slate-950 dark:text-white">
      {bestTwoPlan
        ? `${money(bestTwoPlan.total)} TL`
        : '—'}
    </div>

    <div className="mt-1 text-[9px] sm:text-[10px] text-slate-500">
      {bestTwoPlan
  ? (
      Number(
        bestTwoPlan?.market_count ??
        bestTwoPlan?.markets?.length ??
        1
      ) <= 1
        ? '1 market yeterli'
        : '2 market'
    )
  : 'Plan bulunamadı'}
    </div>
  </button>

  {/* EN HIZLI */}
  <button
    type="button"
    disabled={!bestSinglePlan}
    onClick={() =>
      setOpenPlanBasket('single')
    }
    className="rounded-2xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-800 px-3.5 py-3 sm:px-4 sm:py-4 text-left transition hover:border-emerald-400 hover:shadow-md disabled:opacity-40"
  >
    <div className="text-[10px] font-black uppercase tracking-wide text-slate-500">
      🏪 En Hızlı
    </div>

    <div className="mt-1 text-[20px] sm:text-[24px] font-black tracking-tight text-slate-950 dark:text-white">
      {bestSinglePlan
        ? `${money(bestSinglePlan.total)} TL`
        : '—'}
    </div>

    <div className="mt-1 text-[9px] sm:text-[10px] text-slate-500">
      Tek market
    </div>
  </button>

</div>

{/* NETSEPET SONUÇ DETAYLARI */}
{openPlanBasket && (() => {
  const selectedPlan =
    openPlanBasket === 'two'
      ? bestTwoPlan
      : openPlanBasket === 'mixed'
        ? mixedPlan
        : bestSinglePlan;

  const selectedItems =
    openPlanBasket === 'two'
      ? twoPlanItems
      : openPlanBasket === 'mixed'
        ? mixedPlanItems
        : singlePlanItems;

  const missingItems =
    getPlanMissingItems(selectedPlan);

  const foundCount =
    Array.isArray(selectedItems)
      ? selectedItems.length
      : 0;

  if (!selectedPlan) {
    return null;
  }

  return (
    <div className="mb-5 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-700 dark:bg-slate-800">

      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="text-[10px] font-black uppercase tracking-[0.12em] text-emerald-600">
            Sonuç Detayları
          </div>

          <div className="mt-1 text-lg font-black text-slate-950 dark:text-white">
            {openPlanBasket === 'two'
              ? 'En Fazla 2 Market'
              : openPlanBasket === 'mixed'
                ? 'En Kârlı'
                : 'En Hızlı'}
          </div>

          {requestedBasketCount > 0 && (
            <div className="mt-1 text-xs font-semibold text-slate-500">
              {foundCount} / {requestedBasketCount} ürün bulundu
            </div>
          )}
        </div>

        <button
          type="button"
          onClick={() => setOpenPlanBasket(null)}
          className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-bold text-slate-500 hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-700"
        >
          Kapat
        </button>
      </div>

     <div className="mt-4 space-y-3">
  {Array.isArray(selectedItems) &&
  selectedItems.length > 0 ? (
    Object.entries(
      selectedItems.reduce((groups, item) => {
        const marketName =
          item?.market ||
          item?.market_name ||
          item?.chain ||
          'Market';

        const branchName =
          item?.depot_name ||
          item?.branch_name ||
          '';

        const key = `${marketName}|||${branchName}`;

        if (!groups[key]) {
          groups[key] = [];
        }

        groups[key].push(item);

        return groups;
      }, {})
    ).map(([groupKey, items]) => {
      const [marketName, branchName] =
        groupKey.split('|||');

      const marketSubtotal =
        items.reduce(
          (sum, item) =>
            sum + Number(item?.price || 0),
          0
        );

      return (
        <div
          key={groupKey}
          className="overflow-hidden rounded-2xl border border-slate-200 dark:border-slate-700"
        >
          <div className="flex items-center justify-between gap-3 bg-slate-50 px-3 py-2.5 dark:bg-slate-900">
            <div className="min-w-0">
              <div className="text-sm font-black text-slate-950 dark:text-white">
                {marketName}
              </div>

              {branchName && (
                <div className="mt-0.5 truncate text-[10px] font-semibold text-slate-500">
                  {branchName}
                </div>
              )}
            </div>

            <div className="shrink-0 text-right">
              <div className="text-[10px] font-bold text-slate-500">
                {items.length} ürün
              </div>

              <div className="text-sm font-black text-emerald-600">
                {money(marketSubtotal)} TL
              </div>
            </div>
          </div>

          <div className="divide-y divide-slate-100 dark:divide-slate-700">
            {items.map((item, index) => (
              <div
                key={`${groupKey}-${item?.name || item?.product_name || 'urun'}-${index}`}
                className="flex items-start gap-3 p-3 sm:items-center"
              >
                {item?.image ? (
                  <img
                    src={item.image}
                    alt=""
                    className="h-12 w-12 shrink-0 rounded-lg bg-white object-contain"
                  />
                ) : (
                  <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-lg bg-slate-50 text-lg dark:bg-slate-700">
                    🛒
                  </div>
                )}

                <div className="min-w-0 flex-1">
                  <div className="text-[13px] font-bold leading-snug text-slate-900 dark:text-white sm:truncate sm:text-sm">
                    {item?.name ||
                      item?.product_name ||
                      item?.title ||
                      'Ürün'}
                  </div>

                  <div className="mt-1 text-sm font-black text-slate-950 dark:text-white sm:hidden">
                    {money(Number(item?.price || 0))} TL
                  </div>
                </div>

                <div className="hidden shrink-0 text-sm font-black text-slate-950 dark:text-white sm:block">
                  {money(Number(item?.price || 0))} TL
                </div>
              </div>
            ))}
          </div>
        </div>
      );
    })
  ) : (
    <div className="rounded-xl bg-slate-50 p-3 text-sm text-slate-500 dark:bg-slate-900">
      Bu plan için ürün detayı bulunamadı.
    </div>
  )}
</div>

      {missingItems.length > 0 && (
        <div className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-3 dark:border-amber-900/50 dark:bg-amber-950/20">
          <div className="text-xs font-black text-amber-800 dark:text-amber-300">
            ⚠️ Bulunamayan ürünler
          </div>

          <div className="mt-2 space-y-1">
            {missingItems.map((item, index) => (
              <div
                key={`${String(item)}-${index}`}
                className="text-xs font-semibold text-amber-700 dark:text-amber-300"
              >
                • {typeof item === 'string'
                    ? item
                    : item?.requested_item ||
                      item?.name ||
                      item?.query ||
                      'Ürün'}
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3 dark:border-slate-700">
        <span className="text-xs font-bold text-slate-500">
          Sepet toplamı
        </span>

        <span className="text-lg font-black text-emerald-600">
          {money(selectedPlan.total)} TL
        </span>
      </div>

    </div>
  );
})()}

{/* DİĞER MARKETLERİ KARŞILAŞTIR */}
{otherMarketComparisons.length > 0 && (
  <div className="mb-5 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-700 dark:bg-slate-800">

    <div className="mb-3">
      <div className="text-[10px] font-black uppercase tracking-[0.12em] text-slate-400">
        Market Karşılaştırması
      </div>

      <div className="mt-1 text-base font-black text-slate-950 dark:text-white">
        Diğer marketleri karşılaştır
      </div>

      <div className="mt-1 text-[11px] text-slate-500">
        Sepetinin tek markette ne kadara geldiğini karşılaştır.
      </div>
    </div>

    <div className="space-y-2">
      {otherMarketComparisons.map((entry) => {
        const isComplete =
          requestedBasketCount > 0 &&
          entry.foundCount >= requestedBasketCount;

        return (
          <div
            key={entry.market}
            className="rounded-xl border border-slate-100 px-3 py-3 dark:border-slate-700"
          >
            <div className="flex items-center justify-between gap-3">

              <div className="min-w-0">
                <div className="text-sm font-black text-slate-900 dark:text-white">
                  {entry.market}
                </div>

                <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-[10px] font-semibold">
                  <span
                    className={
                      isComplete
                        ? 'text-emerald-600'
                        : 'text-amber-600'
                    }
                  >
                    {entry.foundCount} / {requestedBasketCount} ürün
                  </span>

                  {!isComplete && (
                    <span className="text-amber-600">
                      · {entry.missingItems.length || Math.max(
                        requestedBasketCount - entry.foundCount,
                        0
                      )} eksik
                    </span>
                  )}
                </div>
              </div>

              <div className="shrink-0 text-right">
                <div className="text-base font-black text-slate-950 dark:text-white">
                  {money(entry.total)} TL
                </div>

                <div className="text-[9px] font-semibold text-slate-400">
                  {isComplete
                    ? 'Sepet tamam'
                    : 'Bulunan ürünler'}
                </div>
              </div>

            </div>

            {entry.items.length > 0 && (
              <details className="mt-2">
                <summary className="cursor-pointer select-none text-[10px] font-black text-emerald-600">
                  Ürünleri gör
                </summary>

                <div className="mt-2 space-y-1.5">
                  {entry.items.map((item, index) => {
                    const requestedName =
                      getPlanRequestedName(item);

                    const marketName =
                      entry.market ||
                      item?.market;

                    const overrideKey =
                      marketName && requestedName
                        ? `${marketName}|||${requestedName}`
                        : `${entry.market}-${index}`;

                    const override =
                      marketBasketOverrides[
                        overrideKey
                      ];

                    const chosenItem =
                      override
                        ? {
                            ...item,
                            ...override,
                          }
                        : item;

                    const basketQuantity =
                      Math.max(
                        1,
                        Number(
                          override?._basket_quantity ||
                          chosenItem?._basket_quantity ||
                          1
                        )
                      );

                    const isOpen =
                      openBasketProduct ===
                      overrideKey;

                    const itemData =
                      getItemData(
                        requestedName,
                        marketName
                      );

                    const productOptions = [
                      ...(itemData?.options || []),
                      ...(itemData?.alternatives || []),
                    ].sort(
                      (a, b) =>
                        Number(a?.price || 0) -
                        Number(b?.price || 0)
                    );

                    return (
                      <div
                        key={overrideKey}
                        className="overflow-hidden rounded-lg bg-slate-50 dark:bg-slate-900"
                      >
                        <div className="px-2.5 py-2.5">
                          <div className="flex items-start gap-2.5">

                            {chosenItem?.image ||
                            chosenItem?.image_url ||
                            chosenItem?.imageUrl ? (
                              <img
                                src={
                                  chosenItem?.image ||
                                  chosenItem?.image_url ||
                                  chosenItem?.imageUrl
                                }
                                alt=""
                                className="h-10 w-10 shrink-0 rounded-md bg-white object-contain"
                              />
                            ) : (
                              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-md bg-white dark:bg-slate-800">
                                🛒
                              </div>
                            )}

                            <div className="min-w-0 flex-1">
                              <div className="text-[11px] font-semibold leading-snug text-slate-700 dark:text-slate-200 sm:line-clamp-2">
                                {productNameOrName(
                                  chosenItem
                                )}
                              </div>

                              {override?._manual_product_selected ===
                                true && (
                                <div className="mt-0.5 text-[8px] font-bold text-amber-600">
                                  Manuel seçildi
                                </div>
                              )}
                            </div>
                          </div>

                          <div className="mt-2 flex items-center justify-between gap-2 pl-[50px]">
                            <div className="flex items-center gap-2">
                              {basketQuantity > 1 && (
                                <span className="text-[10px] font-black text-slate-500 dark:text-slate-400">
                                  ×{basketQuantity}
                                </span>
                              )}

                              <span className="text-[11px] font-black text-slate-900 dark:text-white">
                                {money(
                                  getBasketLineTotal(chosenItem, basketQuantity)
                                )} TL
                              </span>
                            </div>

                            <button
                              type="button"
                              onClick={() =>
                                setOpenBasketProduct(
                                  isOpen
                                    ? null
                                    : overrideKey
                                )
                              }
                              className="shrink-0 rounded-md border border-slate-200 bg-white px-2.5 py-1.5 text-[9px] font-bold text-emerald-700 transition hover:border-emerald-400 dark:border-slate-700 dark:bg-slate-800 dark:text-emerald-400"
                            >
                              {isOpen
                                ? 'Kapat'
                                : 'Değiştir'}
                            </button>
                          </div>
                        </div>

                        {isOpen && (
                          <div className="border-t border-slate-200 bg-white p-2 dark:border-slate-700 dark:bg-slate-800">

                            <div className="mb-2 text-[9px] font-semibold text-slate-400">
                              {marketName} · Diğer uygun seçenekler
                            </div>

                            {override && (
                              <button
                                type="button"
                                onClick={() => {
                                  const nextOverrides = {
                                    ...marketBasketOverrides,
                                  };

                                  delete nextOverrides[
                                    overrideKey
                                  ];

                                  setMarketBasketOverrides(
                                    nextOverrides
                                  );

                                  setOpenBasketProduct(
                                    null
                                  );

                                  reOptimizeWithOverrides(
                                    nextOverrides
                                  );
                                }}
                                className="mb-2 w-full rounded-lg border border-slate-200 px-2 py-1.5 text-left text-[9px] font-bold text-slate-600 hover:border-emerald-400 hover:text-emerald-700 dark:border-slate-700 dark:text-slate-300"
                              >
                                ↺ Otomatik seçime dön
                              </button>
                            )}

                            <div className="max-h-64 space-y-1 overflow-y-auto">
                              {productOptions.length >
                              0 ? (
                                productOptions.map(
                                  (
                                    product,
                                    optionIndex
                                  ) => {
                                    const productId =
                                      product?.product_id ||
                                      product?.id;

                                    return (
                                      <button
                                        type="button"
                                        key={
                                          productId ||
                                          `${overrideKey}-${optionIndex}`
                                        }
                                        onClick={() => {
                                          const nextOverrides =
                                            {
                                              ...marketBasketOverrides,

                                              [overrideKey]:
                                                {
                                                  ...product,

                                                  item:
                                                    requestedName,

                                                  item_name:
                                                    requestedName,

                                                  original_item:
                                                    requestedName,

                                                  requested_item:
                                                    requestedName,

                                                  market:
                                                    marketName,

                                                  _manual_product_selected:
                                                    true,

                                                  _basket_quantity:
                                                    basketQuantity,
                                                },
                                            };

                                          setMarketBasketOverrides(
                                            nextOverrides
                                          );

                                          setOpenBasketProduct(
                                            null
                                          );

                                          reOptimizeWithOverrides(
                                            nextOverrides
                                          );
                                        }}
                                        className="w-full rounded-lg border border-slate-200 p-2 text-left transition hover:border-emerald-400 hover:bg-emerald-50 dark:border-slate-700 dark:hover:bg-emerald-950/20"
                                      >
                                        <div className="flex items-start gap-2.5">

                                          {product?.image ||
                                          product?.image_url ||
                                          product?.imageUrl ? (
                                            <img
                                              src={
                                                product?.image ||
                                                product?.image_url ||
                                                product?.imageUrl
                                              }
                                              alt=""
                                              className="h-10 w-10 shrink-0 rounded-md bg-white object-contain"
                                            />
                                          ) : (
                                            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-md bg-slate-50 dark:bg-slate-900">
                                              🛒
                                            </div>
                                          )}

                                          <div className="min-w-0 flex-1">
                                            <div className="text-[10px] font-semibold leading-snug text-slate-800 dark:text-slate-100 sm:line-clamp-2">
                                              {productNameOrName(
                                                product
                                              )}
                                            </div>

                                            <div className="mt-1 flex flex-wrap items-center justify-between gap-2">
                                              <div>
                                                {getPurchaseDisplay(
                                                  product
                                                ) && (
                                                  <div className="text-[8px] text-slate-400">
                                                    {getPurchaseDisplay(
                                                      product
                                                    )}
                                                  </div>
                                                )}
                                              </div>

                                              <div className="shrink-0 text-[10px] font-black text-slate-900 dark:text-white">
                                                {money(
                                                  getBasketLineTotal(product, basketQuantity)
                                                )}{' '}
                                                TL
                                              </div>
                                            </div>
                                          </div>
                                        </div>
                                      </button>
                                    );
                                  }
                                )
                              ) : (
                                <div className="rounded-lg bg-slate-50 px-2 py-2 text-[9px] font-semibold text-slate-400 dark:bg-slate-900">
                                  Bu markette başka uygun ürün bulunamadı.
                                </div>
                              )}
                            </div>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </details>
            )}

            {entry.missingItems.length > 0 && (
              <details className="mt-2">
                <summary className="cursor-pointer select-none text-[10px] font-black text-amber-600">
                  Eksik ürünleri gör
                </summary>

                <div className="mt-2 rounded-lg bg-amber-50 px-2.5 py-2 dark:bg-amber-950/20">
                  {entry.missingItems.map((item, index) => (
                    <div
                      key={`${entry.market}-missing-${index}`}
                      className="text-[10px] font-semibold text-amber-700 dark:text-amber-300"
                    >
                      •{' '}
                      {typeof item === 'string'
                        ? item
                        : item?.requested_item ||
                          item?.name ||
                          item?.query ||
                          'Ürün'}
                    </div>
                  ))}
                </div>
              </details>
            )}

          </div>
        );
      })}
    </div>

  </div>
)}

  {/* 1 MARKET */}
                <div className="hidden grid-cols-1 gap-4 items-stretch">

                  {/* 1 MARKET */}

                  <div
                    className={`relative overflow-hidden rounded-[18px] border border-slate-200/80 bg-white dark:border-slate-700 dark:bg-slate-800 px-4 py-4 sm:px-5 sm:py-5 md:px-7 md:py-5 shadow-[0_5px_20px_rgba(15,23,42,0.035)] transition hover:shadow-[0_8px_26px_rgba(15,23,42,0.055)] hover:border-slate-300 dark:hover:border-slate-600 min-h-[215px] flex flex-col ${
                      shoppingRecommendation.recommended_type ===
                      'single_market'
                        ? 'border-slate-200 dark:border-slate-700'
                        : 'border-slate-200 dark:border-slate-700'
                    }`}
                  >

                    {shoppingRecommendation.recommended_type ===
                      'single_market' && (
                      <span className="hidden absolute right-3 top-3 bg-emerald-600 text-white rounded-xl px-2 py-0.5 text-[8px] font-black">
                        ⭐ ÖNERİLEN
                      </span>
                    )}

                    <div className="flex items-center gap-2 min-h-[38px] md:pr-36">
                      <span className="h-10 w-10 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 flex items-center justify-center text-[17px] shrink-0">
                        {shoppingMode === 'online' ? '🛵' : '🏪'}
                      </span>
                      <div>
                        <div className="text-[10px] font-black uppercase tracking-[0.14em] text-slate-400">
                          {shoppingMode === 'online' ? 'Tek sipariş' : 'Tek market'}
                        </div>
                        <div className="font-black text-[16px] tracking-[-0.02em] text-slate-950 dark:text-white">
                          En Hızlı
                        </div>
                      </div>
                    </div>

                    {bestSinglePlan ? (
                      <>
                        <div
                          aria-hidden="true"
                          className="pointer-events-none absolute right-7 top-7 hidden h-32 w-32 items-center justify-center rounded-full bg-gradient-to-br from-emerald-50 to-white md:flex dark:from-emerald-950/30 dark:to-slate-900"
                        >
                          <div className="relative flex h-[74px] w-[82px] items-end justify-center">

                            <div className="absolute bottom-[17px] left-[15px] h-[35px] w-[53px] -skew-x-[7deg] rounded-b-[13px] rounded-t-md bg-emerald-600 shadow-[0_8px_18px_rgba(5,150,105,0.16)]">
                              <div className="absolute left-[11px] top-[8px] h-[19px] w-[4px] rounded-full bg-white/25" />
                              <div className="absolute left-[24px] top-[8px] h-[19px] w-[4px] rounded-full bg-white/25" />
                              <div className="absolute left-[37px] top-[8px] h-[19px] w-[4px] rounded-full bg-white/25" />
                            </div>

                            <div className="absolute bottom-[45px] left-[23px] h-[25px] w-[13px] rotate-[-12deg] rounded-t-full rounded-b-md bg-amber-400" />

                            <div className="absolute bottom-[45px] left-[36px] h-[29px] w-[15px] rounded-t-full rounded-b-md bg-emerald-400" />

                            <div className="absolute bottom-[45px] right-[19px] h-[22px] w-[16px] rotate-[8deg] rounded-full bg-red-400" />

                            <div className="absolute bottom-[8px] left-[22px] h-[8px] w-[8px] rounded-full bg-slate-700" />
                            <div className="absolute bottom-[8px] right-[22px] h-[8px] w-[8px] rounded-full bg-slate-700" />
                          </div>
                        </div>
                        {shoppingMode === 'online' ? (
                          <div className="mt-4">
                            <div className="flex items-baseline gap-1.5 flex-wrap">
                              <span className="text-[36px] md:text-[40px] leading-none tracking-[-0.045em] font-black text-slate-950 dark:text-white">
                                {money(
                                  bestSinglePlan.product_total ??
                                  singlePlanItems.reduce(
                                    (sum, item) =>
                                      sum + Number(item?.price || 0),
                                    0
                                  )
                                )}{' '}
                                TL
                              </span>

                              <span className="text-[10px] font-bold text-slate-400">
                                + teslimat
                              </span>
                            </div>
                          </div>
                        ) : (
                          <div className="text-[36px] md:text-[40px] leading-none tracking-[-0.045em] font-black mt-3 text-slate-950 dark:text-white md:pr-40">
                            {money(
                              bestSinglePlan.total
                            )}{' '}
                            TL
                          </div>
                        )}

                        <div className="mt-4 font-semibold text-[11px] leading-snug text-slate-600 dark:text-slate-300">
                          {shoppingMode === 'online' ? (
                            bestSinglePlan.market
                          ) : bestSinglePlan.branch_verified &&
                            bestSinglePlan.depot_name ? (
                            <>
                              {bestSinglePlan.market}
                              {' · '}
                              {String(
                                bestSinglePlan.depot_name
                              ).replace(/\\s+/g, ' ')}
                            </>
                          ) : (
                            bestSinglePlan.market
                          )}
                        </div>

                        {shoppingMode === 'online' ? (
                          <div className="mt-1 text-[9px] text-emerald-600 font-bold">
                            🛵 Online toplam
                          </div>
                        ) : (
                          bestSinglePlan.branch_verified &&
                          bestSinglePlan.depot_name && (
                            <div className="mt-1.5 text-[9px] font-bold text-emerald-600 dark:text-emerald-400">
                              ✓ Şubede doğrulandı
                            </div>
                          )
                        )}

                        <div className="mt-3 text-[11px] font-medium text-slate-400">
                          Tüm alışveriş tek marketten.
                        </div>

                        {singlePlanItems.length > 0 && (
                          <details className="mt-auto border-t border-slate-100/80 dark:border-slate-700 pt-2.5">
                            <summary
                              className="group cursor-pointer list-none select-none flex items-center justify-end rounded-lg px-2 py-2 -mx-2 text-[12px] font-black text-emerald-700 dark:text-emerald-400 hover:bg-emerald-50 dark:hover:bg-emerald-950/30 transition [&::-webkit-details-marker]:hidden"
                            >
                              <span className="group-open:hidden">
                                Sepeti Gör ↓
                              </span>

                              <span className="hidden group-open:inline">
                                Sepeti Gizle ↑
                              </span>
                            </summary>

                            <div className="mt-3 space-y-3">
                              {groupPlanItemsByStore(
                                singlePlanItems
                              ).map((store) => (
                                <div
                                  key={store.key}
                                  className="rounded-lg border border-slate-200/80 dark:border-slate-800 overflow-hidden"
                                >
                                  <div className="px-2.5 py-2 bg-slate-50 dark:bg-slate-900/60 text-[10px] font-black">
                                    📍 {store.market}
                                    {store.depotName
                                      ? ` · ${String(
                                          store.depotName
                                        ).replace(/\s+/g, ' ')}`
                                      : ''}
                                  </div>

                                  <div className="divide-y divide-slate-100 dark:divide-slate-700">
                                    {store.items.map(
                                      (item, index) => (
                                        <div
                                          key={
                                            item?.product_id ||
                                            item?.id ||
                                            `${store.key}-${index}`
                                          }
                                          className="px-2.5 py-2 flex items-start justify-between gap-3"
                                        >
                                          <div className="min-w-0">
                                            <div className="text-[10px] font-semibold leading-snug">
                                              {productNameOrName(
                                                item
                                              )}
                                            </div>

                                            {getPurchaseDisplay(
                                              item
                                            ) && (
                                              <div className="text-[9px] text-slate-400 mt-0.5">
                                                ⚖️{' '}
                                                {getPurchaseDisplay(
                                                  item
                                                )}
                                              </div>
                                            )}
                                          </div>

                                          <div className="text-[10px] font-black whitespace-nowrap">
                                            {money(
                                              item.price
                                            )}{' '}
                                            TL
                                          </div>
                                        </div>
                                      )
                                    )}
                                  </div>
                                </div>
                              ))}
                            </div>
                          </details>
                        )}
                      </>
                    ) : (
                      <div className="mt-4 text-[10px] text-amber-600">
                        Tek markette tam sepet bulunamadı.
                      </div>
                    )}

                  </div>

                  {/* EN FAZLA 2 MARKET */}

                  <div
                    className={`relative overflow-hidden rounded-[18px] border border-slate-200/80 bg-white dark:border-slate-700 dark:bg-slate-800 px-4 py-4 sm:px-5 sm:py-5 md:px-7 md:py-5 shadow-[0_5px_20px_rgba(15,23,42,0.035)] transition hover:shadow-[0_8px_26px_rgba(15,23,42,0.055)] hover:border-slate-300 dark:hover:border-slate-600 min-h-[245px] flex flex-col ${
                      !showTwoPlan || !hasTwoMarketSaving
                        ? 'hidden '
                        : ''
                    }${
                      shoppingRecommendation.recommended_type ===
                      'two_markets'
                        ? 'border-slate-200 dark:border-slate-700'
                        : 'border-slate-200 dark:border-slate-700'
                    }`}
                  >

                    {shoppingRecommendation.recommended_type ===
                      'two_markets' && (
                      <span className="hidden absolute right-3 top-3 bg-emerald-600 text-white rounded-xl px-2 py-0.5 text-[8px] font-black">
                        ⭐ ÖNERİLEN
                      </span>
                    )}

                    <div className="flex items-center gap-2 min-h-[38px] md:pr-36">
                      <span className="h-10 w-10 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 flex items-center justify-center text-[17px] shrink-0">
                        {shoppingMode === 'online' ? '🛵' : '🛍️'}
                      </span>
                      <div>
                        <div className="text-[10px] font-black uppercase tracking-[0.14em] text-slate-400">
                          {shoppingMode === 'online' ? 'İki sipariş' : 'İki market'}
                        </div>
                        <div className="font-black text-[16px] tracking-[-0.02em] text-slate-950 dark:text-white">
                          En Fazla 2 Market
                        </div>
                      </div>
                    </div>

                    {bestTwoPlan ? (
                      <>
                        <div
                          aria-hidden="true"
                          className="pointer-events-none absolute right-7 top-7 hidden h-32 w-32 items-center justify-center rounded-full bg-gradient-to-br from-slate-50 to-white md:flex dark:from-slate-900 dark:to-slate-800"
                        >
                          <div className="relative h-[78px] w-[88px]">

                            <div className="absolute left-[5px] top-[19px] flex h-[44px] w-[44px] items-center justify-center rounded-2xl border border-emerald-100 bg-white shadow-[0_7px_18px_rgba(15,23,42,0.07)] dark:border-emerald-900/40 dark:bg-slate-900">
                              <div className="h-[19px] w-[22px] rounded-md bg-emerald-500/80">
                                <div className="mx-auto -mt-[6px] h-[8px] w-[11px] rounded-t-full border-x-2 border-t-2 border-emerald-500/80" />
                              </div>
                            </div>

                            <div className="absolute right-[3px] top-[31px] flex h-[44px] w-[44px] items-center justify-center rounded-2xl border border-slate-200 bg-white shadow-[0_7px_18px_rgba(15,23,42,0.07)] dark:border-slate-700 dark:bg-slate-900">
                              <div className="h-[19px] w-[22px] rounded-md bg-slate-700/75 dark:bg-slate-300/70">
                                <div className="mx-auto -mt-[6px] h-[8px] w-[11px] rounded-t-full border-x-2 border-t-2 border-slate-700/75 dark:border-slate-300/70" />
                              </div>
                            </div>

                            <div className="absolute right-0 top-0 flex h-[31px] min-w-[31px] items-center justify-center rounded-full bg-emerald-600 px-2 text-[9px] font-black text-white shadow-[0_5px_14px_rgba(5,150,105,0.25)]">
                              2
                            </div>
                          </div>
                        </div>
                        {/* ONLINE TWO TOTAL UI V1 */}
                        {shoppingMode === 'online' ? (
                          <div className="mt-4">
                            <div className="flex items-baseline gap-1.5 flex-wrap">
                              <span className="text-[36px] md:text-[40px] leading-none tracking-[-0.045em] font-black text-slate-950 dark:text-white">
                                {money(
                                  bestTwoPlan.product_total != null
                                    ? Number(bestTwoPlan.product_total)
                                    : Number(bestTwoPlan.total ?? 0)
                                )}{' '}
                                TL
                              </span>

                              <span className="text-[10px] font-bold text-slate-400">
                                + teslimat
                              </span>
                            </div>
                          </div>
                        ) : (
                          <div className="text-[36px] md:text-[40px] leading-none tracking-[-0.045em] font-black mt-3 text-slate-950 dark:text-white md:pr-40">
                            {money(
                              bestTwoPlan.total
                            )}{' '}
                            TL
                          </div>
                        )}

                        <div className="mt-5 space-y-2.5">

                          {bestTwoPlan.branch_verified &&
                          Array.isArray(
                            bestTwoPlan.used_stores
                          ) &&
                          bestTwoPlan.used_stores.length > 0
                            ? bestTwoPlan.used_stores.map(
                                (store, index) => (
                                  <div
                                    key={
                                      store.depot_id ||
                                      `${store.market}-${index}`
                                    }
                                    className="flex items-start gap-2.5"
                                  >
                                    <span className="mt-[1px] flex h-5 w-5 shrink-0 items-center justify-center rounded-md bg-emerald-50 text-[10px] dark:bg-emerald-950/40">
                                      📍
                                    </span>

                                    <div className="min-w-0 text-[11px] leading-snug text-slate-500 dark:text-slate-400">
                                      <span className="font-black text-slate-800 dark:text-slate-100">
                                        {store.market}
                                      </span>

                                      {store.depot_name && (
                                        <>
                                          <span className="mx-1 text-slate-300 dark:text-slate-600">
                                            ·
                                          </span>

                                          <span>
                                            {String(
                                              store.depot_name
                                            ).replace(/\s+/g, ' ')}
                                          </span>
                                        </>
                                      )}
                                    </div>
                                  </div>
                                )
                              )
                            : (
                                bestTwoPlan.markets ||
                                []
                              ).map(
                                (marketName) => (
                                  <div
                                    key={marketName}
                                    className="flex items-center gap-2.5"
                                  >
                                    <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-md bg-emerald-50 text-[10px] dark:bg-emerald-950/40">
                                      📍
                                    </span>

                                    <span className="text-[11px] font-black text-slate-800 dark:text-slate-100">
                                      {marketName}
                                    </span>
                                  </div>
                                )
                              )}

                        </div>

                        {bestSinglePlan &&
                        Number(bestSinglePlan.total) >
                          Number(bestTwoPlan.total) ? (
                          <div className="mt-4 rounded-xl border border-emerald-100 bg-emerald-50/65 px-3.5 py-2.5 dark:border-emerald-900/50 dark:bg-emerald-950/20">
                            <div className="flex items-center gap-2">
                              <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-white text-[11px] shadow-sm dark:bg-slate-900">
                                ↓
                              </span>

                              <div className="text-[11px] font-semibold text-slate-600 dark:text-slate-300">
                                Tek markete göre{' '}
                                <span className="font-black text-[13px] text-emerald-700 dark:text-emerald-400">
                                  {money(
                                    Number(
                                      bestSinglePlan.total
                                    ) -
                                    Number(
                                      bestTwoPlan.total
                                    )
                                  )}{' '}
                                  TL tasarruf
                                </span>
                              </div>
                            </div>
                          </div>
                        ) : (
                          <div className="mt-5 text-[10px] font-semibold text-slate-400">
                            Tek market seçeneği daha avantajlı.
                          </div>
                        )}

                        {twoPlanItems.length > 0 && (
                          <details className="mt-auto border-t border-slate-100/80 dark:border-slate-700 pt-2.5">
                            <summary
                              className="group cursor-pointer list-none select-none flex items-center justify-end rounded-lg px-2 py-2 -mx-2 text-[12px] font-black text-emerald-700 dark:text-emerald-400 hover:bg-emerald-50 dark:hover:bg-emerald-950/30 transition [&::-webkit-details-marker]:hidden"
                            >
                              <span className="group-open:hidden">
                                Sepeti Gör ↓
                              </span>

                              <span className="hidden group-open:inline">
                                Sepeti Gizle ↑
                              </span>
                            </summary>

                            <div className="mt-3 space-y-3">
                              {groupPlanItemsByStore(
                                twoPlanItems
                              ).map((store) => (
                                <div
                                  key={store.key}
                                  className="rounded-lg border border-slate-200/80 dark:border-slate-800 overflow-hidden"
                                >
                                  <div className="px-2.5 py-2 bg-slate-50 dark:bg-slate-900/60 text-[10px] font-black">
                                    📍 {store.market}
                                    {store.depotName
                                      ? ` · ${String(
                                          store.depotName
                                        ).replace(/\s+/g, ' ')}`
                                      : ''}
                                  </div>

                                  <div className="divide-y divide-slate-100 dark:divide-slate-700">
                                    {store.items.map(
                                      (item, index) => (
                                        <div
                                          key={
                                            item?.product_id ||
                                            item?.id ||
                                            `${store.key}-${index}`
                                          }
                                          className="px-2.5 py-2 flex items-start justify-between gap-3"
                                        >
                                          <div className="min-w-0">
                                            <div className="text-[10px] font-semibold leading-snug">
                                              {productNameOrName(
                                                item
                                              )}
                                            </div>

                                            {getPurchaseDisplay(
                                              item
                                            ) && (
                                              <div className="text-[9px] text-slate-400 mt-0.5">
                                                ⚖️{' '}
                                                {getPurchaseDisplay(
                                                  item
                                                )}
                                              </div>
                                            )}
                                          </div>

                                          <div className="text-[10px] font-black whitespace-nowrap">
                                            {money(
                                              item.price
                                            )}{' '}
                                            TL
                                          </div>
                                        </div>
                                      )
                                    )}
                                  </div>
                                </div>
                              ))}
                            </div>
                          </details>
                        )}
                      </>
                    ) : (
                      <div className="mt-4 text-[10px] text-amber-600">
                        2 market planı bulunamadı.
                      </div>
                    )}

                  </div>

                  {/* EN UCUZ */}

                  <div
                    className={`relative rounded-xl border bg-white dark:bg-slate-800 p-4 shadow-[0_1px_2px_rgba(15,23,42,0.03)] transition hover:border-slate-300 dark:hover:border-slate-600 h-full flex flex-col ${
                      !showMixedPlan
                        ? 'hidden '
                        : ''
                    }${
                      shoppingRecommendation.recommended_type ===
                      'mixed'
                        ? 'border-slate-200 dark:border-slate-700'
                        : 'border-slate-200 dark:border-slate-700'
                    }`}
                  >

                    {shoppingRecommendation.recommended_type ===
                      'mixed' && (
                      <span className="hidden absolute right-3 top-3 bg-emerald-600 text-white rounded-xl px-2 py-0.5 text-[8px] font-black">
                        ⭐ ÖNERİLEN
                      </span>
                    )}

                    <div className="flex items-center gap-2 min-h-[38px]">
                      <span className="h-7 w-7 rounded-lg bg-emerald-50 dark:bg-emerald-950/40 flex items-center justify-center text-[13px]">
                        ⚡
                      </span>
                      <div>
                        <div className="text-[9px] font-bold uppercase tracking-[0.12em] text-emerald-600 dark:text-emerald-400">
                          Maksimum tasarruf
                        </div>
                        <div className="font-black text-[13px] tracking-tight">
                          En Kârlı
                        </div>
                      </div>
                    </div>

                    {realCheapestPlan ? (
                      <>
                        <div className="mt-4 flex items-baseline gap-1.5 flex-wrap">
                          <span className="text-[36px] md:text-[40px] leading-none tracking-[-0.045em] font-black text-slate-950 dark:text-white">
                            {money(
                              realCheapestPlan.total
                            )}{' '}
                            TL
                          </span>

                          {shoppingMode === 'online' && (
                            <span className="text-[10px] font-bold text-slate-400">
                              + teslimat
                            </span>
                          )}
                        </div>

                        <div className="mt-1 flex gap-1 flex-wrap">

                          {(
                            realCheapestPlan.markets ||
                            []
                          ).map(
                            (marketName) => (
                              <span
                                key={
                                  marketName
                                }
                                className="text-[9px] px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-700"
                              >
                                {
                                  marketName
                                }
                              </span>
                            )
                          )}

                        </div>

                        <div className="mt-3 space-y-1 text-[10px] text-slate-500">
                          <div>
                            {realCheapestPlan.marketCount}{' '}
                            {shoppingMode === 'online'
                              ? 'sipariş'
                              : 'market'}{' '}
                            · {shoppingMode === 'online'
                              ? 'en düşük ürün toplamı'
                              : 'mümkün olan en düşük toplam'}
                          </div>

                          {Number.isFinite(
                            singleCandidateTotal
                          ) &&
                            Number(realCheapestPlan.total) <
                              Number(singleCandidateTotal) -
                                0.01 && (
                              <div>
                                {shoppingMode === 'online'
                                  ? 'Tek siparişe göre '
                                  : 'Tek markete göre '}
                                <span className="font-black text-emerald-600 dark:text-emerald-400">
                                  {money(
                                    Number(
                                      singleCandidateTotal
                                    ) -
                                      Number(
                                        realCheapestPlan.total
                                      )
                                  )}{' '}
                                  TL tasarruf
                                </span>
                              </div>
                            )}
                        </div>

                        {(
                          realCheapestPlan?.type === 'two'
                            ? twoPlanItems
                            : realCheapestPlan?.type === 'mixed'
                              ? mixedPlanItems
                              : singlePlanItems
                        ).length > 0 && (
                          <details className="mt-auto border-t border-slate-100 dark:border-slate-700 pt-3">
                            <summary
                              onClick={(event) => {
                                event.preventDefault();
                                setOpenPlanBasket(
                                  realCheapestPlan?.type === 'two'
                                    ? 'two'
                                    : realCheapestPlan?.type === 'mixed'
                                      ? 'mixed'
                                      : 'single'
                                );
                              }}
                              className="cursor-pointer select-none flex items-center justify-end rounded-lg px-2 py-2 -mx-2 text-[12px] font-black text-emerald-700 dark:text-emerald-400 hover:bg-emerald-50 dark:hover:bg-emerald-950/30 transition"
                            >
                              Sepeti Gör  →
                            </summary>

                            <div className="mt-3 space-y-3">
                              {groupPlanItemsByStore(
                                (
                          realCheapestPlan?.type === 'two'
                            ? twoPlanItems
                            : realCheapestPlan?.type === 'mixed'
                              ? mixedPlanItems
                              : singlePlanItems
                        )
                              ).map((store) => (
                                <div
                                  key={store.key}
                                  className="rounded-lg border border-slate-200/80 dark:border-slate-800 overflow-hidden"
                                >
                                  <div className="px-2.5 py-2 bg-slate-50 dark:bg-slate-900/60 text-[10px] font-black">
                                    📍 {store.market}
                                    {store.depotName
                                      ? ` · ${String(
                                          store.depotName
                                        ).replace(/\s+/g, ' ')}`
                                      : ''}
                                  </div>

                                  <div className="divide-y divide-slate-100 dark:divide-slate-700">
                                    {store.items.map(
                                      (item, index) => (
                                        <div
                                          key={
                                            item?.product_id ||
                                            item?.id ||
                                            `${store.key}-${index}`
                                          }
                                          className="px-2.5 py-2 flex items-start justify-between gap-3"
                                        >
                                          <div className="min-w-0">
                                            <div className="text-[10px] font-semibold leading-snug">
                                              {productNameOrName(
                                                item
                                              )}
                                            </div>

                                            {getPurchaseDisplay(
                                              item
                                            ) && (
                                              <div className="text-[9px] text-slate-400 mt-0.5">
                                                ⚖️{' '}
                                                {getPurchaseDisplay(
                                                  item
                                                )}
                                              </div>
                                            )}
                                          </div>

                                          <div className="text-[10px] font-black whitespace-nowrap">
                                            {money(
                                              item.price
                                            )}{' '}
                                            TL
                                          </div>
                                        </div>
                                      )
                                    )}
                                  </div>
                                </div>
                              ))}
                            </div>
                          </details>
                        )}
                      </>
                    ) : (
                      <div className="mt-4 text-[10px] text-amber-600">
                        En ucuz plan bulunamadı.
                      </div>
                    )}

                  </div>

                </div>

              </section>
            )}


            {/* =========================================== */}
            {/* MARKET SEPETLERİ */}
            {/* =========================================== */}

            <section className="space-y-3 lg:[grid-column:1/-1]">

              <div className="flex justify-between items-center px-1 flex-wrap gap-2">

                <div>
                  <h3 className="text-[17px] font-bold tracking-[-0.025em] text-slate-950 dark:text-white">
                    Market Sepetleri
                  </h3>
                  <p className="mt-0.5 text-[10px] font-medium text-slate-400">
                    Aynı listenin seçtiğin marketlerdeki toplamını karşılaştır.
                  </p>
                </div>



              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 items-start">

                {marketNames
                  .filter(
                    (marketName) =>
                      effectiveSelectedMarkets.includes(
                        marketName
                      )
                  )
                  .map(
                  (marketName) => {
                    const market =
                      singleMarketData[
                        marketName
                      ] || {};

                    const isComplete =
                      market.complete ===
                      true;

                    const cheapestItems =
                      market.cheapest_items ||
                      [];

                    const missingItems =
                      market.missing_items ||
                      [];

                    // Kullanıcının Market Sepeti içinde yaptığı
                    // ürün değişikliklerini toplam fiyata yansıt.
                    const displayedMarketTotal =
                      cheapestItems.reduce(
                        (total, originalItem) => {
                          const requestedName =
                            originalItem?.item ||
                            originalItem?.original_item ||
                            originalItem?.requested_item ||
                            originalItem?.item_name ||
                            productNameOrName(originalItem);

                          const overrideKey =
                            `${marketName}|||${requestedName}`;

                          const displayedItem =
                            marketBasketOverrides[overrideKey] ||
                            originalItem;

                          const basketQuantity =
                            Math.max(
                              1,
                              Number(
                                displayedItem?._basket_quantity ||
                                1
                              )
                            );

                          return (
                            total +
                            (
                              getBasketLineTotal(displayedItem, basketQuantity)
                            )
                          );
                        },
                        0
                      );

                    return (
                      <div
                        key={
                          marketName
                        }
                        className="bg-white dark:bg-slate-800 rounded-[18px] border border-slate-200/70 dark:border-slate-700/80 p-3 flex flex-col shadow-[0_4px_18px_rgba(15,23,42,0.035)]"
                      >

                        <div>

                          {/* MARKET BAŞLIK */}

                          <div
                            className={`rounded-xl border px-3 py-2 font-semibold text-[11px] mb-1.5 ${
                              marketStyle[
                                marketName
                              ].title
                            }`}
                          >
                            {
                              marketStyle[
                                marketName
                              ].label
                            }
                          </div>

                          {/* DURUM */}

                          <div className="flex items-center justify-end mb-1.5">

                            {isComplete ? (
                              <span className="inline-flex items-center rounded-full bg-emerald-50 px-2.5 py-1 text-[8.5px] font-semibold text-emerald-700 ring-1 ring-emerald-100 dark:bg-emerald-950/40 dark:text-emerald-300 dark:ring-emerald-900">
                                ✓ Tüm Ürünler Var
                              </span>
                            ) : (
                              <span className="inline-flex items-center rounded-full bg-amber-50 px-2.5 py-1 text-[8.5px] font-semibold text-amber-700 ring-1 ring-amber-100 dark:bg-amber-950/40 dark:text-amber-300 dark:ring-amber-900">
                                {
                                  missingItems.length
                                }{' '}
                                Eksik
                              </span>
                            )}

                          </div>

                          {/* ÜRÜNLER */}

                          <details className="group mt-1">
                            <summary className="mb-2 flex cursor-pointer list-none items-center justify-between rounded-xl bg-slate-50/80 dark:bg-slate-900/40 px-3 py-2.5 text-[10px] font-medium text-slate-500 dark:text-slate-300 ring-1 ring-slate-900/[0.04] transition hover:bg-slate-100/80 dark:hover:bg-slate-800 [&::-webkit-details-marker]:hidden">
                              <span>
                                {cheapestItems.length} ürün
                                {missingItems.length > 0
                                  ? ` · ${missingItems.length} eksik`
                                  : ' · liste tamam'}
                              </span>

                              <span className="flex items-center gap-1.5 font-semibold text-emerald-700 dark:text-emerald-400">
                                Sepeti incele
                                <span className="transition-transform group-open:rotate-180">
                                  ↓
                                </span>
                              </span>
                            </summary>

                            <div className="space-y-1">

                            {cheapestItems.map(
                              (originalItem, index) => {
                                const requestedName =
                                  originalItem?.item ||
                                  originalItem?.original_item ||
                                  originalItem?.requested_item ||
                                  originalItem?.item_name ||
                                  productNameOrName(originalItem);

                                const overrideKey =
                                  `${marketName}|||${requestedName}`;

                                const item =
                                  marketBasketOverrides[overrideKey] ||
                                  originalItem;

                                const basketQuantity =
                                  Math.max(
                                    1,
                                    Number(
                                      item?._basket_quantity ||
                                      1
                                    )
                                  );

                                const isOpen =
                                  openBasketProduct === overrideKey;

                                const itemData =
                                  getItemData(
                                    requestedName,
                                    marketName
                                  );

                                // Değiştir ekranında backend'in ürün kimliği
                                // kontrolünden geçmiş strict + güvenli alternatifleri
                                // birlikte göster.
                                //
                                // Böylece aynı ürünün farklı ambalajları
                                // (örn. tekli / 6x200 ml) kaybolmaz.
                                const currentDepotId =
                                  market?.depot_id != null
                                    ? String(market.depot_id)
                                    : null;

                                const productOptions = [
                                  ...(itemData?.options || []),
                                  ...(itemData?.alternatives || []),
                                ]
                                  // Aynı market zincirindeki güvenli ürün
                                  // seçeneklerini tüm uygun şubelerden göster.
                                  // Kullanıcı farklı şubedeki ürünü seçerse
                                  // backend yeniden optimize ederek gerçek
                                  // fiziksel şubeyi günceller.
                                  .sort(
                                    (a, b) =>
                                      Number(a?.price || 0) -
                                      Number(b?.price || 0)
                                  );

                                return (
                                  <div
                                    key={
                                      overrideKey ||
                                      item?.product_id ||
                                      item?.id ||
                                      index
                                    }
                                    className="bg-slate-50/55 dark:bg-slate-900/40 rounded-xl overflow-hidden ring-1 ring-slate-900/[0.04] dark:ring-slate-700/70"
                                  >

                                    <button
                                      type="button"
                                      onClick={() =>
                                        setOpenBasketProduct(
                                          isOpen
                                            ? null
                                            : overrideKey
                                        )
                                      }
                                      className="w-full px-3 pt-2.5 pb-1.5 text-left hover:bg-slate-100/80 dark:hover:bg-slate-800 transition"
                                    >

                                      <div className="flex items-start justify-between gap-2">

                                        <div className="flex items-start gap-2.5 min-w-0 flex-1">

                                          <div className="w-12 h-12 rounded-xl border border-slate-200 dark:border-slate-700 bg-white overflow-hidden flex items-center justify-center shrink-0">
                                            {item?.image || item?.image_url || item?.imageUrl ? (
                                              <img
                                                src={item?.image || item?.image_url || item?.imageUrl}
                                                alt={productNameOrName(item)}
                                                className="w-full h-full object-contain p-1"
                                                loading="lazy"
                                              />
                                            ) : (
                                              <span className="text-lg opacity-40">
                                                🛒
                                              </span>
                                            )}
                                          </div>

                                          <div className="min-w-0 flex-1">

                                            <div className="font-semibold text-[10.5px] leading-[1.3] line-clamp-1 text-slate-800 dark:text-slate-100">
                                              {productNameOrName(item)}
                                            </div>

                                          {getPurchaseDisplay(item) && (
                                            <div className="text-[10px] text-slate-500 dark:text-slate-400 mt-0.5 font-semibold">
                                              ⚖️ {getPurchaseDisplay(item)}
                                            </div>
                                          )}

                                          {item?._manual_product_selected === true && (
                                            <div className="mt-0.5">
                                              <span className="inline-flex items-center rounded-md bg-amber-50 dark:bg-amber-950/40 px-1.5 py-px text-[7.5px] font-semibold text-amber-700 dark:text-amber-300 border border-amber-200 dark:border-amber-800">
                                                ✋ Manuel seçildi
                                              </span>
                                            </div>
                                          )}

                                            <div className="font-semibold text-[10.5px] mt-0.5 text-slate-900 dark:text-white">
                                              {money(
                                                getBasketLineTotal(item, basketQuantity)
                                              )} TL
                                            </div>

                                          </div>

                                        </div>

                                        <div className="shrink-0 text-[9px] font-semibold text-emerald-700 dark:text-emerald-400 pt-0.5">
                                          {isOpen ? '▲ Kapat' : 'Değiştir ›'}
                                        </div>

                                      </div>

                                    </button>

                                    <div className="px-2.5 pb-1.5 flex items-center justify-between gap-2">
                                      <span className="text-[7.5px] font-medium text-slate-400">
                                        Sepet adedi
                                      </span>

                                      <div className="flex items-center gap-0.5 rounded-md border border-slate-200/80 dark:border-slate-800 bg-white dark:bg-slate-800 p-px">
                                        <button
                                          type="button"
                                          onClick={() => {
                                            const nextQuantity =
                                              Math.max(
                                                1,
                                                basketQuantity - 1
                                              );

                                            const nextOverrides = {
                                              ...marketBasketOverrides,
                                              [overrideKey]: {
                                                ...item,
                                                item:
                                                  requestedName,
                                                item_name:
                                                  requestedName,
                                                original_item:
                                                  requestedName,
                                                requested_item:
                                                  requestedName,
                                                market:
                                                  marketName,
                                                _basket_quantity:
                                                  nextQuantity,
                                              },
                                            };

                                            setMarketBasketOverrides(
                                              nextOverrides
                                            );

                                            reOptimizeWithOverrides(
                                              nextOverrides
                                            );
                                          }}
                                          disabled={
                                            basketQuantity <= 1
                                          }
                                          className="w-5 h-5 rounded font-semibold text-[10px] bg-slate-100 dark:bg-slate-700 disabled:opacity-30"
                                        >
                                          −
                                        </button>

                                        <div className="min-w-6 text-center font-semibold text-[10px]">
                                          {basketQuantity}
                                        </div>

                                        <button
                                          type="button"
                                          onClick={() => {
                                            const nextQuantity =
                                              basketQuantity + 1;

                                            const nextOverrides = {
                                              ...marketBasketOverrides,
                                              [overrideKey]: {
                                                ...item,
                                                item:
                                                  requestedName,
                                                item_name:
                                                  requestedName,
                                                original_item:
                                                  requestedName,
                                                requested_item:
                                                  requestedName,
                                                market:
                                                  marketName,
                                                _basket_quantity:
                                                  nextQuantity,
                                              },
                                            };

                                            setMarketBasketOverrides(
                                              nextOverrides
                                            );

                                            reOptimizeWithOverrides(
                                              nextOverrides
                                            );
                                          }}
                                          className="w-5 h-5 rounded font-semibold text-[10px] bg-emerald-50 dark:bg-emerald-950 text-emerald-700 dark:text-emerald-300 border border-emerald-100 dark:border-emerald-900"
                                        >
                                          +
                                        </button>
                                      </div>
                                    </div>

                                    {isOpen && (
                                      <div className="border-t border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 p-2.5">

                                        <div className="text-[9px] font-semibold text-slate-400 mb-2">
                                          {marketName} · Diğer uygun seçenekler
                                        </div>

                                        <div className="space-y-1 max-h-64 overflow-y-auto">

                                          {productOptions.length > 0 ? (

                                            productOptions.map(
                                              (product, optionIndex) => {

                                                const currentId =
                                                  item?.product_id ||
                                                  item?.id;

                                                const productId =
                                                  product?.product_id ||
                                                  product?.id;

                                                const isCurrent =
                                                  currentId &&
                                                  productId &&
                                                  currentId === productId;

                                                return (
                                                  <button
                                                    type="button"
                                                    key={
                                                      productId ||
                                                      `${overrideKey}-${optionIndex}`
                                                    }
                                                    onClick={() => {
                                                      const nextOverrides = {
                                                        ...marketBasketOverrides,
                                                        [overrideKey]: {
                                                          ...product,
                                                          item:
                                                            requestedName,
                                                          item_name:
                                                            requestedName,
                                                          original_item:
                                                            requestedName,
                                                          requested_item:
                                                            requestedName,
                                                          market:
                                                            marketName,
                                                          _manual_product_selected:
                                                            true,
                                                          _basket_quantity:
                                                            Math.max(
                                                              1,
                                                              Number(
                                                                marketBasketOverrides[
                                                                  overrideKey
                                                                ]?._basket_quantity ||
                                                                1
                                                              )
                                                            ),
                                                        },
                                                      };

                                                      setMarketBasketOverrides(
                                                        nextOverrides
                                                      );

                                                      setOpenBasketProduct(
                                                        null
                                                      );

                                                      reOptimizeWithOverrides(
                                                        nextOverrides
                                                      );
                                                    }}
                                                    className={`w-full rounded-lg border p-2 text-left transition ${
                                                      isCurrent
                                                        ? 'border-emerald-500 bg-emerald-50 dark:bg-emerald-950/30'
                                                        : 'border-slate-200 dark:border-slate-700 hover:border-emerald-400 hover:bg-slate-50 dark:hover:bg-slate-700'
                                                    }`}
                                                  >

                                                    <div className="flex items-start justify-between gap-3">

                                                      <div className="flex items-start gap-2 min-w-0 flex-1">

                                                        <div className="w-10 h-10 rounded-lg border border-slate-200 dark:border-slate-700 bg-white overflow-hidden flex items-center justify-center shrink-0">
                                                          {product?.image || product?.image_url || product?.imageUrl ? (
                                                            <img
                                                              src={product?.image || product?.image_url || product?.imageUrl}
                                                              alt={productNameOrName(product)}
                                                              className="w-full h-full object-contain p-1"
                                                              loading="lazy"
                                                            />
                                                          ) : (
                                                            <span className="text-sm opacity-40">
                                                              🛒
                                                            </span>
                                                          )}
                                                        </div>

                                                        <div className="min-w-0 flex-1">

                                                          <div className="text-[10px] font-semibold line-clamp-2">
                                                            {productNameOrName(product)}
                                                          </div>

                                                        {getPurchaseDisplay(product) && (
                                                          <div className="text-[9px] text-slate-400 mt-0.5">
                                                            ⚖️ {getPurchaseDisplay(product)}
                                                          </div>
                                                        )}

                                                        </div>

                                                        {isCurrent && (
                                                          <div className="text-[8px] font-extrabold text-emerald-600 dark:text-emerald-400 mt-0.5">
                                                            ✓ ŞU AN SEÇİLİ
                                                          </div>
                                                        )}

                                                      </div>

                                                      <div className="font-extrabold text-[10px] whitespace-nowrap">
                                                        {money(product.price)} TL
                                                      </div>

                                                    </div>

                                                  </button>
                                                );
                                              }
                                            )

                                          ) : (

                                            <div className="text-[9px] text-slate-400 text-center py-3">
                                              Bu markette başka uygun ürün bulunamadı.
                                            </div>

                                          )}

                                        </div>


                                        {item?._manual_product_selected === true && (
                                          <button
                                            type="button"
                                            onClick={() => {
                                              const nextOverrides = {
                                                ...marketBasketOverrides,
                                              };

                                              delete nextOverrides[
                                                overrideKey
                                              ];

                                              setMarketBasketOverrides(
                                                nextOverrides
                                              );

                                              setOpenBasketProduct(null);

                                              reOptimizeWithOverrides(
                                                nextOverrides
                                              );
                                            }}
                                            className="mt-2 w-full rounded-lg border border-slate-200/80 dark:border-slate-800 py-1.5 text-[9px] font-bold text-slate-500 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-700 transition"
                                          >
                                            ↩ Otomatik seçime dön
                                          </button>
                                        )}

                                      </div>
                                    )}

                                  </div>
                                );
                              }
                            )}

                            {/* EKSİK ÜRÜNLER */}

                            {missingItems.map(
                              (
                                item,
                                index
                              ) => (
                                <div
                                  key={
                                    index
                                  }
                                  className="text-[9.5px] text-amber-700 dark:text-amber-300 bg-amber-50/80 dark:bg-amber-950/40 border border-amber-100 dark:border-amber-900 px-2.5 py-2 rounded-lg"
                                >

                                  {typeof item ===
                                  'string'
                                    ? item
                                    : item?.item ||
                                      item?.item_name ||
                                      item?.original_item ||
                                      item?.requested_item ||
                                      'Ürün'}

                                  <div className="font-bold">
                                    Uygun ürün yok
                                  </div>

                                </div>
                              )
                            )}

                            </div>
                          </details>

                        </div>

                        {/* MARKET TOPLAM */}

                        {shoppingMode === 'online' && isComplete ? (
                          <div className="mt-3 pt-2 border-t border-slate-100 dark:border-slate-700 space-y-1">

                            <div className="flex justify-between text-[10px] text-slate-400">
                              <span>Ürünler:</span>
                              <span>
                                {money(
                                  displayedMarketTotal
                                )} TL
                              </span>
                            </div>

                            {(() => {
                              let automaticDeliveryFee = null;
                              let minimumCartAmount = null;

                              if (marketName === 'ŞOK') {
                                minimumCartAmount = 375;

                                if (displayedMarketTotal >= 1500) {
                                  automaticDeliveryFee = 0;
                                } else if (displayedMarketTotal >= 750) {
                                  automaticDeliveryFee = 49;
                                } else if (displayedMarketTotal >= 375) {
                                  automaticDeliveryFee = 79;
                                }
                              } else if (marketName === 'A101') {
                                automaticDeliveryFee =
                                  displayedMarketTotal >= 1250
                                    ? 0
                                    : 49;
                              } else if (marketName === 'CarrefourSA') {
                                minimumCartAmount = 500;

                                if (displayedMarketTotal >= 500) {
                                  automaticDeliveryFee = 0;
                                }
                              } else if (
                                deliveryFees[marketName] !== '' &&
                                deliveryFees[marketName] !== null &&
                                deliveryFees[marketName] !== undefined
                              ) {
                                automaticDeliveryFee = Number(
                                  deliveryFees[marketName]
                                );
                              }

                              const minimumNotMet =
                                minimumCartAmount !== null &&
                                displayedMarketTotal < minimumCartAmount;

                              return (
                                <>
                                  <div className="flex justify-between text-[10px] text-slate-400">
                                    <span>Teslimat:</span>
                                    <span>
                                      {minimumNotMet
                                        ? `Minimum sepet ${money(
                                            minimumCartAmount
                                          )} TL`
                                        : automaticDeliveryFee === null
                                          ? 'Bilinmiyor'
                                          : automaticDeliveryFee === 0
                                            ? 'Ücretsiz'
                                            : `${money(
                                                automaticDeliveryFee
                                              )} TL`}
                                    </span>
                                  </div>

                                  <div className="flex justify-between items-center pt-1 border-t border-slate-100 dark:border-slate-700">
                                    <span className="text-[10px] font-bold">
                                      Toplam:
                                    </span>

                                    <span className="text-sm font-extrabold">
                                      {minimumNotMet
                                        ? 'Minimum sepet karşılanmıyor'
                                        : automaticDeliveryFee === null
                                          ? 'Teslimat ücreti eksik'
                                          : `${money(
                                              displayedMarketTotal +
                                              automaticDeliveryFee
                                            )} TL`}
                                    </span>
                                  </div>
                                </>
                              );
                            })()}

                          </div>
                        ) : (
                          <div className="mt-2.5 pt-2.5 border-t border-slate-100 dark:border-slate-700 flex justify-between items-end gap-3">

                            <span className="text-slate-400 text-[9.5px] font-medium">
                              Toplam:
                            </span>

                            <span className="text-[17px] font-bold tracking-[-0.025em] text-slate-950 dark:text-white">
                              {isComplete
                                ? `${money(
                                    displayedMarketTotal
                                  )} TL`
                                : 'Eksikli Sepet'}
                            </span>

                          </div>
                        )}

                      </div>
                    );
                  }
                )}

                {/* ======================================= */}
                {/* KARMA SEPET */}
                {/* ======================================= */}

                <div
                  className={`${
                    shoppingRecommendation?.recommended_type ===
                    'single_market'
                      ? 'hidden '
                      : ''
                  }bg-gradient-to-br from-emerald-600 to-teal-700 dark:from-emerald-700 dark:to-teal-900 text-white rounded-xl p-3 flex flex-col justify-between shadow-md`}
                >

                  <div>

                    <div className="flex justify-between items-center font-bold">

                      <span>
                        ⚡ KARMA SEPET
                      </span>

                      <span className="text-[9px] bg-white text-emerald-800 font-extrabold px-1.5 py-0.5 rounded">
                        EN EKONOMİK
                      </span>

                    </div>

                    <div className="mt-2 space-y-1">

                      {selectedItems.length >
                      0 ? (
                        selectedItems.map(
                          (
                            product,
                            index
                          ) => (
                            <div
                              key={
                                product?.product_id ||
                                product?.id ||
                                index
                              }
                              className="bg-emerald-800/40 p-1.5 rounded"
                            >

                              <div className="font-medium line-clamp-2">
                                {productNameOrName(
                                  product
                                )}
                              </div>

                              {getPurchaseDisplay(product) && (
                                <div className="text-[10px] text-emerald-100/90 mt-0.5 font-semibold">
                                  ⚖️ {getPurchaseDisplay(product)}
                                </div>
                              )}

                              <div className="font-bold text-emerald-100 mt-0.5">
                                {
                                  product.market
                                }{' '}
                                ·{' '}
                                {money(
                                  Number(
                                    product.price ||
                                    0
                                  ) *
                                    Number(
                                      product.quantity ||
                                      1
                                    )
                                )}{' '}
                                TL
                              </div>

                            </div>
                          )
                        )
                      ) : (
                        <div className="text-[10px] opacity-80 pt-2">
                          Karma sepeti oluşturmak için butona bas.
                        </div>
                      )}

                    </div>

                  </div>

                  {/* KARMA TOPLAM */}

                  <div className="mt-3 pt-2 border-t border-emerald-400/40">

                    <div className="flex justify-between">

                      <span className="text-[10px] opacity-80">
                        {unknownDeliveryMarkets.length > 0
                          ? 'Bilinen Toplam:'
                          : 'Karma Toplam:'}
                      </span>

                      <span className="text-base font-black">
                        {money(
                          selectedGrandTotal
                        )}{' '}
                        TL
                      </span>

                    </div>

                    {selectedItems.length > 0 && (
                      <div className="mt-2 text-[9px] space-y-1 opacity-90">
                        <div className="flex justify-between">
                          <span>Ürünler</span>
                          <span>{money(selectedTotal)} TL</span>
                        </div>

                        <div className="flex justify-between">
                          <span>Bilinen teslimat</span>
                          <span>{money(knownDeliveryTotal)} TL</span>
                        </div>

                        {unknownDeliveryMarkets.length > 0 && (
                          <div className="bg-amber-100 text-amber-900 rounded p-1.5 mt-1 font-bold">
                            ⚠️ {unknownDeliveryMarkets.join(', ')} teslimat ücreti bilinmiyor. Bu ücretler toplama dahil değil.
                          </div>
                        )}
                      </div>
                    )}

                    {savings > 0 && (
                      <div className="mt-2 text-[10px] bg-white text-emerald-900 p-1.5 rounded font-black text-center">
                        🎉{' '}
                        {money(
                          savings
                        )}{' '}
                        TL TASARRUF
                      </div>
                    )}

                  </div>

                </div>

              </div>

            </section>

            {/* =========================================== */}
            {/* ÜRÜN KARŞILAŞTIRMA */}
            {/* =========================================== */}

            <details className="group rounded-[16px] sm:rounded-[20px] border border-slate-200/70 dark:border-slate-800 bg-white dark:bg-slate-800 overflow-hidden shadow-[0_4px_18px_rgba(15,23,42,0.035)]">

              <summary className="cursor-pointer list-none px-3.5 sm:px-4 py-3 sm:py-3.5 flex items-center justify-between gap-3 hover:bg-slate-50/80 dark:hover:bg-slate-700/40 transition [&::-webkit-details-marker]:hidden">
                <div>
                  <div className="font-bold text-[14px] tracking-[-0.015em] text-slate-950 dark:text-white">
                    Detaylı Ürün Karşılaştırması
                  </div>

                  <div className="text-[10px] text-slate-500 dark:text-slate-400 mt-0.5">
                    Aynı ürünü seçtiğin marketler arasında karşılaştır.
                  </div>
                </div>

                <span className="text-[10px] font-semibold text-emerald-700 dark:text-emerald-400">
                  <span className="group-open:hidden">Göster ▼</span>
                  <span className="hidden group-open:inline">Gizle ▲</span>
                </span>
              </summary>

              <section className="grid grid-cols-1 md:grid-cols-2 gap-3 p-3.5 border-t border-slate-100 dark:border-slate-700 bg-slate-50/35 dark:bg-slate-900/20 items-start">

              {requestedItems.map(
                (itemName) => {
                  // ---------------------------------------
                  // MARKET VERİLERİ
                  // ---------------------------------------

                  const migros =
                    getItemData(
                      itemName,
                      'Migros'
                    );

                  const sok =
                    getItemData(
                      itemName,
                      'ŞOK'
                    );

                  const a101 =
                    getItemData(
                      itemName,
                      'A101'
                    );

                  const bim =
                    getItemData(
                      itemName,
                      'BİM'
                    );

                  const carrefour =
                    getItemData(
                      itemName,
                      'CarrefourSA'
                    );

                  const tarimKredi =
                    getItemData(
                      itemName,
                      'Tarım Kredi'
                    );

                  // ---------------------------------------
                  // TÜM STRICT ÜRÜNLER
                  // ---------------------------------------

                  const allOptions = [
                    ...migros.options,
                    ...sok.options,
                    ...a101.options,
                    ...bim.options,
                    ...carrefour.options,
                    ...tarimKredi.options,
                  ];

                  // ---------------------------------------
                  // MARKALAR
                  // ---------------------------------------

                  const availableBrands =
                    [
                      ...new Set(
                        allOptions
                          .map(
                            (
                              product
                            ) =>
                              product?.brand ||
                              extractBrand(
                                productNameOrName(
                                  product
                                )
                              )
                          )
                          .filter(
                            Boolean
                          )
                      ),
                    ];

                  // ---------------------------------------
                  // BOYUTLAR
                  // ---------------------------------------

                  const availableSizes =
                    [
                      ...new Set(
                        allOptions.map(
                          extractSize
                        )
                      ),
                    ].filter(
                      (size) =>
                        size &&
                        size !==
                          'Diğer'
                    );

                  const currentBrand =
                    selectedBrands[
                      itemName
                    ] ||
                    'HEPSİ';

                  const currentSize =
                    selectedSizes[
                      itemName
                    ] ||
                    'HEPSİ';

                  // ---------------------------------------
                  // FİLTRELENMİŞ ÜRÜNLER
                  // ---------------------------------------

                  const migrosFiltered =
                    getFilteredProducts(
                      itemName,
                      migros.options
                    );

                  const sokFiltered =
                    getFilteredProducts(
                      itemName,
                      sok.options
                    );

                  const a101Filtered =
                    getFilteredProducts(
                      itemName,
                      a101.options
                    );

                  const bimFiltered =
                    getFilteredProducts(
                      itemName,
                      bim.options
                    );

                  const carrefourFiltered =
                    getFilteredProducts(
                      itemName,
                      carrefour.options
                    );

                  const tarimKrediFiltered =
                    getFilteredProducts(
                      itemName,
                      tarimKredi.options
                    );

                  const compatibleCount =
                    allOptions.length;

                  const alternativeCount =
                    migros.alternatives.length +
                    sok.alternatives.length +
                    a101.alternatives.length +
                    bim.alternatives.length +
                    carrefour.alternatives.length +
                    tarimKredi.alternatives.length;

                  const isOpen =
                    openItems[
                      itemName
                    ] === true;

                  const selected =
                    selectedProducts[
                      itemName
                    ];

                  const marketColumns =
                    [
                      {
                        name: 'Migros',
                        filtered: migrosFiltered,
                        alternatives: migros.alternatives,
                      },
                      {
                        name: 'ŞOK',
                        filtered: sokFiltered,
                        alternatives: sok.alternatives,
                      },
                      {
                        name: 'A101',
                        filtered: a101Filtered,
                        alternatives: a101.alternatives,
                      },
                      {
                        name: 'BİM',
                        filtered: bimFiltered,
                        alternatives: bim.alternatives,
                      },
                      {
                        name: 'CarrefourSA',
                        filtered: carrefourFiltered,
                        alternatives: carrefour.alternatives,
                      },
                      {
                        name: 'Tarım Kredi',
                        filtered: tarimKrediFiltered,
                        alternatives: tarimKredi.alternatives,
                      },
                    ];

                  const visibleMarketColumns =
                    marketColumns.filter(
                      (market) =>
                        selectedMarkets.includes(
                          market.name
                        )
                    );


                  const foundMarketCount =
                    visibleMarketColumns.filter(
                      (market) => market.filtered.length > 0
                    ).length;

                  return (
                    <div
                      key={
                        itemName
                      }
                      className={`bg-white dark:bg-slate-800 rounded-2xl border overflow-hidden transition-all shadow-[0_1px_3px_rgba(15,23,42,0.025)] ${
                        isOpen
                          ? 'md:col-span-2 border-emerald-200/80 dark:border-emerald-900/70 shadow-[0_8px_28px_rgba(15,23,42,0.055)]'
                          : 'border-slate-200/70 dark:border-slate-800 hover:border-emerald-200 dark:hover:border-emerald-900/70 hover:shadow-[0_5px_18px_rgba(15,23,42,0.045)]'
                      }`}
                    >

                      {/* ================================= */}
                      {/* ÜRÜN BAŞLIK */}
                      {/* ================================= */}

                      <div className="p-3.5 flex justify-between items-center border-b border-slate-100 dark:border-slate-700 gap-3">

                        <button
                          type="button"
                          onClick={() =>
                            toggleItem(
                              itemName
                            )
                          }
                          className="flex items-center gap-2 text-left flex-1"
                        >

                          <span className="font-semibold text-[12px] text-slate-900 dark:text-white">
                            {itemName}
                          </span>

                          <span className="text-[9.5px] font-medium text-slate-400 dark:text-slate-500">
                            {foundMarketCount}{' '}
                            markette bulundu
                          </span>

                          {alternativeCount >
                            0 && (
                            <span className="text-[10px] text-amber-500">
                              ·{' '}
                              {
                                alternativeCount
                              }{' '}
                              alternatif
                            </span>
                          )}

                          <span className="text-slate-400 font-bold">
                            {isOpen
                              ? '⌃'
                              : '⌄'}
                          </span>

                        </button>

                        {/* SEÇİLEN ÜRÜN */}

                        {selected && (
                          <div className="flex items-center gap-2 bg-emerald-50/80 dark:bg-emerald-950/60 px-2.5 py-1.5 rounded-xl ring-1 ring-emerald-100 dark:ring-emerald-900">

                            <span className="text-[11px] font-bold text-emerald-800 dark:text-emerald-300">
                              ✓{' '}
                              {
                                selected.market
                              }
                              :{' '}
                              {money(
                                Number(
                                  selected.price ||
                                  0
                                ) *
                                  Number(
                                    selected.quantity ||
                                    1
                                  )
                              )}{' '}
                              TL
                            </span>

                            <div className="flex items-center bg-white dark:bg-slate-800 border border-emerald-300 dark:border-emerald-700 rounded">

                              <button
                                type="button"
                                onClick={() =>
                                  handleQuantityChange(
                                    itemName,
                                    -1
                                  )
                                }
                                className="px-1.5 py-0.5 font-bold"
                              >
                                −
                              </button>

                              <span className="font-bold px-1">
                                {selected.quantity ||
                                  1}
                              </span>

                              <button
                                type="button"
                                onClick={() =>
                                  handleQuantityChange(
                                    itemName,
                                    1
                                  )
                                }
                                className="px-1.5 py-0.5 font-bold"
                              >
                                +
                              </button>

                            </div>

                          </div>
                        )}

                      </div>

                      {/* ================================= */}
                      {/* AÇIK ÜRÜN İÇERİĞİ */}
                      {/* ================================= */}

                      {isOpen && (
                        <div className="p-3.5 bg-slate-50/60 dark:bg-slate-900/50 space-y-3">

                          {/* ============================= */}
                          {/* FİLTRELER */}
                          {/* ============================= */}

                          <details className="group overflow-hidden rounded-lg border border-slate-200/80 dark:border-slate-700 bg-white dark:bg-slate-800">

                            <summary className="cursor-pointer list-none px-2.5 py-2 flex items-center justify-between gap-3 hover:bg-slate-50 dark:hover:bg-slate-700/40 transition [&::-webkit-details-marker]:hidden">

                              <span className="text-[9.5px] font-semibold text-slate-600 dark:text-slate-300">
                                Filtrele
                              </span>

                              <span className="flex items-center gap-2 text-[8.5px] font-medium text-slate-400">
                                Marka · Boyut

                                <span className="group-open:hidden">
                                  ↓
                                </span>

                                <span className="hidden group-open:inline">
                                  ↑
                                </span>
                              </span>

                            </summary>

                            <div className="border-t border-slate-100 dark:border-slate-700 p-2.5 space-y-2">

                            {/* MARKA */}

                            {availableBrands.length >
                              0 && (
                              <div className="flex gap-1.5 flex-wrap items-center">

                                <span className="font-semibold text-slate-400">
                                  Marka:
                                </span>

                                <button
                                  type="button"
                                  onClick={() =>
                                    setSelectedBrands(
                                      (
                                        prev
                                      ) => ({
                                        ...prev,

                                        [itemName]:
                                          'HEPSİ',
                                      })
                                    )
                                  }
                                  className={`px-2 py-0.5 rounded ${
                                    currentBrand ===
                                    'HEPSİ'
                                      ? 'bg-slate-800 dark:bg-slate-100 text-white dark:text-slate-900'
                                      : 'bg-slate-100 dark:bg-slate-700 text-slate-600 dark:text-slate-300'
                                  }`}
                                >
                                  Hepsi
                                </button>

                                {availableBrands.map(
                                  (
                                    brand
                                  ) => (
                                    <button
                                      type="button"
                                      key={
                                        brand
                                      }
                                      onClick={() =>
                                        setSelectedBrands(
                                          (
                                            prev
                                          ) => ({
                                            ...prev,

                                            [itemName]:
                                              brand,
                                          })
                                        )
                                      }
                                      className={`px-2 py-0.5 rounded ${
                                        currentBrand ===
                                        brand
                                          ? 'bg-emerald-600 text-white'
                                          : 'bg-slate-100 dark:bg-slate-700 text-slate-600 dark:text-slate-300'
                                      }`}
                                    >
                                      {brand}
                                    </button>
                                  )
                                )}

                              </div>
                            )}

                            {/* BOYUT */}

                            {availableSizes.length >
                              0 && (
                              <div className="flex gap-1.5 flex-wrap items-center pt-2 border-t border-slate-100 dark:border-slate-700">

                                <span className="font-semibold text-slate-400">
                                  Boyut:
                                </span>

                                <button
                                  type="button"
                                  onClick={() =>
                                    setSelectedSizes(
                                      (
                                        prev
                                      ) => ({
                                        ...prev,

                                        [itemName]:
                                          'HEPSİ',
                                      })
                                    )
                                  }
                                  className={`px-2 py-0.5 rounded ${
                                    currentSize ===
                                    'HEPSİ'
                                      ? 'bg-slate-800 dark:bg-slate-100 text-white dark:text-slate-900'
                                      : 'bg-slate-100 dark:bg-slate-700 text-slate-600 dark:text-slate-300'
                                  }`}
                                >
                                  Hepsi
                                </button>

                                {availableSizes.map(
                                  (
                                    size
                                  ) => (
                                    <button
                                      type="button"
                                      key={
                                        size
                                      }
                                      onClick={() =>
                                        setSelectedSizes(
                                          (
                                            prev
                                          ) => ({
                                            ...prev,

                                            [itemName]:
                                              size,
                                          })
                                        )
                                      }
                                      className={`px-2 py-0.5 rounded ${
                                        normalizeSizeForCompare(
                                          currentSize
                                        ) ===
                                        normalizeSizeForCompare(
                                          size
                                        )
                                          ? 'bg-blue-600 text-white'
                                          : 'bg-slate-100 dark:bg-slate-700 text-slate-600 dark:text-slate-300'
                                      }`}
                                    >
                                      {size}
                                    </button>
                                  )
                                )}

                              </div>
                            )}

                          </div>

                          </details>

                          {/* ============================= */}
                          {/* MARKET KARŞILAŞTIRMA */}
                          {/* ============================= */}

                          <div className="space-y-1.5">

                            {(() => {
                              const overallCheapestPrice =
                                Math.min(
                                  ...visibleMarketColumns
                                    .map((market) => {
                                      if (
                                        !market.filtered ||
                                        market.filtered.length === 0
                                      ) {
                                        return Infinity;
                                      }

                                      return Math.min(
                                        ...market.filtered.map(
                                          (product) =>
                                            Number(
                                              product?.price ??
                                              Infinity
                                            )
                                        )
                                      );
                                    })
                                );

                              return visibleMarketColumns.map(
                              (market) => {
                                const cheapestMarketProduct =
                                  market.filtered.length > 0
                                    ? [...market.filtered].sort(
                                        (a, b) =>
                                          Number(a?.price || 0) -
                                          Number(b?.price || 0)
                                      )[0]
                                    : null;

                                const isOverallCheapest =
                                  cheapestMarketProduct &&
                                  Number(
                                    cheapestMarketProduct.price
                                  ) === overallCheapestPrice;

                                const selectedKey =
                                  selected?.product_id ||
                                  selected?.id;

                                const cheapestKey =
                                  cheapestMarketProduct?.product_id ||
                                  cheapestMarketProduct?.id;

                                const isSelected =
                                  selected &&
                                  selected.market === market.name &&
                                  selectedKey &&
                                  cheapestKey &&
                                  selectedKey === cheapestKey;

                                return (
                                  <div
                                    key={market.name}
                                    className="overflow-hidden rounded-lg border border-slate-200/80 dark:border-slate-700 bg-white dark:bg-slate-800"
                                  >
                                    <div className="flex items-center justify-between gap-3 border-b border-slate-100 dark:border-slate-700 px-2.5 py-1.5">
                                      <div
                                        className={`inline-flex rounded-md border px-2 py-0.5 text-[9px] font-semibold ${
                                          marketStyle[
                                            market.name
                                          ].title
                                        }`}
                                      >
                                        {
                                          marketStyle[
                                            market.name
                                          ].label
                                        }
                                      </div>

                                      <div className="flex items-center gap-2">
                                        {isOverallCheapest && (
                                          <span className="inline-flex items-center rounded-full bg-emerald-50 px-2 py-0.5 text-[8px] font-semibold text-emerald-700 ring-1 ring-emerald-100 dark:bg-emerald-950/40 dark:text-emerald-300 dark:ring-emerald-900">
                                            En ucuz
                                          </span>
                                        )}

                                        <span className="text-[8.5px] font-medium text-slate-400">
                                          {market.filtered.length > 0
                                            ? `${market.filtered.length} uygun seçenek`
                                            : 'Bulunamadı'}
                                        </span>
                                      </div>
                                    </div>

                                    {cheapestMarketProduct ? (
                                      <button
                                        type="button"
                                        onClick={() =>
                                          handleSelect(
                                            itemName,
                                            cheapestMarketProduct,
                                            market.name
                                          )
                                        }
                                        className={`w-full px-2.5 py-2 text-left transition ${
                                          isSelected
                                            ? marketStyle[
                                                market.name
                                              ].selected
                                            : 'hover:bg-slate-50 dark:hover:bg-slate-700/50'
                                        }`}
                                      >
                                        <div className="flex items-start justify-between gap-4">

                                          <div className="min-w-0 flex-1">
                                            <div className="line-clamp-1 text-[10.5px] font-semibold leading-tight text-slate-800 dark:text-slate-100">
                                              {productNameOrName(
                                                cheapestMarketProduct
                                              )}
                                            </div>

                                            {cheapestMarketProduct.match_label && (
                                              <div className="mt-0.5 text-[8.5px] text-slate-400">
                                                {
                                                  cheapestMarketProduct.match_label
                                                }
                                              </div>
                                            )}
                                          </div>

                                          <div className="shrink-0 text-right">
                                            <div
                                              className={`text-[12px] font-semibold ${
                                                marketStyle[
                                                  market.name
                                                ].price
                                              }`}
                                            >
                                              {money(
                                                cheapestMarketProduct.price
                                              )}{' '}
                                              TL
                                            </div>

                                            {isSelected && (
                                              <div className="mt-0.5 text-[8px] font-semibold text-emerald-600 dark:text-emerald-400">
                                                ✓ Seçildi
                                              </div>
                                            )}
                                          </div>

                                        </div>
                                      </button>
                                    ) : (
                                      <div className="px-2.5 py-2 text-[9.5px] text-slate-400">
                                        Bu markette uygun ürün bulunamadı.
                                      </div>
                                    )}

                                    {market.filtered.length > 1 && (
                                      <details className="group border-t border-slate-100 dark:border-slate-700">
                                        <summary className="cursor-pointer list-none px-2.5 py-1.5 text-[8.5px] font-semibold text-slate-500 hover:bg-slate-50 dark:hover:bg-slate-700/40 [&::-webkit-details-marker]:hidden">
                                          <span className="group-open:hidden">
                                            Diğer {market.filtered.length - 1} seçeneği gör ↓
                                          </span>
                                          <span className="hidden group-open:inline">
                                            Diğer seçenekleri gizle ↑
                                          </span>
                                        </summary>

                                        <div className="border-t border-slate-100 dark:border-slate-700">
                                          {[...market.filtered]
                                            .sort(
                                              (a, b) =>
                                                Number(a?.price || 0) -
                                                Number(b?.price || 0)
                                            )
                                            .slice(1)
                                            .map(
                                              (product, index) => {
                                                const productKey =
                                                  product?.product_id ||
                                                  product?.id;

                                                const optionSelected =
                                                  selected &&
                                                  selected.market ===
                                                    market.name &&
                                                  selectedKey &&
                                                  productKey &&
                                                  selectedKey ===
                                                    productKey;

                                                return (
                                                  <button
                                                    key={
                                                      productKey ||
                                                      index
                                                    }
                                                    type="button"
                                                    onClick={() =>
                                                      handleSelect(
                                                        itemName,
                                                        product,
                                                        market.name
                                                      )
                                                    }
                                                    className={`w-full border-b border-slate-100 dark:border-slate-700 px-2.5 py-1.5 text-left last:border-b-0 ${
                                                      optionSelected
                                                        ? marketStyle[
                                                            market.name
                                                          ].selected
                                                        : 'hover:bg-slate-50 dark:hover:bg-slate-700/50'
                                                    }`}
                                                  >
                                                    <div className="flex items-start justify-between gap-3">
                                                      <div className="min-w-0 flex-1">
                                                        <div className="line-clamp-1 text-[9.5px] font-medium text-slate-700 dark:text-slate-200">
                                                          {productNameOrName(
                                                            product
                                                          )}
                                                        </div>

                                                        {product.match_label && (
                                                          <div className="mt-0.5 text-[8px] text-slate-400">
                                                            {
                                                              product.match_label
                                                            }
                                                          </div>
                                                        )}
                                                      </div>

                                                      <div
                                                        className={`shrink-0 text-[10px] font-semibold ${
                                                          marketStyle[
                                                            market.name
                                                          ].price
                                                        }`}
                                                      >
                                                        {money(
                                                          product.price
                                                        )}{' '}
                                                        TL
                                                      </div>
                                                    </div>
                                                  </button>
                                                );
                                              }
                                            )}
                                        </div>
                                      </details>
                                    )}

                                  </div>
                                );
                              }
                            )})()}

                          </div>

                          {/* ============================= */}
                          {/* ALTERNATİFLER */}
                          {/* ============================= */}

                          {alternativeCount > 0 && (
                            <details className="group overflow-hidden rounded-lg border border-amber-200/80 dark:border-amber-900 bg-amber-50/40 dark:bg-amber-950/20">

                              <summary className="cursor-pointer list-none px-2.5 py-2 flex items-center justify-between gap-3 hover:bg-amber-50 dark:hover:bg-amber-950/30 transition [&::-webkit-details-marker]:hidden">

                                <span className="text-[9.5px] font-semibold text-amber-700 dark:text-amber-300">
                                  Alternatif ürünler
                                  <span className="ml-1 text-[8.5px] font-medium text-amber-500">
                                    {alternativeCount}
                                  </span>
                                </span>

                                <span className="text-[8.5px] font-semibold text-amber-600 dark:text-amber-400">

                                  <span className="group-open:hidden">
                                    Gör ↓
                                  </span>

                                  <span className="hidden group-open:inline">
                                    Gizle ↑
                                  </span>

                                </span>

                              </summary>

                              <div className="border-t border-amber-100 dark:border-amber-900 p-2.5">



                              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">

                                {visibleMarketColumns.map(
                                  (market) => (
                                    <div
                                      key={`alternative-${market.name}`}
                                      className="space-y-1"
                                    >

                                      <div className="text-[9px] font-bold text-slate-400 text-center">
                                        {
                                          marketStyle[
                                            market.name
                                          ].label
                                        }
                                      </div>

                                      {market.alternatives.length > 0 ? (
                                        market.alternatives
                                          .slice(0, 3)
                                          .map(
                                            (
                                              product,
                                              index
                                            ) => (
                                              <div
                                                key={
                                                  product?.product_id ||
                                                  product?.id ||
                                                  index
                                                }
                                                className="bg-white dark:bg-slate-800 border border-amber-100 dark:border-amber-900 rounded p-1.5"
                                              >

                                                <div className="font-medium text-[10px] line-clamp-2">
                                                  {productNameOrName(
                                                    product
                                                  )}
                                                </div>

                                                <div className="font-bold text-[10px] text-amber-700 dark:text-amber-300 mt-1">
                                                  {money(
                                                    product.price
                                                  )}{' '}
                                                  TL
                                                </div>

                                                <div className="text-[9px] text-amber-500 mt-0.5">
                                                  {product.match_label ||
                                                    'Alternatif'}
                                                </div>

                                              </div>
                                            )
                                          )
                                      ) : (
                                        <div className="text-[9px] text-slate-400 text-center py-2">
                                          Alternatif yok
                                        </div>
                                      )}

                                    </div>
                                  )
                                )}

                              </div>

                              </div>

                            </details>
                          )}

                        </div>
                      )}

                    </div>
                  );
                }
              )}

              {/* HİÇ ÜRÜN YOKSA */}

              {requestedItems.length === 0 && (
                <div className="bg-white dark:bg-slate-800 border border-slate-200/80 dark:border-slate-800 rounded-xl p-5 text-center text-slate-400">
                  Karşılaştırılacak ürün bulunamadı.
                </div>
              )}

              </section>

            </details>

          </div>
        )}

        {/* ============================================= */}
        {/* İLK EKRAN BİLGİSİ */}
        {/* ============================================= */}

        {false && !data && (
          <section className="bg-white dark:bg-slate-800 border border-slate-200/80 dark:border-slate-800 rounded-xl p-5 shadow-sm">

            <div className="max-w-2xl mx-auto text-center">

              <div className="text-2xl mb-2">
                🛒
              </div>

              <h2 className="font-extrabold text-sm text-slate-800 dark:text-slate-100">
                Alışveriş listeni yaz
              </h2>

              <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1 leading-relaxed">
                netSepet ürünlerini Migros, ŞOK, A101, BİM, CarrefourSA ve Tarım Kredi arasında karşılaştırır ve en ekonomik seçenekleri bulur.
              </p>

              <div className="grid sm:grid-cols-3 gap-2 mt-4 text-left">

                <div className="border border-slate-100 dark:border-slate-700 rounded-lg p-3 bg-white dark:bg-slate-950/40">
                  <div className="font-bold text-[11px]">
                    🔎 Akıllı Arama
                  </div>

                  <div className="text-[10px] text-slate-400 mt-1">
                    Ürün yazarken önerileri görüntüle.
                  </div>
                </div>

                <div className="border border-slate-100 dark:border-slate-700 rounded-lg p-3 bg-white dark:bg-slate-950/40">
                  <div className="font-bold text-[11px]">
                    📊 Karşılaştır
                  </div>

                  <div className="text-[10px] text-slate-400 mt-1">
                    Aynı ürünü farklı marketlerde karşılaştır.
                  </div>
                </div>

                <div className="border border-slate-100 dark:border-slate-700 rounded-lg p-3 bg-white dark:bg-slate-950/40">
                  <div className="font-bold text-[11px]">
                    ⚡ Karma Sepet
                  </div>

                  <div className="text-[10px] text-slate-400 mt-1">
                    Ürünleri en ucuz marketlerden otomatik seç.
                  </div>
                </div>

              </div>

            </div>

          </section>
        )}

      </div>

      {/* =============================================== */}
      {/* ALT BİLGİ */}
      {/* =============================================== */}

      <footer className="max-w-[1380px] mx-auto px-3 sm:px-6 lg:px-8 mt-8 sm:mt-10">

        <div className="border-t border-slate-200 dark:border-slate-700 pt-3 text-center text-[9px] text-slate-400">

          netSepet · Fiyatlar marketlerden alınan güncel verilere göre değişebilir.

        </div>

      </footer>

    </main>
  );
}
