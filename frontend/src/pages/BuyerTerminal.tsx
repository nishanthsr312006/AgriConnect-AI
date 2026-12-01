import React, { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowUpRight,
  Clock,
  CreditCard,
  Gavel,
  Printer,
  RefreshCw,
  ShieldAlert,
  TrendingUp,
  Wallet,
} from "lucide-react";
import { Line, LineChart, ResponsiveContainer } from "recharts";
import { useApp } from "../context/AppContext";
import { apiFetch, formatINR, formatINRPerKg, timeLeft } from "../lib/api";
import type { Bid, Listing, Transaction, WalletLedgerEntry } from "../types";

interface WalletData {
  wallet_id: number;
  balance_paise: number;
  ledger_sum_paise: number;
  invariant_ok: boolean;
  low_balance_threshold_paise: number;
  is_low_balance: boolean;
  ledger: WalletLedgerEntry[];
}

export const BuyerTerminal: React.FC = () => {
  const [searchParams] = useSearchParams();
  const { user, refreshUser, pushToast, lastBidEvent, socket } = useApp();

  const [tab, setTab] = useState<"terminal" | "mybids" | "wallet">(
    searchParams.get("tab") === "wallet" ? "wallet" : "terminal"
  );
  const [listings, setListings] = useState<Listing[]>([]);
  const [selected, setSelected] = useState<Listing | null>(null);
  const [bidBook, setBidBook] = useState<Bid[]>([]);
  const [myBids, setMyBids] = useState<Bid[]>([]);
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [wallet, setWallet] = useState<WalletData | null>(null);
  const [flashMap, setFlashMap] = useState<Record<number, "up" | "down">>({});

  // Bid sheet state
  const [bidPriceRs, setBidPriceRs] = useState("");
  const [deliveryTerms, setDeliveryTerms] = useState("Farm Gate Pickup");
  const [bidding, setBidding] = useState(false);

  // Wallet modal state
  const [topupOpen, setTopupOpen] = useState(false);
  const [topupAmountRs, setTopupAmountRs] = useState("50000");
  const [refundRs, setRefundRs] = useState("1000");
  const [receipt, setReceipt] = useState<Record<string, unknown> | null>(null);

  const loadAll = async () => {
    const lsts = await apiFetch<Listing[]>("/api/listings?status=active&sort=highest_bid&limit=50");
    setListings(lsts);
    const paramId = Number(searchParams.get("listing"));
    const target = lsts.find((l) => l.id === paramId) || selected || lsts[0] || null;
    if (target) {
      setSelected(target);
      const b = await apiFetch<Bid[]>(`/api/listings/${target.id}/bids`);
      setBidBook(b);
      const nextSuggested = ((target.current_highest_bid_paise || target.min_price_paise) + 100) / 100;
      setBidPriceRs(nextSuggested.toFixed(2));
    }

    if (user?.role === "buyer") {
      const [mb, txs, wal] = await Promise.all([
        apiFetch<Bid[]>("/api/bids/my"),
        apiFetch<Transaction[]>("/api/transactions"),
        apiFetch<WalletData>("/api/wallet"),
      ]);
      setMyBids(mb);
      setTransactions(txs);
      setWallet(wal);
    }
  };

  useEffect(() => {
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.id]);

  useEffect(() => {
    if (!selected || !socket) return;
    socket.emit("join_listing", { listing_id: selected.id });
    return () => {
      socket.emit("leave_listing", { listing_id: selected.id });
    };
  }, [selected?.id, socket]);

  useEffect(() => {
    if (!lastBidEvent) return;
    setListings((prev) =>
      prev.map((l) => {
        if (l.id !== lastBidEvent.listing_id) return l;
        const prevTop = l.current_highest_bid_paise || l.min_price_paise;
        setFlashMap((fm) => ({
          ...fm,
          [l.id]: lastBidEvent.current_highest_bid_paise >= prevTop ? "up" : "down",
        }));
        setTimeout(() => setFlashMap((fm) => {
          const copy = { ...fm };
          delete copy[l.id];
          return copy;
        }), 1200);
        return {
          ...l,
          current_highest_bid_paise: lastBidEvent.current_highest_bid_paise,
          bid_count: l.bid_count + 1,
        };
      })
    );
    if (selected && lastBidEvent.listing_id === selected.id) {
      apiFetch<Bid[]>(`/api/listings/${selected.id}/bids`).then(setBidBook);
    }
  }, [lastBidEvent, selected]);

  const selectListing = async (lst: Listing) => {
    setSelected(lst);
    const b = await apiFetch<Bid[]>(`/api/listings/${lst.id}/bids`);
    setBidBook(b);
    const nextSuggested = ((lst.current_highest_bid_paise || lst.min_price_paise) + 100) / 100;
    setBidPriceRs(nextSuggested.toFixed(2));
  };

  const handlePlaceBid = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || user?.role !== "buyer") return;
    setBidding(true);
    try {
      await apiFetch(`/api/listings/${selected.id}/bids`, {
        method: "POST",
        body: JSON.stringify({
          price_per_kg_paise: Math.round(parseFloat(bidPriceRs) * 100),
          delivery_terms: deliveryTerms,
        }),
      });
      pushToast({ title: "Live Bid Placed!", body: `${selected.crop_name} @ ₹${bidPriceRs}/kg`, tone: "success" });
      await loadAll();
    } catch (err) {
      pushToast({ title: "Bid Rejected", body: err instanceof Error ? err.message : "Error", tone: "error" });
    } finally {
      setBidding(false);
    }
  };

  const handleTopup = async (outcome: "success" | "failure") => {
    try {
      const amtPaise = Math.round(parseFloat(topupAmountRs) * 100);
      await apiFetch("/api/wallet/topup", {
        method: "POST",
        body: JSON.stringify({
          amount_paise: amtPaise,
          idempotency_key: `ui-topup-${Date.now()}`,
          simulate_outcome: outcome,
        }),
      });
      setTopupOpen(false);
      await Promise.all([loadAll(), refreshUser()]);
      pushToast({ title: "Wallet Funded!", body: `Added ₹${topupAmountRs} via Sandbox Gateway.`, tone: "success" });
    } catch (err) {
      pushToast({ title: "Payment Declined", body: err instanceof Error ? err.message : "Failed", tone: "error" });
      await loadAll();
    }
  };

  const handleRefund = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch("/api/wallet/refund", {
        method: "POST",
        body: JSON.stringify({
          amount_paise: Math.round(parseFloat(refundRs) * 100),
          idempotency_key: `ui-refund-${Date.now()}`,
          reason: "Buyer requested bank refund",
        }),
      });
      await Promise.all([loadAll(), refreshUser()]);
      pushToast({ title: "Refund Processed", tone: "info" });
    } catch (err) {
      pushToast({ title: "Refund Error", body: err instanceof Error ? err.message : "Error", tone: "error" });
    }
  };

  const handlePayTx = async (txId: number) => {
    try {
      await apiFetch(`/api/transactions/${txId}/pay`, { method: "POST" });
      await Promise.all([loadAll(), refreshUser()]);
      pushToast({ title: "Deal Paid & Confirmed!", tone: "success" });
    } catch (err) {
      pushToast({ title: "Payment Failed", body: err instanceof Error ? err.message : "Error", tone: "error" });
    }
  };

  const openReceipt = async (entryId: number) => {
    const r = await apiFetch<Record<string, unknown>>(`/api/wallet/receipts/${entryId}`);
    setReceipt(r);
  };

  if (!user || user.role !== "buyer") {
    return (
      <div className="mx-auto max-w-xl px-4 py-16 text-center">
        <div className="rounded-3xl border border-slate-200 bg-white p-8 shadow-lg dark:border-slate-800 dark:bg-slate-900">
          <TrendingUp className="mx-auto h-12 w-12 text-emerald-600" />
          <h2 className="mt-4 text-2xl font-extrabold">Buyer Trading Terminal</h2>
          <p className="mt-2 text-sm text-slate-500">
            Sign in with a verified Buyer account to place live stock-market bids and manage your prepaid wallet.
          </p>
          <Link
            to="/auth?mode=buyer"
            className="mt-6 inline-block rounded-xl bg-emerald-600 px-6 py-3 text-sm font-bold text-white hover:bg-emerald-700"
          >
            Sign In / Register as Buyer
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-6 pb-24">
      {/* Terminal Top Strip */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-slate-900 p-4 text-white dark:border-slate-800">
        <div>
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <span>{user.buyer_profile?.business_name}</span>
            <span
              className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                user.buyer_profile?.verification_status === "verified"
                  ? "bg-emerald-500/20 text-emerald-300"
                  : "bg-amber-500/20 text-amber-300"
              }`}
            >
              {user.buyer_profile?.verification_status}
            </span>
          </div>
          <h1 className="text-xl font-extrabold">Live Mandi Trading Terminal</h1>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {wallet?.is_low_balance && (
            <span className="inline-flex items-center gap-1 rounded-lg bg-amber-500/20 px-3 py-1.5 text-xs font-bold text-amber-300">
              <AlertTriangle className="h-4 w-4" /> Low Balance Alert
            </span>
          )}
          <div className="rounded-xl bg-slate-800 px-4 py-2">
            <div className="text-[10px] uppercase text-slate-400">Prepaid Wallet</div>
            <div className="font-mono-num text-lg font-extrabold text-emerald-400">
              {formatINR(wallet?.balance_paise ?? user.wallet_balance_paise)}
            </div>
          </div>
          <button
            onClick={() => setTopupOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2.5 text-xs font-bold text-white hover:bg-emerald-500"
          >
            <CreditCard className="h-4 w-4" /> Add Funds
          </button>
        </div>
      </div>

      {user.buyer_profile?.verification_status !== "verified" && (
        <div className="mt-4 flex items-center gap-3 rounded-xl border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-200">
          <ShieldAlert className="h-5 w-5 shrink-0" />
          <span>Your business account is pending admin verification. You can explore prices and top up your wallet, while live bidding activates once verified.</span>
        </div>
      )}

      {/* Sub-tabs */}
      <div className="mt-4 flex gap-2">
        {[
          { id: "terminal", label: "Live Order Book & Bid Sheet", icon: Gavel },
          { id: "mybids", label: `My Bids & Deals (${transactions.length})`, icon: ArrowUpRight },
          { id: "wallet", label: "Prepaid Wallet & Ledger", icon: Wallet },
        ].map((item) => {
          const Icon = item.icon;
          return (
            <button
              key={item.id}
              onClick={() => setTab(item.id as "terminal" | "mybids" | "wallet")}
              className={`flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-bold transition ${
                tab === item.id
                  ? "bg-emerald-600 text-white"
                  : "bg-white text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50 dark:bg-slate-900 dark:text-slate-300 dark:ring-slate-800"
              }`}
            >
              <Icon className="h-4 w-4" />
              <span>{item.label}</span>
            </button>
          );
        })}
      </div>

      {tab === "terminal" && (
        <div className="mt-5 grid grid-cols-1 gap-5 lg:grid-cols-12">
          {/* Listings Ticker Table */}
          <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white lg:col-span-7 dark:border-slate-800 dark:bg-slate-900">
            <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3 dark:border-slate-800">
              <span className="text-sm font-bold">Active Crop Lots ({listings.length})</span>
              <button onClick={loadAll} className="inline-flex items-center gap-1 text-xs text-slate-500 hover:text-emerald-600">
                <RefreshCw className="h-3.5 w-3.5" /> Refresh
              </button>
            </div>
            <div className="max-h-[620px] overflow-y-auto">
              <table className="w-full text-left text-xs">
                <thead className="sticky top-0 bg-slate-50 text-[11px] uppercase text-slate-500 dark:bg-slate-950">
                  <tr>
                    <th className="p-3">Crop / Lot</th>
                    <th className="p-3">Qty</th>
                    <th className="p-3">Min</th>
                    <th className="p-3">Last / Top Bid</th>
                    <th className="p-3">Trend</th>
                    <th className="p-3">TTL</th>
                  </tr>
                </thead>
                <tbody>
                  {listings.map((l) => {
                    const top = l.current_highest_bid_paise || l.min_price_paise;
                    const spark = [
                      { v: l.min_price_paise * 0.96 },
                      { v: l.min_price_paise },
                      { v: (l.min_price_paise + top) / 2 },
                      { v: top },
                    ];
                    const isSel = selected?.id === l.id;
                    const flashCls =
                      flashMap[l.id] === "up" ? "flash-up" : flashMap[l.id] === "down" ? "flash-down" : "";
                    return (
                      <tr
                        key={l.id}
                        onClick={() => selectListing(l)}
                        className={`cursor-pointer border-t border-slate-100 transition hover:bg-emerald-50/50 dark:border-slate-800 dark:hover:bg-emerald-950/30 ${
                          isSel ? "bg-emerald-50 dark:bg-emerald-950/40" : ""
                        }`}
                      >
                        <td className="p-3">
                          <div className="font-bold text-slate-900 dark:text-white">
                            {l.crop_name} <span className="text-[10px] text-slate-400">#{l.id}</span>
                          </div>
                          <div className="text-[11px] text-slate-500">{l.district} • Gr {l.quality_grade}</div>
                        </td>
                        <td className="p-3 font-mono-num">{l.quantity_kg} kg</td>
                        <td className="p-3 font-mono-num text-slate-500">{formatINRPerKg(l.min_price_paise)}</td>
                        <td className={`p-3 font-mono-num font-extrabold text-emerald-600 dark:text-emerald-400 ${flashCls}`}>
                          {l.current_highest_bid_paise ? formatINRPerKg(l.current_highest_bid_paise) : "Open"}
                        </td>
                        <td className="p-3">
                          <div className="h-7 w-16">
                            <ResponsiveContainer width="100%" height="100%">
                              <LineChart data={spark}>
                                <Line type="monotone" dataKey="v" stroke="#10b981" strokeWidth={2} dot={false} />
                              </LineChart>
                            </ResponsiveContainer>
                          </div>
                        </td>
                        <td className="p-3 text-[11px] text-slate-500">
                          <span className="inline-flex items-center gap-1">
                            <Clock className="h-3 w-3" /> {timeLeft(l.expires_at)}
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          {/* Right: Live Bid Book + Bid Sheet */}
          <div className="space-y-4 lg:col-span-5">
            {selected && (
              <>
                <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs dark:border-slate-800 dark:bg-slate-900">
                  <div className="flex items-start justify-between">
                    <div>
                      <span className="text-xs font-bold uppercase text-emerald-600">Lot #{selected.id} • {selected.district}</span>
                      <h2 className="text-xl font-extrabold">{selected.crop_name} ({selected.variety})</h2>
                      <p className="text-xs text-slate-500">
                        Farmer: {selected.farmer_name} • {selected.quantity_kg} kg • Grade {selected.quality_grade}
                      </p>
                    </div>
                    <div className="text-end font-mono-num">
                      <div className="text-[11px] text-slate-400">Highest Bid</div>
                      <div className="text-2xl font-extrabold text-emerald-600">
                        {selected.current_highest_bid_paise
                          ? formatINRPerKg(selected.current_highest_bid_paise)
                          : formatINRPerKg(selected.min_price_paise)}
                      </div>
                    </div>
                  </div>

                  {/* Bid Sheet Form */}
                  <form onSubmit={handlePlaceBid} className="mt-4 space-y-3 rounded-2xl bg-slate-50 p-4 dark:bg-slate-950">
                    <div className="grid grid-cols-2 gap-3">
                      <div>
                        <label className="text-[11px] font-bold uppercase text-slate-500">Your Bid (₹/kg)</label>
                        <input
                          type="number"
                          step="0.25"
                          required
                          value={bidPriceRs}
                          onChange={(e) => setBidPriceRs(e.target.value)}
                          className="mt-1 h-11 w-full rounded-xl border border-slate-200 bg-white px-3 font-mono-num text-base font-bold dark:border-slate-700 dark:bg-slate-900"
                        />
                      </div>
                      <div>
                        <label className="text-[11px] font-bold uppercase text-slate-500">Delivery Terms</label>
                        <select
                          value={deliveryTerms}
                          onChange={(e) => setDeliveryTerms(e.target.value)}
                          className="mt-1 h-11 w-full rounded-xl border border-slate-200 bg-white px-2 text-xs font-semibold dark:border-slate-700 dark:bg-slate-900"
                        >
                          <option>Farm Gate Pickup</option>
                          <option>Mandi Delivery Included</option>
                          <option>Shared Transport 50/50</option>
                        </select>
                      </div>
                    </div>
                    <div className="flex items-center justify-between text-xs text-slate-500">
                      <span>Estimated Lot Value:</span>
                      <span className="font-mono-num font-bold text-slate-800 dark:text-slate-100">
                        {formatINR(Math.round((parseFloat(bidPriceRs) || 0) * 100 * selected.quantity_kg))}
                      </span>
                    </div>
                    <button
                      type="submit"
                      disabled={bidding || user.buyer_profile?.verification_status !== "verified"}
                      className="w-full rounded-xl bg-emerald-600 py-3 text-sm font-extrabold text-white shadow hover:bg-emerald-700 disabled:opacity-50"
                    >
                      {bidding ? "Submitting Bid..." : "Place Live Bid"}
                    </button>
                  </form>
                </div>

                {/* Live Bid Book */}
                <div className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                    Per-Listing Bid Book ({bidBook.length})
                  </h3>
                  <div className="mt-3 max-h-64 space-y-2 overflow-y-auto">
                    {bidBook.length === 0 ? (
                      <p className="py-4 text-center text-xs text-slate-400">No bids yet. Be the first!</p>
                    ) : (
                      bidBook.map((b, i) => (
                        <div
                          key={b.id}
                          className={`flex items-center justify-between rounded-xl p-2.5 text-xs ${
                            i === 0 ? "bg-emerald-50 dark:bg-emerald-950/40" : "bg-slate-50 dark:bg-slate-950"
                          }`}
                        >
                          <div>
                            <div className="flex items-center gap-1.5 font-bold">
                              <span>{b.buyer_business || b.buyer_name}</span>
                              {b.is_demo && (
                                <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-bold text-amber-800">
                                  Demo buyer
                                </span>
                              )}
                            </div>
                            <div className="text-[11px] text-slate-500">{b.delivery_terms}</div>
                          </div>
                          <div className="text-end font-mono-num">
                            <div className="font-extrabold text-emerald-600">{formatINRPerKg(b.price_per_kg_paise)}</div>
                            <div className="text-[10px] uppercase text-slate-400">{b.status}</div>
                          </div>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              </>
            )}
          </div>
        </div>
      )}

      {tab === "mybids" && (
        <div className="mt-5 grid grid-cols-1 gap-5 lg:grid-cols-2">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
            <h3 className="text-base font-bold">My Active & Historical Bids</h3>
            <div className="mt-3 space-y-2">
              {myBids.map((b) => (
                <div key={b.id} className="flex items-center justify-between rounded-xl bg-slate-50 p-3 text-xs dark:bg-slate-950">
                  <div>
                    <div className="font-bold">Listing #{b.listing_id} • {b.quantity_kg} kg</div>
                    <div className="text-slate-500">{b.delivery_terms}</div>
                  </div>
                  <div className="text-end font-mono-num">
                    <div className="font-bold">{formatINRPerKg(b.price_per_kg_paise)}</div>
                    <span className="uppercase text-emerald-600">{b.status}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
            <h3 className="text-base font-bold">Accepted Deals & Settlements</h3>
            <div className="mt-3 space-y-2">
              {transactions.map((tx) => (
                <div key={tx.id} className="flex items-center justify-between rounded-xl bg-slate-50 p-3 text-xs dark:bg-slate-950">
                  <div>
                    <div className="font-bold">Deal #{tx.id} • {tx.crop_name} ({tx.quantity_kg} kg)</div>
                    <div className="text-slate-500">Farmer: {tx.farmer_name} • {tx.status.replace("_", " ")}</div>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono-num font-bold">{formatINR(tx.total_amount_paise)}</span>
                    {tx.status === "pending_payment" && (
                      <button
                        onClick={() => handlePayTx(tx.id)}
                        className="rounded-lg bg-emerald-600 px-3 py-1.5 font-bold text-white hover:bg-emerald-700"
                      >
                        Pay from Wallet
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {tab === "wallet" && wallet && (
        <div className="mt-5 space-y-5">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <div className="rounded-2xl border border-emerald-200 bg-emerald-50/70 p-5 dark:border-emerald-900 dark:bg-emerald-950/30">
              <div className="text-xs font-bold uppercase text-emerald-700 dark:text-emerald-400">Available Wallet Balance</div>
              <div className="mt-1 font-mono-num text-3xl font-extrabold">{formatINR(wallet.balance_paise)}</div>
              <div className="mt-2 text-xs text-slate-600 dark:text-slate-300">
                Ledger Invariant Check: {wallet.invariant_ok ? "VERIFIED (Balance == Ledger Sum)" : "Mismatch"}
              </div>
              <button
                onClick={() => setTopupOpen(true)}
                className="mt-4 w-full rounded-xl bg-emerald-600 py-2.5 text-xs font-bold text-white hover:bg-emerald-700"
              >
                + Top Up via Sandbox Gateway
              </button>
            </div>

            <form
              onSubmit={handleRefund}
              className="rounded-2xl border border-slate-200 bg-white p-5 md:col-span-2 dark:border-slate-800 dark:bg-slate-900"
            >
              <h3 className="text-sm font-bold">Request Refund / Withdrawal</h3>
              <p className="mt-1 text-xs text-slate-500">Refund unused prepaid wallet balance back to your bank account.</p>
              <div className="mt-3 flex gap-3">
                <input
                  type="number"
                  min="1"
                  value={refundRs}
                  onChange={(e) => setRefundRs(e.target.value)}
                  className="h-10 w-44 rounded-xl border border-slate-200 bg-slate-50 px-3 font-mono-num text-sm dark:border-slate-700 dark:bg-slate-950"
                />
                <button
                  type="submit"
                  className="rounded-xl border border-slate-300 px-4 py-2 text-xs font-bold hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                >
                  Process Refund
                </button>
              </div>
            </form>
          </div>

          <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
            <div className="border-b border-slate-200 px-5 py-3 text-sm font-bold dark:border-slate-800">
              Append-Only Wallet Ledger ({wallet.ledger.length} entries)
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-[11px] uppercase text-slate-500 dark:bg-slate-950">
                  <tr>
                    <th className="p-3">Date</th>
                    <th className="p-3">Type</th>
                    <th className="p-3">Description</th>
                    <th className="p-3">Amount</th>
                    <th className="p-3">Balance After</th>
                    <th className="p-3">Receipt</th>
                  </tr>
                </thead>
                <tbody>
                  {wallet.ledger.map((e) => (
                    <tr key={e.id} className="border-t border-slate-100 dark:border-slate-800">
                      <td className="p-3 text-slate-500">{new Date(e.created_at).toLocaleString()}</td>
                      <td className="p-3 uppercase font-bold">{e.entry_type}</td>
                      <td className="p-3">{e.description}</td>
                      <td
                        className={`p-3 font-mono-num font-bold ${
                          e.signed_amount_paise >= 0 ? "text-emerald-600" : "text-rose-600"
                        }`}
                      >
                        {e.signed_amount_paise >= 0 ? "+" : ""}
                        {formatINR(e.signed_amount_paise)}
                      </td>
                      <td className="p-3 font-mono-num">{formatINR(e.balance_after_paise)}</td>
                      <td className="p-3">
                        <button
                          onClick={() => openReceipt(e.id)}
                          className="inline-flex items-center gap-1 rounded-lg bg-slate-100 px-2.5 py-1 text-[11px] font-bold hover:bg-slate-200 dark:bg-slate-800"
                        >
                          <Printer className="h-3 w-3" /> Receipt
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* Sandbox Payment Modal */}
      {topupOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-xs">
          <div className="w-full max-w-md rounded-3xl bg-white p-6 shadow-2xl dark:bg-slate-900">
            <h3 className="text-lg font-extrabold">Sandbox Payment Gateway</h3>
            <p className="mt-1 text-xs text-slate-500">Test both successful settlement and simulated bank failure paths.</p>
            <div className="mt-4">
              <label className="text-xs font-semibold text-slate-500">Amount (₹)</label>
              <input
                type="number"
                min="100"
                value={topupAmountRs}
                onChange={(e) => setTopupAmountRs(e.target.value)}
                className="mt-1 h-11 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 font-mono-num text-base font-bold dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
            <div className="mt-5 grid grid-cols-2 gap-3">
              <button
                onClick={() => handleTopup("success")}
                className="rounded-xl bg-emerald-600 py-3 text-xs font-extrabold text-white hover:bg-emerald-700"
              >
                Simulate Success
              </button>
              <button
                onClick={() => handleTopup("failure")}
                className="rounded-xl border border-rose-300 bg-rose-50 py-3 text-xs font-extrabold text-rose-700 hover:bg-rose-100 dark:border-rose-900 dark:bg-rose-950 dark:text-rose-300"
              >
                Simulate Failure
              </button>
            </div>
            <button onClick={() => setTopupOpen(false)} className="mt-3 w-full text-xs text-slate-500">
              Cancel
            </button>
          </div>
        </div>
      )}

      {/* Printable Receipt Modal */}
      {receipt && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-xs">
          <div className="w-full max-w-md rounded-3xl bg-white p-6 shadow-2xl dark:bg-slate-900">
            <h3 className="text-lg font-extrabold">AgriConnect AI Payment Receipt</h3>
            <div className="mt-3 space-y-2 rounded-2xl bg-slate-50 p-4 text-xs dark:bg-slate-950">
              <div className="flex justify-between"><span>Receipt No:</span><span className="font-mono-num font-bold">{String(receipt.receipt_no)}</span></div>
              <div className="flex justify-between"><span>Buyer:</span><span className="font-bold">{String(receipt.buyer_name)}</span></div>
              <div className="flex justify-between"><span>Type:</span><span className="uppercase">{String(receipt.entry_type)}</span></div>
              <div className="flex justify-between"><span>Amount:</span><span className="font-mono-num font-bold">{formatINR(Number(receipt.amount_paise))}</span></div>
              <div className="flex justify-between"><span>Balance After:</span><span className="font-mono-num">{formatINR(Number(receipt.balance_after_paise))}</span></div>
              <div className="flex justify-between"><span>Ref:</span><span className="font-mono-num">{String(receipt.reference_id)}</span></div>
            </div>
            <div className="mt-4 flex gap-2">
              <button
                onClick={() => window.print()}
                className="flex-1 rounded-xl bg-emerald-600 py-2.5 text-xs font-bold text-white"
              >
                Print Receipt
              </button>
              <button
                onClick={() => setReceipt(null)}
                className="rounded-xl border border-slate-200 px-4 py-2.5 text-xs font-bold dark:border-slate-700"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
