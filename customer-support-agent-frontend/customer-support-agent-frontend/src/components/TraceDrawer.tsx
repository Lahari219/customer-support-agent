import React from "react";
import { CheckCircle2, AlertTriangle, SkipForward, XCircle, Cpu, Clock } from "lucide-react";
import type { AgentChatResponse } from "../types";

const statusIcon = (status: string) => {
  switch (status) {
    case "ok":
      return <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0" />;
    case "fallback":
      return <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0" />;
    case "skipped":
      return <SkipForward className="h-4 w-4 text-slate-400 shrink-0" />;
    default:
      return <XCircle className="h-4 w-4 text-rose-400 shrink-0" />;
  }
};

export const TraceDrawer: React.FC<{ response: AgentChatResponse | null }> = ({ response }) => {
  if (!response) {
    return (
      <div className="flex h-full flex-col items-center justify-center p-6 text-center text-slate-500">
        <Cpu className="mb-3 h-8 w-8 opacity-40" />
        <p className="text-sm font-medium text-slate-400">Agent Reasoning Trace</p>
        <p className="mt-1 text-xs leading-relaxed">
          Send a message or click a Smart Playbook to inspect Hindsight recall, emotion detection,
          SerpAPI search, policy guardrails, and Groq synthesis step by step.
        </p>
      </div>
    );
  }

  return (
    <div className="flex h-full flex-col overflow-y-auto p-4 space-y-4">
      <div className="flex items-center justify-between border-b border-slate-800 pb-3">
        <div>
          <h3 className="text-xs font-semibold uppercase tracking-wider text-indigo-300">
            LangGraph Execution Trace
          </h3>
          <p className="mt-0.5 text-[11px] text-slate-400">
            Intent: <span className="text-slate-200">{response.intent}</span> ({Math.round(response.confidence * 100)}%)
          </p>
        </div>
        <span className="inline-flex items-center gap-1 rounded-md bg-slate-800 px-2 py-1 text-[11px] text-slate-300">
          <Clock className="h-3 w-3" /> {response.latency_ms} ms
        </span>
      </div>

      {/* Emotion Directive */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-3">
        <p className="text-[11px] font-medium uppercase tracking-wide text-slate-400">Emotion AI Directive</p>
        <p className="mt-1 text-xs text-slate-200">{response.emotion.tone_directive}</p>
        <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
          <div
            className={`h-full rounded-full transition-all ${
              response.emotion.frustration_score >= 0.72
                ? "bg-rose-500"
                : response.emotion.frustration_score >= 0.4
                ? "bg-amber-400"
                : "bg-emerald-400"
            }`}
            style={{ width: `${Math.min(100, Math.round(response.emotion.frustration_score * 100))}%` }}
          />
        </div>
      </div>

      {/* Steps */}
      <div className="space-y-2.5">
        {response.trace.map((step, i) => (
          <div key={`${step.node}-${i}`} className="rounded-xl border border-slate-800/90 bg-slate-900/60 p-3">
            <div className="flex items-start gap-2.5">
              {statusIcon(step.status)}
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate text-xs font-semibold text-slate-200">{step.tool}</span>
                  <span className="text-[10px] text-slate-500 shrink-0">{step.duration_ms} ms</span>
                </div>
                <p className="mt-0.5 text-[11px] leading-relaxed text-slate-400">{step.summary}</p>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Hindsight Hits */}
      {response.memory_hits.length > 0 && (
        <div className="rounded-xl border border-indigo-500/20 bg-indigo-950/20 p-3">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-indigo-300">
            Hindsight Memories Used ({response.memory_hits.length})
          </p>
          <ul className="mt-2 space-y-1.5 text-[11px] text-slate-300">
            {response.memory_hits.map((m, idx) => (
              <li key={idx} className="leading-relaxed">• {m}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Escalation Banner */}
      {response.escalated && (
        <div className="rounded-xl border border-rose-500/30 bg-rose-950/30 p-3 text-xs text-rose-200">
          <p className="font-semibold">Escalated to Human Specialist</p>
          <p className="mt-1 text-[11px] text-rose-200/80">{response.escalation_reason}</p>
          {response.ticket_id && (
            <p className="mt-1.5 font-mono text-[11px]">Ticket: {response.ticket_id}</p>
          )}
        </div>
      )}
    </div>
  );
};
