import React, { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { KeyRound, Phone, ShieldCheck, Sprout, Store, UserCheck } from "lucide-react";
import { useApp } from "../context/AppContext";
import { SUPPORTED_LANGUAGES } from "../i18n";
import { apiFetch } from "../lib/api";
import type { User } from "../types";

interface AuthResp {
  access_token: string;
  user: User;
  is_new_user: boolean;
  points_awarded: number;
}

export const AuthPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const initialMode = searchParams.get("mode") || "farmer";
  const [tab, setTab] = useState<"farmer" | "buyer" | "admin">(
    initialMode === "buyer" ? "buyer" : initialMode === "admin" ? "admin" : "farmer"
  );
  const [buyerMode, setBuyerMode] = useState<"login" | "register">("login");

  const { loginSession, pushToast, language, changeLanguage } = useApp();
  const navigate = useNavigate();

  // Farmer OTP state
  const [phone, setPhone] = useState("9876543210");
  const [otpSent, setOtpSent] = useState(false);
  const [otpCode, setOtpCode] = useState("");
  const [fullName, setFullName] = useState("");
  const [district, setDistrict] = useState("Kolar");
  const [village, setVillage] = useState("");
  const [landSize, setLandSize] = useState("3.5");

  // Buyer/Admin state
  const [identifier, setIdentifier] = useState("buyer@agriconnect.in");
  const [password, setPassword] = useState("Buyer@123");
  const [bizName, setBizName] = useState("");
  const [bizType, setBizType] = useState("Wholesale Aggregator");
  const [gst, setGst] = useState("");
  const [regEmail, setRegEmail] = useState("");
  const [regPhone, setRegPhone] = useState("");
  const [busy, setBusy] = useState(false);

  const handleRequestOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await apiFetch<{ message: string; dev_otp?: string }>("/api/auth/otp/request", {
        method: "POST",
        body: JSON.stringify({ phone, language }),
      });
      setOtpSent(true);
      if (res.dev_otp) {
        setOtpCode(res.dev_otp);
        pushToast({
          title: `Dev OTP: ${res.dev_otp}`,
          body: "OTP auto-filled for local testing (also logged on backend).",
          tone: "info",
        });
      } else {
        pushToast({ title: "OTP Sent", body: "Check your SMS / server log.", tone: "info" });
      }
    } catch (err) {
      pushToast({ title: "OTP Failed", body: err instanceof Error ? err.message : "Error", tone: "error" });
    } finally {
      setBusy(false);
    }
  };

  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await apiFetch<AuthResp>("/api/auth/otp/verify", {
        method: "POST",
        body: JSON.stringify({
          phone,
          code: otpCode,
          full_name: fullName || undefined,
          language,
          state: "Karnataka",
          district,
          village,
          land_size_acres: parseFloat(landSize) || 2.0,
        }),
      });
      loginSession(res.access_token, res.user);
      if (res.is_new_user) {
        pushToast({
          title: `Welcome ${res.user.full_name}!`,
          body: `Free account created (+${res.points_awarded} reward points!).`,
          tone: "success",
        });
      } else {
        pushToast({ title: `Welcome back, ${res.user.full_name}`, tone: "success" });
      }
      navigate("/farmer");
    } catch (err) {
      pushToast({ title: "Verification Failed", body: err instanceof Error ? err.message : "Invalid OTP", tone: "error" });
    } finally {
      setBusy(false);
    }
  };

  const handlePasswordLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await apiFetch<AuthResp>("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ identifier, password }),
      });
      loginSession(res.access_token, res.user);
      pushToast({ title: `Signed in as ${res.user.full_name}`, tone: "success" });
      if (res.user.role === "admin") navigate("/admin");
      else if (res.user.role === "buyer") navigate("/buyer");
      else navigate("/farmer");
    } catch (err) {
      pushToast({ title: "Login Failed", body: err instanceof Error ? err.message : "Error", tone: "error" });
    } finally {
      setBusy(false);
    }
  };

  const handleBuyerRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await apiFetch<AuthResp>("/api/auth/buyer/register", {
        method: "POST",
        body: JSON.stringify({
          phone: regPhone,
          email: regEmail || undefined,
          password,
          full_name: fullName,
          language,
          business_name: bizName,
          business_type: bizType,
          gst_number: gst,
          state: "Karnataka",
          district,
        }),
      });
      loginSession(res.access_token, res.user);
      pushToast({
        title: "Buyer Account Registered",
        body: "Pending admin verification before live bidding. You can browse & fund wallet now.",
        tone: "info",
      });
      navigate("/buyer");
    } catch (err) {
      pushToast({ title: "Registration Failed", body: err instanceof Error ? err.message : "Error", tone: "error" });
    } finally {
      setBusy(false);
    }
  };

  const quickDemoLogin = async (ident: string, pass: string) => {
    setBusy(true);
    try {
      const res = await apiFetch<AuthResp>("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ identifier: ident, password: pass }),
      });
      loginSession(res.access_token, res.user);
      pushToast({ title: `Demo Signed In: ${res.user.full_name}`, tone: "success" });
      if (res.user.role === "admin") navigate("/admin");
      else if (res.user.role === "buyer") navigate("/buyer");
      else navigate("/farmer");
    } catch (err) {
      pushToast({ title: "Demo Login Failed", body: err instanceof Error ? err.message : "Error", tone: "error" });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto max-w-xl px-4 py-10">
      <div className="overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-xl dark:border-slate-800 dark:bg-slate-900">
        {/* Role Tabs */}
        <div className="grid grid-cols-3 border-b border-slate-200 bg-slate-50 dark:border-slate-800 dark:bg-slate-950">
          {[
            { id: "farmer", label: "Farmer (Free OTP)", icon: Sprout },
            { id: "buyer", label: "Buyer Terminal", icon: Store },
            { id: "admin", label: "Admin", icon: ShieldCheck },
          ].map((item) => {
            const Icon = item.icon;
            const active = tab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  setTab(item.id as "farmer" | "buyer" | "admin");
                  if (item.id === "admin") {
                    setIdentifier("admin@agriconnect.in");
                    setPassword("Admin@123");
                  } else if (item.id === "buyer") {
                    setIdentifier("buyer@agriconnect.in");
                    setPassword("Buyer@123");
                  }
                }}
                className={`flex items-center justify-center gap-2 py-3.5 text-xs font-bold transition md:text-sm ${
                  active
                    ? "border-b-2 border-emerald-600 bg-white text-emerald-700 dark:bg-slate-900 dark:text-emerald-400"
                    : "text-slate-500 hover:text-slate-800 dark:hover:text-slate-200"
                }`}
              >
                <Icon className="h-4 w-4" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </div>

        <div className="p-6">
          {/* Language Selection at Registration */}
          <div className="mb-5 flex items-center justify-between rounded-xl bg-emerald-50 px-3 py-2 text-xs dark:bg-emerald-950/40">
            <span className="font-semibold text-emerald-800 dark:text-emerald-300">Preferred Language</span>
            <select
              value={language}
              onChange={(e) => changeLanguage(e.target.value)}
              className="rounded-lg border border-emerald-200 bg-white px-2 py-1 text-xs font-semibold text-slate-800 dark:border-emerald-800 dark:bg-slate-900 dark:text-slate-100"
            >
              {SUPPORTED_LANGUAGES.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.native} ({l.name})
                </option>
              ))}
            </select>
          </div>

          {tab === "farmer" && (
            <div>
              <h2 className="text-xl font-extrabold">Free Farmer Registration & OTP Login</h2>
              <p className="mt-1 text-xs text-slate-500">
                Enter your mobile number. New farmers register free and earn +100 welcome points (+150 when profile is filled).
              </p>

              {!otpSent ? (
                <form onSubmit={handleRequestOtp} className="mt-5 space-y-4">
                  <div>
                    <label className="text-xs font-semibold text-slate-600 dark:text-slate-300">Mobile Number</label>
                    <div className="relative mt-1">
                      <Phone className="absolute start-3 top-3 h-4 w-4 text-slate-400" />
                      <input
                        required
                        value={phone}
                        onChange={(e) => setPhone(e.target.value)}
                        placeholder="10-digit mobile number"
                        className="h-11 w-full rounded-xl border border-slate-200 bg-slate-50 pe-3 ps-9 text-sm dark:border-slate-700 dark:bg-slate-950"
                      />
                    </div>
                  </div>
                  <button
                    type="submit"
                    disabled={busy}
                    className="w-full rounded-xl bg-emerald-600 py-3 text-sm font-bold text-white hover:bg-emerald-700 disabled:opacity-50"
                  >
                    {busy ? "Sending OTP..." : "Send OTP (Free)"}
                  </button>
                </form>
              ) : (
                <form onSubmit={handleVerifyOtp} className="mt-5 space-y-3">
                  <div>
                    <label className="text-xs font-semibold text-slate-600 dark:text-slate-300">6-Digit OTP</label>
                    <input
                      required
                      value={otpCode}
                      onChange={(e) => setOtpCode(e.target.value)}
                      placeholder="Enter OTP from toast"
                      className="mt-1 h-11 w-full rounded-xl border border-emerald-400 bg-emerald-50/40 px-3 font-mono-num text-base font-bold tracking-widest dark:bg-slate-950"
                    />
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="text-xs font-semibold text-slate-500">Full Name (if new)</label>
                      <input
                        value={fullName}
                        onChange={(e) => setFullName(e.target.value)}
                        placeholder="e.g. Kiran Kumar"
                        className="mt-1 h-10 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm dark:border-slate-700 dark:bg-slate-950"
                      />
                    </div>
                    <div>
                      <label className="text-xs font-semibold text-slate-500">District</label>
                      <input
                        value={district}
                        onChange={(e) => setDistrict(e.target.value)}
                        className="mt-1 h-10 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm dark:border-slate-700 dark:bg-slate-950"
                      />
                    </div>
                    <div>
                      <label className="text-xs font-semibold text-slate-500">Village</label>
                      <input
                        value={village}
                        onChange={(e) => setVillage(e.target.value)}
                        placeholder="Optional (+150 pts)"
                        className="mt-1 h-10 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm dark:border-slate-700 dark:bg-slate-950"
                      />
                    </div>
                    <div>
                      <label className="text-xs font-semibold text-slate-500">Land (Acres)</label>
                      <input
                        type="number"
                        step="0.5"
                        value={landSize}
                        onChange={(e) => setLandSize(e.target.value)}
                        className="mt-1 h-10 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm dark:border-slate-700 dark:bg-slate-950"
                      />
                    </div>
                  </div>
                  <div className="flex gap-2 pt-2">
                    <button
                      type="button"
                      onClick={() => setOtpSent(false)}
                      className="rounded-xl border border-slate-200 px-4 py-3 text-xs font-bold dark:border-slate-700"
                    >
                      Back
                    </button>
                    <button
                      type="submit"
                      disabled={busy}
                      className="flex-1 rounded-xl bg-emerald-600 py-3 text-sm font-bold text-white hover:bg-emerald-700"
                    >
                      {busy ? "Verifying..." : "Verify & Enter Farmer Hub"}
                    </button>
                  </div>
                </form>
              )}
            </div>
          )}

          {tab === "buyer" && (
            <div>
              <div className="mb-4 flex gap-2">
                <button
                  onClick={() => setBuyerMode("login")}
                  className={`flex-1 rounded-xl py-2 text-xs font-bold ${
                    buyerMode === "login"
                      ? "bg-slate-900 text-white dark:bg-emerald-600"
                      : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"
                  }`}
                >
                  Buyer Sign In
                </button>
                <button
                  onClick={() => setBuyerMode("register")}
                  className={`flex-1 rounded-xl py-2 text-xs font-bold ${
                    buyerMode === "register"
                      ? "bg-slate-900 text-white dark:bg-emerald-600"
                      : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"
                  }`}
                >
                  Register Business
                </button>
              </div>

              {buyerMode === "login" ? (
                <form onSubmit={handlePasswordLogin} className="space-y-3">
                  <div>
                    <label className="text-xs font-semibold text-slate-600 dark:text-slate-300">Email or Phone</label>
                    <input
                      required
                      value={identifier}
                      onChange={(e) => setIdentifier(e.target.value)}
                      className="mt-1 h-11 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm dark:border-slate-700 dark:bg-slate-950"
                    />
                  </div>
                  <div>
                    <label className="text-xs font-semibold text-slate-600 dark:text-slate-300">Password</label>
                    <input
                      required
                      type="password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      className="mt-1 h-11 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm dark:border-slate-700 dark:bg-slate-950"
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={busy}
                    className="w-full rounded-xl bg-emerald-600 py-3 text-sm font-bold text-white hover:bg-emerald-700"
                  >
                    Sign In to Buyer Terminal
                  </button>
                </form>
              ) : (
                <form onSubmit={handleBuyerRegister} className="space-y-3">
                  <div className="grid grid-cols-2 gap-3">
                    <input
                      required
                      placeholder="Full Name"
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      className="h-10 rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm dark:border-slate-700 dark:bg-slate-950"
                    />
                    <input
                      required
                      placeholder="Business Name"
                      value={bizName}
                      onChange={(e) => setBizName(e.target.value)}
                      className="h-10 rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm dark:border-slate-700 dark:bg-slate-950"
                    />
                    <input
                      required
                      placeholder="Mobile Phone"
                      value={regPhone}
                      onChange={(e) => setRegPhone(e.target.value)}
                      className="h-10 rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm dark:border-slate-700 dark:bg-slate-950"
                    />
                    <input
                      placeholder="Business Email"
                      value={regEmail}
                      onChange={(e) => setRegEmail(e.target.value)}
                      className="h-10 rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm dark:border-slate-700 dark:bg-slate-950"
                    />
                    <input
                      placeholder="GST Number"
                      value={gst}
                      onChange={(e) => setGst(e.target.value)}
                      className="h-10 rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm dark:border-slate-700 dark:bg-slate-950"
                    />
                    <select
                      value={bizType}
                      onChange={(e) => setBizType(e.target.value)}
                      className="h-10 rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm dark:border-slate-700 dark:bg-slate-950"
                    >
                      <option>Wholesale Aggregator</option>
                      <option>Food Processor</option>
                      <option>Retail Chain</option>
                      <option>Exporter</option>
                    </select>
                  </div>
                  <input
                    required
                    type="password"
                    placeholder="Password (min 6 chars)"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="h-10 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm dark:border-slate-700 dark:bg-slate-950"
                  />
                  <button
                    type="submit"
                    disabled={busy}
                    className="w-full rounded-xl bg-emerald-600 py-3 text-sm font-bold text-white hover:bg-emerald-700"
                  >
                    Register Buyer Account
                  </button>
                </form>
              )}
            </div>
          )}

          {tab === "admin" && (
            <form onSubmit={handlePasswordLogin} className="space-y-4">
              <h2 className="text-xl font-extrabold">Admin Control Center Sign In</h2>
              <div>
                <label className="text-xs font-semibold text-slate-600 dark:text-slate-300">Admin Email</label>
                <input
                  required
                  value={identifier}
                  onChange={(e) => setIdentifier(e.target.value)}
                  className="mt-1 h-11 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 text-sm dark:border-slate-700 dark:bg-slate-950"
                />
              </div>
              <div>
                <label className="text-xs font-semibold text-slate-600 dark:text-slate-300">Password</label>
                <div className="relative mt-1">
                  <KeyRound className="absolute start-3 top-3 h-4 w-4 text-slate-400" />
                  <input
                    required
                    type="password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="h-11 w-full rounded-xl border border-slate-200 bg-slate-50 pe-3 ps-9 text-sm dark:border-slate-700 dark:bg-slate-950"
                  />
                </div>
              </div>
              <button
                type="submit"
                disabled={busy}
                className="w-full rounded-xl bg-slate-900 py-3 text-sm font-bold text-white hover:bg-slate-800 dark:bg-emerald-600"
              >
                Sign In as Admin
              </button>
            </form>
          )}

          {/* Quick Demo Accounts */}
          <div className="mt-6 border-t border-slate-200 pt-4 dark:border-slate-800">
            <div className="mb-2 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-400">
              <UserCheck className="h-3.5 w-3.5" />
              <span>1-Click Seeded Demo Accounts</span>
            </div>
            <div className="grid grid-cols-3 gap-2">
              <button
                type="button"
                onClick={() => quickDemoLogin("9876543210", "Farmer@123")}
                className="rounded-xl border border-emerald-200 bg-emerald-50 px-2 py-2 text-xs font-bold text-emerald-800 hover:bg-emerald-100 dark:border-emerald-900 dark:bg-emerald-950/60 dark:text-emerald-300"
              >
                Farmer Ramesh
              </button>
              <button
                type="button"
                onClick={() => quickDemoLogin("buyer@agriconnect.in", "Buyer@123")}
                className="rounded-xl border border-sky-200 bg-sky-50 px-2 py-2 text-xs font-bold text-sky-800 hover:bg-sky-100 dark:border-sky-900 dark:bg-sky-950/60 dark:text-sky-300"
              >
                Buyer Arjun
              </button>
              <button
                type="button"
                onClick={() => quickDemoLogin("admin@agriconnect.in", "Admin@123")}
                className="rounded-xl border border-amber-200 bg-amber-50 px-2 py-2 text-xs font-bold text-amber-800 hover:bg-amber-100 dark:border-amber-900 dark:bg-amber-950/60 dark:text-amber-300"
              >
                Admin
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
