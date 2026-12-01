import React from "react";
import { Award, CheckCircle2, PartyPopper, X } from "lucide-react";
import { formatINR, formatINRPerKg } from "../lib/api";
import type { Transaction } from "../types";

interface Props {
  tx: Transaction | null;
  pointsEarned?: number;
  onClose: () => void;
}

export const CelebrationModal: React.FC<Props> = ({ tx, pointsEarned = 100, onClose }) => {
  if (!tx) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-sm">
      <div className="animate-celebrate relative w-full max-w-md overflow-hidden rounded-3xl border border-emerald-200 bg-white p-6 text-center shadow-2xl dark:border-emerald-800 dark:bg-slate-900">
        <button
          onClick={onClose}
          className="absolute end-4 top-4 rounded-full p-1 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
        >
          <X className="h-5 w-5" />
        </button>

        <div className="mx-auto mb-3 flex h-16 w-16 items-center justify-center rounded-full bg-emerald-100 text-emerald-600 dark:bg-emerald-950 dark:text-emerald-400">
          <PartyPopper className="h-8 w-8" />
        </div>
        <h3 className="text-2xl font-extrabold text-slate-900 dark:text-white">Bid Accepted!</h3>
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
          Direct sale closed for <span className="font-semibold">{tx.crop_name}</span> ({tx.quantity_kg} kg)
        </p>

        <div className="mt-5 grid grid-cols-2 gap-3 rounded-2xl bg-slate-50 p-4 text-start dark:bg-slate-800/70">
          <div>
            <div className="text-[11px] uppercase tracking-wider text-slate-500">Accepted Rate</div>
            <div className="font-mono-num text-lg font-bold text-emerald-700 dark:text-emerald-400">
              {formatINRPerKg(tx.price_per_kg_paise)}
            </div>
          </div>
          <div>
            <div className="text-[11px] uppercase tracking-wider text-slate-500">Net Farmer Payout</div>
            <div className="font-mono-num text-lg font-bold text-slate-900 dark:text-white">
              {formatINR(tx.net_farmer_paise)}
            </div>
          </div>
          <div>
            <div className="text-[11px] uppercase tracking-wider text-slate-500">Payment Status</div>
            <div className="mt-0.5 inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2 py-0.5 text-xs font-semibold text-emerald-800 dark:bg-emerald-900/60 dark:text-emerald-300">
              <CheckCircle2 className="h-3.5 w-3.5" />
              <span>{tx.status.replace("_", " ").toUpperCase()}</span>
            </div>
          </div>
          <div>
            <div className="text-[11px] uppercase tracking-wider text-slate-500">Rewards Earned</div>
            <div className="mt-0.5 inline-flex items-center gap-1 font-mono-num text-sm font-bold text-amber-600 dark:text-amber-400">
              <Award className="h-4 w-4" />
              <span>+{pointsEarned} pts</span>
            </div>
          </div>
        </div>

        <button
          onClick={onClose}
          className="mt-5 w-full rounded-xl bg-emerald-600 py-3 text-sm font-bold text-white hover:bg-emerald-700"
        >
          Back to Farmer Hub
        </button>
      </div>
    </div>
  );
};
