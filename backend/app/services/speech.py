import base64
import logging
from typing import Any
import httpx

from app.config import get_settings

logger = logging.getLogger("agriconnect.speech")
settings = get_settings()

BHASHINI_SUPPORTED_LANGS = {
    "as", "bn", "brx", "doi", "en", "gu", "hi", "kn", "ks", "kok",
    "mai", "ml", "mni", "mr", "ne", "or", "pa", "sa", "sat", "sd", "ta", "te", "ur",
}


async def transcribe_audio(audio_bytes: bytes, language: str = "en", filename: str = "audio.webm") -> dict[str, Any]:
    """Bhashini / Whisper backend adapter with graceful Web Speech fallback indicator."""
    if settings.BHASHINI_USER_ID and settings.BHASHINI_API_KEY and settings.BHASHINI_PIPELINE_ID:
        try:
            b64 = base64.b64encode(audio_bytes).decode("ascii")
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    "https://dhruva-api.bhashini.gov.in/services/inference/pipeline",
                    headers={"Authorization": settings.BHASHINI_API_KEY, "userID": settings.BHASHINI_USER_ID},
                    json={
                        "pipelineTasks": [{"taskType": "asr", "config": {"language": {"sourceLanguage": language}}}],
                        "inputData": {"audio": [{"audioContent": b64}]},
                    },
                )
                if resp.status_code == 200:
                    data = resp.json()
                    text = data["pipelineResponse"][0]["output"][0]["source"]
                    return {"provider": "bhashini", "language": language, "transcript": text}
        except Exception as exc:
            logger.warning("Bhashini ASR fallback: %s", exc)

    if settings.WHISPER_API_KEY:
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(
                    "https://api.openai.com/v1/audio/transcriptions",
                    headers={"Authorization": f"Bearer {settings.WHISPER_API_KEY}"},
                    files={"file": (filename, audio_bytes)},
                    data={"model": "whisper-1", "language": language[:2]},
                )
                if resp.status_code == 200:
                    return {"provider": "whisper", "language": language, "transcript": resp.json().get("text", "")}
        except Exception as exc:
            logger.warning("Whisper ASR fallback: %s", exc)

    return {
        "provider": "web_speech_fallback",
        "language": language,
        "transcript": "",
        "message": "Server STT API keys not configured; using browser Web Speech API.",
    }
