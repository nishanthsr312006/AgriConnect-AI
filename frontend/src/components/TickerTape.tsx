import React from "react";
import { Activity, TrendingUp } from "lucide-react";
import { useApp } from "../context/AppContext";

export const TickerTape: React.FC = () => {
  const { tickerItems, connectedWs } = useApp();
  if (!tickerItems.length) return null;

  const doubled = [...tickerItems, ...tickerItems];

  return (
    <div className="w-full overflow-hidden border-b border-emerald-900/20 bg-slate-900 text-xs text-slate-100 dark:border-slate-800 dark:bg-black">
      <div className="flex items-center">
        <div className="z-10 flex shrink-0 items-center gap-1.5 bg-emerald-700 px-3 py-1.5 font-semibold text-white">
          <span className={`h-2 w-2 rounded-full ${connectedWs ? "animate-pulse bg-lime-300" : "bg-amber-300"}`} />
          <Activity className="h-3.5 w-3.5" />
          <span>LIVE MANDI</span>
        </div>
        <div className="relative flex-1 overflow-hidden py-1.5">
          <div className="animate-ticker gap-8 px-4">
            {doubled.map((item, idx) => (
              <span key={`${item.id}-${idx}`} className="inline-flex items-center gap-1.5 whitespace-nowrap font-mono-num">
                <TrendingUp
                  className={`h-3.5 w-3.5 ${
                    item.tone === "deal"
                      ? "text-amber-400"
                      : item.tone === "up"
                      ? "text-emerald-400"
                      : "text-sky-400"
                  }`}
                />
                <span className={item.tone === "deal" ? "font-bold text-amber-300" : "text-slate-200"}>
                  {item.text}
                </span>
                <span className="text-slate-500">({item.timestamp})</span>
              </span>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
