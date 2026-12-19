import React, { useEffect, useRef, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Bot,
  Brain,
  Globe,
  Headphones,
  MessageSquare,
  Mic,
  MicOff,
  Send,
  Settings,
  ShieldAlert,
  Sparkles,
  Ticket as TicketIcon,
  Truck,
  RotateCcw,
  Wrench,
  Volume2,
  BarChart3,
  ExternalLink,
} from "lucide-react";

import { api } from "./api/client";
import { EmotionBadge } from "./components/EmotionBadge";
import { MemoryStudio } from "./components/MemoryStudio";
import { SearchExplorer } from "./components/SearchExplorer";
import { TicketsView } from "./components/TicketsView";
import { TraceDrawer } from "./components/TraceDrawer";
import type {
  AgentChatResponse,
  AnalyticsResponse,
  Customer,
  HealthResponse,
  Playbook,
  UIMessage,
  VoiceOption,
} from "./types";

type Tab = "chat" | "tickets" | "memory" | "search" | "settings";

const PlaybookIcon: React.FC<{ name: string }> = ({ name }) => {
  switch (name) {
    case "truck":
      return <Truck className="h-4 w-4 text-sky-400" />;
    case "rotate-ccw":
      return <RotateCcw className="h-4 w-4 text-emerald-400" />;
    case "wrench":
      return <Wrench className="h-4 w-4 text-amber-400" />;
    case "shield-alert":
      return <ShieldAlert className="h-4 w-4 text-rose-400" />;
    default:
      return <Sparkles className="h-4 w-4 text-indigo-400" />;
  }
};

