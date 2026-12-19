# Customer Support Agent — Frontend

Modern **React 19 + TypeScript + Vite + Tailwind CSS + Framer Motion** interface evolved from **Cartify**'s Voice + Emotion AI & Smart Bundles experience into a full **Customer Support Agent Studio**.

## Features

- **Autonomous Agent Console** with Smart Resolution Playbooks, Emotion AI badges, frustration tension bar, citations, and live **LangGraph Execution Trace Drawer**
- **ElevenLabs Voice Pipeline** with push-to-talk recording (STT) and spoken responses (TTS + browser Web Speech fallback)
- **Hindsight Memory Studio** to `retain`, `recall`, and `reflect` on each customer's persistent memory bank
- **SerpAPI Live Search Explorer** for real-time carrier alerts, manuals, and troubleshooting docs
- **Tickets & Orders Hub** to monitor autonomous resolutions vs supervisor escalations
- **Analytics & Labs Settings** panel for live integration health and ElevenLabs voice selection

## Quick Start

```bash
npm install
cp .env.example .env
# Confirm VITE_API_BASE_URL=http://localhost:8000/api
npm run dev
```

Open `http://localhost:5173`.

## Production Build

```bash
npm run build
npm run preview
```
