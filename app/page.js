'use client';

import { useState } from 'react';

export default function Home() {
  // Şifre doğrulama state'i
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [passcode, setPasscode] = useState('');
  
  // ... kodunun geri kalanı
// Arkadaşlarınıza vereceğiniz özel şifre
const SECRET_CODE = "sepet2026"; 

const handleLogin = (e) => {
  e.preventDefault();
  if (passcode === SECRET_CODE) {
    setIsAuthenticated(true);
  } else {
    alert("Hatalı şifre!");
  }
};

// Eğer giriş yapılmadıysa sadece Şifre Ekranını göster:
if (!isAuthenticated) {
  return (
    <div className="min-h-screen bg-slate-100 flex items-center justify-center p-4 font-sans">
      <form onSubmit={handleLogin} className="bg-white p-6 rounded-xl border border-slate-200 shadow-md max-w-sm w-full space-y-3">
        <h2 className="font-extrabold text-slate-800 text-center text-sm">🔒 netSepet Özel Erişimi</h2>
        <p className="text-[11px] text-slate-500 text-center">Bu uygulama sadece davet edilen kişilere açıktır.</p>
        <input
          type="password"
          placeholder="Erişim Şifresi"
          value={passcode}
          onChange={(e) => setPasscode(e.target.value)}
          className="w-full border border-slate-200 rounded-lg p-2 text-xs outline-none focus:border-emerald-500"
        />
        <button type="submit" className="w-full bg-emerald-600 hover:bg-emerald-700 text-white font-bold py-2 rounded-lg text-xs transition">
          Giriş Yap
        </button>
      </form>
    </div>
  );
}
import { useMemo, useState, useEffect } from 'react';
import Image from 'next/image';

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

function extractBrand(productName) {
  const words = String(productName || '').trim().split(/\s+/);
  if (!words.length) return 'Diğer';
  return words[0];
}

function extractSize(product) {
  const name = productNameOrName(product);
  const match = String(name).match(
    /(\d+(?:[.,]\d+)?)\s*(l|lt|litre|ml|g|gr|gram|kg|kilo)\b/i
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

    if (['l', 'lt', 'litre'].includes(unit)) {
      unit = 'L';
    } else if (['kg', 'kilo'].includes(unit)) {
      unit = 'KG';
    } else if (['g', 'gr', 'gram'].includes(unit)) {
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

    if (amount === 1000 && ['G', 'GRAM'].includes(unit)) {
      return '1 KG';
    }

    if (['LITER', 'LT', 'L'].includes(unit)) {
      unit = 'L';
    }

    if (['GRAM', 'GR', 'G'].includes(unit)) {
      unit = 'G';
    }

    if (['KG', 'KILO'].includes(unit)) {
      unit = 'KG';
    }

    return `${amount} ${unit}`;
  }
  return 'Diğer';
}

function normalizeSizeForCompare(size) {
  let value = String(size || '')
    .replace(/\s+/g, '')
    .toUpperCase();
  if (
    value === '1000ML' ||
    value === '1LITER' ||
    value === '1LT'
  ) {
    return '1L';
  }
  if (
    value === '1000G' ||
    value === '1000GRAM'
  ) {
    return '1KG';
  }
  return value;
}

export default function Home() {
  const [userInput, setUserInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState(null);
  const [selectedProducts, setSelectedProducts] = useState({});
  const [openItems, setOpenItems] = useState({});
  const [selectedBrands, setSelectedBrands] = useState({});
  const [selectedSizes, setSelectedSizes] = useState({});

  // 🌙 DARK MODE STATE
  const [darkMode, setDarkMode] = useState(false);

  useEffect(() => {
    const isDark =
      localStorage.getItem('theme') === 'dark' ||
      (!('theme' in localStorage) &&
        window.matchMedia('(prefers-color-scheme: dark)').matches);
    setDarkMode(isDark);
    if (isDark) {
      document.documentElement.classList.add('dark');
    } else {
      document.documentElement.classList.remove('dark');
    }
  }, []);

  const toggleDarkMode = () => {
    if (darkMode) {
      document.documentElement.classList.remove('dark');
      localStorage.setItem('theme', 'light');
      setDarkMode(false);
    } else {
      document.documentElement.classList.add('dark');
      localStorage.setItem('theme', 'dark');
      setDarkMode(true);
    }
  };

  // 📌 KAYITLI ŞABLON LİSTELERİ
  const [savedLists, setSavedLists] = useState({
    'Protein & Fitness':
      '1kg tavuk göğsü, ton balığı, 30lu yumurta, lor peyniri',
    'Haftalık Ev':
      '5 litre su, 1 litre laktozsuz süt, domates salçası, süzme peynir',
  });
  const [newListName, setNewListName] = useState('');
  const marketNames = ['Migros', 'ŞOK', 'A101'];

  // =========================
  // ŞABLONLAR
  // =========================
  const handleLoadList = (content) => {
    setUserInput(content);
  };

  const handleSaveCurrentList = () => {
    if (!newListName.trim() || !userInput.trim()) {
      return;
    }
    setSavedLists((prev) => ({
      ...prev,
      [newListName.trim()]: userInput,
    }));
    setNewListName('');
  };

  const handleDeleteList = (name) => {
    setSavedLists((prev) => {
      const copy = { ...prev };
      delete copy[name];
      return copy;
    });
  };

  // =========================
  // BACKEND
  // =========================
  const handleOptimize = async () => {
    if (!userInput.trim()) {
      alert('Lütfen en az bir ürün yaz.');
      return;
    }
    setLoading(true);

    try {
      const response = await fetch(
        'http://localhost:8000/api/optimize-basket',
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            user_input: userInput,
          }),
        }
      );

      if (!response.ok) {
        throw new Error(`Backend HTTP ${response.status}`);
      }

      const json = await response.json();

      if (json.status !== 'success') {
        throw new Error(
          json.message || 'Market taraması başarısız.'
        );
      }

      setData(json.analysis);
      setSelectedProducts({});
      setSelectedBrands({});
      setSelectedSizes({});
      setOpenItems({});
    } catch (error) {
      console.error(error);
      alert(
        `Backend sunucusuna bağlanılamadı.\n\n${error.message}`
      );
    } finally {
      setLoading(false);
    }
  };

  const singleMarketData = data?.single_market_options || {};

  // =========================
  // İSTENEN ÜRÜNLER
  // =========================
  const requestedItems = useMemo(() => {
    const items = [];
    Object.values(singleMarketData).forEach((market) => {
      (market?.items || []).forEach((item) => {
        if (item?.item && !items.includes(item.item)) {
          items.push(item.item);
        }
      });
    });

    return items;
  }, [singleMarketData]);

  // =========================
  // MARKET + ÜRÜN VERİSİ
  // =========================
  const getItemData = (itemName, marketName) => {
    const market = singleMarketData[marketName];
    if (!market || !Array.isArray(market.items)) {
      return {
        options: [],
        alternatives: [],
      };
    }

    const found = market.items.find(
      (item) =>
        toTrLower(item.item) === toTrLower(itemName)
    );

    return {
      options: found?.options || [],
      alternatives: found?.alternatives || [],
    };
  };

  // =========================
  // FRONTEND FİLTRE
  // =========================
  const getFilteredProducts = (itemName, products) => {
    const currentBrand = selectedBrands[itemName] || 'HEPSİ';
    const currentSize = selectedSizes[itemName] || 'HEPSİ';

    return [...products]
      .filter((product) => {
        const brand = extractBrand(productNameOrName(product));
        const size = extractSize(product);

        const brandMatch =
          currentBrand === 'HEPSİ' ||
          toTrLower(brand) === toTrLower(currentBrand);

        const sizeMatch =
          currentSize === 'HEPSİ' ||
          normalizeSizeForCompare(size) ===
            normalizeSizeForCompare(currentSize);

        return brandMatch && sizeMatch;
      })
      .sort(
        (a, b) => Number(a.price || 0) - Number(b.price || 0)
      );
  };

  // =========================
  // ÜRÜN SEÇME
  // =========================
  const handleSelect = (itemName, product, marketName) => {
    setSelectedProducts((prev) => {
      const existing = prev[itemName];
      if (existing && existing.id === product.id) {
        const copy = { ...prev };
        delete copy[itemName];
        return copy;
      }

      return {
        ...prev,
        [itemName]: {
          ...product,
          market: marketName,
          quantity: existing?.quantity || 1,
        },
      };
    });

    setOpenItems((prev) => ({
      ...prev,
      [itemName]: false,
    }));
  };

  // =========================
  // MİKTAR
  // =========================
  const handleQuantityChange = (itemName, delta) => {
    setSelectedProducts((prev) => {
      const existing = prev[itemName];
      if (!existing) return prev;

      const newQuantity = (existing.quantity || 1) + delta;
      if (newQuantity <= 0) {
        const copy = { ...prev };
        delete copy[itemName];
        return copy;
      }

      return {
        ...prev,
        [itemName]: {
          ...existing,
          quantity: newQuantity,
        },
      };
    });
  };

  // =========================
  // KARMA SEPET
  // =========================
  const handleAutoSelectKarmaBasket = () => {
    const newSelection = {};
    requestedItems.forEach((itemName) => {
      const candidates = [];

      marketNames.forEach((marketName) => {
        const itemData = getItemData(itemName, marketName);
        const products = itemData.options || [];

        if (products.length > 0) {
          const cheapest = [...products].sort(
            (a, b) => Number(a.price || 0) - Number(b.price || 0)
          )[0];

          candidates.push({
            ...cheapest,
            market: marketName,
          });
        }
      });

      candidates.sort(
        (a, b) => Number(a.price || 0) - Number(b.price || 0)
      );

      if (candidates.length > 0) {
        newSelection[itemName] = {
          ...candidates[0],
          quantity: selectedProducts[itemName]?.quantity || 1,
        };
      }
    });

    setSelectedProducts(newSelection);

    const closedItems = {};
    requestedItems.forEach((item) => {
      closedItems[item] = false;
    });
    setOpenItems(closedItems);
  };

  // =========================
  // TOPLAMLAR
  // =========================
  const selectedItems = Object.values(selectedProducts);
  const selectedTotal = selectedItems.reduce(
    (sum, product) =>
      sum + Number(product.price || 0) * (product.quantity || 1),
    0
  );

  const singleMarketTotals = marketNames
    .map((marketName) => {
      const market = singleMarketData[marketName] || {};
      return {
        name: marketName,
        total: Number(market.total || 0),
        isComplete: market.complete === true,
      };
    })
    .filter((market) => market.isComplete)
    .sort((a, b) => a.total - b.total);

  const cheapestSingle = singleMarketTotals[0];
  const savings =
    cheapestSingle &&
    selectedTotal > 0 &&
    cheapestSingle.total > selectedTotal
      ? cheapestSingle.total - selectedTotal
      : 0;

  // =========================
  // AÇ / KAPAT
  // =========================
  const toggleItem = (itemName) => {
    setOpenItems((prev) => ({
      ...prev,
      [itemName]: prev[itemName] === false ? true : false,
    }));
  };

  // =========================
  // MARKET RENKLERİ
  // =========================
  const marketStyle = {
    Migros: {
      title:
        'text-emerald-700 bg-emerald-50 border-emerald-100 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-900',
      price: 'text-emerald-700 dark:text-emerald-400',
      selected:
        'border-emerald-500 bg-emerald-50 dark:bg-emerald-950/50 ring-1 ring-emerald-300 dark:ring-emerald-700',
    },
    ŞOK: {
      title:
        'text-blue-700 bg-blue-50 border-blue-100 dark:bg-blue-950/50 dark:text-blue-300 dark:border-blue-900',
      price: 'text-blue-700 dark:text-blue-400',
      selected:
        'border-blue-500 bg-blue-50 dark:bg-blue-950/50 ring-1 ring-blue-300 dark:ring-blue-700',
    },
    A101: {
      title:
        'text-cyan-700 bg-cyan-50 border-cyan-100 dark:bg-cyan-950/50 dark:text-cyan-300 dark:border-cyan-900',
      price: 'text-cyan-700 dark:text-cyan-400',
      selected:
        'border-cyan-500 bg-cyan-50 dark:bg-cyan-950/50 ring-1 ring-cyan-300 dark:ring-cyan-700',
    },
  };

  return (
    <main className="min-h-screen bg-slate-50 dark:bg-slate-900 text-slate-800 dark:text-slate-100 pb-24 text-xs font-sans transition-colors duration-200">
      {/* HEADER */}
      <header className="bg-white dark:bg-slate-800 border-b border-slate-200 dark:border-slate-700 sticky top-0 z-30 transition-colors">
        <div className="max-w-6xl mx-auto px-4 py-2.5 flex justify-between items-center">
          <div className="flex items-center gap-2">
            <Image
              src="/logo.png"
              alt="netSepet Logo"
              width={28}
              height={28}
              className="rounded-lg shadow-sm"
            />
            <span className="text-base font-extrabold tracking-tight text-slate-800 dark:text-white">
              <span className="text-emerald-600 dark:text-emerald-400">
                net
              </span>
              Sepet
            </span>
          </div>

          <div className="flex items-center gap-3">
            <span className="text-[11px] font-medium bg-emerald-50 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300 px-2.5 py-0.5 rounded-full border border-emerald-100 dark:border-emerald-800/50">
              Detaylı Şeffaf Sepet Analizi
            </span>

            {/* DARK MODE SWITCH */}
            <button
              type="button"
              onClick={toggleDarkMode}
              className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-100 dark:bg-slate-700 text-slate-700 dark:text-slate-200 hover:bg-slate-200 dark:hover:bg-slate-600 transition"
              title={darkMode ? 'Aydınlık Mod' : 'Karanlık Mod'}
            >
              {darkMode ? '☀️' : '🌙'}
            </button>
          </div>
        </div>
      </header>

      <div className="max-w-6xl mx-auto px-4 mt-4 space-y-4">
        {/* ARAMA */}
        <section className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-4 shadow-sm space-y-3 transition-colors">
          {/* ŞABLONLAR */}
          <div className="flex items-center gap-2 flex-wrap pb-2 border-b border-slate-100 dark:border-slate-700">
            <span className="text-[11px] font-bold text-slate-500 dark:text-slate-400">
              📌 Kayıtlı Şablonlarım:
            </span>

            {Object.entries(savedLists).map(([name, content]) => (
              <div
                key={name}
                className="flex items-center bg-emerald-50 dark:bg-emerald-950/50 border border-emerald-200 dark:border-emerald-800/60 rounded-lg overflow-hidden"
              >
                <button
                  type="button"
                  onClick={() => handleLoadList(content)}
                  className="hover:bg-emerald-100 dark:hover:bg-emerald-900/60 text-emerald-800 dark:text-emerald-300 font-bold px-2.5 py-1 text-[11px] transition"
                >
                  ⚡ {name}
                </button>

                <button
                  type="button"
                  onClick={() => handleDeleteList(name)}
                  className="px-1.5 py-1 text-emerald-600 dark:text-emerald-400 hover:text-red-600 dark:hover:text-red-400 hover:bg-red-50 dark:hover:bg-red-950/50 text-[10px] font-bold border-l border-emerald-200 dark:border-emerald-800/60 transition"
                >
                  ✕
                </button>
              </div>
            ))}
          </div>

          <label className="block font-semibold text-xs text-slate-700 dark:text-slate-200">
            Alışveriş Listesi
          </label>

          <textarea
            rows={3}
            value={userInput}
            onChange={(e) => setUserInput(e.target.value)}
            placeholder="Örn: yoğurt, 1 litre laktozsuz süt, domates salçası"
            className="w-full border border-slate-200 dark:border-slate-700 rounded-lg p-2.5 text-xs outline-none focus:border-emerald-500 dark:focus:border-emerald-400 resize-none bg-slate-50 dark:bg-slate-900/50 text-slate-800 dark:text-slate-100"
          />

          <div className="flex justify-between items-center pt-1 flex-wrap gap-2">
            <div className="flex items-center gap-1.5">
              <input
                type="text"
                placeholder="Liste adı"
                value={newListName}
                onChange={(e) => setNewListName(e.target.value)}
                className="border border-slate-200 dark:border-slate-700 rounded-md px-2 py-1 text-[11px] outline-none focus:border-emerald-500 dark:focus:border-emerald-400 bg-slate-50 dark:bg-slate-900 text-slate-800 dark:text-slate-100"
              />

              <button
                type="button"
                onClick={handleSaveCurrentList}
                className="bg-slate-100 dark:bg-slate-700 hover:bg-slate-200 dark:hover:bg-slate-600 text-slate-700 dark:text-slate-200 font-semibold px-2.5 py-1 rounded-md text-[11px] border border-slate-200 dark:border-slate-600 transition"
              >
                💾 Bu Listeyi Kaydet
              </button>
            </div>

            <button
              type="button"
              onClick={handleOptimize}
              disabled={loading}
              className="bg-emerald-600 hover:bg-emerald-700 disabled:bg-emerald-300 text-white font-semibold px-4 py-2 rounded-lg text-xs shadow-sm transition"
            >
              {loading ? 'Taranıyor...' : '⚡ Marketleri Karşılaştır'}
            </button>
          </div>
        </section>

        {/* SONUÇLAR */}
        {data && (
          <div className="space-y-4">
            {/* MARKET SEPETLERİ */}
            <section className="space-y-2">
              <div className="flex justify-between items-center px-1 flex-wrap gap-2">
                <h3 className="font-bold text-slate-800 dark:text-slate-200 text-xs">
                  📊 Market Sepetleri ve Seçilen Ürünler
                </h3>

                <button
                  type="button"
                  onClick={handleAutoSelectKarmaBasket}
                  className="bg-emerald-600 hover:bg-emerald-700 text-white font-bold px-3 py-1.5 rounded-lg text-[11px] shadow-sm transition"
                >
                  ⚡ En Ekonomik Karma Sepeti Otomatik Seç
                </button>
              </div>

              <div className="grid md:grid-cols-4 gap-3">
                {/* TEK MARKETLER */}
                {marketNames.map((marketName) => {
                  const market = singleMarketData[marketName] || {};
                  const isComplete = market.complete === true;
                  const cheapestItems = market.cheapest_items || [];
                  const missingItems = market.missing_items || [];

                  return (
                    <div
                      key={marketName}
                      className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 p-3 flex flex-col justify-between shadow-sm transition-colors"
                    >
                      <div>
                        <div className="flex justify-between items-center border-b border-slate-100 dark:border-slate-700 pb-2">
                          <span className="font-extrabold text-sm text-slate-800 dark:text-white">
                            {marketName}
                          </span>

                          {isComplete ? (
                            <span className="text-[10px] bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300 font-bold px-2 py-0.5 rounded border border-emerald-200 dark:border-emerald-800">
                              Tüm Ürünler Var
                            </span>
                          ) : (
                            <span className="text-[10px] bg-amber-100 dark:bg-amber-950 text-amber-800 dark:text-amber-300 font-bold px-2 py-0.5 rounded border border-amber-200 dark:border-amber-800">
                              {missingItems.length} Eksik
                            </span>
                          )}
                        </div>

                        <div className="mt-2 space-y-1.5">
                          {cheapestItems.map((item, index) => (
                            <div
                              key={index}
                              className="flex justify-between items-center gap-2 text-[11px] bg-slate-50 dark:bg-slate-900/60 p-1.5 rounded"
                            >
                              <span className="text-slate-700 dark:text-slate-300 font-medium line-clamp-2">
                                {item.product_name}
                              </span>
                              <span className="font-bold text-slate-800 dark:text-slate-100 whitespace-nowrap">
                                {money(item.price)} TL
                              </span>
                            </div>
                          ))}

                          {missingItems.map((item, index) => (
                            <div
                              key={index}
                              className="text-[10px] text-amber-700 dark:text-amber-300 bg-amber-50 dark:bg-amber-950/40 p-1.5 rounded border border-amber-200 dark:border-amber-900/50"
                            >
                              {item}
                              <div className="font-bold mt-0.5">
                                Uygun stok yok
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>

                      <div className="mt-3 pt-2 border-t border-slate-100 dark:border-slate-700 flex justify-between items-center">
                        <span className="text-slate-400 dark:text-slate-500 text-[10px]">
                          Toplam:
                        </span>
                        <span className="text-sm font-extrabold text-slate-800 dark:text-white">
                          {isComplete
                            ? `${money(market.total)} TL`
                            : 'Eksikli Sepet'}
                        </span>
                      </div>
                    </div>
                  );
                })}

                {/* KARMA SEPET */}
                <div className="bg-gradient-to-br from-emerald-600 to-teal-700 dark:from-emerald-700 dark:to-teal-900 text-white rounded-xl p-3 flex flex-col justify-between shadow-md">
                  <div>
                    <div className="flex justify-between items-center font-bold">
                      <span>⚡ KARMA SEPET</span>
                      <span className="text-[9px] bg-white text-emerald-800 font-extrabold px-1.5 py-0.5 rounded">
                        EN EKONOMİK
                      </span>
                    </div>

                    <div className="mt-2 space-y-1 text-[11px]">
                      {selectedItems.length > 0 ? (
                        selectedItems.map((product, index) => (
                          <div
                            key={index}
                            className="bg-emerald-800/40 dark:bg-emerald-950/60 p-1.5 rounded"
                          >
                            <div className="font-medium line-clamp-2">
                              {productNameOrName(product)}
                            </div>
                            <div className="font-bold text-emerald-100 mt-0.5">
                              {product.market} ·{' '}
                              {money(
                                product.price *
                                  (product.quantity || 1)
                              )}{' '}
                              TL
                            </div>
                          </div>
                        ))
                      ) : (
                        <div className="text-[10px] opacity-80 pt-2">
                          Otomatik sepeti oluşturmak için butona bas.
                        </div>
                      )}
                    </div>
                  </div>

                  <div className="mt-3 pt-2 border-t border-emerald-400/40">
                    <div className="flex justify-between items-center">
                      <span className="text-[10px] opacity-80">
                        Karma Toplam:
                      </span>
                      <span className="text-base font-black">
                        {money(selectedTotal)} TL
                      </span>
                    </div>

                    {savings > 0 && (
                      <div className="mt-2 text-[10px] bg-white text-emerald-900 p-1.5 rounded font-black text-center shadow-sm">
                        🎉 {money(savings)} TL TASARRUF!
                      </div>
                    )}
                  </div>
                </div>
              </div>
            </section>

            {/* ÜRÜN KARŞILAŞTIRMA */}
            <section className="space-y-3">
              <h3 className="font-bold text-slate-800 dark:text-slate-200 text-xs px-1">
                🛍️ Ürün Karşılaştırma
              </h3>

              {requestedItems.map((itemName) => {
                const migros = getItemData(itemName, 'Migros');
                const sok = getItemData(itemName, 'ŞOK');
                const a101 = getItemData(itemName, 'A101');

                const allOptions = [
                  ...migros.options,
                  ...sok.options,
                  ...a101.options,
                ];

                const availableBrands = [
                  ...new Set(
                    allOptions.map((product) =>
                      extractBrand(productNameOrName(product))
                    )
                  ),
                ].filter(Boolean);

                const availableSizes = [
                  ...new Set(allOptions.map(extractSize)),
                ].filter((size) => size !== 'Diğer');

                const currentBrand =
                  selectedBrands[itemName] || 'HEPSİ';
                const currentSize =
                  selectedSizes[itemName] || 'HEPSİ';

                const migrosFiltered = getFilteredProducts(
                  itemName,
                  migros.options
                );
                const sokFiltered = getFilteredProducts(
                  itemName,
                  sok.options
                );
                const a101Filtered = getFilteredProducts(
                  itemName,
                  a101.options
                );

                const compatibleCount = allOptions.length;
                const alternativeCount =
                  migros.alternatives.length +
                  sok.alternatives.length +
                  a101.alternatives.length;

                const isOpen = openItems[itemName] !== false;
                const selected = selectedProducts[itemName];

                return (
                  <div
                    key={itemName}
                    className="bg-white dark:bg-slate-800 rounded-xl border border-slate-200 dark:border-slate-700 overflow-hidden shadow-sm transition-colors"
                  >
                    {/* BAŞLIK */}
                    <div className="w-full p-3 flex justify-between items-center border-b border-slate-100 dark:border-slate-700">
                      <button
                        type="button"
                        onClick={() => toggleItem(itemName)}
                        className="flex items-center gap-2 text-left flex-1"
                      >
                        <span className="font-bold text-xs text-slate-800 dark:text-slate-100">
                          {itemName}
                        </span>

                        <span className="text-[10px] text-slate-400 dark:text-slate-500">
                          ✓ {compatibleCount} uygun ürün
                        </span>

                        {alternativeCount > 0 && (
                          <span className="text-[10px] text-amber-500">
                            · {alternativeCount} alternatif
                          </span>
                        )}

                        <span className="text-slate-400 font-bold">
                          {isOpen ? '⌃' : '⌄'}
                        </span>
                      </button>

                      {selected && (
                        <div className="flex items-center gap-2 bg-emerald-50 dark:bg-emerald-950/60 px-2.5 py-1 rounded-lg border border-emerald-200 dark:border-emerald-800/60">
                          <span className="text-[11px] font-bold text-emerald-800 dark:text-emerald-300">
                            ✓ {selected.market}:{' '}
                            {money(
                              selected.price *
                                (selected.quantity || 1)
                            )}{' '}
                            TL
                          </span>

                          <div className="flex items-center gap-1 bg-white dark:bg-slate-800 border border-emerald-300 dark:border-emerald-700 rounded">
                            <button
                              type="button"
                              onClick={() =>
                                handleQuantityChange(itemName, -1)
                              }
                              className="px-1.5 py-0.5 font-bold text-emerald-700 dark:text-emerald-400"
                            >
                              −
                            </button>

                            <span className="font-bold px-1 text-slate-800 dark:text-slate-100">
                              {selected.quantity || 1}
                            </span>

                            <button
                              type="button"
                              onClick={() =>
                                handleQuantityChange(itemName, 1)
                              }
                              className="px-1.5 py-0.5 font-bold text-emerald-700 dark:text-emerald-400"
                            >
                              +
                            </button>
                          </div>
                        </div>
                      )}
                    </div>

                    {/* İÇERİK */}
                    {isOpen && (
                      <div className="p-3 bg-slate-50/50 dark:bg-slate-900/50 space-y-3">
                        {/* FİLTRELER */}
                        <div className="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-lg p-2.5 space-y-2">
                          {availableBrands.length > 0 && (
                            <div className="flex gap-1.5 flex-wrap items-center">
                              <span className="font-semibold text-slate-400 dark:text-slate-500">
                                Marka:
                              </span>

                              <button
                                onClick={() =>
                                  setSelectedBrands((prev) => ({
                                    ...prev,
                                    [itemName]: 'HEPSİ',
                                  }))
                                }
                                className={`px-2 py-0.5 rounded ${
                                  currentBrand === 'HEPSİ'
                                    ? 'bg-slate-800 dark:bg-slate-100 text-white dark:text-slate-900'
                                    : 'bg-slate-100 dark:bg-slate-700 text-slate-600 dark:text-slate-300'
                                }`}
                              >
                                Hepsi
                              </button>

                              {availableBrands.map((brand) => (
                                <button
                                  key={brand}
                                  onClick={() =>
                                    setSelectedBrands((prev) => ({
                                      ...prev,
                                      [itemName]: brand,
                                    }))
                                  }
                                  className={`px-2 py-0.5 rounded ${
                                    currentBrand === brand
                                      ? 'bg-emerald-600 text-white'
                                      : 'bg-slate-100 dark:bg-slate-700 text-slate-600 dark:text-slate-300'
                                  }`}
                                >
                                  {brand}
                                </button>
                              ))}
                            </div>
                          )}

                          {availableSizes.length > 0 && (
                            <div className="flex gap-1.5 flex-wrap items-center pt-2 border-t border-slate-100 dark:border-slate-700">
                              <span className="font-semibold text-slate-400 dark:text-slate-500">
                                Boyut:
                              </span>

                              <button
                                onClick={() =>
                                  setSelectedSizes((prev) => ({
                                    ...prev,
                                    [itemName]: 'HEPSİ',
                                  }))
                                }
                                className={`px-2 py-0.5 rounded ${
                                  currentSize === 'HEPSİ'
                                    ? 'bg-slate-800 dark:bg-slate-100 text-white dark:text-slate-900'
                                    : 'bg-slate-100 dark:bg-slate-700 text-slate-600 dark:text-slate-300'
                                }`}
                              >
                                Hepsi
                              </button>

                              {availableSizes.map((size) => (
                                <button
                                  key={size}
                                  onClick={() =>
                                    setSelectedSizes((prev) => ({
                                      ...prev,
                                      [itemName]: size,
                                    }))
                                  }
                                  className={`px-2 py-0.5 rounded ${
                                    normalizeSizeForCompare(
                                      currentSize
                                    ) ===
                                    normalizeSizeForCompare(size)
                                      ? 'bg-blue-600 text-white'
                                      : 'bg-slate-100 dark:bg-slate-700 text-slate-600 dark:text-slate-300'
                                  }`}
                                >
                                  {size}
                                </button>
                              ))}
                            </div>
                          )}
                        </div>

                        {/* MARKET BAŞLIKLARI */}
                        <div className="grid grid-cols-3 gap-0 text-center font-bold">
                          {marketNames.map((marketName) => (
                            <div
                              key={marketName}
                              className={`py-1 border ${marketStyle[marketName].title}`}
                            >
                              {marketName === 'Migros'
                                ? '🟢 MİGROS'
                                : marketName === 'ŞOK'
                                ? '🔵 ŞOK'
                                : '🔹 A101'}
                            </div>
                          ))}
                        </div>

                        {/* ÜRÜNLER */}
                        <div className="grid grid-cols-3 gap-0">
                          {[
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
                          ].map((market) => (
                            <div
                              key={market.name}
                              className="border border-slate-100 dark:border-slate-700 bg-white dark:bg-slate-800"
                            >
                              {market.filtered.length > 0 ? (
                                market.filtered.map((product, index) => (
                                  <button
                                    key={product.id || index}
                                    type="button"
                                    onClick={() =>
                                      handleSelect(
                                        itemName,
                                        product,
                                        market.name
                                      )
                                    }
                                    className={`w-full text-left border-b border-slate-100 dark:border-slate-700 p-2 transition ${
                                      selected?.id === product.id
                                        ? marketStyle[market.name].selected
                                        : 'hover:bg-slate-50 dark:hover:bg-slate-700/50'
                                    }`}
                                  >
                                    <div className="font-semibold text-slate-800 dark:text-slate-200 leading-tight">
                                      {productNameOrName(product)}
                                    </div>

                                    <div
                                      className={`text-xs font-bold mt-1 ${
                                        marketStyle[market.name].price
                                      }`}
                                    >
                                      {money(product.price)} TL
                                    </div>
                                  </button>
                                ))
                              ) : (
                                <div className="p-2 text-center text-[10px] text-slate-400 dark:text-slate-500">
                                  Uygun ürün yok
                                </div>
                              )}

                              {/* ALTERNATİFLER */}
                              {market.alternatives.length > 0 && (
                                <details className="border-t border-amber-100 dark:border-amber-900/50 bg-amber-50 dark:bg-amber-950/40">
                                  <summary className="cursor-pointer p-2 text-[10px] font-semibold text-amber-700 dark:text-amber-300">
                                    Alternatifler (
                                    {market.alternatives.length})
                                  </summary>

                                  <div>
                                    {market.alternatives
                                      .slice(0, 5)
                                      .map((product, index) => (
                                        <button
                                          key={product.id || index}
                                          type="button"
                                          onClick={() =>
                                            handleSelect(
                                              itemName,
                                              product,
                                              market.name
                                            )
                                          }
                                          className="w-full text-left p-2 border-t border-amber-100 dark:border-amber-900/50 hover:bg-amber-100 dark:hover:bg-amber-900/50"
                                        >
                                          <div className="text-[10px] font-medium text-slate-700 dark:text-slate-300">
                                            {productNameOrName(product)}
                                          </div>

                                          <div className="text-[10px] font-bold text-amber-700 dark:text-amber-400 mt-1">
                                            {money(product.price)} TL
                                          </div>
                                        </button>
                                      ))}
                                  </div>
                                </details>
                              )}
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                );
              })}
            </section>
          </div>
        )}
      </div>
    </main>
  );
}
