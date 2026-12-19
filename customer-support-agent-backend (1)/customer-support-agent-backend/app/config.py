"""Application configuration loaded via Pydantic Settings."""

from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Customer Support Agent API"
    app_env: str = "development"
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    # LLM (Groq) — updated from deprecated llama-3.3-70b-versatile (shut down Aug 16, 2026)
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"

    # SerpAPI
    serpapi_key: str = ""

    # ElevenLabs ("Labs API")
    elevenlabs_api_key: str = ""
    elevenlabs_voice_id: str = "JBFqnCBsd6RMkjVDRZzb"
    elevenlabs_tts_model: str = "eleven_multilingual_v2"
    elevenlabs_stt_model: str = "scribe_v2"

    # Hindsight Memory
    hindsight_base_url: str = "http://localhost:8888"
    hindsight_api_key: str = ""
    hindsight_enabled: bool = True

    # Database
    database_url: str = "sqlite:///./support_agent.db"

    # Guardrails
    auto_refund_max_usd: float = 100.0
    escalation_frustration_threshold: float = 0.78
    max_agent_steps: int = 6

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def has_groq(self) -> bool:
        return bool(self.groq_api_key and not self.groq_api_key.startswith("your_"))

    @property
    def has_serpapi(self) -> bool:
        return bool(self.serpapi_key and not self.serpapi_key.startswith("your_"))

    @property
    def has_elevenlabs(self) -> bool:
        return bool(self.elevenlabs_api_key and not self.elevenlabs_api_key.startswith("your_"))


@lru_cache
def get_settings() -> Settings:
    return Settings()
