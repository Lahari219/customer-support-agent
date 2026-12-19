import React from "react";
import type { EmotionAnalysis } from "../types";

const STYLES: Record<string, string> = {
  happy: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  neutral: "bg-slate-500/15 text-slate-300 border-slate-500/30",
  confused: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  concerned: "bg-orange-500/15 text-orange-300 border-orange-500/30",
  frustrated: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  urgent: "bg-red-500/20 text-red-200 border-red-500/40",
};

export const EmotionBadge: React.FC<{ emotion: EmotionAnalysis }> = ({ emotion }) => {
  const cls = STYLES[emotion.label] || STYLES.neutral;
  const pct = Math.round(emotion.frustration_score * 100);
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${cls}`}>
      <span className="h-1.5 w-1.5 rounded-full bg-current" />
      <span className="capitalize">{emotion.label}</span>
      <span className="opacity-70">· {pct}% tension</span>
    </span>
  );
};
