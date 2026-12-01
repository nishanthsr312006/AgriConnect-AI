import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { io, Socket } from "socket.io-client";
import { useTranslation } from "react-i18next";
import { SUPPORTED_LANGUAGES, applyLanguageEffects } from "../i18n";
import { apiFetch, formatINRPerKg } from "../lib/api";
import type { NotificationItem, User } from "../types";

export interface ToastMessage {
  id: string;
  title: string;
  body?: string;
  tone: "success" | "info" | "warning" | "error";
}

export interface TickerItem {
  id: string;
  text: string;
  tone: "up" | "deal" | "new";
  timestamp: string;
}

interface AppContextValue {
  user: User | null;
  token: string | null;
  loadingAuth: boolean;
  darkMode: boolean;
  toggleDarkMode: () => void;
  language: string;
  changeLanguage: (code: string) => Promise<void>;
  loginSession: (token: string, user: User) => void;
  logout: () => void;
  refreshUser: () => Promise<void>;
  socket: Socket | null;
  connectedWs: boolean;
  toasts: ToastMessage[];
  pushToast: (t: Omit<ToastMessage, "id">) => void;
  dismissToast: (id: string) => void;
  tickerItems: TickerItem[];
  notifications: NotificationItem[];
  unreadCount: number;
  markNotificationsRead: () => Promise<void>;
  aiOpen: boolean;
  setAiOpen: (open: boolean) => void;
  aiInitialPrompt: string;
  openAiWithPrompt: (prompt: string) => void;
  lastBidEvent: { listing_id: number; current_highest_bid_paise: number; ts: number } | null;
}

const AppContext = createContext<AppContextValue | null>(null);

