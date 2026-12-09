"""Only file that talks to an LLM provider. Groq-backed report writing for Mid-1."""
from __future__ import annotations

import importlib.util
import logging
import os

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "openai/gpt-oss-20b"
DEFAULT_TEMPERATURE = 0.2
DEFAULT_MAX_TOKENS = 1200
DEFAULT_TIMEOUT_SECONDS = 60.0


def available() -> bool:
    return bool(os.getenv("GROQ_API_KEY")) and importlib.util.find_spec("groq") is not None


def _model() -> str:
    return (os.getenv("FINSIGHT_GROQ_MODEL") or DEFAULT_MODEL).strip() or DEFAULT_MODEL


def _temperature() -> float:
    raw = os.getenv("FINSIGHT_GROQ_TEMPERATURE")
    try:
        return float(raw) if raw not in (None, "") else DEFAULT_TEMPERATURE
    except ValueError:
        return DEFAULT_TEMPERATURE


def _timeout() -> float:
    raw = os.getenv("FINSIGHT_GROQ_TIMEOUT")
    try:
        return float(raw) if raw not in (None, "") else DEFAULT_TIMEOUT_SECONDS
    except ValueError:
        return DEFAULT_TIMEOUT_SECONDS


def complete(system: str, user: str, max_tokens: int = DEFAULT_MAX_TOKENS) -> str:
    from groq import Groq

    client = Groq(api_key=os.environ["GROQ_API_KEY"], timeout=_timeout())
    response = client.chat.completions.create(
        model=_model(),
        temperature=_temperature(),
        max_tokens=max_tokens,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    )
    choice = (response.choices or [None])[0]
    if choice is None or choice.message is None or not choice.message.content:
        raise RuntimeError("Groq returned an empty completion")
    return str(choice.message.content).strip()
