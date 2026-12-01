import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  Bot,
  CheckCircle,
  Cpu,
  Gavel,
  LayoutDashboard,
  Play,
  ShieldCheck,
  Square,
  Tag,
  Users,
  XCircle,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { apiFetch, formatINR, formatINRPerKg } from "../lib/api";
import type { Bid, Listing, SponsorOffer, Transaction, User } from "../types";

interface AdminStats {
  farmers: number;
  buyers: number;
  pending_buyers: number;
  active_listings: number;
  total_bids: number;
  total_transactions: number;
  gmv_paise: number;
  total_orders: number;
  simulator: {
    demo_mode: boolean;
    running: boolean;
    interval_sec: number;
    bids_placed: number;
  };
}

export const AdminDashboard: React.FC = () => {
  const { user, pushToast } = useApp();
  const [section, setSection] = useState<"overview" | "users" | "listings" | "bids" | "offers">("overview");
  const [stats, setStats] = useState<AdminStats | null>(null);
  const [users, setUsers] = useState<User[]>([]);
  const [listings, setListings] = useState<Listing[]>([]);
  const [bids, setBids] = useState<Bid[]>([]);
  const [txs, setTxs] = useState<Transaction[]>([]);
  const [offers, setOffers] = useState<SponsorOffer[]>([]);

  const [offerTitle, setOfferTitle] = useState("");
  const [offerSponsor, setOfferSponsor] = useState("KrishiTech Agro");
  const [offerCode, setOfferCode] = useState("");
  const [offerPct, setOfferPct] = useState("15");

  const loadAdmin = async () => {
    if (user?.role !== "admin") return;
    const [st, us, ls, bs, ts, ofs] = await Promise.all([
      apiFetch<AdminStats>("/api/admin/stats"),
      apiFetch<User[]>("/api/admin/users"),
      apiFetch<Listing[]>("/api/admin/listings"),
      apiFetch<Bid[]>("/api/admin/bids"),
      apiFetch<Transaction[]>("/api/admin/transactions"),
      apiFetch<SponsorOffer[]>("/api/admin/offers"),
    ]);
    setStats(st);
    setUsers(us);
    setListings(ls);
    setBids(bs);
    setTxs(ts);
    setOffers(ofs);
  };

  useEffect(() => {
    loadAdmin();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.id]);

  if (!user || user.role !== "admin") {
    return (
      <div className="mx-auto max-w-xl px-4 py-16 text-center">
        <div className="rounded-3xl border border-slate-200 bg-white p-8 shadow-lg dark:border-slate-800 dark:bg-slate-900">
          <ShieldCheck className="mx-auto h-12 w-12 text-emerald-600" />
          <h2 className="mt-4 text-2xl font-extrabold">Admin Control Center</h2>
          <p className="mt-2 text-sm text-slate-500">Sign in as Admin to verify buyers, moderate listings, and control the Demo Simulator.</p>
          <Link to="/auth?mode=admin" className="mt-6 inline-block rounded-xl bg-slate-900 px-6 py-3 text-sm font-bold text-white">
            Sign In as Admin
          </Link>
        </div>
      </div>
    );
  }

  const verifyBuyer = async (uid: number, statusVal: "verified" | "rejected") => {
    await apiFetch(`/api/admin/buyers/${uid}/verify?status=${statusVal}`, { method: "POST" });
    pushToast({ title: `Buyer #${uid} ${statusVal}`, tone: "success" });
    await loadAdmin();
  };

  const toggleSimulator = async (action: "start" | "stop") => {
    await apiFetch(`/api/admin/simulator/toggle?action=${action}`, { method: "POST" });
    pushToast({ title: `Demo Simulator ${action === "start" ? "Started" : "Stopped"}`, tone: "info" });
    await loadAdmin();
  };

  const runGuidedDemo = async () => {
    const res = await apiFetch<{ bids_triggered: number }>("/api/admin/simulator/guided-demo", { method: "POST" });
    pushToast({ title: "Guided Demo Burst!", body: `Placed ${res.bids_triggered} live demo bids across active lots.`, tone: "success" });
    await loadAdmin();
  };

  const retrainModels = async () => {
    await apiFetch("/api/market/models/retrain", { method: "POST" });
    pushToast({ title: "XGBoost Models Retrained", tone: "success" });
  };

  const createOffer = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/api/admin/offers", {
      method: "POST",
      body: JSON.stringify({
        sponsor_name: offerSponsor,
        title: offerTitle,
        description: "Admin-created sponsor discount",
        category: "all",
        discount_pct: Number(offerPct),
        max_discount_paise: 100000,
        points_required: 50,
        promo_code: offerCode,
      }),
    });
    setOfferTitle("");
    setOfferCode("");
    pushToast({ title: "Sponsor Offer Created", tone: "success" });
    await loadAdmin();
  };

  return (
    <div className="mx-auto flex max-w-7xl flex-col gap-6 px-4 py-6 pb-24 lg:flex-row">
      {/* Sidebar */}
      <aside className="w-full shrink-0 rounded-2xl border border-slate-200 bg-white p-3 lg:w-60 dark:border-slate-800 dark:bg-slate-900">
        <div className="px-3 py-2 text-xs font-extrabold uppercase tracking-wider text-slate-400">Admin Console</div>
        <div className="space-y-1">
          {[
            { id: "overview", label: "Overview & Simulator", icon: LayoutDashboard },
            { id: "users", label: `Users & Buyers (${stats?.pending_buyers || 0} pending)`, icon: Users },
            { id: "listings", label: `Listings (${listings.length})`, icon: Activity },
            { id: "bids", label: `Bids & Deals (${txs.length})`, icon: Gavel },
            { id: "offers", label: `Sponsor Offers (${offers.length})`, icon: Tag },
          ].map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                onClick={() => setSection(item.id as typeof section)}
                className={`flex w-full items-center gap-2.5 rounded-xl px-3 py-2.5 text-left text-xs font-bold transition ${
                  section === item.id
                    ? "bg-emerald-600 text-white"
                    : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
                }`}
              >
                <Icon className="h-4 w-4" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </div>
      </aside>

      <main className="min-w-0 flex-1 space-y-6">
        {/* Live KPI Cards */}
        {stats && (
          <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
            {[
              { label: "Registered Farmers", val: stats.farmers },
              { label: "Active Listings", val: stats.active_listings },
              { label: "Total Live Bids", val: stats.total_bids },
              { label: "Platform GMV", val: formatINR(stats.gmv_paise) },
            ].map((k) => (
              <div key={k.label} className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                <div className="text-xs text-slate-500">{k.label}</div>
                <div className="mt-1 font-mono-num text-2xl font-extrabold">{k.val}</div>
              </div>
            ))}
          </div>
        )}

        {section === "overview" && stats && (
          <div className="space-y-5">
            {/* Simulator Controls */}
            <div className="rounded-2xl border border-amber-200 bg-amber-50/70 p-5 dark:border-amber-900 dark:bg-amber-950/30">
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div>
                  <div className="flex items-center gap-2 text-sm font-extrabold">
                    <Bot className="h-5 w-5 text-amber-600" />
                    <span>Demo Bidding Simulator (DEMO_MODE={String(stats.simulator.demo_mode)})</span>
                  </div>
                  <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">
                    Status: <strong>{stats.simulator.running ? "RUNNING" : "PAUSED"}</strong> • Interval: {stats.simulator.interval_sec}s • Demo Bids Placed: {stats.simulator.bids_placed}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <button
                    onClick={runGuidedDemo}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-amber-500 px-4 py-2.5 text-xs font-extrabold text-slate-950 shadow hover:bg-amber-400"
                  >
                    <Play className="h-4 w-4" /> Run Guided Demo (3 Live Bids)
                  </button>
                  <button
                    onClick={() => toggleSimulator(stats.simulator.running ? "stop" : "start")}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2.5 text-xs font-bold text-white dark:bg-slate-800"
                  >
                    {stats.simulator.running ? <Square className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
                    <span>{stats.simulator.running ? "Pause Bot Loop" : "Resume Bot Loop"}</span>
                  </button>
                  <button
                    onClick={retrainModels}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-xs font-bold text-slate-800 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
                  >
                    <Cpu className="h-4 w-4 text-emerald-600" /> Retrain ML Models
                  </button>
                </div>
              </div>
            </div>

            {/* Pending Buyer Verifications */}
            <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <h3 className="text-sm font-bold">Buyer Verification Queue</h3>
              <div className="mt-3 space-y-2">
                {users
                  .filter((u) => u.role === "buyer")
                  .map((b) => (
                    <div key={b.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-slate-50 p-3 text-xs dark:bg-slate-950">
                      <div>
                        <div className="font-bold">
                          {b.buyer_profile?.business_name} ({b.full_name}){" "}
                          {b.is_demo && <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] text-amber-800">Demo buyer</span>}
                        </div>
                        <div className="text-slate-500">
                          GST: {b.buyer_profile?.gst_number || "N/A"} • Status: <strong className="uppercase">{b.buyer_profile?.verification_status}</strong>
                        </div>
                      </div>
                      <div className="flex gap-2">
                        <button
                          onClick={() => verifyBuyer(b.id, "verified")}
                          className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 font-bold text-white"
                        >
                          <CheckCircle className="h-3.5 w-3.5" /> Approve
                        </button>
                        <button
                          onClick={() => verifyBuyer(b.id, "rejected")}
                          className="inline-flex items-center gap-1 rounded-lg bg-rose-100 px-3 py-1.5 font-bold text-rose-700"
                        >
                          <XCircle className="h-3.5 w-3.5" /> Reject
                        </button>
                      </div>
                    </div>
                  ))}
              </div>
            </div>
          </div>
        )}

        {section === "users" && (
          <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-[11px] uppercase text-slate-500 dark:bg-slate-950">
                <tr>
                  <th className="p-3">ID</th>
                  <th className="p-3">Name</th>
                  <th className="p-3">Role</th>
                  <th className="p-3">Phone / Email</th>
                  <th className="p-3">Verified</th>
                </tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id} className="border-t border-slate-100 dark:border-slate-800">
                    <td className="p-3 font-mono-num">{u.id}</td>
                    <td className="p-3 font-bold">{u.full_name}</td>
                    <td className="p-3 uppercase">{u.role}</td>
                    <td className="p-3">{u.phone || u.email}</td>
                    <td className="p-3">{u.is_verified ? "Yes" : "Pending"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {section === "listings" && (
          <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-[11px] uppercase text-slate-500 dark:bg-slate-950">
                <tr>
                  <th className="p-3">Lot</th>
                  <th className="p-3">Crop</th>
                  <th className="p-3">Farmer</th>
                  <th className="p-3">Qty</th>
                  <th className="p-3">Top Bid</th>
                  <th className="p-3">Status</th>
                </tr>
              </thead>
              <tbody>
                {listings.map((l) => (
                  <tr key={l.id} className="border-t border-slate-100 dark:border-slate-800">
                    <td className="p-3 font-mono-num">#{l.id}</td>
                    <td className="p-3 font-bold">{l.crop_name}</td>
                    <td className="p-3">{l.farmer_name}</td>
                    <td className="p-3 font-mono-num">{l.quantity_kg} kg</td>
                    <td className="p-3 font-mono-num">{formatINRPerKg(l.current_highest_bid_paise || l.min_price_paise)}</td>
                    <td className="p-3 uppercase">{l.status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {section === "bids" && (
          <div className="space-y-5">
            <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
              <div className="border-b border-slate-200 p-4 text-sm font-bold dark:border-slate-800">Recent Transactions ({txs.length})</div>
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-[11px] uppercase text-slate-500 dark:bg-slate-950">
                  <tr>
                    <th className="p-3">TX</th>
                    <th className="p-3">Crop</th>
                    <th className="p-3">Farmer</th>
                    <th className="p-3">Buyer</th>
                    <th className="p-3">Total</th>
                    <th className="p-3">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {txs.map((t) => (
                    <tr key={t.id} className="border-t border-slate-100 dark:border-slate-800">
                      <td className="p-3 font-mono-num">#{t.id}</td>
                      <td className="p-3 font-bold">{t.crop_name}</td>
                      <td className="p-3">{t.farmer_name}</td>
                      <td className="p-3">{t.buyer_name}</td>
                      <td className="p-3 font-mono-num font-bold">{formatINR(t.total_amount_paise)}</td>
                      <td className="p-3 uppercase">{t.status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-4 text-xs dark:border-slate-800 dark:bg-slate-900">
              <div className="mb-2 text-sm font-bold">Latest Live Bids ({bids.length})</div>
              <div className="space-y-1.5">
                {bids.slice(0, 15).map((b) => (
                  <div key={b.id} className="flex justify-between rounded bg-slate-50 px-3 py-2 dark:bg-slate-950">
                    <span>Lot #{b.listing_id} • {b.buyer_business || b.buyer_name} {b.is_demo && "(Demo)"}</span>
                    <span className="font-mono-num font-bold">{formatINRPerKg(b.price_per_kg_paise)} ({b.status})</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {section === "offers" && (
          <div className="space-y-5">
            <form onSubmit={createOffer} className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <h3 className="text-sm font-bold">Create Sponsor Offer</h3>
              <div className="mt-3 grid grid-cols-2 gap-3 md:grid-cols-4">
                <input
                  required
                  placeholder="Sponsor Name"
                  value={offerSponsor}
                  onChange={(e) => setOfferSponsor(e.target.value)}
                  className="h-10 rounded-xl border border-slate-200 px-3 text-xs dark:border-slate-700 dark:bg-slate-950"
                />
                <input
                  required
                  placeholder="Offer Title"
                  value={offerTitle}
                  onChange={(e) => setOfferTitle(e.target.value)}
                  className="h-10 rounded-xl border border-slate-200 px-3 text-xs dark:border-slate-700 dark:bg-slate-950"
                />
                <input
                  required
                  placeholder="Promo Code"
                  value={offerCode}
                  onChange={(e) => setOfferCode(e.target.value)}
                  className="h-10 rounded-xl border border-slate-200 px-3 text-xs uppercase dark:border-slate-700 dark:bg-slate-950"
                />
                <input
                  required
                  type="number"
                  placeholder="Discount %"
                  value={offerPct}
                  onChange={(e) => setOfferPct(e.target.value)}
                  className="h-10 rounded-xl border border-slate-200 px-3 text-xs dark:border-slate-700 dark:bg-slate-950"
                />
              </div>
              <button type="submit" className="mt-3 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-bold text-white">
                Add Sponsor Offer
              </button>
            </form>

            <div className="space-y-2">
              {offers.map((o) => (
                <div key={o.id} className="flex items-center justify-between rounded-2xl border border-slate-200 bg-white p-4 text-xs dark:border-slate-800 dark:bg-slate-900">
                  <div>
                    <div className="font-bold">{o.sponsor_name} — {o.title}</div>
                    <div className="text-slate-500">Code: {o.promo_code} • {o.discount_pct}% off • Active: {String(o.is_active)}</div>
                  </div>
                  {o.is_active && (
                    <button
                      onClick={async () => {
                        await apiFetch(`/api/admin/offers/${o.id}`, { method: "DELETE" });
                        loadAdmin();
                      }}
                      className="rounded-lg bg-rose-50 px-3 py-1.5 font-bold text-rose-700"
                    >
                      Deactivate
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </main>
    </div>
  );
};