function renderFormattedText(text: string) {
  return text.split(/(\*\*.*?\*\*|`.*?`)/g).map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**")) {
      return (
        <strong key={idx} className="font-semibold text-white">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith("`") && part.endsWith("`")) {
      return (
        <code key={idx} className="rounded bg-slate-800 px-1 py-0.5 font-mono text-[11px] text-indigo-300">
          {part.slice(1, -1)}
        </code>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

export default function App() {
  const [tab, setTab] = useState<Tab>("chat");
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [customerId, setCustomerId] = useState("cust-101");
  const [playbooks, setPlaybooks] = useState<Playbook[]>([]);
  const [voices, setVoices] = useState<VoiceOption[]>([]);
  const [selectedVoice, setSelectedVoice] = useState("JBFqnCBsd6RMkjVDRZzb");
  const [voiceMode, setVoiceMode] = useState("demo");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [analytics, setAnalytics] = useState<AnalyticsResponse | null>(null);

  const [useWebSearch, setUseWebSearch] = useState(true);
  const [useHindsight, setUseHindsight] = useState(true);
  const [autoSpeak, setAutoSpeak] = useState(false);

  const [messages, setMessages] = useState<UIMessage[]>([
    {
      id: "welcome",
      role: "assistant",
      content:
        "Welcome to **Customer Support Agent** — evolved from Cartify's Voice + Emotion AI architecture. Ask about an order, refund, or technical issue (or tap a **Smart Playbook** on the left). Every turn uses **Hindsight memory**, **SerpAPI**, **Groq**, and **ElevenLabs**.",
      timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    },
  ]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [recording, setRecording] = useState(false);
  const [latestResponse, setLatestResponse] = useState<AgentChatResponse | null>(null);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const sessionId = useRef(`sess-${Date.now()}`);

  useEffect(() => {
    Promise.all([
      api.customers(),
      api.playbooks(),
      api.voices(),
      api.health(),
      api.analytics(),
    ])
      .then(([c, p, v, h, a]) => {
        setCustomers(c);
        setPlaybooks(p);
        setVoices(v.voices);
        setSelectedVoice(v.default_voice_id);
        setVoiceMode(v.mode);
        setHealth(h);
        setAnalytics(a);
      })
      .catch(() => {
        setErrorBanner("Backend API not reachable at http://localhost:8000 — start FastAPI server to enable live responses.");
      });
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  const speakResponse = (resp: AgentChatResponse) => {
    if (resp.audio_base64 && resp.audio_mime_type) {
      const audio = new Audio(`data:${resp.audio_mime_type};base64,${resp.audio_base64}`);
      audio.play().catch(() => {});
      return;
    }
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
      const plain = resp.reply.replace(/\*\*/g, "").replace(/`/g, "");
      const utter = new SpeechSynthesisUtterance(plain);
      window.speechSynthesis.speak(utter);
    }
  };

  const sendMessage = async (textOverride?: string) => {
    const content = (textOverride ?? input).trim();
    if (!content || sending) return;
    setErrorBanner(null);
    setInput("");

    const userMsg: UIMessage = {
      id: `u-${Date.now()}`,
      role: "user",
      content,
      timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    };
    setMessages((prev) => [...prev, userMsg]);
    setSending(true);

    try {
      const resp = await api.chat({
        message: content,
        customer_id: customerId,
        session_id: sessionId.current,
        history: messages.slice(-6).map((m) => ({ role: m.role, content: m.content })),
        use_web_search: useWebSearch,
        use_hindsight: useHindsight,
        include_audio: autoSpeak,
        voice_id: selectedVoice,
      });

      setLatestResponse(resp);
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          content: resp.reply,
          timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
          meta: resp,
        },
      ]);

      if (autoSpeak) speakResponse(resp);
      api.analytics().then(setAnalytics).catch(() => {});
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Failed to reach backend API.");
    } finally {
      setSending(false);
    }
  };

  const toggleRecording = async () => {
    if (recording && mediaRecorderRef.current) {
      mediaRecorderRef.current.stop();
      setRecording(false);
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      audioChunksRef.current = [];
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) audioChunksRef.current.push(e.data);
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(audioChunksRef.current, { type: "audio/webm" });
        const form = new FormData();
        form.append("file", blob, "voice.webm");
        form.append("customer_id", customerId);
        form.append("session_id", sessionId.current);
        form.append("voice_id", selectedVoice);

        setSending(true);
        try {
          const res = await api.voiceConverse(form);
          if (res.transcript && res.agent) {
            setMessages((prev) => [
              ...prev,
              {
                id: `u-v-${Date.now()}`,
                role: "user",
                content: res.transcript,
                timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
              },
              {
                id: `a-v-${Date.now()}`,
                role: "assistant",
                content: res.agent!.reply,
                timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
                meta: res.agent,
              },
            ]);
            setLatestResponse(res.agent);
            speakResponse(res.agent);
          } else {
            setErrorBanner(res.error || "Voice transcription requires ELEVENLABS_API_KEY in backend/.env.");
          }
        } catch (err) {
          setErrorBanner(err instanceof Error ? err.message : "Voice upload failed.");
        } finally {
          setSending(false);
        }
      };

      mediaRecorderRef.current = recorder;
      recorder.start();
      setRecording(true);
    } catch {
      setErrorBanner("Microphone access denied or unavailable.");
    }
  };

  const navItems: Array<{ id: Tab; label: string; icon: React.ReactNode }> = [
    { id: "chat", label: "Agent Console", icon: <MessageSquare className="h-4 w-4" /> },
    { id: "tickets", label: "Tickets & Orders", icon: <TicketIcon className="h-4 w-4" /> },
    { id: "memory", label: "Hindsight Memory", icon: <Brain className="h-4 w-4" /> },
    { id: "search", label: "SerpAPI Search", icon: <Globe className="h-4 w-4" /> },
    { id: "settings", label: "Analytics & Labs", icon: <Settings className="h-4 w-4" /> },
  ];

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-slate-950 text-slate-100">
      {/* Top Bar */}
      <header className="flex items-center justify-between border-b border-slate-800 bg-slate-950/90 px-4 py-2.5 backdrop-blur">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-violet-600 shadow-lg shadow-indigo-900/40">
            <Headphones className="h-5 w-5 text-white" />
          </div>
          <div>
            <h1 className="text-sm font-bold tracking-tight text-white">Customer Support Agent</h1>
            <p className="text-[11px] text-slate-400">
              Cartify-evolved · LangGraph · Groq · SerpAPI · ElevenLabs · Hindsight
            </p>
          </div>
        </div>

        <nav className="hidden items-center gap-1 md:flex">
          {navItems.map((item) => (
            <button
              key={item.id}
              onClick={() => setTab(item.id)}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                tab === item.id
                  ? "bg-indigo-600/20 text-indigo-300 ring-1 ring-indigo-500/40"
                  : "text-slate-400 hover:bg-slate-900 hover:text-slate-200"
              }`}
            >
              {item.icon}
              {item.label}
            </button>
          ))}
        </nav>

        <div className="flex items-center gap-2">
          <select
            value={customerId}
            onChange={(e) => setCustomerId(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-200 focus:border-indigo-500 focus:outline-none"
          >
            {customers.length > 0 ? (
              customers.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} ({c.tier})
                </option>
              ))
            ) : (
              <option value="cust-101">Aarav Sharma (enterprise)</option>
            )}
          </select>
        </div>
      </header>

      {/* Mobile Nav */}
      <div className="flex gap-1 overflow-x-auto border-b border-slate-800 bg-slate-950 px-3 py-1.5 md:hidden">
        {navItems.map((item) => (
          <button
            key={item.id}
            onClick={() => setTab(item.id)}
            className={`inline-flex shrink-0 items-center gap-1 rounded-lg px-2.5 py-1 text-xs ${
              tab === item.id ? "bg-indigo-600 text-white" : "text-slate-400"
            }`}
          >
            {item.icon}
            {item.label}
          </button>
        ))}
      </div>

      {errorBanner && (
        <div className="flex items-center justify-between border-b border-amber-500/30 bg-amber-950/40 px-4 py-1.5 text-xs text-amber-200">
          <span>{errorBanner}</span>
          <button onClick={() => setErrorBanner(null)} className="underline">Dismiss</button>
        </div>
      )}

      {/* Main Content */}
      <main className="flex-1 overflow-hidden">
        {tab === "chat" && (
          <div className="grid h-full grid-cols-1 lg:grid-cols-[270px_1fr_320px]">
            {/* Left Sidebar: Smart Resolution Playbooks (from Cartify Smart Bundles) */}
            <aside className="hidden overflow-y-auto border-r border-slate-800 bg-slate-950/60 p-4 lg:block">
              <div className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-indigo-300">
                <Sparkles className="h-3.5 w-3.5" /> Smart Playbooks
              </div>
              <div className="space-y-2.5">
                {playbooks.map((pb) => (
                  <button
                    key={pb.id}
                    onClick={() => sendMessage(pb.prompt_template)}
                    className="w-full rounded-xl border border-slate-800 bg-slate-900/70 p-3 text-left transition hover:border-indigo-500/40 hover:bg-slate-900"
                  >
                    <div className="flex items-center gap-2">
                      <PlaybookIcon name={pb.icon} />
                      <span className="text-xs font-semibold text-white">{pb.title}</span>
                    </div>
                    <p className="mt-1 text-[11px] leading-relaxed text-slate-400">{pb.description}</p>
                    <span className="mt-2 inline-block text-[10px] text-slate-500">
                      {pb.uses_count} resolutions
                    </span>
                  </button>
                ))}
              </div>

              <div className="mt-6 space-y-2.5 border-t border-slate-800 pt-4 text-xs">
                <p className="font-semibold uppercase tracking-wider text-slate-400">Agent Capabilities</p>
                <label className="flex items-center justify-between text-slate-300">
                  <span>Hindsight Memory</span>
                  <input type="checkbox" checked={useHindsight} onChange={(e) => setUseHindsight(e.target.checked)} className="accent-indigo-500" />
                </label>
                <label className="flex items-center justify-between text-slate-300">
                  <span>SerpAPI Web Search</span>
                  <input type="checkbox" checked={useWebSearch} onChange={(e) => setUseWebSearch(e.target.checked)} className="accent-indigo-500" />
                </label>
                <label className="flex items-center justify-between text-slate-300">
                  <span>Auto-speak (Labs TTS)</span>
                  <input type="checkbox" checked={autoSpeak} onChange={(e) => setAutoSpeak(e.target.checked)} className="accent-indigo-500" />
                </label>
              </div>
            </aside>

            {/* Center: Conversation */}
            <section className="flex h-full flex-col overflow-hidden">
              <div className="flex-1 overflow-y-auto px-4 py-5 space-y-4">
                <AnimatePresence initial={false}>
                  {messages.map((msg) => (
                    <motion.div
                      key={msg.id}
                      initial={{ opacity: 0, y: 10 }}
                      animate={{ opacity: 1, y: 0 }}
                      className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
                    >
                      <div
                        className={`max-w-[82%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                          msg.role === "user"
                            ? "bg-indigo-600 text-white"
                            : "border border-slate-800 bg-slate-900/80 text-slate-200"
                        }`}
                      >
                        <div className="mb-1 flex flex-wrap items-center gap-2 text-[10px] opacity-75">
                          <span className="inline-flex items-center gap-1 font-semibold">
                            {msg.role === "assistant" && <Bot className="h-3 w-3 text-indigo-400" />}
                            {msg.role === "user" ? "Customer" : "Support Agent"}
                          </span>
                          <span>{msg.timestamp}</span>
                          {msg.meta && <EmotionBadge emotion={msg.meta.emotion} />}
                          {msg.meta && (
                            <button
                              onClick={() => speakResponse(msg.meta!)}
                              className="inline-flex items-center gap-0.5 text-indigo-300 hover:text-indigo-200"
                              title="Play voice reply"
                            >
                              <Volume2 className="h-3 w-3" /> Speak
                            </button>
                          )}
                        </div>

                        <p className="whitespace-pre-wrap">{renderFormattedText(msg.content)}</p>

                        {msg.meta && msg.meta.citations.length > 0 && (
                          <div className="mt-3 flex flex-wrap gap-1.5 border-t border-slate-800 pt-2">
                            {msg.meta.citations.map((c, i) => (
                              <a
                                key={i}
                                href={c.url}
                                target="_blank"
                                rel="noreferrer"
                                className="inline-flex items-center gap-1 rounded-md bg-slate-800 px-2 py-0.5 text-[10px] text-indigo-300 hover:bg-slate-700"
                              >
                                <Globe className="h-2.5 w-2.5" /> {c.source} <ExternalLink className="h-2.5 w-2.5" />
                              </a>
                            ))}
                          </div>
                        )}

                        {msg.meta && msg.meta.suggested_actions.length > 0 && (
                          <div className="mt-2.5 flex flex-wrap gap-1.5">
                            {msg.meta.suggested_actions.map((act) => (
                              <button
                                key={act}
                                onClick={() => sendMessage(act)}
                                className="rounded-full border border-indigo-500/30 bg-indigo-500/10 px-2.5 py-0.5 text-[11px] text-indigo-200 transition hover:bg-indigo-500/20"
                              >
                                {act}
                              </button>
                            ))}
                          </div>
                        )}
                      </div>
                    </motion.div>
                  ))}
                </AnimatePresence>

                {sending && (
                  <div className="flex items-center gap-2 text-xs text-slate-400">
                    <span className="h-2 w-2 animate-pulse rounded-full bg-indigo-400" />
                    Running Hindsight recall → Emotion AI → SerpAPI & Policy → Groq...
                  </div>
                )}
                <div ref={bottomRef} />
              </div>

              {/* Composer */}
              <div className="border-t border-slate-800 bg-slate-950/90 p-3">
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    sendMessage();
                  }}
                  className="mx-auto flex max-w-4xl items-center gap-2"
                >
                  <button
                    type="button"
                    onClick={toggleRecording}
                    className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border transition ${
                      recording
                        ? "animate-pulse border-rose-500 bg-rose-500/20 text-rose-300"
                        : "border-slate-700 bg-slate-900 text-slate-300 hover:border-indigo-500 hover:text-white"
                    }`}
                    title="Voice input (ElevenLabs Scribe STT)"
                  >
                    {recording ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
                  </button>
                  <input
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    placeholder="Ask about an order (e.g., ORD-9042), refund, billing issue, or technical problem..."
                    className="flex-1 rounded-xl border border-slate-700 bg-slate-900 px-4 py-2.5 text-sm text-white placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
                  />
                  <button
                    type="submit"
                    disabled={sending || !input.trim()}
                    className="inline-flex h-10 items-center gap-1.5 rounded-xl bg-indigo-600 px-4 text-sm font-medium text-white transition hover:bg-indigo-500 disabled:opacity-40"
                  >
                    <Send className="h-4 w-4" /> Send
                  </button>
                </form>
              </div>
            </section>

            {/* Right Sidebar: Trace Drawer */}
            <aside className="hidden overflow-hidden border-l border-slate-800 bg-slate-950/60 lg:block">
              <TraceDrawer response={latestResponse} />
            </aside>
          </div>
        )}

        {tab === "tickets" && (
          <div className="h-full overflow-y-auto">
            <TicketsView customerId={customerId} />
          </div>
        )}

        {tab === "memory" && (
          <div className="h-full overflow-y-auto">
            <MemoryStudio customerId={customerId} />
          </div>
        )}

        {tab === "search" && (
          <div className="h-full overflow-y-auto">
            <SearchExplorer />
          </div>
        )}

        {tab === "settings" && (
          <div className="h-full overflow-y-auto">
            <div className="mx-auto max-w-4xl space-y-6 p-6">
              <h2 className="flex items-center gap-2 text-xl font-semibold text-white">
                <BarChart3 className="h-5 w-5 text-indigo-400" /> Analytics & Labs API Settings
              </h2>

              {analytics && (
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
                    <p className="text-xs text-slate-400">Autonomous Rate</p>
                    <p className="mt-1 text-2xl font-bold text-emerald-400">{analytics.autonomous_resolution_rate}%</p>
                  </div>
                  <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
                    <p className="text-xs text-slate-400">Avg Latency</p>
                    <p className="mt-1 text-2xl font-bold text-indigo-300">{analytics.avg_latency_ms} ms</p>
                  </div>
                  <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
                    <p className="text-xs text-slate-400">Total Interactions</p>
                    <p className="mt-1 text-2xl font-bold text-white">{analytics.total_interactions}</p>
                  </div>
                  <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
                    <p className="text-xs text-slate-400">Escalated Tickets</p>
                    <p className="mt-1 text-2xl font-bold text-rose-400">{analytics.escalated_tickets}</p>
                  </div>
                </div>
              )}

              {/* Voice Selection */}
              <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-white">ElevenLabs ("Labs API") Voice</h3>
                  <span className="rounded-full bg-slate-800 px-2.5 py-0.5 text-[10px] uppercase text-indigo-300">
                    mode: {voiceMode}
                  </span>
                </div>
                <div className="grid gap-2 sm:grid-cols-2">
                  {voices.map((v) => (
                    <button
                      key={v.id}
                      onClick={() => setSelectedVoice(v.id)}
                      className={`rounded-xl border p-3 text-left transition ${
                        selectedVoice === v.id
                          ? "border-indigo-500 bg-indigo-500/15"
                          : "border-slate-800 bg-slate-950/60 hover:border-slate-700"
                      }`}
                    >
                      <p className="text-sm font-medium text-white">{v.name}</p>
                      <p className="text-xs text-slate-400">{v.style}</p>
                    </button>
                  ))}
                </div>
              </div>

              {/* Integration Status */}
              {health && (
                <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5 space-y-3">
                  <h3 className="text-sm font-semibold text-white">Backend Integration Health</h3>
                  <div className="grid gap-2 sm:grid-cols-2 text-xs">
                    {Object.entries(health.integrations).map(([k, v]) => (
                      <div key={k} className="flex items-center justify-between rounded-lg bg-slate-950/70 px-3 py-2">
                        <span className="text-slate-400">{k}</span>
                        <span className="font-mono text-indigo-300">{String(v)}</span>
                      </div>
                    ))}
                  </div>
                  <p className="text-[11px] text-slate-500">
                    Auto-refund ceiling: ${health.guardrails.auto_refund_max_usd} · Escalation frustration threshold: {health.guardrails.escalation_frustration_threshold}
                  </p>
                </div>
              )}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
