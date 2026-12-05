"""Only file that talks to an LLM provider. Swap the body of complete() for Gemini/Groq/etc."""
import importlib.util
import os


def available() -> bool:
    return bool(os.getenv("ANTHROPIC_API_KEY")) and importlib.util.find_spec("anthropic") is not None


def complete(system: str, user: str, max_tokens: int = 1200) -> str:
    import anthropic
    client = anthropic.Anthropic()
    msg = client.messages.create(model=os.getenv("FINSIGHT_MODEL", "claude-sonnet-5-5"),
                                 max_tokens=max_tokens, system=system,
                                 messages=[{"role": "user", "content": user}])
    return "".join(b.text for b in msg.content if b.type == "text")
