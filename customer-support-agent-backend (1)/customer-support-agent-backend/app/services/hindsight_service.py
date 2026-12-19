"""Vectorize Hindsight persistent agent memory integration (retain / recall / reflect).

Connects to a self-hosted Hindsight server (`HINDSIGHT_BASE_URL`) or Hindsight Cloud via
the official `hindsight-client` SDK. When the Hindsight server is unreachable or disabled,
automatically falls back to an isolated local JSON memory store so development and demos
continue working with zero friction.
"""

import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.config import get_settings

try:
    from hindsight_client import Hindsight
except ImportError:  # pragma: no cover
    Hindsight = None


LOCAL_STORE_PATH = Path("./data/hindsight_fallback.json")


class HindsightMemoryService:
    """Customer-scoped memory service wrapping Hindsight `retain`, `recall`, and `reflect`."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self._client: Optional[Any] = None
        self._ensure_local_seed()

    def _get_client(self):
        if not self.settings.hindsight_enabled or Hindsight is None:
            return None
        if self._client is None:
            kwargs: Dict[str, Any] = {"base_url": self.settings.hindsight_base_url}
            if self.settings.hindsight_api_key:
                kwargs["api_key"] = self.settings.hindsight_api_key
            self._client = Hindsight(**kwargs)
        return self._client

    @staticmethod
    def _bank_id(customer_id: str) -> str:
        return f"support-customer-{customer_id}"

    def _ensure_local_seed(self) -> None:
        os.makedirs(LOCAL_STORE_PATH.parent, exist_ok=True)
        if not LOCAL_STORE_PATH.exists():
            seed = {
                "support-customer-cust-101": [
                    {
                        "id": "mem-seed-1",
                        "content": "Aarav Sharma is an Enterprise customer who prefers concise updates and FedEx morning deliveries.",
                        "context": "profile",
                        "tags": ["tier:enterprise", "preference"],
                        "timestamp": "2026-12-10T09:15:00Z",
                    },
                    {
                        "id": "mem-seed-2",
                        "content": "Previously purchased USB-C Studio Hub (ORD-9088) for $149 and Apex Pro Wireless Headphones (ORD-9042).",
                        "context": "order_history",
                        "tags": ["orders"],
                        "timestamp": "2026-12-15T14:22:00Z",
                    },
                ],
                "support-customer-cust-102": [
                    {
                        "id": "mem-seed-3",
                        "content": "Maya Patel received a replacement lid for her Ceramic Espresso Grinder (ORD-9115) on Dec 17.",
                        "context": "resolution",
                        "tags": ["refund_return", "resolved"],
                        "timestamp": "2026-12-17T11:05:00Z",
                    },
                ],
            }
            LOCAL_STORE_PATH.write_text(json.dumps(seed, indent=2), encoding="utf-8")

    def _load_local(self) -> Dict[str, List[Dict[str, Any]]]:
        self._ensure_local_seed()
        try:
            return json.loads(LOCAL_STORE_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _save_local(self, store: Dict[str, List[Dict[str, Any]]]) -> None:
        self._ensure_local_seed()
        LOCAL_STORE_PATH.write_text(json.dumps(store, indent=2), encoding="utf-8")

    async def retain(
        self,
        customer_id: str,
        content: str,
        context: str = "customer_support_interaction",
        tags: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        started = time.perf_counter()
        bank_id = self._bank_id(customer_id)
        tags = tags or ["support"]

        client = self._get_client()
        if client is not None:
            try:
                await client.aretain(
                    bank_id=bank_id,
                    content=content,
                    context=context,
                    tags=tags,
                )
                return {
                    "mode": "live",
                    "bank_id": bank_id,
                    "retained": True,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                }
            except Exception as exc:
                # Fall back to local store so interactions are never lost
                self._retain_local(bank_id, content, context, tags)
                return {
                    "mode": "fallback",
                    "bank_id": bank_id,
                    "retained": True,
                    "error": str(exc),
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                }

        self._retain_local(bank_id, content, context, tags)
        return {
            "mode": "local_fallback",
            "bank_id": bank_id,
            "retained": True,
            "duration_ms": round((time.perf_counter() - started) * 1000, 1),
        }

    def _retain_local(self, bank_id: str, content: str, context: str, tags: List[str]) -> None:
        store = self._load_local()
        store.setdefault(bank_id, []).append(
            {
                "id": f"mem-{int(time.time() * 1000)}",
                "content": content,
                "context": context,
                "tags": tags,
                "timestamp": datetime.utcnow().isoformat() + "Z",
            }
        )
        self._save_local(store)

    async def recall(
        self,
        customer_id: str,
        query: str,
        budget: str = "mid",
        max_tokens: int = 1200,
    ) -> Dict[str, Any]:
        started = time.perf_counter()
        bank_id = self._bank_id(customer_id)

        client = self._get_client()
        if client is not None:
            try:
                res = await client.arecall(
                    bank_id=bank_id,
                    query=query,
                    budget=budget,
                    max_tokens=max_tokens,
                )
                items = self._normalize_recall(res)
                return {
                    "mode": "live",
                    "bank_id": bank_id,
                    "memories": items,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                }
            except Exception as exc:
                items = self._recall_local(bank_id, query)
                return {
                    "mode": "fallback",
                    "bank_id": bank_id,
                    "memories": items,
                    "error": str(exc),
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                }

        items = self._recall_local(bank_id, query)
        return {
            "mode": "local_fallback",
            "bank_id": bank_id,
            "memories": items,
            "duration_ms": round((time.perf_counter() - started) * 1000, 1),
        }

    @staticmethod
    def _normalize_recall(res: Any) -> List[Dict[str, Any]]:
        results = getattr(res, "results", None)
        if results is None and isinstance(res, dict):
            results = res.get("results", [])
        if not results:
            return [{"content": str(res), "score": 1.0, "context": "hindsight"}]
        normalized: List[Dict[str, Any]] = []
        for r in results:
            if isinstance(r, dict):
                normalized.append(
                    {
                        "content": str(r.get("text") or r.get("content") or r),
                        "score": float(r.get("score", 0.85)),
                        "context": str(r.get("context", "memory")),
                        "timestamp": str(r.get("timestamp", "")),
                    }
                )
            else:
                normalized.append(
                    {
                        "content": str(getattr(r, "text", getattr(r, "content", r))),
                        "score": float(getattr(r, "score", 0.85)),
                        "context": str(getattr(r, "context", "memory")),
                        "timestamp": str(getattr(r, "timestamp", "")),
                    }
                )
        return normalized

    def _recall_local(self, bank_id: str, query: str) -> List[Dict[str, Any]]:
        store = self._load_local()
        entries = store.get(bank_id, [])
        if not entries:
            return []
        q_tokens = {t for t in query.lower().split() if len(t) > 2}
        scored: List[Dict[str, Any]] = []
        for entry in entries:
            text = entry.get("content", "").lower()
            overlap = sum(1 for tok in q_tokens if tok in text)
            score = round(min(0.99, 0.35 + (overlap * 0.15)), 2)
            scored.append({**entry, "score": score})
        scored.sort(key=lambda x: (x["score"], x.get("timestamp", "")), reverse=True)
        return scored[:6]

    async def reflect(
        self,
        customer_id: str,
        query: str,
        budget: str = "low",
    ) -> Dict[str, Any]:
        started = time.perf_counter()
        bank_id = self._bank_id(customer_id)

        client = self._get_client()
        if client is not None:
            try:
                res = await client.areflect(bank_id=bank_id, query=query, budget=budget)
                text = getattr(res, "text", None) or (res.get("text") if isinstance(res, dict) else str(res))
                return {
                    "mode": "live",
                    "bank_id": bank_id,
                    "reflection": str(text),
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                }
            except Exception as exc:
                local_items = self._recall_local(bank_id, query)
                return {
                    "mode": "fallback",
                    "bank_id": bank_id,
                    "reflection": self._synthesize_local(customer_id, query, local_items),
                    "error": str(exc),
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                }

        local_items = self._recall_local(bank_id, query)
        return {
            "mode": "local_fallback",
            "bank_id": bank_id,
            "reflection": self._synthesize_local(customer_id, query, local_items),
            "duration_ms": round((time.perf_counter() - started) * 1000, 1),
        }

    @staticmethod
    def _synthesize_local(customer_id: str, query: str, items: List[Dict[str, Any]]) -> str:
        if not items:
            return f"No stored memories yet for {customer_id}. As support conversations happen, Hindsight builds a persistent mental model."
        bullets = "\n".join(f"- {m.get('content', '')}" for m in items[:4])
        return (
            f"Mental-model reflection for '{customer_id}' regarding \"{query}\":\n"
            f"{bullets}\n"
            "Recommendation: Tailor tone to prior history, avoid asking repeated questions, and proactively confirm SLA expectations."
        )

    def list_local_memories(self, customer_id: str) -> List[Dict[str, Any]]:
        store = self._load_local()
        return list(reversed(store.get(self._bank_id(customer_id), [])))


hindsight_service = HindsightMemoryService()
