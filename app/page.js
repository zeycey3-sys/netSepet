'use client';

import { useEffect, useMemo, useState } from 'react';
import Image from 'next/image';

// ======================================================
// YARDIMCI FONKSİYONLAR
// ======================================================

function money(value) {
  return Number(value || 0).toFixed(2);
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


function getPurchaseDisplay(product) {
  const purchaseQuantity = Number(
    product?.purchase_quantity ?? 1
  );

  const productName = String(
    productNameOrName(product) || ''
  );

  const normalizedName =
    productName.toLocaleLowerCase('tr-TR');

  // YUMURTA:
  // 15'li / 15li / 15 li -> 15 adet
  if (normalizedName.includes('yumurta')) {
    const match = normalizedName.match(
      /(\d+)\s*['’]?\s*li\b/i
    );

    if (match) {
      return `${Number(match[1])} adet`;
    }

    // Ürün yumurtaysa 63-72 G gibi ağırlığı
    // satın alma miktarı olarak göstermiyoruz.
    return null;
  }

  const size = extractSize(product);

  const unit = String(
    product?.unit || ''
  ).toUpperCase();

  // KG ile tartılan ürün
  if (
    purchaseQuantity > 0 &&
    purchaseQuantity < 1 &&
    /\b(kg|kilo)\b/i.test(normalizedName)
  ) {
    return `${purchaseQuantity} KG`;
  }

  // 2 litre süt -> 2 adet × 1 L
  if (
    purchaseQuantity > 1 &&
    size &&
    size !== 'Diğer'
  ) {
    return `${purchaseQuantity} adet × ${size}`;
  }

  if (
    purchaseQuantity === 1 &&
    size &&
    size !== 'Diğer'
  ) {
    return size;
  }

  return null;
}

export default function Home() {
  // ====================================================
  // STATE
  // ====================================================

  const [userInput, setUserInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState(null);

  // NETSEPET SHOPPING MODE V1
  const [shoppingMode, setShoppingMode] =
    useState('practical');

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
    'Macrocenter',
  ];

  // Kullanıcının karşılaştırmaya dahil etmek istediği marketler
  const [selectedMarkets, setSelectedMarkets] =
    useState([
      'Migros',
      'ŞOK',
      'A101',
      'Macrocenter',
    ]);

  // Boş string = teslimat ücreti bilinmiyor.
  const [deliveryFees, setDeliveryFees] =
    useState({
      Migros: '',
      ŞOK: '',
      A101: '',
      Macrocenter: '',
    });

  const toggleMarket = (marketName) => {
    setSelectedMarkets((prev) => {
      if (prev.includes(marketName)) {
        // En az bir market seçili kalsın.
        if (prev.length === 1) {
          return prev;
        }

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

  // ====================================================
  // CANLI ÜRÜN ÖNERİLERİ
  // ====================================================

  useEffect(() => {
    const query = activeSearchPart.trim();

    if (
      query.length < 2 ||
      smartProduct
    ) {
      setSmartSuggestions([]);
      setSmartSuggestionLoading(false);
      return;
    }

    const controller =
      new AbortController();

    // Kullanıcı yazmayı bıraktıktan
    // 450 ms sonra backend'e sor.
    const timer = setTimeout(
      async () => {
        try {
          setSmartSuggestionLoading(true);

          const response = await fetch(
            `http://127.0.0.1:8000/api/product-suggestions?q=${encodeURIComponent(
              query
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

          const json =
            await response.json();

          setSmartSuggestions(
            Array.isArray(
              json.suggestions
            )
              ? json.suggestions
              : []
          );
        } catch (error) {
          if (
            error.name !==
            'AbortError'
          ) {
            console.error(
              'Ürün önerisi alınamadı:',
              error
            );

            setSmartSuggestions(
              []
            );
          }
        } finally {
          if (
            !controller.signal
              .aborted
          ) {
            setSmartSuggestionLoading(
              false
            );
          }
        }
      },
      450
    );

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [
    activeSearchPart,
    smartProduct,
  ]);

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
        Macrocenter: {
      title:
        'text-violet-700 bg-violet-50 border-violet-100 dark:bg-violet-950/50 dark:text-violet-300 dark:border-violet-900',

      price:
        'text-violet-700 dark:text-violet-400',

      selected:
        'border-violet-500 bg-violet-50 dark:bg-violet-950/50 ring-1 ring-violet-300 dark:ring-violet-700',

      label:
        '🟣 MACROCENTER',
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

    setDarkMode(isDark);

    if (isDark) {
      document.documentElement.classList.add(
        'dark'
      );
    } else {
      document.documentElement.classList.remove(
        'dark'
      );
    }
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

  const handleOptimize = async () => {
    if (!userInput.trim()) {
      alert(
        'Lütfen en az bir ürün yaz.'
      );

      return;
    }

    setLoading(true);

    try {
      const response = await fetch(
        'http://127.0.0.1:8000/api/ai-optimize',
        {
          method: 'POST',

          headers: {
            'Content-Type':
              'application/json',
          },

          body: JSON.stringify({
            user_input:
              userInput,
          }),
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
      console.error(error);

      alert(
        `Backend sunucusuna bağlanılamadı.\n\n${error.message}`
      );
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

  const bestSinglePlan =
    recommendationComparison?.best_single_market ||
    null;

  const bestTwoPlan =
    recommendationComparison?.best_two_markets ||
    null;

  const mixedPlan =
    recommendationComparison?.mixed ||
    null;

  const recommendationSavings =
    shoppingRecommendation?.savings ||
    {};

  // ====================================================
  // NETSEPET MOD + TASARRUF HESAPLAMA
  // ====================================================

  const singlePlanTotal =
    Number(bestSinglePlan?.total);

  const twoPlanTotal =
    Number(bestTwoPlan?.total);

  const mixedPlanTotal =
    Number(mixedPlan?.total);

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

  const effectiveShoppingMode =
    shoppingMode === 'cheapest' &&
    !hasMixedSaving
      ? hasTwoMarketSaving
        ? 'balanced'
        : 'practical'
      : shoppingMode === 'balanced' &&
          !hasTwoMarketSaving
        ? 'practical'
        : shoppingMode;

  const activeShoppingPlan =
    effectiveShoppingMode === 'cheapest' &&
    mixedPlan
      ? {
          type: 'cheapest',
          label: 'En Ucuz',
          icon: '⚡',
          total: mixedPlanTotal,
          markets:
            mixedPlan?.markets || [],
          marketCount:
            mixedPlan?.market_count ||
            mixedPlan?.markets?.length ||
            0,
        }
      : effectiveShoppingMode ===
            'balanced' &&
          bestTwoPlan
        ? {
            type: 'balanced',
            label: 'Dengeli',
            icon: '⚖️',
            total: twoPlanTotal,
            markets:
              bestTwoPlan?.markets || [],
            marketCount:
              bestTwoPlan?.markets?.length ||
              0,
          }
        : bestSinglePlan
          ? {
              type: 'practical',
              label: 'En Pratik',
              icon: '🏪',
              total: singlePlanTotal,
              markets:
                bestSinglePlan?.market
                  ? [
                      bestSinglePlan.market,
                    ]
                  : [],
              marketCount: 1,
            }
          : null;

  const activeSaving =
    activeShoppingPlan &&
    hasSinglePlan
      ? Math.max(
          0,
          singlePlanTotal -
            Number(
              activeShoppingPlan.total
            )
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

  const showTwoPlan =
    Boolean(bestTwoPlan) &&
    (
      !bestSinglePlan ||
      isMeaningfulSaving(
        bestSinglePlan?.total,
        bestTwoPlan?.total
      ) ||
      shoppingRecommendation?.recommended_type ===
        'two_markets'
    );

  const mixedComparisonBase =
    showTwoPlan && bestTwoPlan
      ? bestTwoPlan?.total
      : bestSinglePlan?.total;

  const showMixedPlan =
    Boolean(mixedPlan) &&
    (
      !mixedComparisonBase ||
      isMeaningfulSaving(
        mixedComparisonBase,
        mixedPlan?.total
      ) ||
      shoppingRecommendation?.recommended_type ===
        'mixed'
    );

  const visiblePlanCount =
    1 +
    (showTwoPlan ? 1 : 0) +
    (showMixedPlan ? 1 : 0);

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

          function getPurchaseDisplay(product) {
  const purchaseQuantity = Number(
    product?.purchase_quantity ?? 1
  );

  const size = extractSize(product);

  // Tartılarak satılan ürün:
  // Örn. yarım kilo kıyma
  const unit = String(product?.unit || '').toUpperCase();
  const productName = String(
    productNameOrName(product)
  ).toLocaleLowerCase('tr-TR');

  const isKgPricedProduct =
    ['GRAM', 'GR', 'G', 'KG'].includes(unit) &&
    /\b(kg|kilo)\b/i.test(productName);

  if (
    isKgPricedProduct &&
    purchaseQuantity > 0 &&
    purchaseQuantity < 1
  ) {
    return `${purchaseQuantity} KG`;
  }

  // Paketli ürün:
  // 2 litre süt + 1 L paket = 2 adet × 1 L
  if (
    purchaseQuantity > 1 &&
    size &&
    size !== 'Diğer'
  ) {
    return `${purchaseQuantity} adet × ${size}`;
  }

  if (
    purchaseQuantity === 1 &&
    size &&
    size !== 'Diğer'
  ) {
    return size;
  }

  return null;
}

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
      if (selectedMarkets.length === 0) {
        alert(
          'En az bir market seçmelisin.'
        );
        return;
      }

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
    <main className="min-h-screen bg-slate-50 dark:bg-slate-900 text-slate-800 dark:text-slate-100 pb-24 text-xs font-sans transition-colors">

      {/* =============================================== */}
      {/* HEADER */}
      {/* =============================================== */}

      <header className="bg-white dark:bg-slate-800 border-b border-slate-200 dark:border-slate-700 sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 py-2.5 flex justify-between items-center">

          <div className="flex items-center gap-2">
            <Image
              src="/logo.png"
              alt="netSepet Logo"
              width={28}
              height={28}
              className="rounded-lg shadow-sm"
            />

            <span className="text-base font-extrabold tracking-tight">
              <span className="text-emerald-600 dark:text-emerald-400">
                net
              </span>
              Sepet
            </span>
          </div>

          <div className="flex items-center gap-3">
            <span className="hidden sm:block text-[11px] font-medium bg-emerald-50 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300 px-2.5 py-0.5 rounded-full border border-emerald-100 dark:border-emerald-800">
              Migros · ŞOK · A101 · Macrocenter
            </span>

            <button
              type="button"
              onClick={
                toggleDarkMode
              }
              className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-100 dark:bg-slate-700"
            >
              {darkMode
                ? '☀️'
                : '🌙'}
            </button>
          </div>

        </div>
      </header>

      <div className="max-w-7xl mx-auto px-4 mt-4 space-y-4">

        {/* ============================================= */}
        {/* ARAMA */}
        {/* ============================================= */}

        <section className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-4 shadow-sm space-y-3">

          {/* ŞABLONLAR */}

          <div className="flex items-center gap-2 flex-wrap pb-2 border-b border-slate-100 dark:border-slate-700">

            <span className="text-[11px] font-bold text-slate-500 dark:text-slate-400">
              📌 Kayıtlı Şablonlarım:
            </span>

            {Object.entries(
              savedLists
            ).map(
              ([
                name,
                content,
              ]) => (
                <div
                  key={name}
                  className="flex items-center bg-emerald-50 dark:bg-emerald-950/50 border border-emerald-200 dark:border-emerald-800 rounded-lg overflow-hidden"
                >

                  <button
                    type="button"
                    onClick={() =>
                      handleLoadList(
                        content
                      )
                    }
                    className="hover:bg-emerald-100 dark:hover:bg-emerald-900 text-emerald-800 dark:text-emerald-300 font-bold px-2.5 py-1 text-[11px]"
                  >
                    ⚡ {name}
                  </button>

                  <button
                    type="button"
                    onClick={() =>
                      handleDeleteList(
                        name
                      )
                    }
                    className="px-1.5 py-1 text-red-500 border-l border-emerald-200 dark:border-emerald-800"
                  >
                    ✕
                  </button>

                </div>
              )
            )}
          </div>

          <label className="block font-semibold text-xs">
            Alışveriş Listesi
          </label>

          {/* =========================================== */}
          {/* AKILLI ARAMA TEXTAREA */}
          {/* =========================================== */}

          <div className="relative">

            <textarea
              rows={3}
              value={userInput}
              onChange={(e) => {
                setUserInput(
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
              placeholder="Örn: yoğurt, 1 litre laktozsuz süt, domates salçası"
              className="w-full border border-slate-200 dark:border-slate-700 rounded-lg p-2.5 text-xs outline-none focus:border-emerald-500 dark:focus:border-emerald-400 resize-none bg-slate-50 dark:bg-slate-900/50 text-slate-800 dark:text-slate-100"
            />

            {/* ARANIYOR */}

            {smartSuggestionLoading && (
              <div className="absolute right-2 top-2 text-[10px] text-slate-400 bg-white/90 dark:bg-slate-800/90 px-2 py-1 rounded-md">
                🔎 Aranıyor...
              </div>
            )}

            {/* ÜRÜN ÖNERİLERİ */}

            {smartSuggestions.length >
              0 && (
              <div className="absolute left-0 right-0 top-full mt-1 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl shadow-xl z-50 overflow-hidden">

                <div className="px-3 py-2 text-[10px] font-bold text-slate-400 uppercase tracking-wide border-b border-slate-100 dark:border-slate-700">
                  Ürün önerileri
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
                        handleSmartProductClick(
                          product
                        )
                      }
                      className="w-full flex items-center justify-between px-3 py-2.5 text-left hover:bg-emerald-50 dark:hover:bg-emerald-950/40 border-b last:border-b-0 border-slate-100 dark:border-slate-700 transition"
                    >

                      <div>
                        <div className="font-semibold text-xs text-slate-800 dark:text-slate-100">
                          {product.name}
                        </div>

                        <div className="text-[10px] text-slate-400 mt-0.5">
                          {product.markets?.length >
                          0
                            ? `${product.markets.length} markette bulundu`
                            : 'Gramaj ve marka seçebilirsin'}
                        </div>
                      </div>

                      <span className="text-emerald-600 dark:text-emerald-400 font-bold">
                        ›
                      </span>

                    </button>
                  )
                )}

              </div>
            )}

          </div>

          {/* =========================================== */}
          {/* SEÇİLEN ÜRÜNÜ NETLEŞTİR */}
          {/* =========================================== */}

          {smartProduct && (
            <div className="mt-2 border border-emerald-200 dark:border-emerald-900 bg-emerald-50/70 dark:bg-emerald-950/30 rounded-xl p-3 space-y-3">

              <div className="flex items-center justify-between">

                <div>
                  <div className="text-[10px] text-emerald-600 dark:text-emerald-400 font-semibold">
                    Seçilen ürün
                  </div>

                  <div className="font-bold text-sm text-slate-800 dark:text-white">
                    {smartProduct.name}
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => {
                    setSmartProduct(
                      null
                    );

                    setSmartSize(
                      ''
                    );

                    setSmartBrand(
                      'Farketmez'
                    );

                    setSmartFeature(
                      'Farketmez'
                    );
                  }}
                  className="text-slate-400 hover:text-red-500 text-sm px-2"
                >
                  ✕
                </button>

              </div>

              {/* BOYUT */}

              {smartProduct.sizes
                ?.length > 0 && (
                <div>

                  <div className="text-[10px] font-bold text-slate-500 dark:text-slate-400 mb-1.5">
                    Miktar / Boyut
                  </div>

                  <div className="flex flex-wrap gap-1.5">

                    {smartProduct.sizes.map(
                      (size) => (
                        <button
                          key={
                            size
                          }
                          type="button"
                          onClick={() =>
                            setSmartSize(
                              smartSize ===
                                size
                                ? ''
                                : size
                            )
                          }
                          className={`px-2.5 py-1 rounded-lg border text-[11px] font-semibold transition ${
                            smartSize ===
                            size
                              ? 'bg-emerald-600 text-white border-emerald-600'
                              : 'bg-white dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:border-emerald-400'
                          }`}
                        >
                          {size}
                        </button>
                      )
                    )}

                  </div>
                </div>
              )}

              {/* MARKA */}

              {smartProduct.brands
                ?.length > 0 && (
                <div>

                  <div className="text-[10px] font-bold text-slate-500 dark:text-slate-400 mb-1.5">
                    Marka
                  </div>

                  <div className="flex flex-wrap gap-1.5">

                    <button
                      type="button"
                      onClick={() =>
                        setSmartBrand(
                          'Farketmez'
                        )
                      }
                      className={`px-2.5 py-1 rounded-lg border text-[11px] font-semibold transition ${
                        smartBrand ===
                        'Farketmez'
                          ? 'bg-blue-600 text-white border-blue-600'
                          : 'bg-white dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700'
                      }`}
                    >
                      Farketmez
                    </button>

                    {smartProduct.brands.map(
                      (brand) => (
                        <button
                          key={
                            brand
                          }
                          type="button"
                          onClick={() =>
                            setSmartBrand(
                              brand
                            )
                          }
                          className={`px-2.5 py-1 rounded-lg border text-[11px] font-semibold transition ${
                            smartBrand ===
                            brand
                              ? 'bg-blue-600 text-white border-blue-600'
                              : 'bg-white dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:border-blue-400'
                          }`}
                        >
                          {brand}
                        </button>
                      )
                    )}

                  </div>
                </div>
              )}

              {/* ÖN İZLEME */}

              <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-lg p-2">

                <div className="text-[9px] text-slate-400 mb-1">
                  Listeye eklenecek:
                </div>

                <div className="font-semibold text-xs text-slate-800 dark:text-slate-100">
                  {[
                    smartSize,

                    smartBrand !==
                    'Farketmez'
                      ? smartBrand
                      : '',

                    smartFeature !==
                      'Farketmez' &&
                    smartFeature !==
                      'Normal'
                      ? smartFeature
                      : '',

                    smartProduct.name,
                  ]
                    .filter(
                      Boolean
                    )
                    .join(' ')}
                </div>

              </div>

              <button
                type="button"
                onClick={
                  handleAddSmartProduct
                }
                className="w-full bg-emerald-600 hover:bg-emerald-700 text-white font-bold rounded-lg py-2 text-xs transition"
              >
                + Listeye Ekle
              </button>

              <div className="text-[9px] text-center text-slate-400">
                Gramaj ve marka seçmek zorunlu değil.
              </div>

            </div>
          )}

          {/* =========================================== */}
          {/* MARKET + TESLİMAT AYARLARI */}
          {/* =========================================== */}

          <div className="border border-slate-200 dark:border-slate-700 rounded-xl p-3 bg-slate-50 dark:bg-slate-900/40">

            <div className="flex items-center justify-between gap-3 mb-3">

              <div>
                <div className="font-bold text-xs">
                  🏪 Market Ayarları
                </div>

                <div className="text-[10px] text-slate-400 mt-0.5">
                  Karşılaştırılacak marketleri seç. Teslimat ücretini bilmiyorsan boş bırak.
                </div>
              </div>

              <button
                type="button"
                onClick={() =>
                  setSelectedMarkets(
                    [...marketNames]
                  )
                }
                className="text-[10px] font-bold text-emerald-600 dark:text-emerald-400 whitespace-nowrap"
              >
                Tümünü Seç
              </button>

            </div>

            <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-2">

              {marketNames.map(
                (marketName) => {
                  const active =
                    selectedMarkets.includes(
                      marketName
                    );

                  const fee =
                    deliveryFees[
                      marketName
                    ];

                  return (
                    <div
                      key={marketName}
                      className={`rounded-lg border p-2.5 transition ${
                        active
                          ? 'bg-white dark:bg-slate-800 border-emerald-300 dark:border-emerald-700'
                          : 'bg-slate-100 dark:bg-slate-900 border-slate-200 dark:border-slate-800 opacity-60'
                      }`}
                    >

                      <label className="flex items-center gap-2 cursor-pointer">

                        <input
                          type="checkbox"
                          checked={active}
                          onChange={() =>
                            toggleMarket(
                              marketName
                            )
                          }
                          className="accent-emerald-600"
                        />

                        <span className="font-bold text-[11px]">
                          {
                            marketStyle[
                              marketName
                            ].label
                          }
                        </span>

                      </label>

                      <div className="mt-2">

                        <label className="block text-[9px] text-slate-400 mb-1">
                          Teslimat ücreti
                        </label>

                        <div className="relative">

                          <input
                            type="number"
                            min="0"
                            step="0.01"
                            disabled={!active}
                            value={fee}
                            onChange={(e) =>
                              handleDeliveryFeeChange(
                                marketName,
                                e.target.value
                              )
                            }
                            placeholder="Bilinmiyor"
                            className="w-full rounded-md border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-2 py-1.5 pr-7 text-[11px] outline-none focus:border-emerald-500 disabled:opacity-40"
                          />

                          <span className="absolute right-2 top-1.5 text-[10px] text-slate-400">
                            TL
                          </span>

                        </div>

                        <div className="mt-1 text-[9px] text-slate-400">
                          {fee === ''
                            ? 'Bilinmiyor · toplama dahil değil'
                            : `${money(fee)} TL hesaba dahil`}
                        </div>

                      </div>

                    </div>
                  );
                }
              )}

            </div>

          </div>

          {/* =========================================== */}
          {/* LİSTE KAYDET + KARŞILAŞTIR */}
          {/* =========================================== */}

          <div className="flex justify-between items-center pt-1 flex-wrap gap-2">

            <div className="flex items-center gap-1.5">

              <input
                type="text"
                placeholder="Liste adı"
                value={
                  newListName
                }
                onChange={(e) =>
                  setNewListName(
                    e.target.value
                  )
                }
                className="border border-slate-200 dark:border-slate-700 rounded-md px-2 py-1 text-[11px] bg-slate-50 dark:bg-slate-900"
              />

              <button
                type="button"
                onClick={
                  handleSaveCurrentList
                }
                className="bg-slate-100 dark:bg-slate-700 px-2.5 py-1 rounded-md text-[11px] border border-slate-200 dark:border-slate-600"
              >
                💾 Listeyi Kaydet
              </button>

            </div>

            <button
              type="button"
              onClick={
                handleOptimize
              }
              disabled={
                loading
              }
              className="bg-emerald-600 hover:bg-emerald-700 disabled:bg-emerald-300 text-white font-semibold px-4 py-2 rounded-lg"
            >
              {loading
                ? 'Marketler Taranıyor...'
                : '⚡ Marketleri Karşılaştır'}
            </button>

          </div>

        </section>

        {/* ============================================= */}
        {/* SONUÇLAR */}
        {/* ============================================= */}

        {data && (
          <div className="space-y-4">

            {/* =========================================== */}
            {/* NETSEPET AKILLI KARAR KARTLARI */}
            {/* =========================================== */}

            {shoppingRecommendation && (
              <section className="space-y-3">

                {/* ======================================= */}
                {/* ALIŞVERİŞ MODU */}
                {/* ======================================= */}

                {hasShoppingAlternatives && (
                <div className="rounded-2xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 p-3 shadow-sm">

                  <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">

                    <div>
                      <div className="font-black text-xs">
                        Nasıl alışveriş yapmak istiyorsun?
                      </div>

                      <div className="text-[10px] text-slate-500 mt-0.5">
                        netSepet sepetini seçtiğin önceliğe göre planlar.
                      </div>
                    </div>

                    <div className="flex gap-2 flex-wrap">

                      <button
                        type="button"
                        onClick={() =>
                          setShoppingMode(
                            'practical'
                          )
                        }
                        className={`px-3 py-2 rounded-xl border text-[10px] font-black transition ${
                          effectiveShoppingMode ===
                          'practical'
                            ? 'bg-emerald-600 text-white border-emerald-600'
                            : 'bg-slate-50 dark:bg-slate-900 border-slate-200 dark:border-slate-700'
                        }`}
                      >
                        🏪 En Pratik
                      </button>

                      {hasTwoMarketSaving && (
                        <button
                          type="button"
                          onClick={() =>
                            setShoppingMode(
                              'balanced'
                            )
                          }
                          className={`px-3 py-2 rounded-xl border text-[10px] font-black transition ${
                            effectiveShoppingMode ===
                            'balanced'
                              ? 'bg-emerald-600 text-white border-emerald-600'
                              : 'bg-slate-50 dark:bg-slate-900 border-slate-200 dark:border-slate-700'
                          }`}
                        >
                          ⚖️ Dengeli
                        </button>
                      )}

                      {hasMixedSaving && (
                        <button
                          type="button"
                          onClick={() =>
                            setShoppingMode(
                              'cheapest'
                            )
                          }
                          className={`px-3 py-2 rounded-xl border text-[10px] font-black transition ${
                            effectiveShoppingMode ===
                            'cheapest'
                              ? 'bg-emerald-600 text-white border-emerald-600'
                              : 'bg-slate-50 dark:bg-slate-900 border-slate-200 dark:border-slate-700'
                          }`}
                        >
                          ⚡ En Ucuz
                        </button>
                      )}

                    </div>

                  </div>

                </div>
                )}

                {shouldShowSavingSummary && activeShoppingPlan && (
                  <div className="rounded-2xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 p-4 shadow-sm">

                    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">

                      <div>

                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="text-lg">
                            💰
                          </span>

                          <span className="font-black text-sm">
                            Tasarruf Özeti
                          </span>

                          <span className="text-[9px] font-black bg-slate-100 dark:bg-slate-700 px-2 py-1 rounded-full">
                            {activeShoppingPlan.icon}{' '}
                            {activeShoppingPlan.label}
                          </span>
                        </div>

                        <div className="mt-3 flex gap-1.5 flex-wrap">
                          {activeShoppingPlan.markets.map(
                            (marketName) => (
                              <span
                                key={marketName}
                                className="border border-slate-200 dark:border-slate-700 rounded-lg px-2 py-1 text-[10px] font-bold"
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

                <div className="rounded-2xl border border-emerald-300 dark:border-emerald-800 bg-emerald-50 dark:bg-emerald-950/40 p-4 shadow-sm">

                  <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">

                    <div>
                      <div className="flex items-center gap-2 flex-wrap">

                        <span className="text-lg">
                          🧠
                        </span>

                        <span className="font-black text-sm">
                          netSepet Önerisi
                        </span>

                        <span className="text-[9px] bg-emerald-600 text-white font-black px-2 py-0.5 rounded-full">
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

                <div
                  className={`grid gap-3 ${
                    visiblePlanCount === 1
                      ? 'grid-cols-1'
                      : visiblePlanCount === 2
                        ? 'md:grid-cols-2'
                        : 'md:grid-cols-3'
                  }`}
                >

                  {/* 1 MARKET */}

                  <div
                    className={`relative rounded-xl border bg-white dark:bg-slate-800 p-4 shadow-sm ${
                      shoppingRecommendation.recommended_type ===
                      'single_market'
                        ? 'border-emerald-500 ring-2 ring-emerald-100 dark:ring-emerald-900'
                        : 'border-slate-200 dark:border-slate-700'
                    }`}
                  >

                    {shoppingRecommendation.recommended_type ===
                      'single_market' && (
                      <span className="absolute right-3 top-3 bg-emerald-600 text-white rounded-full px-2 py-0.5 text-[8px] font-black">
                        ⭐ ÖNERİLEN
                      </span>
                    )}

                    <div className="text-[9px] font-bold text-slate-400">
                      EN PRATİK
                    </div>

                    <div className="font-black text-sm mt-1">
                      🏪 1 Market
                    </div>

                    {bestSinglePlan ? (
                      <>
                        <div className="text-xl font-black mt-4">
                          {money(
                            bestSinglePlan.total
                          )}{' '}
                          TL
                        </div>

                        <div className="mt-1 font-bold text-[11px]">
                          {
                            bestSinglePlan.market
                          }
                        </div>

                        <div className="mt-3 text-[10px] text-slate-500">
                          Tüm alışveriş tek marketten.
                        </div>
                      </>
                    ) : (
                      <div className="mt-4 text-[10px] text-amber-600">
                        Tek markette tam sepet bulunamadı.
                      </div>
                    )}

                  </div>

                  {/* EN FAZLA 2 MARKET */}

                  <div
                    className={`relative rounded-xl border bg-white dark:bg-slate-800 p-4 shadow-sm ${
                      !showTwoPlan
                        ? 'hidden '
                        : ''
                    }${
                      shoppingRecommendation.recommended_type ===
                      'two_markets'
                        ? 'border-emerald-500 ring-2 ring-emerald-100 dark:ring-emerald-900'
                        : 'border-slate-200 dark:border-slate-700'
                    }`}
                  >

                    {shoppingRecommendation.recommended_type ===
                      'two_markets' && (
                      <span className="absolute right-3 top-3 bg-emerald-600 text-white rounded-full px-2 py-0.5 text-[8px] font-black">
                        ⭐ ÖNERİLEN
                      </span>
                    )}

                    <div className="text-[9px] font-bold text-slate-400">
                      DENGELİ
                    </div>

                    <div className="font-black text-sm mt-1">
                      🛍️ En Fazla 2 Market
                    </div>

                    {bestTwoPlan ? (
                      <>
                        <div className="text-xl font-black mt-4">
                          {money(
                            bestTwoPlan.total
                          )}{' '}
                          TL
                        </div>

                        <div className="mt-1 flex gap-1 flex-wrap">

                          {(
                            bestTwoPlan.markets ||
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

                        <div className="mt-3 text-[10px] text-slate-500">
                          {Number(
                            recommendationSavings.single_to_two ||
                              0
                          ) > 0
                            ? `Tek marketten ${money(
                                recommendationSavings.single_to_two
                              )} TL daha ucuz.`
                            : 'Tek markete göre ek tasarruf sağlamıyor.'}
                        </div>
                      </>
                    ) : (
                      <div className="mt-4 text-[10px] text-amber-600">
                        2 market planı bulunamadı.
                      </div>
                    )}

                  </div>

                  {/* EN UCUZ */}

                  <div
                    className={`relative rounded-xl border bg-white dark:bg-slate-800 p-4 shadow-sm ${
                      !showMixedPlan
                        ? 'hidden '
                        : ''
                    }${
                      shoppingRecommendation.recommended_type ===
                      'mixed'
                        ? 'border-emerald-500 ring-2 ring-emerald-100 dark:ring-emerald-900'
                        : 'border-slate-200 dark:border-slate-700'
                    }`}
                  >

                    {shoppingRecommendation.recommended_type ===
                      'mixed' && (
                      <span className="absolute right-3 top-3 bg-emerald-600 text-white rounded-full px-2 py-0.5 text-[8px] font-black">
                        ⭐ ÖNERİLEN
                      </span>
                    )}

                    <div className="text-[9px] font-bold text-slate-400">
                      MAKSİMUM TASARRUF
                    </div>

                    <div className="font-black text-sm mt-1">
                      ⚡ En Ucuz
                    </div>

                    {mixedPlan ? (
                      <>
                        <div className="text-xl font-black mt-4">
                          {money(
                            mixedPlan.total
                          )}{' '}
                          TL
                        </div>

                        <div className="mt-1 flex gap-1 flex-wrap">

                          {(
                            mixedPlan.markets ||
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

                        <div className="mt-3 text-[10px] text-slate-500">
                          {
                            mixedPlan.market_count
                          }{' '}
                          market · mümkün olan en düşük toplam
                        </div>
                      </>
                    ) : (
                      <div className="mt-4 text-[10px] text-amber-600">
                        Karma plan bulunamadı.
                      </div>
                    )}

                  </div>

                </div>

              </section>
            )}

            {/* =========================================== */}
            {/* MARKET SEPETLERİ */}
            {/* =========================================== */}

            <section className="space-y-2">

              <div className="flex justify-between items-center px-1 flex-wrap gap-2">

                <h3 className="font-bold text-xs">
                  📊 Market Sepetleri
                </h3>

                <button
                  type="button"
                  onClick={
                    handleAutoSelectKarmaBasket
                  }
                  // NETSEPET SINGLE MARKET KARMA HIDE
                  className={`${
                    shoppingRecommendation?.recommended_type ===
                    'single_market'
                      ? 'hidden '
                      : ''
                  }bg-emerald-600 hover:bg-emerald-700 text-white font-bold px-3 py-1.5 rounded-lg text-[11px]`}
                >
                  ⚡ En Ekonomik Karma Sepeti Oluştur
                </button>

              </div>

              <div className="grid sm:grid-cols-2 xl:grid-cols-5 gap-3">

                {marketNames
                  .filter(
                    (marketName) =>
                      selectedMarkets.includes(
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

                    return (
                      <div
                        key={
                          marketName
                        }
                        className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-3 flex flex-col justify-between shadow-sm"
                      >

                        <div>

                          {/* MARKET BAŞLIK */}

                          <div
                            className={`rounded-lg border px-2 py-1.5 font-extrabold mb-2 ${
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

                          <div className="flex justify-end mb-2">

                            {isComplete ? (
                              <span className="text-[9px] bg-emerald-100 dark:bg-emerald-950 text-emerald-700 dark:text-emerald-300 px-1.5 py-0.5 rounded">
                                ✓ Tüm Ürünler Var
                              </span>
                            ) : (
                              <span className="text-[9px] bg-amber-100 dark:bg-amber-950 text-amber-700 dark:text-amber-300 px-1.5 py-0.5 rounded">
                                {
                                  missingItems.length
                                }{' '}
                                Eksik
                              </span>
                            )}

                          </div>

                          {/* ÜRÜNLER */}

                          <div className="space-y-1.5">

                            {cheapestItems.map(
                              (
                                item,
                                index
                              ) => (
                                <div
                                  key={
                                    item?.product_id ||
                                    item?.id ||
                                    index
                                  }
                                  className="bg-slate-50 dark:bg-slate-900/60 p-1.5 rounded"
                                >

                                  <div className="font-medium line-clamp-2">
  {productNameOrName(item)}
</div>
{getPurchaseDisplay(item) && (
  <div className="text-[10px] text-slate-500 dark:text-slate-400 mt-0.5 font-semibold">
    🛒 {getPurchaseDisplay(item)}
  </div>
)}

<div className="font-bold mt-1">
  {money(item.price)} TL
</div>
                                  </div>
                              )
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
                                  className="text-[10px] text-amber-700 dark:text-amber-300 bg-amber-50 dark:bg-amber-950/40 p-1.5 rounded"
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

                        </div>

                        {/* MARKET TOPLAM */}

                        <div className="mt-3 pt-2 border-t border-slate-100 dark:border-slate-700 flex justify-between items-center">

                          <span className="text-slate-400 text-[10px]">
                            Toplam:
                          </span>

                          <span className="text-sm font-extrabold">
                            {isComplete
                              ? `${money(
                                  market.total
                                )} TL`
                              : 'Eksikli Sepet'}
                          </span>

                        </div>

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
                                  🛒 {getPurchaseDisplay(product)}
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

            <section className="space-y-3">

              <h3 className="font-bold text-xs px-1">
                🛍️ Ürün Karşılaştırma
              </h3>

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

                  const macrocenter =
                    getItemData(
                      itemName,
                      'Macrocenter'
                    );

                  // ---------------------------------------
                  // TÜM STRICT ÜRÜNLER
                  // ---------------------------------------

                  const allOptions = [
                    ...migros.options,
                    ...sok.options,
                    ...a101.options,
                    ...macrocenter.options,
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

                  const macrocenterFiltered =
                    getFilteredProducts(
                      itemName,
                      macrocenter.options
                    );

                  const compatibleCount =
                    allOptions.length;

                  const alternativeCount =
                    migros.alternatives
                      .length +
                    sok.alternatives
                      .length +
                    a101.alternatives
                      .length +
                    macrocenter
                      .alternatives
                      .length;

                  const isOpen =
                    openItems[
                      itemName
                    ] !== false;

                  const selected =
                    selectedProducts[
                      itemName
                    ];

                  const marketColumns =
                    [
                      {
                        name:
                          'Migros',

                        filtered:
                          migrosFiltered,

                        alternatives:
                          migros.alternatives,
                      },

                      {
                        name:
                          'ŞOK',

                        filtered:
                          sokFiltered,

                        alternatives:
                          sok.alternatives,
                      },

                      {
                        name:
                          'A101',

                        filtered:
                          a101Filtered,

                        alternatives:
                          a101.alternatives,
                      },

                      {
                        name:
                          'Macrocenter',

                        filtered:
                          macrocenterFiltered,

                        alternatives:
                          macrocenter.alternatives,
                      },
                    ];

                  const visibleMarketColumns =
                    marketColumns.filter(
                      (market) =>
                        selectedMarkets.includes(
                          market.name
                        )
                    );

                  return (
                    <div
                      key={
                        itemName
                      }
                      className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 overflow-hidden shadow-sm"
                    >

                      {/* ================================= */}
                      {/* ÜRÜN BAŞLIK */}
                      {/* ================================= */}

                      <div className="p-3 flex justify-between items-center border-b border-slate-100 dark:border-slate-700 gap-3">

                        <button
                          type="button"
                          onClick={() =>
                            toggleItem(
                              itemName
                            )
                          }
                          className="flex items-center gap-2 text-left flex-1"
                        >

                          <span className="font-bold text-xs">
                            {itemName}
                          </span>

                          <span className="text-[10px] text-slate-400">
                            ✓{' '}
                            {
                              compatibleCount
                            }{' '}
                            uygun ürün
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
                          <div className="flex items-center gap-2 bg-emerald-50 dark:bg-emerald-950/60 px-2.5 py-1 rounded-lg border border-emerald-200 dark:border-emerald-800">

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
                        <div className="p-3 bg-slate-50/50 dark:bg-slate-900/50 space-y-3">

                          {/* ============================= */}
                          {/* FİLTRELER */}
                          {/* ============================= */}

                          <div className="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-lg p-2.5 space-y-2">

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

                          {/* ============================= */}
                          {/* MARKET BAŞLIKLARI */}
                          {/* ============================= */}

                          <div className="overflow-x-auto">

                            <div className="min-w-[900px]">

                              <div className="grid grid-cols-4 gap-0 text-center font-bold">

                                {marketNames.map(
                                  (
                                    marketName
                                  ) => (
                                    <div
                                      key={
                                        marketName
                                      }
                                      className={`py-1.5 border ${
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
                                  )
                                )}

                              </div>

                              {/* ========================= */}
                              {/* MARKET ÜRÜNLERİ */}
                              {/* ========================= */}

                              <div className="grid grid-cols-4 gap-0">

                                {visibleMarketColumns.map(
                                  (
                                    market
                                  ) => (
                                    <div
                                      key={
                                        market.name
                                      }
                                      className="border border-slate-100 dark:border-slate-700 bg-white dark:bg-slate-800"
                                    >

                                      {market.filtered.length >
                                      0 ? (
                                        market.filtered.map(
                                          (
                                            product,
                                            index
                                          ) => {
                                            const selectedKey =
                                              selected?.product_id ||
                                              selected?.id;

                                            const productKey =
                                              product?.product_id ||
                                              product?.id;

                                            const isSelected =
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
                                                className={`w-full text-left border-b border-slate-100 dark:border-slate-700 p-2 transition ${
                                                  isSelected
                                                    ? marketStyle[
                                                        market
                                                          .name
                                                      ]
                                                        .selected
                                                    : 'hover:bg-slate-50 dark:hover:bg-slate-700/50'
                                                }`}
                                              >

                                                <div className="font-semibold text-slate-800 dark:text-slate-200 leading-tight">
                                                  {productNameOrName(
                                                    product
                                                  )}
                                                </div>

                                                <div
                                                  className={`text-xs font-bold mt-1 ${
                                                    marketStyle[
                                                      market
                                                        .name
                                                    ]
                                                      .price
                                                  }`}
                                                >
                                                  {money(
                                                    product.price
                                                  )}{' '}
                                                  TL
                                                </div>

                                                {product.match_label && (
                                                  <div className="text-[9px] text-slate-400 mt-1">
                                                    {
                                                      product.match_label
                                                    }
                                                  </div>
                                                )}

                                              </button>
                                            );
                                          }
                                        )
                                      ) : (
                                        <div className="p-4 text-center text-[10px] text-slate-400">
                                          Uygun ürün bulunamadı
                                        </div>
                                      )}

                                    </div>
                                  )
                                )}

                              </div>

                            </div>

                          </div>
                                                    {/* ============================= */}
                          {/* ALTERNATİFLER */}
                          {/* ============================= */}

                          {alternativeCount > 0 && (
                            <div className="bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900 rounded-lg p-2.5">

                              <div className="font-bold text-[11px] text-amber-700 dark:text-amber-300 mb-2">
                                💡 Alternatifler
                              </div>

                              <div className="grid grid-cols-4 gap-2">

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
                          )}

                        </div>
                      )}

                    </div>
                  );
                }
              )}

              {/* HİÇ ÜRÜN YOKSA */}

              {requestedItems.length === 0 && (
                <div className="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl p-5 text-center text-slate-400">
                  Karşılaştırılacak ürün bulunamadı.
                </div>
              )}

            </section>

          </div>
        )}

        {/* ============================================= */}
        {/* İLK EKRAN BİLGİSİ */}
        {/* ============================================= */}

        {!data && (
          <section className="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl p-5 shadow-sm">

            <div className="max-w-2xl mx-auto text-center">

              <div className="text-2xl mb-2">
                🛒
              </div>

              <h2 className="font-extrabold text-sm text-slate-800 dark:text-slate-100">
                Alışveriş listeni yaz
              </h2>

              <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1 leading-relaxed">
                netSepet ürünlerini Migros, ŞOK, A101 ve Macrocenter arasında karşılaştırır ve en ekonomik seçenekleri bulur.
              </p>

              <div className="grid sm:grid-cols-3 gap-2 mt-4 text-left">

                <div className="border border-slate-100 dark:border-slate-700 rounded-lg p-3 bg-slate-50 dark:bg-slate-900/40">
                  <div className="font-bold text-[11px]">
                    🔎 Akıllı Arama
                  </div>

                  <div className="text-[10px] text-slate-400 mt-1">
                    Ürün yazarken önerileri görüntüle.
                  </div>
                </div>

                <div className="border border-slate-100 dark:border-slate-700 rounded-lg p-3 bg-slate-50 dark:bg-slate-900/40">
                  <div className="font-bold text-[11px]">
                    📊 Karşılaştır
                  </div>

                  <div className="text-[10px] text-slate-400 mt-1">
                    Aynı ürünü farklı marketlerde karşılaştır.
                  </div>
                </div>

                <div className="border border-slate-100 dark:border-slate-700 rounded-lg p-3 bg-slate-50 dark:bg-slate-900/40">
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

      <footer className="max-w-7xl mx-auto px-4 mt-6">

        <div className="border-t border-slate-200 dark:border-slate-700 pt-3 text-center text-[9px] text-slate-400">

          netSepet · Fiyatlar marketlerden alınan güncel verilere göre değişebilir.

        </div>

      </footer>

    </main>
  );
}