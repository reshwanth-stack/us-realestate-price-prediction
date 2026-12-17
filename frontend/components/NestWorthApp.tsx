"use client";

import { useEffect, useMemo, useState } from "react";
import { useTheme } from "next-themes";
import { motion, useReducedMotion } from "framer-motion";
import {
  AlertCircle,
  BarChart3,
  Building2,
  Home,
  Layers,
  MapPin,
  Minus,
  Moon,
  Plus,
  RotateCcw,
  Sliders,
  Sparkles,
  Sun,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

const getApiBase = () => {
  if (process.env.NEXT_PUBLIC_API_URL) return process.env.NEXT_PUBLIC_API_URL;
  if (typeof window !== "undefined") {
    // Behind Nginx (port 80/443), use same-origin /api/v1/*
    if (window.location.port === "" || window.location.port === "80" || window.location.port === "443") {
      return "";
    }
    return `${window.location.protocol}//${window.location.hostname}:8000`;
  }
  return "http://localhost:8000";
};
const API_BASE = getApiBase();

interface StateItem {
  code: string;
  name: string;
  count: number;
}
interface CityItem {
  state: string;
  city: string;
  count: number;
  median_price: number;
  median_ppsf: number;
}
interface ZipItem {
  state: string;
  city: string;
  zip: string;
  count: number;
  median_price: number;
  median_ppsf: number;
  median_lot: number;
}
interface MarketOverviewData {
  scope: string;
  date_range: string;
  is_demo_data: boolean;
  kpis: {
    homes_sold: number;
    typical_price: number;
    states_covered: number;
    price_per_sqft: number;
  };
  states: { state: string; count: number; median_price: number; median_ppsf: number }[];
  most_expensive: { state: string; median_price: number }[];
  most_affordable: { state: string; median_price: number }[];
}
interface EstimateData {
  estimated_price: number;
  lower: number;
  upper: number;
  confidence: "High" | "Medium" | "Low";
  confidence_reason: string;
  price_per_sqft: number;
  local_median_ppsf: number;
  zip_median_price: number;
  pct_diff_vs_zip_median: number;
  benchmarks: { label: string; value: number }[];
  model_version: string;
  is_demo_data: boolean;
  disclaimer: string;
}
interface CompItem {
  sold_date: string;
  price: number;
  bedrooms: number;
  bathrooms: number;
  living_area_sqft: number;
  lot_area_sqft: number;
  zip: string;
  similarity_pct: number;
}

const fmtUSD = (n: number) =>
  new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 }).format(n);

function AnimatedPrice({ value }: { value: number }) {
  const reduced = useReducedMotion();
  const [display, setDisplay] = useState(reduced ? value : 0);
  useEffect(() => {
    if (reduced) {
      setDisplay(value);
      return;
    }
    let frame = 0;
    const id = setInterval(() => {
      frame += 1;
      const p = Math.min(1, frame / 20);
      setDisplay(Math.round(value * (1 - Math.pow(1 - p, 3))));
      if (frame >= 20) clearInterval(id);
    }, 16);
    return () => clearInterval(id);
  }, [value, reduced]);
  return <span className="tabular-nums">{fmtUSD(display)}</span>;
}

