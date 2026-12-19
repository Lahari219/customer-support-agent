"""ElevenLabs API ("Labs API") integration for Speech-to-Text and Text-to-Speech."""

import asyncio
import base64
import io
from typing import Any, Dict, List, Optional

from app.config import get_settings

try:
    from elevenlabs.client import ElevenLabs
except ImportError:  # pragma: no cover
    ElevenLabs = None


DEFAULT_VOICES: List[Dict[str, str]] = [
    {"id": "JBFqnCBsd6RMkjVDRZzb", "name": "George", "style": "Warm, calm support lead"},
    {"id": "EXAVITQu4vr4xnSDxMaL", "name": "Sarah", "style": "Friendly, empathetic specialist"},
    {"id": "TX3LPaxmHKxFdv7VOQHJ", "name": "Liam", "style": "Clear, concise technical agent"},
    {"id": "21m00Tcm4TlvDq8ikWAM", "name": "Rachel", "style": "Professional, reassuring tone"},
]


class ElevenLabsService:
    """Wrapper around ElevenLabs official SDK for TTS and STT."""

    def __init__(self) -> None:
        self.settings = get_settings()

    def _client(self):
        if not self.settings.has_elevenlabs or ElevenLabs is None:
            return None
        return ElevenLabs(api_key=self.settings.elevenlabs_api_key)

    def list_voices(self) -> Dict[str, Any]:
        return {
            "mode": "live" if (self.settings.has_elevenlabs and ElevenLabs is not None) else "demo",
            "default_voice_id": self.settings.elevenlabs_voice_id,
            "tts_model": self.settings.elevenlabs_tts_model,
            "stt_model": self.settings.elevenlabs_stt_model,
            "voices": DEFAULT_VOICES,
        }

    async def text_to_speech(self, text: str, voice_id: Optional[str] = None) -> Dict[str, Any]:
        selected_voice = voice_id or self.settings.elevenlabs_voice_id
        client = self._client()
        if client is None:
            return {
                "mode": "demo",
                "audio_base64": None,
                "mime_type": None,
                "voice_id": selected_voice,
                "message": "ELEVENLABS_API_KEY not set — browser Web Speech fallback can be used.",
            }

        def _run_tts() -> bytes:
            audio_stream = client.text_to_speech.convert(
                text=text,
                voice_id=selected_voice,
                model_id=self.settings.elevenlabs_tts_model,
                output_format="mp3_44100_128",
            )
            return b"".join(chunk for chunk in audio_stream if chunk)

        try:
            audio_bytes = await asyncio.to_thread(_run_tts)
            return {
                "mode": "live",
                "audio_base64": base64.b64encode(audio_bytes).decode("utf-8"),
                "mime_type": "audio/mpeg",
                "voice_id": selected_voice,
            }
        except Exception as exc:
            return {
                "mode": "fallback",
                "audio_base64": None,
                "mime_type": None,
                "voice_id": selected_voice,
                "error": str(exc),
            }

    async def speech_to_text(self, audio_bytes: bytes, filename: str = "voice.webm") -> Dict[str, Any]:
        client = self._client()
        if client is None:
            return {
                "mode": "demo",
                "text": "",
                "message": "Configure ELEVENLABS_API_KEY in backend/.env to enable ElevenLabs Scribe STT.",
            }

        def _run_stt() -> str:
            buf = io.BytesIO(audio_bytes)
            buf.name = filename
            transcription = client.speech_to_text.convert(
                file=buf,
                model_id=self.settings.elevenlabs_stt_model,
                tag_audio_events=True,
            )
            return getattr(transcription, "text", str(transcription))

        try:
            transcript = await asyncio.to_thread(_run_stt)
            return {
                "mode": "live",
                "text": transcript.strip(),
                "model": self.settings.elevenlabs_stt_model,
            }
        except Exception as exc:
            return {
                "mode": "fallback",
                "text": "",
                "error": str(exc),
            }


elevenlabs_service = ElevenLabsService()
