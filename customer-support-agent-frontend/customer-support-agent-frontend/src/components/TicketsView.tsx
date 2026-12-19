import React, { useEffect, useState } from "react";
import { Ticket as TicketIcon, Package, CheckCircle2, ShieldAlert } from "lucide-react";
import { api } from "../api/client";
import type { Order, Ticket } from "../types";

export const TicketsView: React.FC<{ customerId: string }> = ({ customerId }) => {
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [filter, setFilter] = useState("all");

  const load = async () => {
    const [t, o] = await Promise.all([api.tickets(filter), api.orders(customerId)]);
    setTickets(t);
    setOrders(o);
  };

  useEffect(() => {
    load().catch(() => {});
  }, [filter, customerId]);

  const markResolved = async (id: string) => {
    await api.updateTicket(id, { status: "resolved", resolution_note: "Resolved from Support Console." });
    await load();
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6 p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-xl font-semibold text-white">
            <TicketIcon className="h-5 w-5 text-indigo-400" /> Tickets & Customer Orders
          </h2>
          <p className="mt-1 text-sm text-slate-400">
            Track autonomous resolutions vs supervisor escalations created by the LangGraph agent.
          </p>
        </div>
        <div className="flex gap-1.5 rounded-xl border border-slate-800 bg-slate-900 p-1">
          {["all", "open", "escalated", "resolved"].map((s) => (
            <button
              key={s}
              onClick={() => setFilter(s)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium capitalize transition ${
                filter === s ? "bg-indigo-600 text-white" : "text-slate-400 hover:text-white"
              }`}
            >
              {s}
            </button>
          ))}
        </div>
      </div>

      {/* Tickets */}
      <div className="space-y-3">
        {tickets.map((t) => (
          <div key={t.id} className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4 flex flex-wrap items-start justify-between gap-4">
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono text-xs text-indigo-300">{t.id}</span>
                <span className="text-sm font-semibold text-white">{t.subject}</span>
                <span
                  className={`rounded-full px-2 py-0.5 text-[10px] font-medium uppercase ${
                    t.status === "escalated"
                      ? "bg-rose-500/20 text-rose-300"
                      : t.status === "resolved"
                      ? "bg-emerald-500/20 text-emerald-300"
                      : "bg-amber-500/20 text-amber-300"
                  }`}
                >
                  {t.status}
                </span>
                {t.handled_autonomously ? (
                  <span className="rounded-full bg-indigo-500/15 px-2 py-0.5 text-[10px] text-indigo-300">
                    AI Autonomous
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 rounded-full bg-rose-500/15 px-2 py-0.5 text-[10px] text-rose-300">
                    <ShieldAlert className="h-3 w-3" /> Escalated
                  </span>
                )}
              </div>
              <p className="mt-1.5 text-xs text-slate-300">{t.summary}</p>
              {t.resolution_note && (
                <p className="mt-1 text-xs text-emerald-300/90">Resolution: {t.resolution_note}</p>
              )}
              <div className="mt-2 flex flex-wrap gap-3 text-[11px] text-slate-500">
                <span>Customer: {t.customer_id}</span>
                {t.order_id && <span>Order: {t.order_id}</span>}
                <span>Emotion: {t.emotion}</span>
                <span>Priority: {t.priority}</span>
              </div>
            </div>
            {t.status !== "resolved" && (
              <button
                onClick={() => markResolved(t.id)}
                className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3 py-1.5 text-xs font-medium text-emerald-300 hover:bg-emerald-500/20"
              >
                <CheckCircle2 className="h-3.5 w-3.5" /> Mark Resolved
              </button>
            )}
          </div>
        ))}
        {tickets.length === 0 && (
          <div className="rounded-2xl border border-dashed border-slate-800 p-8 text-center text-sm text-slate-500">
            No tickets match this filter.
          </div>
        )}
      </div>

      {/* Orders */}
      <div>
        <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-200">
          <Package className="h-4 w-4 text-indigo-400" /> Orders for {customerId}
        </h3>
        <div className="grid gap-3 md:grid-cols-2">
          {orders.map((o) => (
            <div key={o.id} className="rounded-2xl border border-slate-800 bg-slate-900/50 p-4">
              <div className="flex items-center justify-between">
                <span className="font-mono text-xs text-indigo-300">{o.id}</span>
                <span className="rounded-full bg-slate-800 px-2.5 py-0.5 text-[11px] capitalize text-slate-200">
                  {o.status}
                </span>
              </div>
              <p className="mt-1.5 text-sm font-medium text-white">{o.product_name}</p>
              <p className="mt-1 text-xs text-slate-400">
                ${o.amount_usd.toFixed(2)} · {o.carrier} · Tracking: <span className="font-mono text-slate-300">{o.tracking_number}</span>
              </p>
              <p className="mt-1 text-xs text-amber-300/90">ETA: {o.eta}</p>
              {o.issue_note && <p className="mt-1 text-[11px] text-slate-400">{o.issue_note}</p>}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
