"""Groq LLM client for FinSight report writing (config isolated from writer logic).

Reads credentials and generation settings from environment variables only.
Never logs or returns the API key.
"""
from __future__ import annotations

import importlib.util
import logging
import os
from typing import Any

logger = logging.getLogger(__name__)

# Default must match a model currently available on the configured Groq account.
DEFAULT_MODEL = "openai/gpt-oss-20b"
FALLBACK_MODELS = (
    "openai/gpt-oss-20b",
    "qwen/qwen3.8-27b",
    "openai/gpt-oss-120b",
)
DEFAULT_TEMPERATURE = 0.2
DEFAULT_MAX_TOKENS = 3500
DEFAULT_TIMEOUT_SECONDS = 90.0


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def groq_configured() -> bool:
    """True when GROQ_API_KEY is set and the groq package is importable."""
    return bool(os.getenv("GROQ_API_KEY")) and importlib.util.find_spec("groq") is not None


def llm_available() -> bool:
    """Public availability check used by Mid-2 writer and APIs."""
    return groq_configured()


def model_name() -> str:
    return (os.getenv("FINSIGHT_GROQ_MODEL") or DEFAULT_MODEL).strip() or DEFAULT_MODEL


def temperature() -> float:
    return _env_float("FINSIGHT_GROQ_TEMPERATURE", DEFAULT_TEMPERATURE)


def max_tokens(default: int = DEFAULT_MAX_TOKENS) -> int:
    return _env_int("FINSIGHT_GROQ_MAX_TOKENS", default)


def timeout_seconds() -> float:
    return _env_float("FINSIGHT_GROQ_TIMEOUT", DEFAULT_TIMEOUT_SECONDS)


def complete(
    system: str,
    user: str,
    *,
    max_tokens_override: int | None = None,
) -> str:
    """Call Groq chat completions. Raises on API/rate-limit/timeout failures."""
    from groq import Groq

    client = Groq(
        api_key=os.environ["GROQ_API_KEY"],
        timeout=timeout_seconds(),
    )
    tokens = max_tokens_override if max_tokens_override is not None else max_tokens()
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]
    preferred = model_name()
    candidates: list[str] = []
    for name in (preferred, *FALLBACK_MODELS):
        if name and name not in candidates:
            candidates.append(name)

    last_error: Exception | None = None
    for model in candidates:
        try:
            response = client.chat.completions.create(
                model=model,
                temperature=temperature(),
                max_tokens=tokens,
                messages=messages,
            )
        except Exception as exc:  # noqa: BLE001 — try next model on 404/access errors
            last_error = exc
            msg = str(exc).lower()
            if "model_not_found" in msg or "does not exist" in msg or "do not have access" in msg:
                logger.warning("Groq model unavailable (%s); trying fallback", model)
                continue
            raise
        choice = (response.choices or [None])[0]
        if choice is None or choice.message is None or not choice.message.content:
            last_error = RuntimeError(f"Groq returned an empty completion for model {model}")
            continue
        if model != preferred:
            logger.info("Groq completion used fallback model %s", model)
        return str(choice.message.content).strip()
    if last_error is not None:
        raise last_error
    raise RuntimeError("Groq returned an empty completion")


def describe_availability() -> dict[str, Any]:
    """Safe status payload for APIs (no secrets)."""
    package_ok = importlib.util.find_spec("groq") is not None
    key_ok = bool(os.getenv("GROQ_API_KEY"))
    return {
        "provider": "groq",
        "llm_available": bool(key_ok and package_ok),
        "package_installed": package_ok,
        "api_key_configured": key_ok,
        "model": model_name() if (key_ok and package_ok) else None,
        "default_writer": "ai_groq" if (key_ok and package_ok) else "template",
    }
