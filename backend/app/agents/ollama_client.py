"""Optional local LLM connection through Ollama.

All functions return None when Ollama is disabled or unreachable, so the
inventory application keeps working without AI.
"""

import logging

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


def is_enabled() -> bool:
    return settings.ollama_enabled


def generate(prompt: str, system: str | None = None) -> str | None:
    """Return model text, or None if disabled/unavailable."""
    if not settings.ollama_enabled:
        return None

    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    try:
        response = httpx.post(
            f"{settings.ollama_base_url.rstrip('/')}/api/chat",
            json={
                "model": settings.ollama_model,
                "messages": messages,
                "stream": False,
                # qwen3 supports reasoning; disable it for short factual answers.
                "think": False,
                "options": {
                    "num_predict": 256,
                    "temperature": 0.2,
                },
            },
            timeout=settings.ollama_timeout_seconds,
        )
        response.raise_for_status()
        data = response.json()
        content = (data.get("message") or {}).get("content")
        return content.strip() if isinstance(content, str) and content.strip() else None
    except Exception as exc:  # noqa: BLE001 - AI must never break core requests
        logger.warning("Ollama request failed: %s", exc)
        return None
