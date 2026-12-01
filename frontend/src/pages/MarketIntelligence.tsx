import React, { useEffect, useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertCircle, BarChart3, Compass, Sparkles, TrendingDown, TrendingUp } from "lucide-react";
import { apiFetch, formatINRPerKg } from "../lib/api";

interface PricesData {
  crop_name: string;
  as_of_date: string;
  is_synthetic: boolean;
  data_source: string;
  mandis: Array<{
    mandi_id: number;
    mandi_name: string;
    state: string;
    district: string;
    modal_price_paise: number;
    min_price_paise: number;
    max_price_paise: number;
    arrivals_tonnes: number;
  }>;
  history: Array<{ date: string; avg_modal_paise: number }>;
}

interface ForecastData {
  crop_name: string;
  as_of_date: string;
  current_modal_price_paise: number;
  forecast_7d_paise: number;
  forecast_14d_paise: number;
  forecast_30d_paise: number;
  change_7d_pct: number;
  change_14d_pct: number;
  change_30d_pct: number;
  trend: string;
  recommendation: string;
  advice: string;
  mape_pct: number;
  data_source: string;
  is_synthetic: boolean;
  series: Array<{ day: number; date: string; predicted_price_paise: number }>;
}

interface RecommendData {
  best_market: {
    mandi_name: string;
    distance_km: number;
    modal_price_paise: number;
    transport_cost_paise_per_kg: number;
    net_price_paise_per_kg: number;
  };
  ranked_markets: Array<{
    mandi_id: number;
    mandi_name: string;
    state: string;
    distance_km: number;
    modal_price_paise: number;
    transport_cost_paise_per_kg: number;
    net_price_paise_per_kg: number;
  }>;
}

interface DemandTrend {
  crop_name: string;
  active_listings: number;
  total_bids: number;
  demand_index: number;
  demand_label: string;
}

const DISTRICTS = ["Kolar", "Bengaluru Rural", "Mandya", "Mysuru", "Hassan", "Dharwad", "Belagavi", "Chikballapur", "Nashik"];

