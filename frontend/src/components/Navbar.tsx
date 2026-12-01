import React, { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import {
  Award,
  Bell,
  Bot,
  Globe,
  LogOut,
  Menu,
  Moon,
  ShieldCheck,
  ShoppingBag,
  Sprout,
  Sun,
  TrendingUp,
  Wallet,
  X,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { SUPPORTED_LANGUAGES } from "../i18n";
import { formatINR } from "../lib/api";
import { TickerTape } from "./TickerTape";

export const Navbar: React.FC = () => {
  const { t } = useTranslation();
  const {
    user,
    logout,
    darkMode,
    toggleDarkMode,
    language,
    changeLanguage,
    notifications,
    unreadCount,
    markNotificationsRead,
    setAiOpen,
  } = useApp();
  const location = useLocation();
  const navigate = useNavigate();
  const [notifOpen, setNotifOpen] = useState(false);
  const [mobileMenu, setMobileMenu] = useState(false);

  const navItems = [
    { to: "/", label: t("nav.marketplace"), icon: Sprout, show: true },
    { to: "/farmer", label: t("nav.farmer"), icon: Award, show: !user || user.role === "farmer" },
    { to: "/buyer", label: t("nav.buyer"), icon: TrendingUp, show: !user || user.role === "buyer" },
    { to: "/equipment", label: t("nav.equipment"), icon: ShoppingBag, show: true },
    { to: "/intelligence", label: t("nav.intelligence"), icon: TrendingUp, show: true },
    { to: "/admin", label: t("nav.admin"), icon: ShieldCheck, show: user?.role === "admin" },
  ].filter((n) => n.show);

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200 bg-white/95 backdrop-blur dark:border-slate-800 dark:bg-slate-950/95">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-2.5">
        <div className="flex items-center gap-3">
          <Link to="/" className="flex items-center gap-2 font-extrabold tracking-tight text-emerald-700 dark:text-emerald-400">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-600 text-white shadow-sm">
              <Sprout className="h-5 w-5" />
            </span>
            <span className="text-lg">AgriConnect <span className="text-amber-600 dark:text-amber-400">AI</span></span>
          </Link>

          <nav className="hidden items-center gap-1 lg:flex">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = location.pathname === item.to;
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition ${
                    active
                      ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                      : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-900"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </nav>
        </div>

        <div className="flex items-center gap-2">
          {/* Role Quick Metric Pill */}
          {user?.role === "farmer" && (
            <Link
              to="/farmer"
              className="hidden items-center gap-1.5 rounded-full bg-amber-50 px-3 py-1 text-xs font-bold text-amber-800 ring-1 ring-amber-200 sm:flex dark:bg-amber-950/50 dark:text-amber-300 dark:ring-amber-800"
            >
              <Award className="h-3.5 w-3.5" />
              <span className="font-mono-num">{user.reward_points} pts</span>
            </Link>
          )}
          {user?.role === "buyer" && (
            <Link
              to="/buyer?tab=wallet"
              className="hidden items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1 text-xs font-bold text-emerald-800 ring-1 ring-emerald-200 sm:flex dark:bg-emerald-950/50 dark:text-emerald-300 dark:ring-emerald-800"
            >
              <Wallet className="h-3.5 w-3.5" />
              <span className="font-mono-num">{formatINR(user.wallet_balance_paise)}</span>
            </Link>
          )}

          {/* Language Selector (All 22 Scheduled + English) */}
          <div className="relative flex items-center">
            <Globe className="pointer-events-none absolute start-2.5 h-3.5 w-3.5 text-slate-500" />
            <select
              aria-label="Language"
              value={language}
              onChange={(e) => changeLanguage(e.target.value)}
              className="rounded-lg border border-slate-200 bg-slate-50 py-1.5 pe-2 ps-8 text-xs font-medium text-slate-700 focus:border-emerald-500 focus:outline-none dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
            >
              {SUPPORTED_LANGUAGES.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.native} ({l.name})
                </option>
              ))}
            </select>
          </div>

          {/* AI Assistant Button */}
          <button
            type="button"
            onClick={() => setAiOpen(true)}
            className="hidden items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white shadow-sm hover:bg-emerald-700 sm:flex"
          >
            <Bot className="h-4 w-4" />
            <span>AI</span>
          </button>

          {/* Theme Toggle */}
          <button
            type="button"
            onClick={toggleDarkMode}
            aria-label="Toggle theme"
            className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
          >
            {darkMode ? <Sun className="h-4 w-4 text-amber-400" /> : <Moon className="h-4 w-4" />}
          </button>

          {/* Notifications */}
          {user && (
            <div className="relative">
              <button
                type="button"
                onClick={() => {
                  setNotifOpen((o) => !o);
                  if (!notifOpen && unreadCount > 0) markNotificationsRead();
                }}
                aria-label="Notifications"
                className="relative rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
              >
                <Bell className="h-4 w-4" />
                {unreadCount > 0 && (
                  <span className="absolute -end-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-rose-600 px-1 text-[10px] font-bold text-white">
                    {unreadCount}
                  </span>
                )}
              </button>
              {notifOpen && (
                <div className="absolute end-0 mt-2 w-80 rounded-xl border border-slate-200 bg-white p-3 shadow-xl dark:border-slate-700 dark:bg-slate-900">
                  <div className="mb-2 flex items-center justify-between">
                    <span className="text-xs font-bold uppercase tracking-wider text-slate-500">Notifications</span>
                    <button onClick={() => setNotifOpen(false)} className="text-xs text-slate-400 hover:text-slate-600">
                      Close
                    </button>
                  </div>
                  <div className="max-h-72 space-y-2 overflow-y-auto">
                    {notifications.length === 0 ? (
                      <p className="py-4 text-center text-xs text-slate-500">No notifications yet.</p>
                    ) : (
                      notifications.slice(0, 12).map((n) => (
                        <div key={n.id} className="rounded-lg bg-slate-50 p-2 text-xs dark:bg-slate-800/70">
                          <div className="font-semibold text-slate-800 dark:text-slate-100">{n.title}</div>
                          <div className="mt-0.5 text-slate-600 dark:text-slate-300">{n.body}</div>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Auth Button */}
          {user ? (
            <div className="flex items-center gap-2">
              <div className="hidden text-end text-xs md:block">
                <div className="font-semibold text-slate-800 dark:text-slate-100">{user.full_name}</div>
                <div className="uppercase tracking-wider text-[10px] text-emerald-600 dark:text-emerald-400">{user.role}</div>
              </div>
              <button
                type="button"
                onClick={() => {
                  logout();
                  navigate("/auth");
                }}
                title={t("nav.logout")}
                className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-rose-50 hover:text-rose-600 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-rose-950"
              >
                <LogOut className="h-4 w-4" />
              </button>
            </div>
          ) : (
            <Link
              to="/auth"
              className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 dark:bg-emerald-600 dark:hover:bg-emerald-700"
            >
              {t("nav.login")}
            </Link>
          )}

          <button
            type="button"
            onClick={() => setMobileMenu((m) => !m)}
            className="rounded-lg p-1.5 text-slate-600 lg:hidden dark:text-slate-300"
          >
            {mobileMenu ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {mobileMenu && (
        <div className="border-t border-slate-200 bg-white px-4 py-2 lg:hidden dark:border-slate-800 dark:bg-slate-950">
          <div className="grid grid-cols-2 gap-1.5">
            {navItems.map((item) => (
              <Link
                key={item.to}
                to={item.to}
                onClick={() => setMobileMenu(false)}
                className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-900"
              >
                <item.icon className="h-4 w-4 text-emerald-600" />
                <span>{item.label}</span>
              </Link>
            ))}
          </div>
        </div>
      )}

      <TickerTape />
    </header>
  );
};
