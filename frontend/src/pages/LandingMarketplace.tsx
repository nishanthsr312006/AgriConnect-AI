import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import {
  ArrowRight,
  Clock,
  Filter,
  Gavel,
  MapPin,
  Search,
  Sparkles,
  Sprout,
  TrendingUp,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { apiFetch, assetUrl, formatINRPerKg, timeLeft } from "../lib/api";
import type { Bid, Listing } from "../types";

export const LandingMarketplace: React.FC = () => {
  const { t } = useTranslation();
  const { user, lastBidEvent, openAiWithPrompt } = useApp();
  const navigate = useNavigate();

  const [listings, setListings] = useState<Listing[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [cropFilter, setCropFilter] = useState("");
  const [gradeFilter, setGradeFilter] = useState("");
  const [stateFilter, setStateFilter] = useState("");
  const [sortBy, setSortBy] = useState("newest");
  const [selected, setSelected] = useState<Listing | null>(null);
  const [bids, setBids] = useState<Bid[]>([]);
  const [flashIds, setFlashIds] = useState<Record<number, boolean>>({});

  const fetchListings = async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ status: "active", sort: sortBy, limit: "48" });
      if (search.trim()) params.set("search", search.trim());
      if (cropFilter) params.set("crop", cropFilter);
      if (gradeFilter) params.set("quality_grade", gradeFilter);
      if (stateFilter) params.set("state", stateFilter);
      const data = await apiFetch<Listing[]>(`/api/listings?${params.toString()}`);
      setListings(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchListings();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cropFilter, gradeFilter, stateFilter, sortBy]);

  useEffect(() => {
    if (!lastBidEvent) return;
    setListings((prev) =>
      prev.map((l) =>
        l.id === lastBidEvent.listing_id
          ? {
              ...l,
              current_highest_bid_paise: lastBidEvent.current_highest_bid_paise,
              bid_count: l.bid_count + 1,
            }
          : l
      )
    );
    setFlashIds((prev) => ({ ...prev, [lastBidEvent.listing_id]: true }));
    setTimeout(() => {
      setFlashIds((prev) => ({ ...prev, [lastBidEvent.listing_id]: false }));
    }, 1200);
  }, [lastBidEvent]);

  const openDetail = async (lst: Listing) => {
    setSelected(lst);
    const b = await apiFetch<Bid[]>(`/api/listings/${lst.id}/bids`);
    setBids(b);
  };

  const uniqueCrops = ["Tomato", "Onion", "Rice", "Wheat", "Potato", "Cotton", "Sugarcane", "Ragi", "Turmeric", "Chilli", "Maize", "Banana"];
  const uniqueStates = ["Karnataka", "Maharashtra", "Andhra Pradesh", "Tamil Nadu", "Delhi"];

  return (
    <div className="mx-auto max-w-7xl px-4 py-6">
      {/* Hero Banner */}
      <section className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-emerald-800 via-emerald-700 to-teal-700 p-6 text-white shadow-xl md:p-10">
        <div className="relative z-10 max-w-3xl">
          <div className="inline-flex items-center gap-2 rounded-full bg-white/15 px-3 py-1 text-xs font-bold backdrop-blur">
            <Sprout className="h-4 w-4 text-lime-300" />
            <span>{t("hero.freeFarmer")} • Direct APMC & Farm-Gate Auctions</span>
          </div>
          <h1 className="mt-4 text-3xl font-extrabold tracking-tight md:text-5xl">
            {t("hero.title")}
          </h1>
          <p className="mt-3 text-sm text-emerald-50/90 md:text-base">{t("hero.subtitle")}</p>

          <div className="mt-6 flex flex-wrap gap-3">
            <Link
              to={user?.role === "farmer" ? "/farmer" : "/auth?mode=farmer"}
              className="inline-flex items-center gap-2 rounded-xl bg-amber-400 px-5 py-3 text-sm font-extrabold text-slate-950 shadow-md transition hover:bg-amber-300"
            >
              <span>{t("hero.listCrop")}</span>
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              to={user?.role === "buyer" ? "/buyer" : "/auth?mode=buyer"}
              className="inline-flex items-center gap-2 rounded-xl bg-white/15 px-5 py-3 text-sm font-bold text-white ring-1 ring-white/30 backdrop-blur transition hover:bg-white/25"
            >
              <TrendingUp className="h-4 w-4" />
              <span>{t("hero.openTerminal")}</span>
            </Link>
            <button
              type="button"
              onClick={() => openAiWithPrompt("What is Tomato price and 14-day forecast?")}
              className="inline-flex items-center gap-2 rounded-xl bg-emerald-950/60 px-4 py-3 text-sm font-semibold text-emerald-100 ring-1 ring-emerald-400/30 hover:bg-emerald-950"
            >
              <Sparkles className="h-4 w-4 text-amber-300" />
              <span>Ask AI Price Advisor</span>
            </button>
          </div>
        </div>
      </section>

      {/* Search & Filter Bar */}
      <section className="mt-6 rounded-2xl border border-slate-200 bg-white p-4 shadow-xs dark:border-slate-800 dark:bg-slate-900">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-6">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              fetchListings();
            }}
            className="relative md:col-span-2"
          >
            <Search className="pointer-events-none absolute start-3 top-3 h-4 w-4 text-slate-400" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search crop, variety, district..."
              className="h-10 w-full rounded-xl border border-slate-200 bg-slate-50 pe-3 ps-9 text-sm focus:border-emerald-500 focus:outline-none dark:border-slate-700 dark:bg-slate-950"
            />
          </form>

          <select
            value={cropFilter}
            onChange={(e) => setCropFilter(e.target.value)}
            className="h-10 rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm dark:border-slate-700 dark:bg-slate-950"
          >
            <option value="">All Crops</option>
            {uniqueCrops.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>

          <select
            value={stateFilter}
            onChange={(e) => setStateFilter(e.target.value)}
            className="h-10 rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm dark:border-slate-700 dark:bg-slate-950"
          >
            <option value="">All States</option>
            {uniqueStates.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>

          <select
            value={gradeFilter}
            onChange={(e) => setGradeFilter(e.target.value)}
            className="h-10 rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm dark:border-slate-700 dark:bg-slate-950"
          >
            <option value="">Any Grade</option>
            <option value="A+">Grade A+</option>
            <option value="A">Grade A</option>
            <option value="B">Grade B</option>
          </select>

          <div className="flex items-center gap-2">
            <Filter className="h-4 w-4 text-slate-400" />
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              className="h-10 flex-1 rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="newest">Newest</option>
              <option value="highest_bid">Highest Bid</option>
              <option value="min_price">Lowest Min Price</option>
              <option value="qty">Largest Quantity</option>
            </select>
          </div>
        </div>
      </section>

      {/* Listings Grid */}
      <section className="mt-6">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-lg font-bold text-slate-900 dark:text-white">
            Live Crop Auctions ({listings.length})
          </h2>
          <span className="text-xs text-slate-500">Real-time prices update automatically via Socket.IO</span>
        </div>

        {loading ? (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {Array.from({ length: 8 }).map((_, i) => (
              <div key={i} className="h-80 animate-pulse rounded-2xl bg-slate-200 dark:bg-slate-800" />
            ))}
          </div>
        ) : listings.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-300 p-12 text-center dark:border-slate-700">
            <p className="text-sm font-medium text-slate-500">No active crop lots match your filters.</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
            {listings.map((lst) => (
              <div
                key={lst.id}
                onClick={() => openDetail(lst)}
                className={`group cursor-pointer overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs transition hover:-translate-y-0.5 hover:shadow-md dark:border-slate-800 dark:bg-slate-900 ${
                  flashIds[lst.id] ? "flash-up ring-2 ring-emerald-500" : ""
                }`}
              >
                <div className="relative h-40 w-full overflow-hidden bg-slate-100 dark:bg-slate-800">
                  {lst.image_url && (
                    <img
                      src={assetUrl(lst.image_url)}
                      alt={lst.crop_name}
                      className="h-full w-full object-cover transition duration-300 group-hover:scale-105"
                    />
                  )}
                  <span className="absolute start-2.5 top-2.5 rounded-full bg-slate-950/75 px-2.5 py-0.5 text-[11px] font-bold text-white backdrop-blur">
                    Grade {lst.quality_grade}
                  </span>
                  <span className="absolute end-2.5 top-2.5 flex items-center gap-1 rounded-full bg-emerald-600/90 px-2.5 py-0.5 text-[11px] font-bold text-white">
                    <Gavel className="h-3 w-3" /> {lst.bid_count} bids
                  </span>
                </div>

                <div className="p-4">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h3 className="font-bold text-slate-900 dark:text-white">{lst.crop_name}</h3>
                      <p className="text-xs text-slate-500">{lst.variety}</p>
                    </div>
                    <span className="rounded-lg bg-slate-100 px-2 py-1 font-mono-num text-xs font-bold text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                      {lst.quantity_kg.toLocaleString()} kg
                    </span>
                  </div>

                  <div className="mt-3 flex items-center gap-1.5 text-xs text-slate-500">
                    <MapPin className="h-3.5 w-3.5 text-emerald-600" />
                    <span className="truncate">{lst.district}, {lst.state}</span>
                  </div>

                  <div className="mt-3 grid grid-cols-2 gap-2 rounded-xl bg-slate-50 p-2.5 dark:bg-slate-950">
                    <div>
                      <div className="text-[10px] uppercase text-slate-400">{t("status.minPrice")}</div>
                      <div className="font-mono-num text-xs font-semibold text-slate-700 dark:text-slate-300">
                        {formatINRPerKg(lst.min_price_paise)}
                      </div>
                    </div>
                    <div>
                      <div className="text-[10px] uppercase text-emerald-600">{t("status.highestBid")}</div>
                      <div className="font-mono-num text-sm font-extrabold text-emerald-600 dark:text-emerald-400">
                        {lst.current_highest_bid_paise ? formatINRPerKg(lst.current_highest_bid_paise) : "No bids"}
                      </div>
                    </div>
                  </div>

                  <div className="mt-3 flex items-center justify-between text-[11px] text-slate-500">
                    <span>By {lst.farmer_name}</span>
                    <span className="inline-flex items-center gap-1">
                      <Clock className="h-3 w-3" /> {timeLeft(lst.expires_at)}
                    </span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Detail Modal */}
      {selected && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-xs">
          <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-3xl bg-white p-6 shadow-2xl dark:bg-slate-900">
            <div className="flex items-start justify-between gap-4">
              <div>
                <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-bold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                  Listing #{selected.id} • Grade {selected.quality_grade}
                </span>
                <h3 className="mt-2 text-2xl font-extrabold text-slate-900 dark:text-white">
                  {selected.crop_name} ({selected.variety})
                </h3>
                <p className="text-sm text-slate-500">
                  {selected.farmer_name} • {selected.district}, {selected.state} ({selected.quantity_kg} kg)
                </p>
              </div>
              <button
                onClick={() => setSelected(null)}
                className="rounded-lg bg-slate-100 px-3 py-1.5 text-xs font-bold text-slate-600 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300"
              >
                Close
              </button>
            </div>

            <p className="mt-3 text-sm text-slate-600 dark:text-slate-300">{selected.description}</p>

            <div className="mt-4 grid grid-cols-3 gap-3 rounded-2xl bg-slate-50 p-4 dark:bg-slate-950">
              <div>
                <div className="text-xs text-slate-500">Min Price</div>
                <div className="font-mono-num text-lg font-bold">{formatINRPerKg(selected.min_price_paise)}</div>
              </div>
              <div>
                <div className="text-xs text-slate-500">Expected</div>
                <div className="font-mono-num text-lg font-bold">{formatINRPerKg(selected.expected_price_paise)}</div>
              </div>
              <div>
                <div className="text-xs text-emerald-600">Top Bid</div>
                <div className="font-mono-num text-lg font-extrabold text-emerald-600">
                  {selected.current_highest_bid_paise ? formatINRPerKg(selected.current_highest_bid_paise) : "Open"}
                </div>
              </div>
            </div>

            <div className="mt-5">
              <h4 className="text-sm font-bold uppercase tracking-wider text-slate-500">Live Bid Book ({bids.length})</h4>
              <div className="mt-2 space-y-2">
                {bids.length === 0 ? (
                  <p className="text-xs text-slate-500">No bids placed yet.</p>
                ) : (
                  bids.map((b, idx) => (
                    <div
                      key={b.id}
                      className={`flex items-center justify-between rounded-xl border p-3 text-sm ${
                        idx === 0
                          ? "border-emerald-300 bg-emerald-50/70 dark:border-emerald-800 dark:bg-emerald-950/40"
                          : "border-slate-200 dark:border-slate-800"
                      }`}
                    >
                      <div>
                        <div className="flex items-center gap-2 font-bold">
                          <span>{b.buyer_business || b.buyer_name}</span>
                          {b.is_demo && (
                            <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-bold text-amber-800">
                              Demo buyer
                            </span>
                          )}
                        </div>
                        <div className="text-xs text-slate-500">{b.delivery_terms}</div>
                      </div>
                      <div className="text-end font-mono-num">
                        <div className="font-extrabold text-emerald-700 dark:text-emerald-400">
                          {formatINRPerKg(b.price_per_kg_paise)}
                        </div>
                        <div className="text-[11px] uppercase text-slate-500">{b.status}</div>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>

            <div className="mt-6 flex justify-end gap-3">
              <button
                onClick={() => {
                  const id = selected.id;
                  setSelected(null);
                  navigate(`/buyer?listing=${id}`);
                }}
                className="rounded-xl bg-emerald-600 px-5 py-2.5 text-sm font-bold text-white hover:bg-emerald-700"
              >
                Open in Buyer Bidding Terminal
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
