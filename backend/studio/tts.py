from __future__ import annotations

import os
from pathlib import Path
from typing import Protocol, runtime_checkable

import httpx


@runtime_checkable
class TTSProvider(Protocol):
    def synthesize(self, text: str, voice: str, out_path: str) -> str:
        ...


class ElevenLabsProvider:
    """ElevenLabs TTS provider behind a small, replaceable Protocol."""

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.getenv("ELEVENLABS_API_KEY")
        self.model_id = os.getenv("ELEVENLABS_MODEL_ID", "eleven_multilingual_v2")

    def synthesize(self, text: str, voice: str, out_path: str) -> str:
        if not self.api_key:
            raise RuntimeError(
                "ELEVENLABS_API_KEY is required. Create a free ElevenLabs API key "
                "and put it in backend/.env."
            )

        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        response = httpx.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
            params={"output_format": "mp3_44100_128"},
            headers={"xi-api-key": self.api_key, "Content-Type": "application/json"},
            json={"text": text, "model_id": self.model_id},
            timeout=120,
        )
        if response.status_code >= 400:
            raise RuntimeError(
                f"ElevenLabs TTS failed ({response.status_code}): {response.text[:500]}"
            )
        Path(out_path).write_bytes(response.content)
        return out_path


def get_default_provider() -> TTSProvider:
    if os.getenv("TTS_PROVIDER", "elevenlabs").lower() != "elevenlabs":
        raise ValueError("The submission requires ElevenLabs as the TTS provider.")
    return ElevenLabsProvider()


def voice_for_speaker(speaker: str) -> str:
    env_name = f"ELEVENLABS_VOICE_{speaker.upper().replace(' ', '_')}"
    if os.getenv(env_name):
        return os.environ[env_name]

    defaults = {
        "Host": os.getenv("ELEVENLABS_HOST_VOICE_ID", "JBFqnCBsd6RMkjVDRZzb"),
        "Guest": os.getenv("ELEVENLABS_GUEST_VOICE_ID", "21m00Tcm4TlvDq8ikWAM"),
        "Narrator": os.getenv("ELEVENLABS_NARRATOR_VOICE_ID", "JBFqnCBsd6RMkjVDRZzb"),
    }
    return defaults.get(speaker, defaults["Narrator"])
