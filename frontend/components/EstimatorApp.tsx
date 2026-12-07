"use client";

import { useEffect, useMemo, useState } from "react";
import { useTheme } from "next-themes";
import { motion, useReducedMotion } from "framer-motion";
import {
  AlertCircle,
  Building2,
  Check,
  Copy,
  HelpCircle,
  Home,
  Minus,
  Moon,
  Plus,
  RotateCcw,
  Sparkles,
  Sun,
} from "lucide-react";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface StateOption {
  code: string;
  name: string;
}

interface ZipOption {
  zip: string;
  city: string;
  state: string;
  county: string;
}

interface DriverItem {
  feature: string;
  dollar_impact: number;
}

interface EstimateResult {
  estimated_price: number;
  lower: number;
  upper: number;
  confidence: "High" | "Medium" | "Low";
  confidence_reason: string;
  price_per_sqft: number;
  local_median_price_per_sqft: number;
  drivers: DriverItem[];
  model_version: string;
  data_vintage: string;
  is_demo_data: boolean;
  disclaimer: string;
}

function formatUSD(n: number) {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(n);
}

function CountUpPrice({ value }: { value: number }) {
  const prefersReduced = useReducedMotion();
  const [display, setDisplay] = useState(prefersReduced ? value : 0);

  useEffect(() => {
    if (prefersReduced) {
      setDisplay(value);
      return;
    }
    let frame = 0;
    const totalFrames = 24;
    const start = 0;
    const id = setInterval(() => {
      frame += 1;
      const progress = Math.min(1, frame / totalFrames);
      const eased = 1 - Math.pow(1 - progress, 3);
      setDisplay(Math.round(start + (value - start) * eased));
      if (frame >= totalFrames) clearInterval(id);
    }, 16);
    return () => clearInterval(id);
  }, [value, prefersReduced]);

  return <span className="tabular-nums">{formatUSD(display)}</span>;
}

function FieldTooltip({ text }: { text: string }) {
  return (
    <span className="relative group inline-flex items-center ml-1.5">
      <HelpCircle className="h-3.5 w-3.5 text-slate-400 hover:text-teal-500 cursor-help" />
      <span className="pointer-events-none opacity-0 group-hover:opacity-100 transition-opacity absolute bottom-full left-1/2 -translate-x-1/2 mb-1.5 w-52 rounded-lg bg-[#0B1F3A] text-white text-[11px] p-2 shadow-lg z-30">
        {text}
      </span>
    </span>
  );
}