export function NestWorthApp() {
  const { resolvedTheme, setTheme } = useTheme();
  const [mounted, setMounted] = useState(false);
  const [activeTab, setActiveTab] = useState<"overview" | "estimator">("overview");
  const [statesCount, setStatesCount] = useState(0);
  const [isDemoData, setIsDemoData] = useState(true);
  const [backendOffline, setBackendOffline] = useState(false);

  // Tab 1: Market Overview
  const [areaScope, setAreaScope] = useState("ALL");
  const [overview, setOverview] = useState<MarketOverviewData | null>(null);
  const [sortCol, setSortCol] = useState<"state" | "median_price" | "median_ppsf" | "count">("median_price");
  const [sortAsc, setSortAsc] = useState(false);

  // Tab 2: Price Estimator
  const [states, setStates] = useState<StateItem[]>([]);
  const [cities, setCities] = useState<CityItem[]>([]);
  const [zips, setZips] = useState<ZipItem[]>([]);
  const [stateCode, setStateCode] = useState("");
  const [city, setCity] = useState("");
  const [zip, setZip] = useState("");

  const [bedrooms, setBedrooms] = useState(3);
  const [bathrooms, setBathrooms] = useState(2.5);
  const [livingArea, setLivingArea] = useState("2100");
  const [lotSize, setLotSize] = useState("6500");
  const [lotUnit, setLotUnit] = useState<"sqft" | "acres">("sqft");

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<EstimateData | null>(null);
  const [resultTab, setResultTab] = useState<"area" | "whatif" | "similar">("area");
  const [comps, setComps] = useState<CompItem[]>([]);

  useEffect(() => {
    setMounted(true);
    fetch(`${API_BASE}/api/v1/health`)
      .then((r) => r.json())
      .then((d) => {
        setStatesCount(d.states_count || 0);
        setIsDemoData(Boolean(d.is_demo_data));
        setBackendOffline(false);
      })
      .catch(() => setBackendOffline(true));

    fetch(`${API_BASE}/api/v1/states`)
      .then((r) => r.json())
      .then((d: StateItem[]) => {
        setStates(d);
        if (d.length > 0 && !stateCode) {
          const ca = d.find((s) => s.code === "CA") || d[0];
          setStateCode(ca.code);
        }
      })
      .catch(() => setBackendOffline(true));
  }, []);

  useEffect(() => {
    fetch(`${API_BASE}/api/v1/market-overview?state=${encodeURIComponent(areaScope)}`)
      .then((r) => r.json())
      .then((d) => setOverview(d))
      .catch(() => {});
  }, [areaScope]);

  useEffect(() => {
    if (!stateCode) {
      setCities([]);
      return;
    }
    fetch(`${API_BASE}/api/v1/cities?state=${encodeURIComponent(stateCode)}`)
      .then((r) => r.json())
      .then((d: CityItem[]) => {
        setCities(d);
        if (d.length > 0) setCity(d[0].city);
        else {
          setCity("");
          setZip("");
        }
      })
      .catch(() => {});
  }, [stateCode]);

  useEffect(() => {
    if (!stateCode || !city) {
      setZips([]);
      setZip("");
      return;
    }
    fetch(`${API_BASE}/api/v1/zips?state=${encodeURIComponent(stateCode)}&city=${encodeURIComponent(city)}`)
      .then((r) => r.json())
      .then((d: ZipItem[]) => {
        setZips(d);
        if (d.length > 0) setZip(d[0].zip);
        else setZip("");
      })
      .catch(() => {});
  }, [stateCode, city]);

  const selectedCityInfo = useMemo(() => cities.find((c) => c.city === city), [cities, city]);

  const lotSqft = useMemo(() => {
    const n = parseFloat(lotSize);
    if (Number.isNaN(n)) return 0;
    return lotUnit === "acres" ? Math.round(n * 43560) : Math.round(n);
  }, [lotSize, lotUnit]);

  const lotAcres = useMemo(() => +(lotSqft / 43560).toFixed(2), [lotSqft]);

  const sortedStatesTable = useMemo(() => {
    if (!overview) return [];
    return [...overview.states].sort((a, b) => {
      const av = a[sortCol];
      const bv = b[sortCol];
      if (typeof av === "string" && typeof bv === "string") {
        return sortAsc ? av.localeCompare(bv) : bv.localeCompare(av);
      }
      return sortAsc ? Number(av) - Number(bv) : Number(bv) - Number(av);
    });
  }, [overview, sortCol, sortAsc]);

  const runEstimate = async (
    beds = bedrooms,
    baths = bathrooms,
    la = parseFloat(livingArea),
    lot = lotSqft
  ) => {
    setError(null);
    if (!stateCode || !city || !/^\d{5}$/.test(zip)) {
      setError("Please select a valid State, City, and 5-digit ZIP.");
      return;
    }
    if (Number.isNaN(la) || la < 250 || la > 20000) {
      setError("Living area must be between 250 and 20,000 sq ft.");
      return;
    }
    if (beds >= 5 && la < 700) {
      setError(`Unrealistic input: ${beds} bedrooms in ${la} sq ft.`);
      return;
    }

    setLoading(true);
    try {
      const payload = {
        state: stateCode,
        city,
        zip,
        bedrooms: beds,
        bathrooms: baths,
        living_area_sqft: la,
        lot_area_sqft: Math.max(250, lot),
      };
      const [estRes, simRes] = await Promise.all([
        fetch(`${API_BASE}/api/v1/estimate`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        }),
        fetch(`${API_BASE}/api/v1/similar-homes`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        }),
      ]);
      if (!estRes.ok) {
        const e = await estRes.json().catch(() => ({}));
        throw new Error(typeof e.detail === "string" ? e.detail : "Estimate failed.");
      }
      setResult(await estRes.json());
      if (simRes.ok) {
        const sData = await simRes.json();
        setComps(sData.comps || []);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Backend offline.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!result || resultTab !== "whatif") return;
    const t = setTimeout(() => {
      runEstimate(bedrooms, bathrooms, parseFloat(livingArea), lotSqft);
    }, 350);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [bedrooms, bathrooms, livingArea, lotSqft]);

  const whatIfCurve = useMemo(() => {
    if (!result) return [];
    const baseLa = parseFloat(livingArea) || 2000;
    return [0.75, 0.9, 1.0, 1.15, 1.3].map((mult) => {
      const sqft = Math.round(baseLa * mult);
      return { sqft, price: Math.round((sqft * result.price_per_sqft) / 1000) * 1000 };
    });
  }, [result, livingArea]);

  return (
    <div className="min-h-screen bg-[#F7F8FA] dark:bg-slate-950 text-slate-900 dark:text-slate-100 flex flex-col">
      {/* Top Navigation */}
      <header className="sticky top-0 z-40 border-b border-slate-200 dark:border-slate-800 bg-white/90 dark:bg-slate-900/90 backdrop-blur-md">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-xl bg-[#1E40AF] text-white flex items-center justify-center shadow-sm">
              <Building2 className="h-5 w-5" />
            </div>
            <div>
              <div className="font-display font-bold text-base tracking-tight">NestWorth</div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400">Know what a home is worth</div>
            </div>
          </div>

          {/* Pill Tab Switch */}
          <div className="inline-flex rounded-xl bg-slate-100 dark:bg-slate-800 p-1">
            <button
              type="button"
              onClick={() => setActiveTab("overview")}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                activeTab === "overview"
                  ? "bg-[#1E40AF] text-white shadow-sm"
                  : "text-slate-600 dark:text-slate-300 hover:text-slate-900"
              }`}
            >
              Market Overview
            </button>
            <button
              type="button"
              onClick={() => setActiveTab("estimator")}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                activeTab === "estimator"
                  ? "bg-[#1E40AF] text-white shadow-sm"
                  : "text-slate-600 dark:text-slate-300 hover:text-slate-900"
              }`}
            >
              Price Estimator
            </button>
          </div>

          <div className="flex items-center gap-2">
            {isDemoData && (
              <span className="hidden md:inline-flex rounded-full bg-[#E0F2FE] text-[#1E40AF] px-2.5 py-1 text-[11px] font-medium">
                Estimated from market index
              </span>
            )}
            <span className="hidden sm:inline-flex items-center gap-1.5 rounded-full border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-1 text-xs font-medium tabular-nums">
              <span className={`h-2 w-2 rounded-full ${backendOffline ? "bg-red-500" : "bg-emerald-500"}`} />
              {backendOffline
                ? "Engine offline"
                : statesCount === 51
                ? "All 50 states + DC ready"
                : `${statesCount} of 51 states ready`}
            </span>
            {mounted && (
              <button
                type="button"
                onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}
                aria-label="Toggle theme"
                className="p-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 hover:bg-slate-50 dark:hover:bg-slate-800"
              >
                {resolvedTheme === "dark" ? <Sun className="h-4 w-4 text-amber-400" /> : <Moon className="h-4 w-4 text-slate-700" />}
              </button>
            )}
          </div>
        </div>
      </header>

      <main className="flex-1 mx-auto w-full max-w-7xl px-4 sm:px-6 py-8 space-y-6">
        {backendOffline && (
          <div className="rounded-2xl border border-red-200 bg-red-50 dark:bg-red-950/30 p-4 text-xs text-red-700 dark:text-red-300 flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" />
            Backend API ({API_BASE}) is offline. Run <code className="font-mono font-semibold">npm run dev</code> from the project root.
          </div>
        )}

        {activeTab === "overview" ? (
          <div className="space-y-6">
            {/* Header Card */}
            <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div>
                <h1 className="font-display text-2xl sm:text-3xl font-bold text-slate-900 dark:text-white">
                  US Housing Market at a Glance
                </h1>
                <p className="text-sm text-slate-600 dark:text-slate-400 mt-1 tabular-nums">
                  {overview
                    ? `${overview.kpis.homes_sold.toLocaleString()} home sales recorded (${overview.date_range}).`
                    : "Loading US housing market data..."}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <label className="text-xs font-medium text-slate-500">Choose area</label>
                <select
                  value={areaScope}
                  onChange={(e) => setAreaScope(e.target.value)}
                  className="rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-3 py-2 text-xs font-semibold focus:outline-none focus:ring-2 focus:ring-[#1E40AF]"
                >
                  <option value="ALL">All US (50 States + DC)</option>
                  {states.map((s) => (
                    <option key={s.code} value={s.code}>
                      {s.name} ({s.code})
                    </option>
                  ))}
                </select>
              </div>
            </div>

            {/* 4 Summary Cards */}
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              {[
                { label: "Homes sold", value: overview ? overview.kpis.homes_sold.toLocaleString() : "—" },
                { label: "Typical price", value: overview ? fmtUSD(overview.kpis.typical_price) : "—" },
                { label: "States covered", value: overview ? `${overview.kpis.states_covered} of 51` : "—" },
                { label: "Price per sq ft", value: overview ? `$${overview.kpis.price_per_sqft}` : "—" },
              ].map((k) => (
                <div key={k.label} className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm">
                  <div className="text-xs font-medium text-slate-500 dark:text-slate-400">{k.label}</div>
                  <div className="text-2xl font-display font-bold text-[#1E40AF] dark:text-sky-400 tabular-nums mt-1">
                    {k.value}
                  </div>
                </div>
              ))}
            </div>

            {/* Map + Top/Bottom 10 */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              <div className="lg:col-span-6 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm space-y-4">
                <div className="flex items-center justify-between">
                  <h2 className="font-display font-bold text-base">Home prices by state</h2>
                  <span className="text-xs text-slate-500">Click a state to filter</span>
                </div>
                <div className="grid grid-cols-5 sm:grid-cols-7 gap-1.5">
                  {overview?.states.map((s) => {
                    const p = s.median_price;
                    const color =
                      p > 700000
                        ? "bg-[#F59E0B] text-slate-950"
                        : p > 450000
                        ? "bg-[#1E40AF] text-white"
                        : p > 300000
                        ? "bg-sky-500/30 text-slate-900 dark:text-white"
                        : "bg-[#E0F2FE] text-[#1E40AF]";
                    return (
                      <button
                        key={s.state}
                        type="button"
                        title={`${s.state}: ${fmtUSD(p)} (${s.count} sales)`}
                        onClick={() => setAreaScope(s.state === areaScope ? "ALL" : s.state)}
                        className={`rounded-lg p-2 text-left transition-transform hover:scale-105 ${color} ${
                          areaScope === s.state ? "ring-2 ring-[#F59E0B]" : ""
                        }`}
                      >
                        <div className="font-bold text-[11px]">{s.state}</div>
                        <div className="text-[10px] tabular-nums opacity-90">${Math.round(p / 1000)}k</div>
                      </button>
                    );
                  })}
                </div>
                <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-500 pt-1">
                  <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded bg-[#E0F2FE]" /> Low</span>
                  <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded bg-[#1E40AF]" /> Mid-High</span>
                  <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded bg-[#F59E0B]" /> Most Expensive</span>
                </div>
              </div>

              <div className="lg:col-span-6 space-y-6">
                <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm">
                  <h2 className="font-display font-bold text-sm mb-3">Most expensive states</h2>
                  <div className="h-40 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={overview?.most_expensive || []}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="state" fontSize={11} />
                        <YAxis fontSize={11} tickFormatter={(v) => `$${Math.round(v / 1000)}k`} />
                        <Tooltip formatter={(v) => [typeof v === "number" ? fmtUSD(v) : String(v ?? "—"), "Typical price"]} />
                        <Bar dataKey="median_price" fill="#1E40AF" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 shadow-sm">
                  <h2 className="font-display font-bold text-sm mb-3">Most affordable states</h2>
                  <div className="h-40 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={overview?.most_affordable || []}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="state" fontSize={11} />
                        <YAxis fontSize={11} tickFormatter={(v) => `$${Math.round(v / 1000)}k`} />
                        <Tooltip formatter={(v) => [typeof v === "number" ? fmtUSD(v) : String(v ?? "—"), "Typical price"]} />
                        <Bar dataKey="median_price" fill="#F59E0B" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </div>
            </div>

            {/* Sortable 51-State Table */}
            <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm">
              <h2 className="font-display font-bold text-base mb-4">All 50 States + DC</h2>
              <div className="overflow-x-auto max-h-72">
                <table className="w-full text-xs text-left">
                  <thead>
                    <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-500 uppercase">
                      {[
                        { key: "state", label: "State" },
                        { key: "median_price", label: "Typical price" },
                        { key: "median_ppsf", label: "Price per sq ft" },
                        { key: "count", label: "Homes sold" },
                      ].map((col) => (
                        <th
                          key={col.key}
                          onClick={() => {
                            if (sortCol === col.key) setSortAsc(!sortAsc);
                            else {
                              setSortCol(col.key as typeof sortCol);
                              setSortAsc(false);
                            }
                          }}
                          className="py-2 pr-4 cursor-pointer hover:text-[#1E40AF]"
                        >
                          {col.label}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800 tabular-nums">
                    {sortedStatesTable.map((s) => (
                      <tr key={s.state}>
                        <td className="py-2 pr-4 font-semibold">{s.state}</td>
                        <td className="py-2 pr-4">{fmtUSD(s.median_price)}</td>
                        <td className="py-2 pr-4">${s.median_ppsf.toFixed(0)}</td>
                        <td className="py-2">{s.count}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        ) : (
          <div className="space-y-6">
            <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm">
              <h1 className="font-display text-2xl sm:text-3xl font-bold">Home Price Estimator</h1>
              <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
                Tell us where the home is and how big it is to get an instant price estimate.
              </p>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
              {/* Left Form */}
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  runEstimate();
                }}
                className="lg:col-span-5 space-y-5"
              >
                <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm space-y-4">
                  <h2 className="font-display font-bold text-sm text-[#1E40AF] dark:text-sky-400 flex items-center gap-1.5">
                    <MapPin className="h-4 w-4" />
                    Where is the home?
                  </h2>

                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">State</label>
                      <select
                        value={stateCode}
                        onChange={(e) => {
                          setStateCode(e.target.value);
                          setCity("");
                          setZip("");
                        }}
                        className="w-full rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-3 py-2 text-sm"
                      >
                        <option value="">Select...</option>
                        {states.map((s) => (
                          <option key={s.code} value={s.code}>
                            {s.name} ({s.code})
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">City</label>
                      <select
                        value={city}
                        onChange={(e) => setCity(e.target.value)}
                        disabled={!stateCode}
                        className="w-full rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-3 py-2 text-sm disabled:opacity-50"
                      >
                        {cities.map((c) => (
                          <option key={c.city} value={c.city}>{c.city}</option>
                        ))}
                      </select>
                    </div>
                  </div>

                  <div>
                    <label className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">ZIP code</label>
                    <select
                      value={zip}
                      onChange={(e) => setZip(e.target.value)}
                      disabled={zips.length === 0}
                      className="w-full rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-3 py-2 text-sm tabular-nums"
                    >
                      {zips.map((z) => (
                        <option key={z.zip} value={z.zip}>
                          {z.zip} ({z.count} homes sold)
                        </option>
                      ))}
                    </select>
                    {selectedCityInfo && (
                      <p className="text-xs text-[#1E40AF] dark:text-sky-400 mt-1.5 tabular-nums">
                        {selectedCityInfo.city}, {stateCode}: {selectedCityInfo.count} homes sold nearby · Typical price {fmtUSD(selectedCityInfo.median_price)}
                      </p>
                    )}
                  </div>
                </div>

                <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm space-y-4">
                  <h2 className="font-display font-bold text-sm text-[#1E40AF] dark:text-sky-400 flex items-center gap-1.5">
                    <Home className="h-4 w-4" />
                    About the home
                  </h2>

                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">Bedrooms</label>
                      <div className="flex items-center justify-between rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2 py-1.5">
                        <button type="button" onClick={() => setBedrooms((b) => Math.max(1, b - 1))} className="p-1"><Minus className="h-4 w-4" /></button>
                        <span className="font-semibold text-sm tabular-nums">{bedrooms}</span>
                        <button type="button" onClick={() => setBedrooms((b) => Math.min(10, b + 1))} className="p-1"><Plus className="h-4 w-4" /></button>
                      </div>
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">Bathrooms</label>
                      <div className="flex items-center justify-between rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-2 py-1.5">
                        <button type="button" onClick={() => setBathrooms((b) => Math.max(1, +(b - 0.5).toFixed(1)))} className="p-1"><Minus className="h-4 w-4" /></button>
                        <span className="font-semibold text-sm tabular-nums">{bathrooms}</span>
                        <button type="button" onClick={() => setBathrooms((b) => Math.min(8, +(b + 0.5).toFixed(1)))} className="p-1"><Plus className="h-4 w-4" /></button>
                      </div>
                    </div>
                  </div>

                  <div>
                    <label className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">Living area (sq ft)</label>
                    <input
                      type="number"
                      value={livingArea}
                      onChange={(e) => setLivingArea(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-3 py-2 text-sm tabular-nums"
                    />
                  </div>

                  <div>
                    <div className="flex items-center justify-between mb-1">
                      <label className="text-xs font-medium text-slate-600 dark:text-slate-400">Lot size</label>
                      <div className="inline-flex rounded-lg border border-slate-200 dark:border-slate-700 p-0.5 text-[10px]">
                        <button type="button" onClick={() => setLotUnit("sqft")} className={`px-2 py-0.5 rounded ${lotUnit === "sqft" ? "bg-[#1E40AF] text-white" : ""}`}>sq ft</button>
                        <button type="button" onClick={() => setLotUnit("acres")} className={`px-2 py-0.5 rounded ${lotUnit === "acres" ? "bg-[#1E40AF] text-white" : ""}`}>acres</button>
                      </div>
                    </div>
                    <input
                      type="number"
                      step={lotUnit === "acres" ? "0.01" : "1"}
                      value={lotSize}
                      onChange={(e) => setLotSize(e.target.value)}
                      className="w-full rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 px-3 py-2 text-sm tabular-nums"
                    />
                  </div>

                  {error && (
                    <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-700">
                      {error}
                    </div>
                  )}

                  <div className="flex gap-3 pt-1">
                    <button
                      type="submit"
                      disabled={loading}
                      className="flex-1 rounded-xl bg-[#1E40AF] hover:bg-blue-800 text-white font-semibold py-2.5 text-sm transition-colors disabled:opacity-60"
                    >
                      {loading ? "Estimating..." : "Get my estimate"}
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setResult(null);
                        setError(null);
                      }}
                      className="rounded-xl border border-slate-200 dark:border-slate-700 px-4 py-2.5 text-xs font-medium inline-flex items-center gap-1.5"
                    >
                      <RotateCcw className="h-3.5 w-3.5" />
                      Reset
                    </button>
                  </div>
                </div>
              </form>

              {/* Right Result Card */}
              <div className="lg:col-span-7 space-y-6">
                <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-sm overflow-hidden">
                  <div className="h-2 bg-gradient-to-r from-[#1E40AF] via-sky-500 to-[#F59E0B]" />
                  <div className="p-6 sm:p-7">
                    {!result ? (
                      <div className="py-14 text-center space-y-3">
                        <div className="mx-auto h-12 w-12 rounded-2xl bg-[#E0F2FE] text-[#1E40AF] flex items-center justify-center">
                          <Sparkles className="h-6 w-6" />
                        </div>
                        <h2 className="font-display font-bold text-lg">Estimated home value</h2>
                        <p className="text-sm text-slate-500 max-w-sm mx-auto">
                          Choose a location and home size on the left, then click <strong>Get my estimate</strong>.
                        </p>
                      </div>
                    ) : (
                      <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="space-y-5">
                        <div className="flex flex-wrap items-start justify-between gap-3">
                          <div>
                            <div className="text-xs font-semibold uppercase tracking-wider text-[#1E40AF] dark:text-sky-400">
                              Estimated home value
                            </div>
                            <div className="text-4xl sm:text-5xl font-display font-bold mt-1">
                              <AnimatedPrice value={result.estimated_price} />
                            </div>
                            <div className="text-xs text-slate-500 mt-1 tabular-nums">
                              ${result.price_per_sqft}/sq ft •{" "}
                              {Math.abs(result.pct_diff_vs_zip_median)}%{" "}
                              {result.pct_diff_vs_zip_median >= 0 ? "above" : "below"} the typical home in this ZIP
                            </div>
                          </div>

                          <div className="text-right">
                            <div className="text-[11px] text-slate-500 mb-1">How sure are we?</div>
                            <span
                              className={`rounded-full px-3 py-1 text-xs font-semibold ${
                                result.confidence === "High"
                                  ? "bg-emerald-100 text-emerald-800"
                                  : result.confidence === "Medium"
                                  ? "bg-amber-100 text-amber-800"
                                  : "bg-red-100 text-red-800"
                              }`}
                            >
                              {result.confidence}
                            </span>
                          </div>
                        </div>

                        <div className="space-y-1.5">
                          <div className="flex justify-between text-xs text-slate-600 dark:text-slate-400 tabular-nums">
                            <span>Likely range: {fmtUSD(result.lower)}</span>
                            <span>{fmtUSD(result.upper)}</span>
                          </div>
                          <div className="h-2.5 w-full rounded-full bg-slate-100 dark:bg-slate-800 relative overflow-hidden">
                            <div className="absolute left-[15%] right-[15%] top-0 bottom-0 rounded-full bg-[#E0F2FE]" />
                            <div className="absolute left-1/2 -translate-x-1/2 top-0 bottom-0 w-2 rounded-full bg-[#F59E0B]" />
                          </div>
                          <p className="text-xs text-slate-500">{result.confidence_reason}</p>
                        </div>

                        <div className="flex flex-wrap gap-2 text-xs">
                          {[
                            `${city}, ${stateCode} ${zip}`,
                            `${bedrooms} beds`,
                            `${bathrooms} baths`,
                            `${Number(livingArea).toLocaleString()} sq ft`,
                            `${lotAcres} acres`,
                          ].map((chip) => (
                            <span key={chip} className="rounded-lg bg-[#E0F2FE] text-[#1E40AF] px-2.5 py-1 font-medium tabular-nums">
                              {chip}
                            </span>
                          ))}
                        </div>

                        <p className="text-[11px] text-slate-500 pt-2 border-t border-slate-100 dark:border-slate-800">
                          {result.disclaimer}
                        </p>
                      </motion.div>
                    )}
                  </div>
                </div>

                {result && (
                  <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm space-y-5">
                    <div className="flex flex-wrap gap-2 border-b border-slate-100 dark:border-slate-800 pb-3">
                      {[
                        { id: "area", label: "Area Comparison", icon: BarChart3 },
                        { id: "whatif", label: "What If?", icon: Sliders },
                        { id: "similar", label: "Similar Homes", icon: Layers },
                      ].map((t) => (
                        <button
                          key={t.id}
                          type="button"
                          onClick={() => setResultTab(t.id as typeof resultTab)}
                          className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold ${
                            resultTab === t.id ? "bg-[#1E40AF] text-white" : "text-slate-500 hover:text-slate-900"
                          }`}
                        >
                          <t.icon className="h-3.5 w-3.5" />
                          {t.label}
                        </button>
                      ))}
                    </div>

                    {resultTab === "area" && (
                      <div className="h-60 w-full">
                        <ResponsiveContainer width="100%" height="100%">
                          <BarChart data={result.benchmarks}>
                            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                            <XAxis dataKey="label" fontSize={11} />
                            <YAxis fontSize={11} tickFormatter={(v) => `$${Math.round(v / 1000)}k`} />
                            <Tooltip formatter={(v) => [typeof v === "number" ? fmtUSD(v) : String(v ?? "—"), "Typical value"]} />
                            <Bar dataKey="value" radius={[6, 6, 0, 0]}>
                              {result.benchmarks.map((_, idx) => (
                                <Cell key={idx} fill={idx === 0 ? "#1E40AF" : "#94a3b8"} />
                              ))}
                            </Bar>
                          </BarChart>
                        </ResponsiveContainer>
                      </div>
                    )}

                    {resultTab === "whatif" && (
                      <div className="space-y-4">
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                          <div>
                            <div className="flex justify-between mb-1">
                              <span>Living area</span>
                              <span className="tabular-nums font-semibold text-[#1E40AF]">{livingArea} sq ft</span>
                            </div>
                            <input type="range" min={600} max={6000} step={50} value={livingArea} onChange={(e) => setLivingArea(e.target.value)} className="w-full accent-[#1E40AF]" />
                          </div>
                          <div>
                            <div className="flex justify-between mb-1">
                              <span>Bedrooms</span>
                              <span className="tabular-nums font-semibold text-[#1E40AF]">{bedrooms}</span>
                            </div>
                            <input type="range" min={1} max={8} value={bedrooms} onChange={(e) => setBedrooms(Number(e.target.value))} className="w-full accent-[#1E40AF]" />
                          </div>
                        </div>
                        <div className="h-48 w-full">
                          <ResponsiveContainer width="100%" height="100%">
                            <LineChart data={whatIfCurve}>
                              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                              <XAxis dataKey="sqft" fontSize={11} />
                              <YAxis fontSize={11} tickFormatter={(v) => `$${Math.round(v / 1000)}k`} />
                              <Tooltip formatter={(v) => [typeof v === "number" ? fmtUSD(v) : String(v ?? "—"), "Estimate"]} />
                              <Line type="monotone" dataKey="price" stroke="#1E40AF" strokeWidth={2.5} dot={{ r: 4 }} />
                            </LineChart>
                          </ResponsiveContainer>
                        </div>
                      </div>
                    )}

                    {resultTab === "similar" && (
                      <div className="space-y-4">
                        <div className="overflow-x-auto">
                          <table className="w-full text-xs text-left">
                            <thead>
                              <tr className="border-b border-slate-200 text-slate-500 uppercase">
                                <th className="py-2 pr-3">Sold Date</th>
                                <th className="py-2 pr-3">Price</th>
                                <th className="py-2 pr-3">Beds / Baths</th>
                                <th className="py-2 pr-3">Sq Ft</th>
                                <th className="py-2">Match</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-slate-100 tabular-nums">
                              {comps.map((c, i) => (
                                <tr key={i}>
                                  <td className="py-2 pr-3">{c.sold_date}</td>
                                  <td className="py-2 pr-3 font-semibold">{fmtUSD(c.price)}</td>
                                  <td className="py-2 pr-3">{c.bedrooms}bd / {c.bathrooms}ba</td>
                                  <td className="py-2 pr-3">{c.living_area_sqft.toLocaleString()}</td>
                                  <td className="py-2 text-[#1E40AF] font-semibold">{c.similarity_pct}%</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                        <div className="h-48 w-full">
                          <ResponsiveContainer width="100%" height="100%">
                            <ScatterChart>
                              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                              <XAxis type="number" dataKey="living_area_sqft" name="Sq Ft" fontSize={11} />
                              <YAxis type="number" dataKey="price" name="Price" fontSize={11} tickFormatter={(v) => `$${Math.round(v / 1000)}k`} />
                              <Tooltip formatter={(v, name) => [name === "Price" && typeof v === "number" ? fmtUSD(v) : String(v ?? "—"), String(name ?? "")]} />
                              <Scatter name="Similar Homes" data={comps} fill="#94a3b8" />
                              <Scatter name="Your Home" data={[{ living_area_sqft: Number(livingArea), price: result.estimated_price }]} fill="#F59E0B" />
                            </ScatterChart>
                          </ResponsiveContainer>
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
