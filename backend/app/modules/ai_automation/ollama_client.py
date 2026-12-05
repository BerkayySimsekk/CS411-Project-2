import json
import logging
import os
from http.client import HTTPException
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


logger = logging.getLogger(__name__)


class OllamaError(RuntimeError):
    """Ollama could not return a usable reply."""


def generate_reply(messages: list[dict[str, str]], *, json_output: bool = False) -> str:
    base_url = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    model = os.getenv("OLLAMA_MODEL", "qwen3.5:9b")

    payload = {
        "model": model,
        "messages": messages,
        "think": False,
        "stream": False,
    }
    if json_output:
        payload["format"] = "json"
    started_at = monotonic()
    http_status = None
    try:
        request = Request(
            f"{base_url.rstrip('/')}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=60) as response:
            http_status = response.status
            result = json.load(response)

        answer = result["message"]["content"]
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("Ollama returned an empty or invalid reply.")
    except (OSError, HTTPException, ValueError, KeyError, TypeError) as exc:
        if isinstance(exc, HTTPError):
            http_status = exc.code
        cause = exc.reason if isinstance(exc, URLError) else None
        logger.warning(
            "Ollama chat failed exception_type=%s cause_type=%s http_status=%s elapsed_ms=%.0f",
            type(exc).__name__,
            type(cause).__name__ if isinstance(cause, BaseException) else None,
            http_status,
            (monotonic() - started_at) * 1000,
        )
        raise OllamaError("Could not get a reply from Ollama.") from exc

    return answer.strip()
