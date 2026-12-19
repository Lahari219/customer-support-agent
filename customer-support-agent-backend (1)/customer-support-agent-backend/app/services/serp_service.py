"""SerpAPI integration for live troubleshooting, carrier alerts, and policy search."""

import asyncio
import time
from typing import Any, Dict, List

from app.config import get_settings

try:
    import serpapi
except ImportError:  # pragma: no cover
    serpapi = None


class SerpSearchService:
    """Real-time web search service powered by the official `serpapi` Python SDK."""

    def __init__(self) -> None:
        self.settings = get_settings()

    async def search(self, query: str, num_results: int = 5) -> Dict[str, Any]:
        started = time.perf_counter()

        if self.settings.has_serpapi and serpapi is not None:
            try:
                raw = await asyncio.to_thread(self._execute_serpapi, query, num_results)
                items = self._normalize_results(raw, num_results)
                return {
                    "provider": "serpapi",
                    "mode": "live",
                    "query": query,
                    "results": items,
                    "answer_box": self._extract_answer_box(raw),
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                }
            except Exception as exc:
                return {
                    "provider": "serpapi",
                    "mode": "fallback",
                    "error": str(exc),
                    "query": query,
                    "results": self._demo_results(query, num_results),
                    "answer_box": None,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                }

        return {
            "provider": "serpapi",
            "mode": "demo",
            "query": query,
            "results": self._demo_results(query, num_results),
            "answer_box": (
                "Configure SERPAPI_KEY in backend/.env to enable live Google/support search results."
            ),
            "duration_ms": round((time.perf_counter() - started) * 1000, 1),
        }

    def _execute_serpapi(self, query: str, num_results: int) -> Dict[str, Any]:
        client = serpapi.Client(api_key=self.settings.serpapi_key)
        response = client.search(
            engine="google",
            q=query,
            num=num_results,
            hl="en",
            gl="us",
        )
        return dict(response) if hasattr(response, "items") else response.as_dict()

    @staticmethod
    def _normalize_results(raw: Dict[str, Any], limit: int) -> List[Dict[str, str]]:
        organic = raw.get("organic_results", [])[:limit]
        results: List[Dict[str, str]] = []
        for entry in organic:
            results.append(
                {
                    "title": str(entry.get("title", "Untitled result")),
                    "url": str(entry.get("link", "")),
                    "snippet": str(entry.get("snippet", "")),
                    "source": str(entry.get("source", entry.get("displayed_link", "web"))),
                }
            )
        return results

    @staticmethod
    def _extract_answer_box(raw: Dict[str, Any]) -> str | None:
        box = raw.get("answer_box") or {}
        if isinstance(box, dict):
            return box.get("answer") or box.get("snippet") or None
        return None

    @staticmethod
    def _demo_results(query: str, limit: int) -> List[Dict[str, str]]:
        q_lower = query.lower()
        if any(k in q_lower for k in ("fedex", "delay", "tracking", "shipment", "memphis")):
            items = [
                {
                    "title": "FedEx Service Alerts — Weather & Sorting Hub Updates",
                    "url": "https://www.fedex.com/en-us/service-alerts.html",
                    "snippet": "Regional weather events at major sorting hubs may add 24-48 hours to Priority and Ground transit times.",
                    "source": "fedex.com",
                },
                {
                    "title": "How to Request a Shipping Delay Refund or Fee Credit",
                    "url": "https://support.example.com/policies/shipping-delays",
                    "snippet": "Orders delayed over 48 hours past promised ETA qualify for shipping fee refunds or $15 goodwill credit.",
                    "source": "support.example.com",
                },
            ]
        elif any(k in q_lower for k in ("bluetooth", "headphones", "pair", "firmware")):
            items = [
                {
                    "title": "Apex Pro Wireless Headphones — Bluetooth Reset & Pairing Guide",
                    "url": "https://support.example.com/manuals/apex-pro-reset",
                    "snippet": "Hold Power + Volume Up for 8 seconds until the LED flashes amber/blue to clear stale pairings after firmware updates.",
                    "source": "support.example.com",
                },
                {
                    "title": "Firmware v2.4 Known Issue: Multipoint Reconnect Fix",
                    "url": "https://support.example.com/releases/apex-pro-v24",
                    "snippet": "Forget the device from OS Bluetooth settings, power cycle for 15 seconds, and re-pair via the companion app.",
                    "source": "support.example.com",
                },
            ]
        else:
            items = [
                {
                    "title": f"Support Knowledge Result for '{query}'",
                    "url": "https://support.example.com/help-center",
                    "snippet": "Demo SerpAPI result. Add SERPAPI_KEY to .env for live web answers, carrier notices, and product docs.",
                    "source": "support.example.com",
                },
                {
                    "title": "30-Day Returns, Exchanges & Instant Refund Policy",
                    "url": "https://support.example.com/policies/returns",
                    "snippet": "Eligible items under $100 receive automated instant refund approval; higher values route to billing review.",
                    "source": "support.example.com",
                },
            ]
        return items[:limit]


serp_service = SerpSearchService()
