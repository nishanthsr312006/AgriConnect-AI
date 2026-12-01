import React, { useEffect, useState } from "react";
import { Award, Check, PackageCheck, Scale, ShoppingCart, Tag, Truck } from "lucide-react";
import { useApp } from "../context/AppContext";
import { apiFetch, assetUrl, formatINR } from "../lib/api";
import type { Product, SponsorOffer } from "../types";

interface OrderRecord {
  id: number;
  items: Array<{ product_id: number; name: string; qty: number; unit_price_paise: number }>;
  subtotal_paise: number;
  points_used: number;
  points_discount_paise: number;
  sponsor_discount_paise: number;
  total_paise: number;
  payment_method: string;
  payment_status: string;
  order_status: string;
  payment_ref: string;
  created_at: string;
}

export const EquipmentStore: React.FC = () => {
  const { user, pushToast, refreshUser } = useApp();
  const [tab, setTab] = useState<"catalog" | "orders">("catalog");
  const [products, setProducts] = useState<Product[]>([]);
  const [offers, setOffers] = useState<SponsorOffer[]>([]);
  const [orders, setOrders] = useState<OrderRecord[]>([]);
  const [category, setCategory] = useState("all");
  const [compareIds, setCompareIds] = useState<number[]>([]);
  const [cart, setCart] = useState<Record<number, number>>({});
  const [promoCode, setPromoCode] = useState("");
  const [pointsToRedeem, setPointsToRedeem] = useState(0);
  const [payMethod, setPayMethod] = useState<"cod" | "sandbox">("cod");
  const [address, setAddress] = useState("Malur Village, Kolar District, Karnataka 561000");

  const loadStore = async () => {
    const [prods, offs] = await Promise.all([
      apiFetch<Product[]>(`/api/equipment/products?category=${category}`),
      apiFetch<SponsorOffer[]>("/api/equipment/offers"),
    ]);
    setProducts(prods);
    setOffers(offs);
    if (user) {
      const ords = await apiFetch<OrderRecord[]>("/api/equipment/orders");
      setOrders(ords);
    }
  };

  useEffect(() => {
    loadStore();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [category, user?.id]);

  const toggleCompare = (id: number) => {
    setCompareIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : prev.length < 3 ? [...prev, id] : prev
    );
  };

  const addToCart = (id: number) => {
    setCart((prev) => ({ ...prev, [id]: (prev[id] || 0) + 1 }));
    pushToast({ title: "Added to Cart", tone: "success" });
  };

  const cartItems = Object.entries(cart)
    .map(([pid, qty]) => {
      const p = products.find((x) => x.id === Number(pid));
      return p ? { product: p, qty } : null;
    })
    .filter(Boolean) as Array<{ product: Product; qty: number }>;

  const subtotalPaise = cartItems.reduce((acc, it) => acc + it.product.price_paise * it.qty, 0);
  const maxPointsCap = Math.floor(
    cartItems.reduce((acc, it) => acc + (it.product.price_paise * it.qty * it.product.max_points_discount_pct) / 100, 0) / 100
  );
  const availablePts = user?.reward_points || 0;
  const maxRedeemable = Math.min(availablePts, maxPointsCap);

  const handleCheckout = async (outcome: "success" | "failure" = "success") => {
    if (!user) {
      pushToast({ title: "Sign in as Farmer", body: "Sign in free to place equipment orders.", tone: "warning" });
      return;
    }
    try {
      await apiFetch("/api/equipment/orders", {
        method: "POST",
        body: JSON.stringify({
          items: cartItems.map((c) => ({ product_id: c.product.id, quantity: c.qty })),
          promo_code: promoCode || undefined,
          points_to_redeem: Math.min(pointsToRedeem, maxRedeemable),
          payment_method: payMethod,
          simulate_outcome: outcome,
          shipping_address: address,
        }),
      });
      setCart({});
      setPointsToRedeem(0);
      await Promise.all([loadStore(), refreshUser()]);
      setTab("orders");
      pushToast({ title: "Order Placed!", body: "Track your delivery under Order History.", tone: "success" });
    } catch (err) {
      pushToast({ title: "Checkout Failed", body: err instanceof Error ? err.message : "Error", tone: "error" });
    }
  };

  const comparedProducts = products.filter((p) => compareIds.includes(p.id));

  return (
    <div className="mx-auto max-w-7xl px-4 py-6 pb-24">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold">Agri Equipment & Inputs Marketplace</h1>
          <p className="text-xs text-slate-500">
            No farmer wallet required — pay via Cash on Delivery (COD) or Sandbox Payment, and redeem loyalty points!
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => setTab("catalog")}
            className={`rounded-xl px-4 py-2 text-xs font-bold ${
              tab === "catalog" ? "bg-emerald-600 text-white" : "bg-white ring-1 ring-slate-200 dark:bg-slate-900 dark:ring-slate-800"
            }`}
          >
            Store Catalog
          </button>
          <button
            onClick={() => setTab("orders")}
            className={`rounded-xl px-4 py-2 text-xs font-bold ${
              tab === "orders" ? "bg-emerald-600 text-white" : "bg-white ring-1 ring-slate-200 dark:bg-slate-900 dark:ring-slate-800"
            }`}
          >
            Orders & Tracking ({orders.length})
          </button>
        </div>
      </div>

      {/* Sponsor Offers Banner */}
      <div className="mt-5 grid grid-cols-1 gap-3 md:grid-cols-3 lg:grid-cols-5">
        {offers.map((o) => (
          <div
            key={o.id}
            className="rounded-2xl border border-amber-200 bg-gradient-to-br from-amber-50 to-orange-50 p-3 dark:border-amber-900 dark:from-amber-950/40 dark:to-orange-950/30"
          >
            <div className="flex items-center gap-1 text-[10px] font-bold uppercase text-amber-700 dark:text-amber-400">
              <Tag className="h-3 w-3" /> {o.sponsor_name}
            </div>
            <div className="mt-1 text-xs font-extrabold">{o.title}</div>
            <div className="mt-2 flex items-center justify-between">
              <span className="rounded bg-white px-2 py-0.5 font-mono-num text-[11px] font-bold text-slate-800 dark:bg-slate-900 dark:text-amber-300">
                {o.promo_code}
              </span>
              <button
                onClick={() => {
                  setPromoCode(o.promo_code);
                  pushToast({ title: `Applied ${o.promo_code}`, tone: "info" });
                }}
                className="text-[11px] font-bold text-emerald-700 hover:underline dark:text-emerald-400"
              >
                Apply
              </button>
            </div>
          </div>
        ))}
      </div>

      {tab === "catalog" && (
        <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="lg:col-span-8">
            <div className="mb-4 flex flex-wrap gap-2">
              {["all", "equipment", "tools", "seeds", "fertilizers"].map((cat) => (
                <button
                  key={cat}
                  onClick={() => setCategory(cat)}
                  className={`rounded-full px-4 py-1.5 text-xs font-bold capitalize ${
                    category === cat
                      ? "bg-slate-900 text-white dark:bg-emerald-600"
                      : "bg-white text-slate-600 ring-1 ring-slate-200 dark:bg-slate-900 dark:text-slate-300 dark:ring-slate-800"
                  }`}
                >
                  {cat}
                </button>
              ))}
            </div>

            {comparedProducts.length > 0 && (
              <div className="mb-5 overflow-x-auto rounded-2xl border border-emerald-200 bg-emerald-50/50 p-4 dark:border-emerald-900 dark:bg-emerald-950/20">
                <div className="mb-2 flex items-center justify-between text-xs font-bold">
                  <span>Product Comparison ({comparedProducts.length}/3)</span>
                  <button onClick={() => setCompareIds([])} className="text-rose-600">Clear</button>
                </div>
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="text-slate-500">
                      <th className="p-2">Product</th>
                      <th className="p-2">Brand</th>
                      <th className="p-2">Price</th>
                      <th className="p-2">Max Points Cap</th>
                      <th className="p-2">Specs</th>
                    </tr>
                  </thead>
                  <tbody>
                    {comparedProducts.map((p) => (
                      <tr key={p.id} className="border-t border-emerald-200/60 dark:border-emerald-900">
                        <td className="p-2 font-bold">{p.name}</td>
                        <td className="p-2">{p.brand}</td>
                        <td className="p-2 font-mono-num font-bold">{formatINR(p.price_paise)}</td>
                        <td className="p-2">{p.max_points_discount_pct}%</td>
                        <td className="p-2 text-[11px]">{Object.entries(p.specs).map(([k, v]) => `${k}: ${v}`).join(" • ")}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              {products.map((p) => (
                <div
                  key={p.id}
                  className="flex flex-col justify-between overflow-hidden rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900"
                >
                  <div>
                    <div className="relative h-36 bg-slate-100 dark:bg-slate-800">
                      {p.image_url && (
                        <img src={assetUrl(p.image_url)} alt={p.name} className="h-full w-full object-cover" />
                      )}
                      <span className="absolute start-2.5 top-2.5 rounded-full bg-slate-950/75 px-2.5 py-0.5 text-[10px] font-bold uppercase text-white">
                        {p.category}
                      </span>
                      <span className="absolute end-2.5 top-2.5 rounded-full bg-amber-400 px-2 py-0.5 text-[10px] font-extrabold text-slate-950">
                        Up to {p.max_points_discount_pct}% pts off
                      </span>
                    </div>
                    <div className="p-4">
                      <div className="text-[11px] font-semibold text-emerald-600">{p.brand}</div>
                      <h3 className="font-bold text-slate-900 dark:text-white">{p.name}</h3>
                      <p className="mt-1 text-xs text-slate-500">{p.description}</p>
                      <div className="mt-2 flex flex-wrap gap-1">
                        {Object.entries(p.specs).map(([k, v]) => (
                          <span key={k} className="rounded bg-slate-100 px-2 py-0.5 text-[10px] text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                            {k}: {v}
                          </span>
                        ))}
                      </div>
                    </div>
                  </div>
                  <div className="flex items-center justify-between border-t border-slate-100 px-4 py-3 dark:border-slate-800">
                    <div>
                      <span className="font-mono-num text-lg font-extrabold">{formatINR(p.price_paise)}</span>
                      <span className="ms-1.5 font-mono-num text-xs text-slate-400 line-through">{formatINR(p.mrp_paise)}</span>
                    </div>
                    <div className="flex gap-1.5">
                      <button
                        onClick={() => toggleCompare(p.id)}
                        className={`rounded-xl border px-2.5 py-2 text-xs font-bold ${
                          compareIds.includes(p.id)
                            ? "border-emerald-600 bg-emerald-50 text-emerald-700"
                            : "border-slate-200 text-slate-600 dark:border-slate-700 dark:text-slate-300"
                        }`}
                        title="Compare"
                      >
                        <Scale className="h-4 w-4" />
                      </button>
                      <button
                        onClick={() => addToCart(p.id)}
                        className="rounded-xl bg-emerald-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-emerald-700"
                      >
                        + Add
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Cart & Checkout */}
          <div className="lg:col-span-4">
            <div className="sticky top-28 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-center gap-2 text-base font-extrabold">
                <ShoppingCart className="h-5 w-5 text-emerald-600" />
                <span>Cart & Checkout</span>
              </div>

              {cartItems.length === 0 ? (
                <p className="py-8 text-center text-xs text-slate-400">Your cart is empty. Add seeds, tools, or equipment.</p>
              ) : (
                <div className="mt-4 space-y-3">
                  {cartItems.map(({ product, qty }) => (
                    <div key={product.id} className="flex items-center justify-between text-xs">
                      <div>
                        <div className="font-bold">{product.name}</div>
                        <div className="text-slate-500">Qty: {qty} × {formatINR(product.price_paise)}</div>
                      </div>
                      <button
                        onClick={() =>
                          setCart((prev) => {
                            const next = { ...prev };
                            delete next[product.id];
                            return next;
                          })
                        }
                        className="text-rose-500 hover:underline"
                      >
                        Remove
                      </button>
                    </div>
                  ))}

                  <div className="border-t border-slate-100 pt-3 dark:border-slate-800">
                    <label className="text-[11px] font-bold uppercase text-slate-500">Sponsor Promo Code</label>
                    <input
                      value={promoCode}
                      onChange={(e) => setPromoCode(e.target.value)}
                      placeholder="e.g. KRISHI15"
                      className="mt-1 h-9 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 text-xs uppercase dark:border-slate-700 dark:bg-slate-950"
                    />
                  </div>

                  {user?.role === "farmer" && (
                    <div className="rounded-xl bg-amber-50 p-3 text-xs dark:bg-amber-950/30">
                      <div className="flex items-center justify-between font-bold text-amber-800 dark:text-amber-300">
                        <span className="inline-flex items-center gap-1"><Award className="h-3.5 w-3.5" /> Redeem Points</span>
                        <span>{pointsToRedeem} / {maxRedeemable} pts</span>
                      </div>
                      <input
                        type="range"
                        min={0}
                        max={maxRedeemable}
                        value={Math.min(pointsToRedeem, maxRedeemable)}
                        onChange={(e) => setPointsToRedeem(Number(e.target.value))}
                        className="mt-2 w-full accent-amber-500"
                      />
                    </div>
                  )}

                  <div>
                    <label className="text-[11px] font-bold uppercase text-slate-500">Shipping Address</label>
                    <input
                      value={address}
                      onChange={(e) => setAddress(e.target.value)}
                      className="mt-1 h-9 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 text-xs dark:border-slate-700 dark:bg-slate-950"
                    />
                  </div>

                  <div className="grid grid-cols-2 gap-2">
                    <button
                      type="button"
                      onClick={() => setPayMethod("cod")}
                      className={`rounded-xl border py-2 text-xs font-bold ${
                        payMethod === "cod" ? "border-emerald-600 bg-emerald-50 text-emerald-800" : "border-slate-200"
                      }`}
                    >
                      Cash on Delivery
                    </button>
                    <button
                      type="button"
                      onClick={() => setPayMethod("sandbox")}
                      className={`rounded-xl border py-2 text-xs font-bold ${
                        payMethod === "sandbox" ? "border-emerald-600 bg-emerald-50 text-emerald-800" : "border-slate-200"
                      }`}
                    >
                      Sandbox Online
                    </button>
                  </div>

                  <div className="flex items-center justify-between border-t border-slate-200 pt-3 font-mono-num text-sm font-extrabold dark:border-slate-800">
                    <span>Subtotal (before promo)</span>
                    <span>{formatINR(subtotalPaise - pointsToRedeem * 100)}</span>
                  </div>

                  <button
                    onClick={() => handleCheckout("success")}
                    className="w-full rounded-xl bg-emerald-600 py-3 text-sm font-extrabold text-white hover:bg-emerald-700"
                  >
                    Place Order ({payMethod.toUpperCase()})
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {tab === "orders" && (
        <div className="mt-6 space-y-3">
          {orders.length === 0 ? (
            <p className="rounded-2xl bg-white p-8 text-center text-sm text-slate-500 dark:bg-slate-900">No equipment orders yet.</p>
          ) : (
            orders.map((o) => (
              <div
                key={o.id}
                className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900"
              >
                <div>
                  <div className="flex items-center gap-2 text-xs text-slate-500">
                    <span>Order #{o.id}</span>
                    <span>• Ref: {o.payment_ref}</span>
                    <span>• {new Date(o.created_at).toLocaleDateString()}</span>
                  </div>
                  <div className="mt-1 font-bold">
                    {o.items.map((i) => `${i.name} (×${i.qty})`).join(", ")}
                  </div>
                  <div className="mt-1 flex items-center gap-3 text-xs text-emerald-600">
                    <span className="inline-flex items-center gap-1"><Truck className="h-3.5 w-3.5" /> Status: {o.order_status.toUpperCase()}</span>
                    {o.points_used > 0 && (
                      <span className="inline-flex items-center gap-1 text-amber-600"><Check className="h-3.5 w-3.5" /> Saved {formatINR(o.points_discount_paise)} with {o.points_used} pts</span>
                    )}
                  </div>
                </div>
                <div className="text-end font-mono-num">
                  <div className="text-lg font-extrabold">{formatINR(o.total_paise)}</div>
                  <span className="inline-flex items-center gap-1 text-[11px] uppercase text-slate-500">
                    <PackageCheck className="h-3.5 w-3.5" /> {o.payment_method} ({o.payment_status})
                  </span>
                </div>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
};
