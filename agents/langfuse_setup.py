"""
Langfuse tracing setup. If LANGFUSE_PUBLIC_KEY/SECRET_KEY aren't in .env,
this returns an empty callback list and the pipeline runs exactly as before -
tracing is observability, never a functional dependency.
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

_handler = None
_checked = False


def get_langfuse_callbacks() -> list:
    global _handler, _checked
    if _checked:
        return [_handler] if _handler else []
    _checked = True

    if not (os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY")):
        print("[langfuse] keys not set in .env - tracing disabled, pipeline runs normally.")
        return []

    try:
        from langfuse.langchain import CallbackHandler
        _handler = CallbackHandler()
        print("[langfuse] tracing enabled")
        return [_handler]
    except Exception as e:
        print(f"[langfuse] failed to initialize ({e}) - tracing disabled, pipeline runs normally.")
        return []