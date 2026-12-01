import React from "react";
import { CheckCircle2, AlertTriangle, Info, X, XCircle } from "lucide-react";
import { useApp } from "../context/AppContext";

export const ToastStack: React.FC = () => {
  const { toasts, dismissToast } = useApp();
  if (!toasts.length) return null;

  return (
    <div className="fixed end-4 top-24 z-50 flex w-80 max-w-[calc(100vw-2rem)] flex-col gap-2">
      {toasts.map((t) => {
        const icon =
          t.tone === "success" ? (
            <CheckCircle2 className="h-5 w-5 text-emerald-500" />
          ) : t.tone === "warning" ? (
            <AlertTriangle className="h-5 w-5 text-amber-500" />
          ) : t.tone === "error" ? (
            <XCircle className="h-5 w-5 text-rose-500" />
          ) : (
            <Info className="h-5 w-5 text-sky-500" />
          );
        return (
          <div
            key={t.id}
            className="flex items-start gap-2.5 rounded-xl border border-slate-200 bg-white p-3 shadow-lg dark:border-slate-700 dark:bg-slate-900"
          >
            <div className="mt-0.5 shrink-0">{icon}</div>
            <div className="min-w-0 flex-1">
              <div className="text-sm font-bold text-slate-900 dark:text-white">{t.title}</div>
              {t.body && <div className="mt-0.5 text-xs text-slate-600 dark:text-slate-300">{t.body}</div>}
            </div>
            <button onClick={() => dismissToast(t.id)} className="text-slate-400 hover:text-slate-600">
              <X className="h-4 w-4" />
            </button>
          </div>
        );
      })}
    </div>
  );
};
