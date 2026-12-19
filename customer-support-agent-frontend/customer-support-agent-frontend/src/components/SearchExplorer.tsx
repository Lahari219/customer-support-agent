import React, { useState } from "react";
import { Globe, Search, ExternalLink } from "lucide-react";
import { api } from "../api/client";

export const SearchExplorer: React.FC = () => {
  const [query, setQuery] = useState("FedEx service alert shipping delay Memphis hub");
  const [loading, setLoading] = useState(false);
  const [mode, setMode] = useState("");
  const [answerBox, setAnswerBox] = useState<string | null>(null);
  const [results, setResults] = useState<
    Array<{ title: string; url: string; snippet: string; source: string }>
  >([]);

  const runSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    setLoading(true);
    try {
      const res = await api.search(query.trim(), 6);
      setMode(`${res.mode} · ${res.duration_ms} ms`);
      setAnswerBox(res.answer_box || null);
      setResults(res.results);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6 p-6">
      <div>
        <h2 className="flex items-center gap-2 text-xl font-semibold text-white">
          <Globe className="h-5 w-5 text-indigo-400" /> SerpAPI Live Support Search
        </h2>
        <p className="mt-1 text-sm text-slate-400">
          Test the real-time web, carrier alert, and product troubleshooting tool used by the agent.
        </p>
      </div>

      <form onSubmit={runSearch} className="flex gap-2">
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search carrier alerts, firmware resets, refund policies..."
          className="flex-1 rounded-xl border border-slate-700 bg-slate-900 px-4 py-2.5 text-sm text-white focus:border-indigo-500 focus:outline-none"
        />
        <button
          type="submit"
          disabled={loading}
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-indigo-500 disabled:opacity-50"
        >
          <Search className="h-4 w-4" /> Search
        </button>
      </form>

      {mode && <p className="text-xs text-slate-400">Provider: SerpAPI ({mode})</p>}
      {answerBox && (
        <div className="rounded-xl border border-indigo-500/30 bg-indigo-950/25 p-4 text-sm text-indigo-100">
          {answerBox}
        </div>
      )}

      <div className="space-y-3">
        {results.map((r, idx) => (
          <a
            key={idx}
            href={r.url}
            target="_blank"
            rel="noreferrer"
            className="block rounded-2xl border border-slate-800 bg-slate-900/70 p-4 transition hover:border-indigo-500/40"
          >
            <div className="flex items-start justify-between gap-2">
              <h3 className="text-sm font-semibold text-indigo-300">{r.title}</h3>
              <ExternalLink className="h-4 w-4 shrink-0 text-slate-500" />
            </div>
            <p className="mt-1 text-xs leading-relaxed text-slate-300">{r.snippet}</p>
            <p className="mt-1.5 text-[11px] text-slate-500">{r.source}</p>
          </a>
        ))}
      </div>
    </div>
  );
};