export const MarketIntelligence: React.FC = () => {
  const [crops, setCrops] = useState<string[]>(["Tomato", "Onion", "Rice", "Wheat", "Potato", "Cotton"]);
  const [crop, setCrop] = useState("Tomato");
  const [district, setDistrict] = useState("Kolar");
  const [prices, setPrices] = useState<PricesData | null>(null);
  const [forecast, setForecast] = useState<ForecastData | null>(null);
  const [recommend, setRecommend] = useState<RecommendData | null>(null);
  const [demand, setDemand] = useState<DemandTrend[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch<{ crops: string[] }>("/api/market/crops").then((r) => {
      if (r.crops.length) setCrops(r.crops);
    });
    apiFetch<{ trends: DemandTrend[] }>("/api/market/demand").then((r) => setDemand(r.trends));
  }, []);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      apiFetch<PricesData>(`/api/market/prices?crop=${encodeURIComponent(crop)}&days=90`),
      apiFetch<ForecastData>(`/api/market/forecast?crop=${encodeURIComponent(crop)}`),
      apiFetch<RecommendData>(`/api/market/recommend?crop=${encodeURIComponent(crop)}&district=${encodeURIComponent(district)}`),
    ])
      .then(([p, f, r]) => {
        setPrices(p);
        setForecast(f);
        setRecommend(r);
      })
      .finally(() => setLoading(false));
  }, [crop, district]);

  const histChart = (prices?.history || []).map((h) => ({
    date: h.date.slice(5),
    priceRs: Number((h.avg_modal_paise / 100).toFixed(2)),
  }));

  const fcChart = (forecast?.series || []).map((s) => ({
    date: s.date.slice(5),
    predRs: Number((s.predicted_price_paise / 100).toFixed(2)),
  }));

  return (
    <div className="mx-auto max-w-7xl px-4 py-6 pb-24">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold">Market Intelligence & XGBoost Price Forecasts</h1>
          <p className="text-xs text-slate-500">
            Mandi price comparison, historical trends, 7/14/30-day ML forecasts, and net-of-transport market recommendations.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <select
            value={crop}
            onChange={(e) => setCrop(e.target.value)}
            className="h-10 rounded-xl border border-slate-200 bg-white px-3 text-sm font-bold dark:border-slate-700 dark:bg-slate-900"
          >
            {crops.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>

          <select
            value={district}
            onChange={(e) => setDistrict(e.target.value)}
            className="h-10 rounded-xl border border-slate-200 bg-white px-3 text-sm font-semibold dark:border-slate-700 dark:bg-slate-900"
          >
            {DISTRICTS.map((d) => (
              <option key={d} value={d}>From: {d}</option>
            ))}
          </select>
        </div>
      </div>

      {/* Data Attribution Banner */}
      {prices && (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-200 bg-amber-50/70 px-4 py-2.5 text-xs text-amber-900 dark:border-amber-900 dark:bg-amber-950/30 dark:text-amber-200">
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>
              <strong>Data Source:</strong> {prices.data_source} • <strong>Latest Date:</strong> {prices.as_of_date}
              {prices.is_synthetic && " (Labeled Synthetic — place real Agmarknet CSVs in /data/raw to override)"}
            </span>
          </div>
          {forecast && (
            <span className="rounded-full bg-white px-2.5 py-0.5 font-mono-num font-bold text-slate-800 dark:bg-slate-900 dark:text-emerald-400">
              XGBoost Validation MAPE: {forecast.mape_pct}%
            </span>
          )}
        </div>
      )}

      {loading ? (
        <div className="mt-6 grid grid-cols-1 gap-4 md:grid-cols-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <div key={i} className="h-44 animate-pulse rounded-2xl bg-slate-200 dark:bg-slate-800" />
          ))}
        </div>
      ) : (
        <>
          {/* KPI Forecast & Sell Now vs Wait */}
          {forecast && (
            <div className="mt-6 grid grid-cols-1 gap-4 lg:grid-cols-4">
              <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
                <div className="text-xs font-bold uppercase text-slate-400">Current Modal Price</div>
                <div className="mt-1 font-mono-num text-3xl font-extrabold text-slate-900 dark:text-white">
                  {formatINRPerKg(forecast.current_modal_price_paise)}
                </div>
                <div className="mt-2 inline-flex items-center gap-1 text-xs font-bold text-emerald-600">
                  {forecast.trend === "falling" ? <TrendingDown className="h-4 w-4 text-rose-500" /> : <TrendingUp className="h-4 w-4" />}
                  <span>Trend: {forecast.trend.toUpperCase()}</span>
                </div>
              </div>

              <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
                <div className="text-xs font-bold uppercase text-slate-400">7 / 14 / 30 Day Forecast</div>
                <div className="mt-2 space-y-1 font-mono-num text-sm">
                  <div className="flex justify-between">
                    <span>7 Days:</span>
                    <span className="font-bold">{formatINRPerKg(forecast.forecast_7d_paise)} ({forecast.change_7d_pct >= 0 ? "+" : ""}{forecast.change_7d_pct}%)</span>
                  </div>
                  <div className="flex justify-between">
                    <span>14 Days:</span>
                    <span className="font-bold">{formatINRPerKg(forecast.forecast_14d_paise)} ({forecast.change_14d_pct >= 0 ? "+" : ""}{forecast.change_14d_pct}%)</span>
                  </div>
                  <div className="flex justify-between">
                    <span>30 Days:</span>
                    <span className="font-bold">{formatINRPerKg(forecast.forecast_30d_paise)} ({forecast.change_30d_pct >= 0 ? "+" : ""}{forecast.change_30d_pct}%)</span>
                  </div>
                </div>
              </div>

              <div className="rounded-2xl border border-emerald-200 bg-emerald-50/70 p-5 lg:col-span-2 dark:border-emerald-900 dark:bg-emerald-950/30">
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase text-emerald-700 dark:text-emerald-400">
                    <Sparkles className="h-4 w-4" /> Sell Now vs Wait Recommender
                  </span>
                  <span className="rounded-full bg-emerald-600 px-3 py-0.5 text-xs font-extrabold uppercase text-white">
                    {forecast.recommendation.replace("_", " ")}
                  </span>
                </div>
                <p className="mt-3 text-sm font-medium text-slate-800 dark:text-slate-100">{forecast.advice}</p>
                {recommend?.best_market && (
                  <div className="mt-3 flex items-center gap-2 text-xs font-bold text-emerald-800 dark:text-emerald-300">
                    <Compass className="h-4 w-4" />
                    <span>
                      Best Net Mandi from {district}: {recommend.best_market.mandi_name} (
                      {formatINRPerKg(recommend.best_market.net_price_paise_per_kg)} net after {recommend.best_market.distance_km} km transport)
                    </span>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Charts */}
          <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <h3 className="mb-3 text-sm font-bold">90-Day Historical Mandi Average (₹/kg)</h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={histChart}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Area type="monotone" dataKey="priceRs" stroke="#10b981" fill="#10b981" fillOpacity={0.18} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <h3 className="mb-3 text-sm font-bold">30-Day XGBoost Price Forecast (₹/kg)</h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={fcChart}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Line type="monotone" dataKey="predRs" stroke="#f59e0b" strokeWidth={2.5} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Best Market Table & Demand Index */}
          <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-12">
            <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white lg:col-span-7 dark:border-slate-800 dark:bg-slate-900">
              <div className="border-b border-slate-200 px-5 py-3 text-sm font-bold dark:border-slate-800">
                Mandi Comparison Net of Transport (from {district})
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 text-[11px] uppercase text-slate-500 dark:bg-slate-950">
                    <tr>
                      <th className="p-3">Mandi</th>
                      <th className="p-3">Distance</th>
                      <th className="p-3">Modal Price</th>
                      <th className="p-3">Transport Est.</th>
                      <th className="p-3">Net Return/kg</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(recommend?.ranked_markets || []).map((m, idx) => (
                      <tr
                        key={m.mandi_id}
                        className={`border-t border-slate-100 dark:border-slate-800 ${
                          idx === 0 ? "bg-emerald-50/70 dark:bg-emerald-950/30" : ""
                        }`}
                      >
                        <td className="p-3 font-bold">
                          {m.mandi_name} <span className="text-slate-400">({m.state})</span>
                        </td>
                        <td className="p-3 font-mono-num">{m.distance_km} km</td>
                        <td className="p-3 font-mono-num">{formatINRPerKg(m.modal_price_paise)}</td>
                        <td className="p-3 font-mono-num text-rose-600">-{formatINRPerKg(m.transport_cost_paise_per_kg)}</td>
                        <td className="p-3 font-mono-num font-extrabold text-emerald-600">
                          {formatINRPerKg(m.net_price_paise_per_kg)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 lg:col-span-5 dark:border-slate-800 dark:bg-slate-900">
              <div className="mb-3 flex items-center gap-2 text-sm font-bold">
                <BarChart3 className="h-4 w-4 text-emerald-600" />
                <span>Live Platform Demand Index (from Bid Activity)</span>
              </div>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={demand.slice(0, 8)}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis dataKey="crop_name" tick={{ fontSize: 10 }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="demand_index" fill="#10b981" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