export function EstimatorApp() {
  const { resolvedTheme, setTheme } = useTheme();
  const [mounted, setMounted] = useState(false);

  // Location options
  const [states, setStates] = useState<StateOption[]>([]);
  const [cities, setCities] = useState<string[]>([]);
  const [zips, setZips] = useState<ZipOption[]>([]);
  const [backendOffline, setBackendOffline] = useState(false);
  const [isDemoData, setIsDemoData] = useState(true);

  // Form state
  const [stateCode, setStateCode] = useState("");
  const [city, setCity] = useState("");
  const [zip, setZip] = useState("");
  const [bedrooms, setBedrooms] = useState(3);
  const [bathrooms, setBathrooms] = useState(2);
  const [livingArea, setLivingArea] = useState("2100");
  const [lotSize, setLotSize] = useState("6500");
  const [lotUnit, setLotUnit] = useState<"sqft" | "acres">("sqft");

  // Result state
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<EstimateResult | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    setMounted(true);
    fetch(`${API_BASE}/api/v1/health`)
      .then((r) => r.json())
      .then((d) => {
        setIsDemoData(Boolean(d.is_demo_data));
        setBackendOffline(false);
      })
      .catch(() => setBackendOffline(true));

    fetch(`${API_BASE}/api/v1/states`)
      .then((r) => r.json())
      .then((d) => setStates(d))
      .catch(() => setBackendOffline(true));
  }, []);

  // Load cities when state changes
  useEffect(() => {
    if (!stateCode) {
      setCities([]);
      return;
    }
    fetch(`${API_BASE}/api/v1/cities?state=${encodeURIComponent(stateCode)}`)
      .then((r) => r.json())
      .then((d) => setCities(d))
      .catch(() => {});
  }, [stateCode]);

  // Load zips when state/city changes
  useEffect(() => {
    if (!stateCode) {
      setZips([]);
      return;
    }
    const params = new URLSearchParams({ state: stateCode });
    if (city) params.set("city", city);
    fetch(`${API_BASE}/api/v1/zips?${params.toString()}`)
      .then((r) => r.json())
      .then((d) => setZips(d))
      .catch(() => {});
  }, [stateCode, city]);

  // Auto-fill city & state when a known 5-digit ZIP is typed
  const handleZipChange = (val: string) => {
    const cleaned = val.replace(/\D/g, "").slice(0, 5);
    setZip(cleaned);
    if (cleaned.length === 5) {
      fetch(`${API_BASE}/api/v1/zips?q=${cleaned}`)
        .then((r) => r.json())
        .then((rows: ZipOption[]) => {
          const exact = rows.find((r) => r.zip === cleaned);
          if (exact) {
            setStateCode(exact.state);
            setCity(exact.city);
          }
        })
        .catch(() => {});
    }
  };

  const lotSqft = useMemo(() => {
    const num = parseFloat(lotSize);
    if (Number.isNaN(num)) return 0;
    return lotUnit === "acres" ? Math.round(num * 43560) : Math.round(num);
  }, [lotSize, lotUnit]);

  const validateForm = (): string | null => {
    if (!stateCode) return "Please select a state.";
    if (!city.trim()) return "Please select or enter a city.";
    if (!/^\d{5}$/.test(zip)) return "Please enter a valid 5-digit US ZIP code.";
    const la = parseFloat(livingArea);
    if (Number.isNaN(la) || la < 250 || la > 20000) {
      return "Living area must be between 250 and 20,000 sq ft.";
    }
    if (lotSqft < 250 || lotSqft > 2000000) {
      return "Lot size must be between 250 sq ft and 2,000,000 sq ft (~45.9 acres).";
    }
    if (bedrooms >= 5 && la < 700) {
      return `Unrealistic input: ${bedrooms} bedrooms in ${la} sq ft.`;
    }
    if (la / bedrooms < 110) {
      return "Living area is too small for the selected number of bedrooms.";
    }
    return null;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const validationErr = validateForm();
    if (validationErr) {
      setError(validationErr);
      return;
    }

    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/v1/estimate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          state: stateCode,
          city: city.trim(),
          zip,
          bedrooms,
          bathrooms,
          living_area_sqft: parseFloat(livingArea),
          lot_area_sqft: lotSqft,
        }),
      });
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        const msg =
          typeof errData.detail === "string"
            ? errData.detail
            : errData.detail?.[0]?.msg || "Unable to estimate value.";
        throw new Error(msg);
      }
      const data: EstimateResult = await res.json();
      setResult(data);
      setBackendOffline(false);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Backend server is offline.";
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  const handleFillExample = () => {
    setStateCode("TX");
    setCity("Austin");
    setZip("78704");
    setBedrooms(3);
    setBathrooms(2.5);
    setLivingArea("2150");
    setLotUnit("sqft");
    setLotSize("6800");
    setError(null);
  };

  const handleReset = () => {
    setStateCode("");
    setCity("");
    setZip("");
    setBedrooms(3);
    setBathrooms(2);
    setLivingArea("2100");
    setLotUnit("sqft");
    setLotSize("6500");
    setResult(null);
    setError(null);
  };

  const handleCopy = () => {
    if (!result) return;
    const summary = `US House Price Estimate (${city}, ${stateCode} ${zip}): ${formatUSD(
      result.estimated_price
    )} (Range: ${formatUSD(result.lower)} – ${formatUSD(result.upper)}, Confidence: ${
      result.confidence
    }). ${result.disclaimer}`;
    navigator.clipboard.writeText(summary);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const maxDriver = useMemo(() => {
    if (!result) return 1;
    return Math.max(1, ...result.drivers.map((d) => Math.abs(d.dollar_impact)));
  }, [result]);

  return (
    <div className="min-h-screen flex flex-col">
      {/* Slim Header */}
      <header className="border-b border-slate-200 dark:border-slate-800 bg-white/85 dark:bg-[#060d18]/85 backdrop-blur-md">
        <div className="mx-auto max-w-6xl px-4 sm:px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <span className="h-8 w-8 rounded-xl bg-[#0B1F3A] dark:bg-teal-500/20 border border-teal-500/30 flex items-center justify-center text-teal-400">
              <Building2 className="h-4 w-4" />
            </span>
            <span className="font-display font-bold text-base sm:text-lg text-[#0B1F3A] dark:text-white">
              US House Price Estimator
            </span>
            {isDemoData && (
              <span className="rounded-full border border-teal-500/30 bg-teal-500/10 px-2.5 py-0.5 text-[11px] font-medium text-teal-700 dark:text-teal-300">
                Demo data
              </span>
            )}
          </div>

          {mounted && (
            <button
              type="button"
              onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}
              aria-label="Toggle color theme"
              className="p-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 hover:bg-slate-100 dark:hover:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-teal-500"
            >
              {resolvedTheme === "dark" ? (
                <Sun className="h-4 w-4 text-amber-400" />
              ) : (
                <Moon className="h-4 w-4 text-[#0B1F3A]" />
              )}
            </button>
          )}
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 mx-auto w-full max-w-6xl px-4 sm:px-6 py-8 sm:py-12 space-y-8">
        <div className="text-center max-w-2xl mx-auto space-y-2">
          <h1 className="font-display text-3xl sm:text-4xl font-bold tracking-tight text-[#0B1F3A] dark:text-white">
            Estimate your home&apos;s value
          </h1>
          <p className="text-sm sm:text-base text-slate-600 dark:text-slate-400">
            Select a US location and enter basic house and land details for an instant, transparent valuation range.
          </p>
        </div>

        {backendOffline && (
          <div className="rounded-2xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-xs text-amber-900 dark:text-amber-200 flex items-center gap-2.5">
            <AlertCircle className="h-4 w-4 text-amber-600 shrink-0" />
            <span>
              Backend API ({API_BASE}) is offline. Start both servers with{" "}
              <code className="font-mono font-semibold">npm run dev</code> from the project root.
            </span>
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
          {/* Left: Form Card */}
          <form
            onSubmit={handleSubmit}
            className="lg:col-span-6 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#0c1729] p-6 sm:p-7 shadow-sm space-y-5"
          >
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {/* 1. State */}
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
                  1. State
                  <FieldTooltip text="Select any of the 50 US states or DC." />
                </label>
                <select
                  value={stateCode}
                  onChange={(e) => {
                    setStateCode(e.target.value);
                    setCity("");
                    setZip("");
                  }}
                  suppressHydrationWarning
                  className="w-full rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-teal-500"
                >
                  <option value="">Select state...</option>
                  {states.map((s) => (
                    <option key={s.code} value={s.code}>
                      {s.name} ({s.code})
                    </option>
                  ))}
                </select>
              </div>

              {/* 2. City */}
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
                  2. City
                  <FieldTooltip text="Filtered by the selected state." />
                </label>
                <input
                  list="city-options"
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                  placeholder={stateCode ? "Select or type city..." : "Select state first"}
                  disabled={!stateCode}
                  suppressHydrationWarning
                  className="w-full rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 px-3 py-2.5 text-sm disabled:opacity-50 focus:outline-none focus:ring-2 focus:ring-teal-500"
                />
                <datalist id="city-options">
                  {cities.map((c) => (
                    <option key={c} value={c} />
                  ))}
                </datalist>
              </div>
            </div>

            {/* 3. ZIP Code */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
                3. ZIP Code
                <FieldTooltip text="Enter a 5-digit US ZIP code. Known ZIPs auto-fill city and state." />
              </label>
              <input
                list="zip-options"
                value={zip}
                onChange={(e) => handleZipChange(e.target.value)}
                placeholder="e.g. 78704"
                maxLength={5}
                suppressHydrationWarning
                className="w-full rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 px-3 py-2.5 text-sm tabular-nums focus:outline-none focus:ring-2 focus:ring-teal-500"
              />
              <datalist id="zip-options">
                {zips.map((z) => (
                  <option key={z.zip} value={z.zip}>
                    {z.zip} — {z.city}, {z.state}
                  </option>
                ))}
              </datalist>
            </div>

            {/* 4 & 5. Bedrooms & Bathrooms */}
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
                  4. Bedrooms
                  <FieldTooltip text="Total bedrooms (1 to 10)." />
                </label>
                <div className="flex items-center justify-between rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 px-2 py-1.5">
                  <button
                    type="button"
                    onClick={() => setBedrooms((b) => Math.max(1, b - 1))}
                    aria-label="Decrease bedrooms"
                    className="p-1.5 rounded-lg hover:bg-slate-200 dark:hover:bg-slate-800"
                  >
                    <Minus className="h-4 w-4" />
                  </button>
                  <span className="font-semibold text-sm tabular-nums">{bedrooms}</span>
                  <button
                    type="button"
                    onClick={() => setBedrooms((b) => Math.min(10, b + 1))}
                    aria-label="Increase bedrooms"
                    className="p-1.5 rounded-lg hover:bg-slate-200 dark:hover:bg-slate-800"
                  >
                    <Plus className="h-4 w-4" />
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
                  5. Bathrooms
                  <FieldTooltip text="Full + half bathrooms in 0.5 steps (1 to 8)." />
                </label>
                <div className="flex items-center justify-between rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 px-2 py-1.5">
                  <button
                    type="button"
                    onClick={() => setBathrooms((b) => Math.max(1, +(b - 0.5).toFixed(1)))}
                    aria-label="Decrease bathrooms"
                    className="p-1.5 rounded-lg hover:bg-slate-200 dark:hover:bg-slate-800"
                  >
                    <Minus className="h-4 w-4" />
                  </button>
                  <span className="font-semibold text-sm tabular-nums">{bathrooms}</span>
                  <button
                    type="button"
                    onClick={() => setBathrooms((b) => Math.min(8, +(b + 0.5).toFixed(1)))}
                    aria-label="Increase bathrooms"
                    className="p-1.5 rounded-lg hover:bg-slate-200 dark:hover:bg-slate-800"
                  >
                    <Plus className="h-4 w-4" />
                  </button>
                </div>
              </div>
            </div>

            {/* 6. Living Area */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
                6. Living area (sq ft)
                <FieldTooltip text="Conditioned interior floor area (250 – 20,000 sq ft)." />
              </label>
              <input
                type="number"
                min={250}
                max={20000}
                value={livingArea}
                onChange={(e) => setLivingArea(e.target.value)}
                suppressHydrationWarning
                className="w-full rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 px-3 py-2.5 text-sm tabular-nums focus:outline-none focus:ring-2 focus:ring-teal-500"
              />
            </div>

            {/* 7. Lot Size */}
            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                  7. Lot size / land area
                  <FieldTooltip text="Total parcel land area. Toggle between sq ft and acres." />
                </label>
                <div className="inline-flex rounded-lg border border-slate-200 dark:border-slate-700 p-0.5 text-[11px]">
                  <button
                    type="button"
                    onClick={() => setLotUnit("sqft")}
                    className={`px-2 py-0.5 rounded-md font-medium ${
                      lotUnit === "sqft"
                        ? "bg-[#0B1F3A] text-white dark:bg-teal-600"
                        : "text-slate-500"
                    }`}
                  >
                    sq ft
                  </button>
                  <button
                    type="button"
                    onClick={() => setLotUnit("acres")}
                    className={`px-2 py-0.5 rounded-md font-medium ${
                      lotUnit === "acres"
                        ? "bg-[#0B1F3A] text-white dark:bg-teal-600"
                        : "text-slate-500"
                    }`}
                  >
                    acres
                  </button>
                </div>
              </div>
              <input
                type="number"
                step={lotUnit === "acres" ? "0.01" : "1"}
                value={lotSize}
                onChange={(e) => setLotSize(e.target.value)}
                suppressHydrationWarning
                className="w-full rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-900 px-3 py-2.5 text-sm tabular-nums focus:outline-none focus:ring-2 focus:ring-teal-500"
              />
            </div>

            {error && (
              <div className="rounded-xl border border-red-500/30 bg-red-500/10 px-3.5 py-2.5 text-xs text-red-700 dark:text-red-300 flex items-center gap-2">
                <AlertCircle className="h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <button
                type="submit"
                disabled={loading}
                suppressHydrationWarning
                className="flex-1 rounded-xl bg-[#0B1F3A] hover:bg-[#132f54] dark:bg-teal-600 dark:hover:bg-teal-500 text-white px-5 py-3 text-sm font-semibold transition-colors disabled:opacity-60"
              >
                {loading ? "Estimating..." : "Estimate value"}
              </button>
              <button
                type="button"
                onClick={handleFillExample}
                className="rounded-xl border border-slate-200 dark:border-slate-700 px-3.5 py-3 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800 inline-flex items-center gap-1.5"
              >
                <Sparkles className="h-3.5 w-3.5 text-teal-500" />
                Fill example
              </button>
              <button
                type="button"
                onClick={handleReset}
                className="rounded-xl border border-slate-200 dark:border-slate-700 px-3.5 py-3 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800 inline-flex items-center gap-1.5"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Reset
              </button>
            </div>
          </form>

          {/* Right: Result Card */}
          <div className="lg:col-span-6 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-[#0c1729] p-6 sm:p-7 shadow-sm min-h-[460px] flex flex-col justify-between">
            {loading ? (
              <div className="space-y-5 animate-pulse">
                <div className="h-4 w-32 rounded bg-slate-200 dark:bg-slate-800" />
                <div className="h-12 w-56 rounded bg-slate-200 dark:bg-slate-800" />
                <div className="h-3 w-full rounded bg-slate-200 dark:bg-slate-800" />
                <div className="h-24 w-full rounded-xl bg-slate-100 dark:bg-slate-800/60" />
                <div className="h-32 w-full rounded-xl bg-slate-100 dark:bg-slate-800/60" />
              </div>
            ) : !result ? (
              <div className="flex-1 flex flex-col items-center justify-center text-center py-12 space-y-3">
                <div className="h-14 w-14 rounded-2xl bg-teal-500/10 border border-teal-500/20 flex items-center justify-center text-teal-600 dark:text-teal-400">
                  <Home className="h-7 w-7" />
                </div>
                <h2 className="font-display font-bold text-lg text-[#0B1F3A] dark:text-white">
                  Ready to estimate
                </h2>
                <p className="text-sm text-slate-500 dark:text-slate-400 max-w-xs">
                  Enter a US location and property details on the left, or click{" "}
                  <strong>Fill example</strong> to try a sample Austin, TX home.
                </p>
              </div>
            ) : (
              <motion.div
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                className="space-y-6"
              >
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="text-xs font-semibold uppercase tracking-wider text-teal-600 dark:text-teal-400">
                      Estimated Property Value
                    </div>
                    <div className="text-4xl sm:text-5xl font-display font-bold text-[#0B1F3A] dark:text-white mt-1">
                      <CountUpPrice value={result.estimated_price} />
                    </div>
                  </div>
                  <span
                    className={`rounded-full px-3 py-1 text-xs font-semibold border ${
                      result.confidence === "High"
                        ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/30"
                        : result.confidence === "Medium"
                        ? "bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/30"
                        : "bg-red-500/15 text-red-700 dark:text-red-300 border-red-500/30"
                    }`}
                  >
                    {result.confidence} Confidence
                  </span>
                </div>

                {/* Range Bar */}
                <div className="space-y-1.5">
                  <div className="flex justify-between text-xs text-slate-600 dark:text-slate-300 tabular-nums">
                    <span>Low: {formatUSD(result.lower)}</span>
                    <span>High: {formatUSD(result.upper)}</span>
                  </div>
                  <div className="h-2.5 w-full rounded-full bg-slate-100 dark:bg-slate-800 relative overflow-hidden">
                    <div className="absolute left-[15%] right-[15%] top-0 bottom-0 rounded-full bg-teal-500/35" />
                    <div className="absolute left-1/2 -translate-x-1/2 top-0 bottom-0 w-1.5 rounded-full bg-teal-600 dark:bg-teal-400" />
                  </div>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    {result.confidence_reason}
                  </p>
                </div>

                {/* $/sqft comparison */}
                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div className="rounded-xl bg-slate-50 dark:bg-slate-900 p-3 border border-slate-100 dark:border-slate-800">
                    <div className="text-slate-500">Estimated $/sq ft</div>
                    <div className="font-bold text-base tabular-nums mt-0.5">
                      ${result.price_per_sqft}/sqft
                    </div>
                  </div>
                  <div className="rounded-xl bg-slate-50 dark:bg-slate-900 p-3 border border-slate-100 dark:border-slate-800">
                    <div className="text-slate-500">Typical Local $/sq ft</div>
                    <div className="font-bold text-base tabular-nums mt-0.5">
                      ${result.local_median_price_per_sqft}/sqft
                    </div>
                  </div>
                </div>

                {/* Drivers */}
                <div className="space-y-2.5">
                  <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    What influenced this estimate
                  </div>
                  {result.drivers.map((d) => {
                    const widthPct = Math.max(8, Math.round((Math.abs(d.dollar_impact) / maxDriver) * 100));
                    const positive = d.dollar_impact >= 0;
                    return (
                      <div key={d.feature} className="space-y-1 text-xs">
                        <div className="flex justify-between">
                          <span className="text-slate-700 dark:text-slate-300">{d.feature}</span>
                          <span
                            className={`font-semibold tabular-nums ${
                              positive
                                ? "text-teal-600 dark:text-teal-400"
                                : "text-amber-600 dark:text-amber-400"
                            }`}
                          >
                            {positive ? "+" : ""}
                            {formatUSD(d.dollar_impact)}
                          </span>
                        </div>
                        <div className="h-1.5 w-full rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
                          <div
                            className={`h-full rounded-full ${
                              positive ? "bg-teal-500" : "bg-amber-500"
                            }`}
                            style={{ width: `${widthPct}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>

                {/* Actions */}
                <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-slate-100 dark:border-slate-800">
                  <button
                    type="button"
                    onClick={handleCopy}
                    className="rounded-xl border border-slate-200 dark:border-slate-700 px-3.5 py-2 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800 inline-flex items-center gap-1.5"
                  >
                    {copied ? <Check className="h-3.5 w-3.5 text-emerald-500" /> : <Copy className="h-3.5 w-3.5" />}
                    {copied ? "Copied" : "Copy summary"}
                  </button>
                  <button
                    type="button"
                    onClick={handleReset}
                    className="rounded-xl border border-slate-200 dark:border-slate-700 px-3.5 py-2 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
                  >
                    Estimate another
                  </button>
                </div>

                <p className="text-[11px] text-slate-500 dark:text-slate-400">
                  {result.disclaimer} ({result.model_version} • {result.data_vintage})
                </p>
              </motion.div>
            )}
          </div>
        </div>
      </main>

      {/* Small Footer Disclaimer */}
      <footer className="border-t border-slate-200 dark:border-slate-800 py-4 text-center text-xs text-slate-500 dark:text-slate-400">
        Estimate for information only. Not an appraisal or financial advice.
      </footer>
    </div>
  );
}
