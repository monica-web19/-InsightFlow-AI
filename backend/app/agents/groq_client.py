"""Groq LLM client wrapper with structured error, rate-limit, and JSON validation recovery."""

import json
import logging
import re
import time
from typing import Any
from groq import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    Groq,
    RateLimitError,
)

from app.config import get_settings

logger = logging.getLogger(__name__)


class GroqServiceError(Exception):
    """Base exception for Groq integration failures."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class GroqNotConfiguredError(GroqServiceError):
    def __init__(self) -> None:
        super().__init__(
            "GROQ_API_KEY is not configured. Add a valid GROQ_API_KEY to your .env file to run the AI Analyst.",
            status_code=503,
        )


class GroqRateLimitError(GroqServiceError):
    def __init__(self, detail: str = "") -> None:
        msg = "Groq API rate limit reached. Please wait a few seconds and try again."
        if detail:
            msg = f"{msg} ({detail})"
        super().__init__(msg, status_code=429)


def _extract_json_object(raw: str) -> dict[str, Any]:
    """Extract and parse a JSON object from raw LLM output, handling code fences or surrounding text."""
    text = (raw or "").strip()
    if not text:
        raise ValueError("Empty response from LLM")

    # Strip ```json ... ``` fences if present
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL | re.IGNORECASE)
    if fenced:
        text = fenced.group(1).strip()

    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # Balanced-brace scan for the first valid JSON object
    start = text.find("{")
    if start != -1:
        depth = 0
        in_str = False
        escape = False
        for i in range(start, len(text)):
            ch = text[i]
            if escape:
                escape = False
                continue
            if ch == "\\" and in_str:
                escape = True
                continue
            if ch == '"':
                in_str = not in_str
                continue
            if not in_str:
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        candidate = text[start : i + 1]
                        parsed = json.loads(candidate)
                        if isinstance(parsed, dict):
                            return parsed
                        break

    raise ValueError("Could not parse a valid JSON object from model output.")


class GroqClientWrapper:
    """Thin, safe wrapper around the official Groq Python SDK."""

    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def is_configured(self) -> bool:
        return self.settings.is_groq_configured

    def _get_client(self) -> Groq:
        if not self.is_configured:
            raise GroqNotConfiguredError()
        return Groq(api_key=self.settings.groq_api_key.strip(), timeout=45.0, max_retries=0)

    def complete(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.1,
        json_mode: bool = False,
        max_tokens: int = 2048,
    ) -> str:
        """Invoke Groq chat completions API with bounded exponential backoff for transient errors."""
        client = self._get_client()
        kwargs: dict[str, Any] = {
            "model": self.settings.groq_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        max_attempts = 3
        base_delay = 0.8
        for attempt in range(1, max_attempts + 1):
            try:
                response = client.chat.completions.create(**kwargs)
                content = response.choices[0].message.content or ""
                return content.strip()
            except AuthenticationError as exc:
                raise GroqServiceError(
                    "Groq API authentication failed. Please verify GROQ_API_KEY in your environment.",
                    status_code=502,
                ) from exc
            except BadRequestError as exc:
                raise GroqServiceError(f"Groq request error: {exc}", status_code=400) from exc
            except RateLimitError as exc:
                if attempt < max_attempts:
                    delay = min(4.0, base_delay * (2 ** (attempt - 1)))
                    logger.warning("Groq rate limit (429) on attempt %d/%d; retrying in %.1fs.", attempt, max_attempts, delay)
                    time.sleep(delay)
                    continue
                raise GroqRateLimitError(str(exc)) from exc
            except APITimeoutError as exc:
                if attempt < max_attempts:
                    delay = min(4.0, base_delay * (2 ** (attempt - 1)))
                    logger.warning("Groq timeout on attempt %d/%d; retrying in %.1fs.", attempt, max_attempts, delay)
                    time.sleep(delay)
                    continue
                raise GroqServiceError("Groq API request timed out. Please try again.", status_code=504) from exc
            except APIConnectionError as exc:
                if attempt < max_attempts:
                    delay = min(4.0, base_delay * (2 ** (attempt - 1)))
                    logger.warning("Groq connection error on attempt %d/%d; retrying in %.1fs.", attempt, max_attempts, delay)
                    time.sleep(delay)
                    continue
                raise GroqServiceError("Unable to reach Groq API. Check network connectivity.", status_code=503) from exc
            except APIError as exc:
                status_code = getattr(exc, "status_code", None)
                if attempt < max_attempts and (status_code is None or int(status_code) >= 500):
                    delay = min(4.0, base_delay * (2 ** (attempt - 1)))
                    logger.warning("Groq server error (%s) on attempt %d/%d; retrying in %.1fs.", status_code, attempt, max_attempts, delay)
                    time.sleep(delay)
                    continue
                raise GroqServiceError(f"Groq API error: {exc}", status_code=502) from exc

    def complete_json(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.05,
        max_tokens: int = 1600,
    ) -> dict[str, Any]:
        """Invoke Groq expecting a JSON object, recovering cleanly from json_validate_failed 400 errors."""
        # Ensure 'json' appears in system/user prompt as required by Groq json_object mode
        prepared = list(messages)
        if prepared and "json" not in prepared[0].get("content", "").lower():
            prepared[0] = {
                "role": prepared[0]["role"],
                "content": prepared[0]["content"] + "\nRespond strictly with a valid JSON object.",
            }

        try:
            raw = self.complete(messages=prepared, temperature=temperature, json_mode=True, max_tokens=max_tokens)
            return _extract_json_object(raw)
        except GroqServiceError as exc:
            err_lower = exc.message.lower()
            if exc.status_code == 400 or "json_validate_failed" in err_lower or "failed to generate json" in err_lower:
                logger.warning("Groq json_validate_failed encountered; retrying with text-mode JSON extraction.")
                retry_msgs = list(prepared) + [
                    {
                        "role": "system",
                        "content": "IMPORTANT: Output ONLY a single raw valid JSON object starting with { and ending with }. No prose, no markdown.",
                    }
                ]
                raw_fallback = self.complete(
                    messages=retry_msgs,
                    temperature=0.0,
                    json_mode=False,
                    max_tokens=max_tokens,
                )
                try:
                    return _extract_json_object(raw_fallback)
                except ValueError as parse_exc:
                    raise GroqServiceError(
                        "AI model returned invalid structured JSON. Please retry your request.",
                        status_code=502,
                    ) from parse_exc
            raise
        except ValueError as exc:
            raise GroqServiceError(
                "AI model returned malformed JSON during agent reasoning.",
                status_code=502,
            ) from exc
