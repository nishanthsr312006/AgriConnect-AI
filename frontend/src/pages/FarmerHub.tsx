import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import {
  Award,
  Check,
  Mic,
  PackagePlus,
  ReceiptText,
  Scale,
  Sprout,
  Upload,
  X,
} from "lucide-react";
import { CelebrationModal } from "../components/CelebrationModal";
import { useApp } from "../context/AppContext";
import { apiFetch, formatINR, formatINRPerKg } from "../lib/api";
import type { Bid, Listing, Transaction } from "../types";

interface RewardsPayload {
  points_balance: number;
  note: string;
  rules: Record<string, number>;
  current_tier: { tier: string; min_points: number; perks: string };
  next_tier: { tier: string; min_points: number; perks: string } | null;
  ledger: Array<{ id: number; points: number; event_type: string; description: string; created_at: string }>;
}

const CROPS = ["Tomato", "Onion", "Rice", "Wheat", "Potato", "Cotton", "Sugarcane", "Ragi", "Turmeric", "Chilli", "Maize", "Banana"];

export const FarmerHub: React.FC = () => {
  const { t } = useTranslation();
  const { user, refreshUser, pushToast, lastBidEvent, openAiWithPrompt } = useApp();

  const [tab, setTab] = useState<"listings" | "deals" | "rewards">("listings");
  const [myListings, setMyListings] = useState<Listing[]>([]);
  const [bidsMap, setBidsMap] = useState<Record<number, Bid[]>>({});
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [rewards, setRewards] = useState<RewardsPayload | null>(null);
  const [compareListingId, setCompareListingId] = useState<number | null>(null);

  const [showCreate, setShowCreate] = useState(false);
  const [cropName, setCropName] = useState("Tomato");
  const [variety, setVariety] = useState("Natti Hybrid");
  const [grade, setGrade] = useState<"A+" | "A" | "B" | "C">("A");
  const [qtyKg, setQtyKg] = useState("500");
  const [minPriceRs, setMinPriceRs] = useState("28");
  const [expPriceRs, setExpPriceRs] = useState("34");
  const [district, setDistrict] = useState(user?.farmer_profile?.district || "Kolar");
  const [imageUrl, setImageUrl] = useState("");
  const [desc, setDesc] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const [celebrateTx, setCelebrateTx] = useState<Transaction | null>(null);

  const loadData = async () => {
    if (!user || user.role !== "farmer") return;
    const [lsts, txs, rew] = await Promise.all([
      apiFetch<Listing[]>(`/api/listings?farmer_id=${user.id}&status=all&limit=50`),
      apiFetch<Transaction[]>("/api/transactions"),
      apiFetch<RewardsPayload>("/api/rewards"),
    ]);
    setMyListings(lsts);
    setTransactions(txs);
    setRewards(rew);

    const active = lsts.filter((l) => l.status === "active");
    const entries = await Promise.all(
      active.map(async (l) => [l.id, await apiFetch<Bid[]>(`/api/listings/${l.id}/bids`)] as const)
    );
    const map: Record<number, Bid[]> = {};
    for (const [id, b] of entries) map[id] = b;
    setBidsMap(map);
  };

  useEffect(() => {
    loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.id, lastBidEvent]);

  if (!user || user.role !== "farmer") {
    return (
      <div className="mx-auto max-w-xl px-4 py-16 text-center">
        <div className="rounded-3xl border border-slate-200 bg-white p-8 shadow-lg dark:border-slate-800 dark:bg-slate-900">
          <Sprout className="mx-auto h-12 w-12 text-emerald-600" />
          <h2 className="mt-4 text-2xl font-extrabold">Farmer Hub</h2>
          <p className="mt-2 text-sm text-slate-500">
            Free registration with mobile + OTP. List crops, compare live buyer bids, and earn loyalty reward points.
          </p>
          <Link
            to="/auth?mode=farmer"
            className="mt-6 inline-block rounded-xl bg-emerald-600 px-6 py-3 text-sm font-bold text-white hover:bg-emerald-700"
          >
            Sign In / Register Free as Farmer
          </Link>
        </div>
      </div>
    );
  }

  const handleImageUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    try {
      const res = await apiFetch<{ image_url: string }>("/api/listings/upload-image", { method: "POST", body: fd });
      setImageUrl(res.image_url);
      pushToast({ title: "Crop photo uploaded", tone: "success" });
    } catch (err) {
      pushToast({ title: "Upload failed", body: err instanceof Error ? err.message : "Error", tone: "error" });
    }
  };

  const handleCreateListing = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await apiFetch("/api/listings", {
        method: "POST",
        body: JSON.stringify({
          crop_name: cropName,
          category: ["Rice", "Wheat", "Maize"].includes(cropName) ? "Grains" : "Vegetables",
          variety,
          quality_grade: grade,
          quantity_kg: parseFloat(qtyKg),
          min_price_paise: Math.round(parseFloat(minPriceRs) * 100),
          expected_price_paise: Math.round(parseFloat(expPriceRs) * 100),
          harvest_date: new Date().toISOString().slice(0, 10),
          state: user.farmer_profile?.state || "Karnataka",
          district,
          image_url: imageUrl || undefined,
          description: desc || `Fresh Grade ${grade} ${cropName} from ${district}`,
        }),
      });
      setShowCreate(false);
      await Promise.all([loadData(), refreshUser()]);
      pushToast({ title: "Crop Listed Live! (+25 pts)", body: "Verified buyers can bid immediately.", tone: "success" });
    } catch (err) {
      pushToast({ title: "Error", body: err instanceof Error ? err.message : "Failed", tone: "error" });
    } finally {
      setSubmitting(false);
    }
  };

  const handleAcceptBid = async (listingId: number, bidId: number) => {
    try {
      const tx = await apiFetch<Transaction>(`/api/listings/${listingId}/bids/${bidId}/accept`, {
        method: "POST",
      });
      setCelebrateTx(tx);
      await Promise.all([loadData(), refreshUser()]);
    } catch (err) {
      pushToast({ title: "Accept Failed", body: err instanceof Error ? err.message : "Error", tone: "error" });
    }
  };

  const handleRejectBid = async (listingId: number, bidId: number) => {
    try {
      await apiFetch(`/api/listings/${listingId}/bids/${bidId}/reject`, { method: "POST" });
      await loadData();
      pushToast({ title: "Bid Rejected", tone: "info" });
    } catch (err) {
      pushToast({ title: "Reject Failed", body: err instanceof Error ? err.message : "Error", tone: "error" });
    }
  };

  const progressPct = rewards?.next_tier
    ? Math.min(100, Math.round((rewards.points_balance / rewards.next_tier.min_points) * 100))
    : 100;

  return (
    <div className="mx-auto max-w-6xl px-4 py-6 pb-24">
      {/* Mobile-First Big Action Header */}
      <div className="rounded-3xl bg-gradient-to-r from-emerald-700 to-teal-700 p-5 text-white shadow-lg md:p-7">
        <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
          <div>
            <div className="text-xs font-bold uppercase tracking-wider text-emerald-200">
              {user.farmer_profile?.district}, {user.farmer_profile?.state} • Free Farmer Account
            </div>
            <h1 className="mt-1 text-2xl font-extrabold md:text-3xl">Namaste, {user.full_name}</h1>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <div className="rounded-2xl bg-white/15 px-4 py-2.5 backdrop-blur">
              <div className="text-[11px] uppercase text-emerald-100">Reward Points</div>
              <div className="font-mono-num text-2xl font-extrabold text-amber-300">{user.reward_points} pts</div>
            </div>
            <button
              onClick={() => setShowCreate(true)}
              className="flex h-14 items-center gap-2 rounded-2xl bg-amber-400 px-6 text-base font-extrabold text-slate-950 shadow-md transition hover:bg-amber-300"
            >
              <PackagePlus className="h-5 w-5" />
              <span>{t("hero.listCrop")}</span>
            </button>
            <button
              onClick={() => openAiWithPrompt("List 500 kg tomatoes at 30 rupees")}
              className="flex h-14 items-center gap-2 rounded-2xl bg-white/15 px-4 text-sm font-bold text-white ring-1 ring-white/30 hover:bg-white/25"
            >
              <Mic className="h-5 w-5" />
              <span>Voice List</span>
            </button>
          </div>
        </div>
      </div>

      {/* Big Touch Tabs */}
      <div className="mt-5 grid grid-cols-3 gap-2">
        {[
          { id: "listings", label: `My Listings (${myListings.length})`, icon: Sprout },
          { id: "deals", label: `Completed Deals (${transactions.length})`, icon: ReceiptText },
          { id: "rewards", label: `Rewards (${user.reward_points} pts)`, icon: Award },
        ].map((item) => {
          const Icon = item.icon;
          return (
            <button
              key={item.id}
              onClick={() => setTab(item.id as "listings" | "deals" | "rewards")}
              className={`flex h-14 items-center justify-center gap-2 rounded-2xl border text-sm font-bold transition ${
                tab === item.id
                  ? "border-emerald-600 bg-emerald-600 text-white shadow"
                  : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200"
              }`}
            >
              <Icon className="h-5 w-5" />
              <span>{item.label}</span>
            </button>
          );
        })}
      </div>

      {tab === "listings" && (
        <div className="mt-6 space-y-5">
          {myListings.map((lst) => {
            const bids = bidsMap[lst.id] || [];
            const activeBids = bids.filter((b) => b.status !== "rejected");
            return (
              <div
                key={lst.id}
                className="overflow-hidden rounded-3xl border border-slate-200 bg-white p-5 shadow-xs dark:border-slate-800 dark:bg-slate-900"
              >
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4 dark:border-slate-800">
                  <div>
                    <div className="flex items-center gap-2">
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-xs font-bold uppercase ${
                          lst.status === "active"
                            ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                            : "bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                        }`}
                      >
                        {lst.status}
                      </span>
                      <span className="text-xs text-slate-500">Lot #{lst.id} • Grade {lst.quality_grade}</span>
                    </div>
                    <h3 className="mt-1 text-xl font-extrabold">
                      {lst.crop_name} — {lst.quantity_kg} kg
                    </h3>
                    <p className="text-xs text-slate-500">
                      Min: {formatINRPerKg(lst.min_price_paise)} • Expected: {formatINRPerKg(lst.expected_price_paise)}
                    </p>
                  </div>

                  <div className="flex items-center gap-2">
                    {activeBids.length > 1 && (
                      <button
                        onClick={() => setCompareListingId(compareListingId === lst.id ? null : lst.id)}
                        className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-2 text-xs font-bold hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
                      >
                        <Scale className="h-4 w-4 text-emerald-600" />
                        <span>Compare Bids</span>
                      </button>
                    )}
                    <button
                      onClick={() => openAiWithPrompt(`What is the best bid for listing #${lst.id}?`)}
                      className="rounded-xl bg-emerald-50 px-3 py-2 text-xs font-bold text-emerald-700 hover:bg-emerald-100 dark:bg-emerald-950 dark:text-emerald-300"
                    >
                      Ask AI Best Bid
                    </button>
                  </div>
                </div>

                {/* Compare View */}
                {compareListingId === lst.id && activeBids.length > 1 && (
                  <div className="mt-4 overflow-x-auto rounded-2xl bg-slate-50 p-3 dark:bg-slate-950">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="text-slate-500">
                          <th className="p-2">Buyer</th>
                          <th className="p-2">Rate/kg</th>
                          <th className="p-2">Total Deal</th>
                          <th className="p-2">Delivery Terms</th>
                          <th className="p-2">vs Min Price</th>
                        </tr>
                      </thead>
                      <tbody>
                        {activeBids.slice(0, 4).map((b) => {
                          const diffPct = Math.round(((b.price_per_kg_paise - lst.min_price_paise) / lst.min_price_paise) * 100);
                          return (
                            <tr key={b.id} className="border-t border-slate-200 dark:border-slate-800">
                              <td className="p-2 font-bold">{b.buyer_business || b.buyer_name}</td>
                              <td className="p-2 font-mono-num font-bold text-emerald-600">{formatINRPerKg(b.price_per_kg_paise)}</td>
                              <td className="p-2 font-mono-num">{formatINR(b.total_amount_paise)}</td>
                              <td className="p-2">{b.delivery_terms}</td>
                              <td className="p-2 font-bold text-emerald-600">+{diffPct}%</td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}

                {/* Incoming Bids */}
                {lst.status === "active" && (
                  <div className="mt-4 space-y-2.5">
                    {activeBids.length === 0 ? (
                      <div className="rounded-2xl bg-slate-50 p-4 text-center text-sm text-slate-500 dark:bg-slate-950">
                        Waiting for verified buyers to bid...
                      </div>
                    ) : (
                      activeBids.map((b, idx) => (
                        <div
                          key={b.id}
                          className={`flex flex-col justify-between gap-3 rounded-2xl border p-4 sm:flex-row sm:items-center ${
                            idx === 0
                              ? "border-emerald-400 bg-emerald-50/70 dark:border-emerald-700 dark:bg-emerald-950/30"
                              : "border-slate-200 dark:border-slate-800"
                          }`}
                        >
                          <div>
                            <div className="flex items-center gap-2">
                              {idx === 0 && (
                                <span className="rounded-full bg-emerald-600 px-2 py-0.5 text-[10px] font-extrabold text-white">
                                  HIGHEST BID
                                </span>
                              )}
                              <span className="font-bold">{b.buyer_business || b.buyer_name}</span>
                              {b.is_demo && (
                                <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-bold text-amber-800">
                                  Demo buyer
                                </span>
                              )}
                            </div>
                            <div className="mt-1 text-xs text-slate-600 dark:text-slate-300">
                              {b.quantity_kg} kg • {b.delivery_terms}
                            </div>
                          </div>

                          <div className="flex flex-wrap items-center gap-3">
                            <div className="text-end font-mono-num">
                              <div className="text-lg font-extrabold text-emerald-700 dark:text-emerald-400">
                                {formatINRPerKg(b.price_per_kg_paise)}
                              </div>
                              <div className="text-xs text-slate-500">Total: {formatINR(b.total_amount_paise)}</div>
                            </div>
                            <button
                              onClick={() => handleAcceptBid(lst.id, b.id)}
                              className="flex h-12 items-center gap-1.5 rounded-xl bg-emerald-600 px-5 text-sm font-extrabold text-white shadow hover:bg-emerald-700"
                            >
                              <Check className="h-5 w-5" />
                              <span>{t("action.accept")}</span>
                            </button>
                            <button
                              onClick={() => handleRejectBid(lst.id, b.id)}
                              className="flex h-12 items-center gap-1 rounded-xl border border-rose-200 bg-rose-50 px-4 text-sm font-bold text-rose-700 hover:bg-rose-100 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-300"
                            >
                              <X className="h-4 w-4" />
                              <span>{t("action.reject")}</span>
                            </button>
                          </div>
                        </div>
                      ))
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {tab === "deals" && (
        <div className="mt-6 space-y-3">
          {transactions.length === 0 ? (
            <p className="rounded-2xl bg-white p-8 text-center text-sm text-slate-500 dark:bg-slate-900">
              No completed crop deals yet. Accept a live bid to close a sale!
            </p>
          ) : (
            transactions.map((tx) => (
              <div
                key={tx.id}
                className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
              >
                <div>
                  <div className="text-xs text-slate-500">Transaction #{tx.id} • {new Date(tx.created_at).toLocaleDateString()}</div>
                  <div className="text-lg font-bold">{tx.crop_name} ({tx.quantity_kg} kg)</div>
                  <div className="text-xs text-slate-500">Buyer: {tx.buyer_name} • Rate: {formatINRPerKg(tx.price_per_kg_paise)}</div>
                </div>
                <div className="text-end font-mono-num">
                  <div className="text-lg font-extrabold text-emerald-600">{formatINR(tx.net_farmer_paise)}</div>
                  <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-bold uppercase text-emerald-800">
                    {tx.status.replace("_", " ")}
                  </span>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {tab === "rewards" && rewards && (
        <div className="mt-6 space-y-5">
          <div className="rounded-3xl border border-amber-200 bg-amber-50/70 p-6 dark:border-amber-900 dark:bg-amber-950/30">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <div className="text-xs font-bold uppercase text-amber-700 dark:text-amber-400">
                  Tier: {rewards.current_tier.tier}
                </div>
                <div className="mt-1 font-mono-num text-3xl font-extrabold text-slate-900 dark:text-white">
                  {rewards.points_balance} Points
                </div>
                <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">{rewards.note}</p>
              </div>
              <Link
                to="/equipment"
                className="rounded-xl bg-amber-500 px-5 py-3 text-sm font-extrabold text-slate-950 hover:bg-amber-400"
              >
                Redeem in Equipment Store
              </Link>
            </div>
            {rewards.next_tier && (
              <div className="mt-4">
                <div className="mb-1 flex justify-between text-xs font-semibold">
                  <span>Progress to {rewards.next_tier.tier}</span>
                  <span>{rewards.points_balance} / {rewards.next_tier.min_points} pts</span>
                </div>
                <div className="h-3 w-full overflow-hidden rounded-full bg-amber-200/70 dark:bg-amber-900/50">
                  <div className="h-full rounded-full bg-amber-500 transition-all" style={{ width: `${progressPct}%` }} />
                </div>
              </div>
            )}
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
            <h3 className="text-sm font-bold uppercase tracking-wider text-slate-500">Points Ledger</h3>
            <div className="mt-3 space-y-2">
              {rewards.ledger.map((e) => (
                <div key={e.id} className="flex items-center justify-between rounded-xl bg-slate-50 px-4 py-2.5 text-sm dark:bg-slate-950">
                  <div>
                    <div className="font-semibold">{e.description}</div>
                    <div className="text-[11px] text-slate-500">{new Date(e.created_at).toLocaleString()}</div>
                  </div>
                  <div className={`font-mono-num font-extrabold ${e.points >= 0 ? "text-emerald-600" : "text-rose-600"}`}>
                    {e.points >= 0 ? `+${e.points}` : e.points} pts
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Create Listing Modal */}
      {showCreate && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-xs">
          <form
            onSubmit={handleCreateListing}
            className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-3xl bg-white p-6 shadow-2xl dark:bg-slate-900"
          >
            <div className="flex items-center justify-between">
              <h3 className="text-xl font-extrabold">List Crop for Live Bidding</h3>
              <button type="button" onClick={() => setShowCreate(false)} className="text-slate-400 hover:text-slate-600">
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="mt-4 grid grid-cols-2 gap-3">
              <div>
                <label className="text-xs font-semibold text-slate-500">Crop</label>
                <select
                  value={cropName}
                  onChange={(e) => setCropName(e.target.value)}
                  className="mt-1 h-11 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm dark:border-slate-700 dark:bg-slate-950"
                >
                  {CROPS.map((c) => (
                    <option key={c}>{c}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="text-xs font-semibold text-slate-500">Quality Grade</label>
                <select
                  value={grade}
                  onChange={(e) => setGrade(e.target.value as "A+" | "A" | "B" | "C")}
                  className="mt-1 h-11 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm dark:border-slate-700 dark:bg-slate-950"
                >
                  <option value="A+">Grade A+</option>
                  <option value="A">Grade A</option>
                  <option value="B">Grade B</option>
                  <option value="C">Grade C</option>
                </select>
              </div>
              <div>
                <label className="text-xs font-semibold text-slate-500">Variety</label>
                <input
                  value={variety}
                  onChange={(e) => setVariety(e.target.value)}
                  className="mt-1 h-11 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm dark:border-slate-700 dark:bg-slate-950"
                />
              </div>
              <div>
                <label className="text-xs font-semibold text-slate-500">Quantity (kg)</label>
                <input
                  type="number"
                  required
                  min="1"
                  value={qtyKg}
                  onChange={(e) => setQtyKg(e.target.value)}
                  className="mt-1 h-11 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm dark:border-slate-700 dark:bg-slate-950"
                />
              </div>
              <div>
                <label className="text-xs font-semibold text-slate-500">Min Price (₹/kg)</label>
                <input
                  type="number"
                  step="0.5"
                  required
                  value={minPriceRs}
                  onChange={(e) => setMinPriceRs(e.target.value)}
                  className="mt-1 h-11 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm dark:border-slate-700 dark:bg-slate-950"
                />
              </div>
              <div>
                <label className="text-xs font-semibold text-slate-500">Expected Price (₹/kg)</label>
                <input
                  type="number"
                  step="0.5"
                  required
                  value={expPriceRs}
                  onChange={(e) => setExpPriceRs(e.target.value)}
                  className="mt-1 h-11 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm dark:border-slate-700 dark:bg-slate-950"
                />
              </div>
            </div>

            <div className="mt-3">
              <label className="text-xs font-semibold text-slate-500">District</label>
              <input
                value={district}
                onChange={(e) => setDistrict(e.target.value)}
                className="mt-1 h-11 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
            </div>

            <div className="mt-3">
              <label className="text-xs font-semibold text-slate-500">Crop Photo (Optional)</label>
              <label className="mt-1 flex cursor-pointer items-center gap-2 rounded-xl border border-dashed border-slate-300 p-3 text-xs font-semibold text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300">
                <Upload className="h-4 w-4 text-emerald-600" />
                <span>{imageUrl ? "Photo uploaded!" : "Upload image from device"}</span>
                <input type="file" accept="image/*" className="hidden" onChange={handleImageUpload} />
              </label>
            </div>

            <textarea
              placeholder="Harvest notes, moisture, packaging..."
              value={desc}
              onChange={(e) => setDesc(e.target.value)}
              rows={2}
              className="mt-3 w-full rounded-xl border border-slate-200 bg-slate-50 p-3 text-sm dark:border-slate-700 dark:bg-slate-950"
            />

            <button
              type="submit"
              disabled={submitting}
              className="mt-4 w-full rounded-xl bg-emerald-600 py-3.5 text-base font-extrabold text-white hover:bg-emerald-700"
            >
              {submitting ? "Publishing..." : "Publish Live Listing (+25 pts)"}
            </button>
          </form>
        </div>
      )}

      <CelebrationModal tx={celebrateTx} pointsEarned={150} onClose={() => setCelebrateTx(null)} />
    </div>
  );
};
