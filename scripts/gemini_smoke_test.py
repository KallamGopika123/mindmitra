"""Make one harmless Gemini text request using server-side environment config."""

import os
from pathlib import Path
import re
import sys

from dotenv import load_dotenv
from google.genai.errors import APIError
import httpx

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from modules.gemini_services import create_gemini_client


PROMPT = "Explain what an AI language model is in two sentences."


def _safe_provider_message(error, api_key):
    message = getattr(error, "message", None)
    if not isinstance(message, str):
        return ""
    if api_key:
        message = message.replace(api_key, "[REDACTED]")
    message = re.sub(
        r"(?i)(AIza[0-9A-Za-z_-]{20,}|AQ\.[A-Za-z0-9._-]{20,})",
        "[REDACTED]",
        message,
    )
    message = re.sub(
        r"(?i)(api[_ -]?key)\s*[:=]\s*[^,\s]+",
        r"\1=[REDACTED]",
        message,
    )
    return message.strip()[:300]


def main():
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    model = os.environ.get("GEMINI_CHAT_MODEL", "").strip()

    if not api_key:
        print("GEMINI_API_KEY is missing from the environment and local .env.")
        return 1
    if not model:
        print("GEMINI_CHAT_MODEL is missing from the environment and local .env.")
        return 1

    try:
        client = create_gemini_client(api_key)
        response = client.models.generate_content(model=model, contents=PROMPT)
    except APIError as error:
        code = getattr(error, "code", None)
        status = getattr(error, "status", None)
        if isinstance(status, str) and re.fullmatch(r"[A-Z_]{1,32}", status):
            print(f"Provider status: {status}")
        provider_message = _safe_provider_message(error, api_key)
        if provider_message:
            print(f"Provider message: {provider_message}")
        if code in (401, 403):
            print(f"Gemini authorization failed (HTTP {code}); check API access and key validity.")
        elif code == 404:
            print(f"Gemini model was not found or is unavailable to this account (HTTP {code}): {model}")
        elif code == 429:
            print("Gemini quota or rate limit was reached (HTTP 429).")
        elif code in (500, 502, 503, 504):
            print(f"Gemini service is temporarily unavailable (HTTP {code}); no response was received.")
        else:
            status = f"HTTP {code}" if isinstance(code, int) else "provider error"
            print(f"Gemini request failed ({status}).")
        return 1
    except httpx.HTTPError as error:
        print(f"Gemini network request failed ({type(error).__name__}); check connectivity and retry.")
        return 1
    except (OSError, TypeError, ValueError) as error:
        print(f"Gemini client/request setup failed ({type(error).__name__}).")
        return 1

    text = getattr(response, "text", None)
    if not isinstance(text, str) or not text.strip():
        print("Gemini returned no response text.")
        return 1

    print(f"Gemini responded using model {model}:")
    print(text.strip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
