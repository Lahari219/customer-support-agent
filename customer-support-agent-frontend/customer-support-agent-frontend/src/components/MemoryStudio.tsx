import React, { useEffect, useState } from "react";
import { Brain, Plus, Sparkles, Search, RefreshCw } from "lucide-react";
import { api } from "../api/client";
import type { MemoryItem } from "../types";

export const MemoryStudio: React.FC<{ customerId: string }> = ({ customerId }) => {
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [bankId, setBankId] = useState("");
  const [newFact, setNewFact] = useState("");
  const [query, setQuery] = useState("What are this customer's preferences and recent issues?");
  const [recallRes, setRecallRes] = useState<MemoryItem[] | null>(null);
  const [reflection, setReflection] = useState<string>("");
  const [modeNote, setModeNote] = useState<string>("");
  const [loading, setLoading] = useState(false);

  const loadMemories = async () => {
    const res = await api.getMemories(customerId);
    setBankId(res.bank_id);
    setMemories(res.memories);
  };

  useEffect(() => {
    loadMemories().catch(() => {});
  }, [customerId]);

  const handleRetain = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newFact.trim()) return;
    setLoading(true);
    try {
      const res = await api.retainMemory(customerId, newFact.trim(), ["manual", "support"]);
      setModeNote(`Retained via Hindsight (${res.mode})`);
      setNewFact("");
      await loadMemories();
    } finally {
      setLoading(false);
    }
  };

  const handleRecall = async () => {
    setLoading(true);
    try {
      const res = await api.recallMemory(customerId, query);
      setRecallRes(res.memories);
      setModeNote(`Recalled ${res.memories.length} items (${res.mode}, ${res.duration_ms} ms)`);
    } finally {
      setLoading(false);
    }
  };

  const handleReflect = async () => {
    setLoading(true);
    try {
      const res = await api.reflectMemory(customerId, query);
      setReflection(res.reflection);
      setModeNote(`Reflection generated (${res.mode}, ${res.duration_ms} ms)`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6 p-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="flex items-center gap-2 text-xl font-semibold text-white">
            <Brain className="h-5 w-5 text-indigo-400" /> Hindsight Memory Studio
          </h2>
          <p className="mt-1 text-sm text-slate-400">
            Persistent customer memory bank: <code className="rounded bg-slate-800 px-1.5 py-0.5 text-indigo-300">{bankId || `support-customer-${customerId}`}</code>
          </p>
        </div>
        <button
          onClick={loadMemories}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-800"
        >
          <RefreshCw className="h-3.5 w-3.5" /> Refresh Bank
        </button>
      </div>

      {modeNote && (
        <div className="rounded-lg border border-indigo-500/30 bg-indigo-950/30 px-3 py-2 text-xs text-indigo-200">
          {modeNote}
        </div>
      )}

      {/* Retain */}
      <form onSubmit={handleRetain} className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
        <label className="text-xs font-semibold uppercase tracking-wide text-slate-400">
          Retain New Customer Memory (`aretain`)
        </label>
        <div className="mt-2 flex gap-2">
          <input
            value={newFact}
            onChange={(e) => setNewFact(e.target.value)}
            placeholder="e.g., Customer prefers SMS alerts instead of email and works in EST timezone."
            className="flex-1 rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2 text-sm text-white placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500 disabled:opacity-50"
          >
            <Plus className="h-4 w-4" /> Retain
          </button>
        </div>
      </form>

      {/* Recall + Reflect */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4 space-y-3">
        <label className="text-xs font-semibold uppercase tracking-wide text-slate-400">
          Query Memory Bank (`arecall` & `areflect`)
        </label>
        <div className="flex flex-wrap gap-2">
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="min-w-[260px] flex-1 rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2 text-sm text-white focus:border-indigo-500 focus:outline-none"
          />
          <button
            onClick={handleRecall}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-800 px-4 py-2 text-sm font-medium text-slate-100 hover:bg-slate-700"
          >
            <Search className="h-4 w-4" /> Recall
          </button>
          <button
            onClick={handleReflect}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-xl bg-violet-600 px-4 py-2 text-sm font-medium text-white hover:bg-violet-500"
          >
            <Sparkles className="h-4 w-4" /> Reflect
          </button>
        </div>

        {reflection && (
          <div className="rounded-xl border border-violet-500/30 bg-violet-950/25 p-4 text-sm whitespace-pre-line text-violet-100">
            {reflection}
          </div>
        )}

        {recallRes && (
          <div className="space-y-2 pt-2">
            <p className="text-xs font-medium text-slate-400">Top Recalled Matches</p>
            {recallRes.map((m, idx) => (
              <div key={idx} className="rounded-xl border border-slate-800 bg-slate-950/60 p-3 text-xs text-slate-200">
                <div className="flex items-center justify-between gap-2">
                  <span>{m.content}</span>
                  {typeof m.score === "number" && (
                    <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-indigo-300 shrink-0">
                      score {m.score}
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Stored Timeline */}
      <div>
        <h3 className="mb-3 text-sm font-semibold text-slate-200">Stored Timeline ({memories.length})</h3>
        <div className="grid gap-3 md:grid-cols-2">
          {memories.map((m, idx) => (
            <div key={m.id || idx} className="rounded-xl border border-slate-800 bg-slate-900/50 p-3.5">
              <p className="text-xs leading-relaxed text-slate-200">{m.content}</p>
              <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[10px] text-slate-400">
                <span className="rounded bg-slate-800 px-1.5 py-0.5">{m.context || "memory"}</span>
                {m.tags?.map((t) => (
                  <span key={t} className="rounded bg-indigo-500/15 px-1.5 py-0.5 text-indigo-300">
                    #{t}
                  </span>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