export const AppProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { i18n } = useTranslation();
  const [token, setToken] = useState<string | null>(() => localStorage.getItem("agriconnect_token"));
  const [user, setUser] = useState<User | null>(null);
  const [loadingAuth, setLoadingAuth] = useState<boolean>(!!localStorage.getItem("agriconnect_token"));
  const [darkMode, setDarkMode] = useState<boolean>(() => localStorage.getItem("agriconnect_dark") === "true");
  const [language, setLanguage] = useState<string>(() => {
    const saved = localStorage.getItem("agriconnect_lang");
    return saved && SUPPORTED_LANGUAGES.some(l => l.code === saved) ? saved : (i18n.language || "en");
  });

  const [toasts, setToasts] = useState<ToastMessage[]>([]);
  const [tickerItems, setTickerItems] = useState<TickerItem[]>([]);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [connectedWs, setConnectedWs] = useState(false);
  const [aiOpen, setAiOpen] = useState(false);
  const [aiInitialPrompt, setAiInitialPrompt] = useState("");
  const [lastBidEvent, setLastBidEvent] = useState<{
    listing_id: number;
    current_highest_bid_paise: number;
    ts: number;
  } | null>(null);

  const socketRef = useRef<Socket | null>(null);

  // ── Sync language on mount ──────────────────────────────────────────────────
  useEffect(() => {
    const saved = localStorage.getItem("agriconnect_lang");
    const initial = saved && SUPPORTED_LANGUAGES.some(l => l.code === saved) ? saved : (i18n.language || "en");
    if (initial !== i18n.language) {
      i18n.changeLanguage(initial).then(() => {
        applyLanguageEffects(initial);
        setLanguage(initial);
      });
    } else {
      applyLanguageEffects(initial);
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // ── Dark mode ───────────────────────────────────────────────────────────────
  useEffect(() => {
    document.documentElement.classList.toggle("dark", darkMode);
    localStorage.setItem("agriconnect_dark", String(darkMode));
  }, [darkMode]);

  const toggleDarkMode = useCallback(() => setDarkMode((d) => !d), []);

  // ── Toast helpers ───────────────────────────────────────────────────────────
  const pushToast = useCallback((t: Omit<ToastMessage, "id">) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setToasts((prev) => [...prev.slice(-4), { ...t, id }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((item) => item.id !== id));
    }, 6500);
  }, []);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  // ── Notifications ───────────────────────────────────────────────────────────
  const refreshNotifications = useCallback(async () => {
    if (!localStorage.getItem("agriconnect_token")) return;
    try {
      const data = await apiFetch<{ unread_count: number; items: NotificationItem[] }>("/api/notifications");
      setNotifications(data.items);
      setUnreadCount(data.unread_count);
    } catch {
      // ignore
    }
  }, []);

  // ── Auth: refresh user ──────────────────────────────────────────────────────
  const refreshUser = useCallback(async () => {
    const tok = localStorage.getItem("agriconnect_token");
    if (!tok) {
      setUser(null);
      setLoadingAuth(false);
      return;
    }
    try {
      const me = await apiFetch<User>("/api/auth/me");
      setUser(me);
      if (me.language && me.language !== i18n.language) {
        await i18n.changeLanguage(me.language);
        applyLanguageEffects(me.language);
        setLanguage(me.language);
      }
      await refreshNotifications();
    } catch {
      localStorage.removeItem("agriconnect_token");
      setToken(null);
      setUser(null);
    } finally {
      setLoadingAuth(false);
    }
  }, [i18n, refreshNotifications]);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  // ── Seed ticker from live listings ─────────────────────────────────────────
  useEffect(() => {
    apiFetch<Array<{ id: number; crop_name: string; district: string; current_highest_bid_paise: number | null; min_price_paise: number }>>(
      "/api/listings?limit=10&sort=highest_bid"
    )
      .then((rows) => {
        setTickerItems(
          rows.map((r) => ({
            id: `init-${r.id}`,
            text: `${r.crop_name} (${r.district}) • ${
              r.current_highest_bid_paise
                ? `Top Bid ${formatINRPerKg(r.current_highest_bid_paise)}`
                : `Min ${formatINRPerKg(r.min_price_paise)}`
            }`,
            tone: r.current_highest_bid_paise ? "up" : "new",
            timestamp: new Date().toLocaleTimeString(),
          }))
        );
      })
      .catch(() => {});
  }, []);

  // ── Socket.IO connection ────────────────────────────────────────────────────
  useEffect(() => {
    const wsBase = import.meta.env.VITE_WS_URL || window.location.origin;
    const sock = io(wsBase, {
      auth: token ? { token } : undefined,
      transports: ["websocket", "polling"],
    });
    socketRef.current = sock;

    sock.on("connect", () => setConnectedWs(true));
    sock.on("disconnect", () => setConnectedWs(false));

    sock.on("bid_placed", (payload: { listing_id: number; crop_name: string; district?: string; current_highest_bid_paise: number; bid?: { buyer_business?: string; is_demo?: boolean } }) => {
      setLastBidEvent({
        listing_id: payload.listing_id,
        current_highest_bid_paise: payload.current_highest_bid_paise,
        ts: Date.now(),
      });
      setTickerItems((prev) => [
        {
          id: `bid-${Date.now()}-${payload.listing_id}`,
          text: `LIVE BID #${payload.listing_id} ${payload.crop_name}: ${formatINRPerKg(payload.current_highest_bid_paise)}${
            payload.bid?.is_demo ? " [Demo buyer]" : ""
          }`,
          tone: "up",
          timestamp: new Date().toLocaleTimeString(),
        },
        ...prev.slice(0, 14),
      ]);
    });

    sock.on("bid_accepted", (payload: { listing_id: number; transaction?: { crop_name: string; price_per_kg_paise: number; total_amount_paise: number }; farmer_points?: number }) => {
      if (payload.transaction) {
        setTickerItems((prev) => [
          {
            id: `deal-${Date.now()}`,
            text: `DEAL CLOSED: ${payload.transaction!.crop_name} @ ${formatINRPerKg(payload.transaction!.price_per_kg_paise)}`,
            tone: "deal",
            timestamp: new Date().toLocaleTimeString(),
          },
          ...prev.slice(0, 14),
        ]);
      }
      refreshUser();
    });

    sock.on("outbid_alert", (payload: { crop_name: string; new_price_paise: number; listing_id: number }) => {
      pushToast({
        title: `Outbid on ${payload.crop_name} (#${payload.listing_id})`,
        body: `New highest bid is ${formatINRPerKg(payload.new_price_paise)}. Raise your bid to stay on top!`,
        tone: "warning",
      });
    });

    sock.on("wallet_updated", (payload: { balance_paise: number }) => {
      setUser((u) => (u ? { ...u, wallet_balance_paise: payload.balance_paise } : u));
    });

    sock.on("rewards_updated", (payload: { points: number }) => {
      setUser((u) => (u ? { ...u, reward_points: payload.points } : u));
    });

    sock.on("notification", (n: NotificationItem) => {
      setNotifications((prev) => [n, ...prev]);
      setUnreadCount((c) => c + 1);
      pushToast({ title: n.title, body: n.body, tone: "info" });
    });

    return () => {
      sock.disconnect();
      socketRef.current = null;
    };
  }, [token, pushToast, refreshUser]);

  // ── Auth actions ────────────────────────────────────────────────────────────
  const loginSession = useCallback(
    (newToken: string, newUser: User) => {
      localStorage.setItem("agriconnect_token", newToken);
      setToken(newToken);
      setUser(newUser);
      if (newUser.language) {
        i18n.changeLanguage(newUser.language);
        applyLanguageEffects(newUser.language);
        setLanguage(newUser.language);
      }
      setTimeout(() => {
        refreshNotifications();
      }, 150);
    },
    [i18n, refreshNotifications],
  );

  const logout = useCallback(() => {
    localStorage.removeItem("agriconnect_token");
    setToken(null);
    setUser(null);
    setNotifications([]);
    setUnreadCount(0);
  }, []);

  // ── Language ────────────────────────────────────────────────────────────────
  const changeLanguage = useCallback(
    async (code: string) => {
      await i18n.changeLanguage(code);
      applyLanguageEffects(code);
      setLanguage(code);
      if (localStorage.getItem("agriconnect_token")) {
        try {
          const updated = await apiFetch<User>("/api/auth/me/language", {
            method: "PATCH",
            body: JSON.stringify({ language: code }),
          });
          setUser(updated);
        } catch {
          // keep local language even if backend call fails
        }
      }
    },
    [i18n],
  );

  // ── Misc actions ────────────────────────────────────────────────────────────
  const markNotificationsRead = useCallback(async () => {
    try {
      await apiFetch("/api/notifications/read-all", { method: "POST" });
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
      setUnreadCount(0);
    } catch {
      // ignore
    }
  }, []);

  const openAiWithPrompt = useCallback((prompt: string) => {
    setAiInitialPrompt(prompt);
    setAiOpen(true);
  }, []);

  return (
    <AppContext.Provider
      value={{
        user,
        token,
        loadingAuth,
        darkMode,
        toggleDarkMode,
        language,
        changeLanguage,
        loginSession,
        logout,
        refreshUser,
        socket: socketRef.current,
        connectedWs,
        toasts,
        pushToast,
        dismissToast,
        tickerItems,
        notifications,
        unreadCount,
        markNotificationsRead,
        aiOpen,
        setAiOpen,
        aiInitialPrompt,
        openAiWithPrompt,
        lastBidEvent,
      }}
    >
      {children}
    </AppContext.Provider>
  );
};

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used inside AppProvider");
  return ctx;
}
