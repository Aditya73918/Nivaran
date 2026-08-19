"""
The ONLY file that talks to the LLM API. Swap providers/models by editing
just this file — every other module calls `ask_llm(system, user)` and
doesn't know or care which provider is behind it.

Currently wired to Gemini via the google-genai SDK.
"""

import time

from google import genai
from google.genai import types
from google.genai import errors as genai_errors

from src import config

_client = None

# Gemini's free tier occasionally returns 503 (server overloaded) during
# high-traffic periods. Retry a few times with a short backoff before
# giving up — this keeps a transient blip from crashing a live demo.
MAX_RETRIES = 3
RETRY_DELAY_SECONDS = 4


def _get_client():
    global _client
    if _client is None:
        _client = genai.Client(api_key=config.GEMINI_API_KEY)
    return _client


def ask_llm(system_prompt: str, user_prompt: str, max_tokens: int = None) -> str:
    """Single-turn call. Returns plain text response.

    Retries on transient server errors (503) up to MAX_RETRIES times.
    If every attempt fails, returns a friendly message instead of raising,
    so the Streamlit app doesn't crash mid-demo.
    """
    client = _get_client()

    last_error = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = client.models.generate_content(
                model=config.LLM_MODEL,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    max_output_tokens=max_tokens or config.LLM_MAX_TOKENS,
                ),
            )
            return response.text or ""
        except genai_errors.ServerError as e:
            last_error = e
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY_SECONDS * attempt)  # backoff: 4s, 8s
                continue
        except genai_errors.ClientError as e:
            # Bad request / auth / quota issues won't fix themselves on retry.
            return f"⚠️ Gemini API error (not retryable): {e}"

    return (
        "⚠️ Gemini's servers are currently overloaded (503) and didn't "
        "respond after several retries. This is usually temporary — "
        "please wait a moment and try asking again."
    )
