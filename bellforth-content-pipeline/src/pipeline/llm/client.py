"""Anthropic LLM client wrapper.

Centralizes every call to the Anthropic API behind one class so retry,
timeout, JSON-mode prompting, and Pydantic validation logic lives in one
place. Set ``mock=True`` (or leave ``ANTHROPIC_API_KEY`` unset) to run
against canned responses instead of the real API -- this is what the test
suite uses so no network calls or API keys are needed to run `pytest`.

Supports both text-only prompts and vision prompts (image + text) via the
same retry/JSON-validation machinery -- see :meth:`complete_with_images` /
:meth:`complete_json_with_images` and :class:`ImageInput`.
"""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, TypeVar

import structlog
from pydantic import BaseModel, ValidationError
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from pipeline.config import settings

logger = structlog.get_logger(__name__)

T = TypeVar("T", bound=BaseModel)

_JSON_REMINDER = (
    "\n\nReturn ONLY valid JSON matching the requested schema. "
    "No markdown code fences, no commentary, no leading/trailing text."
)
_JSON_RETRY_SUFFIX = (
    "\n\nYour previous response was not valid JSON. Return ONLY the JSON object, nothing else."
)


class LLMError(RuntimeError):
    """Raised when the LLM call fails or its output can't be validated."""


class RetryableLLMError(LLMError):
    """A transient failure (timeout, rate limit, 5xx) worth retrying."""


@dataclass
class ImageInput:
    """A single image to attach to a vision call, ready for the Anthropic API."""

    media_type: str  # e.g. "image/png", "image/jpeg"
    data_base64: str

    @classmethod
    def from_file(cls, path: Path, media_type: str) -> "ImageInput":
        """Read an image file from disk and base64-encode it."""
        raw = path.read_bytes()
        return cls(media_type=media_type, data_base64=base64.b64encode(raw).decode("ascii"))

    def to_content_block(self) -> dict[str, Any]:
        return {
            "type": "image",
            "source": {"type": "base64", "media_type": self.media_type, "data": self.data_base64},
        }


class LLMClient:
    """Thin wrapper around the Anthropic SDK with retry + strict-JSON validation.

    Parameters
    ----------
    mock:
        If ``True``, every ``complete*`` method returns pre-registered
        canned responses instead of calling the API. Useful for tests and
        offline development. Defaults to ``True`` when no API key is
        configured, so the app degrades gracefully rather than crashing at
        import time.
    mock_responses:
        Optional queue of canned text responses consumed in order (FIFO).
        If exhausted, a generic empty-JSON-object response is returned.
    """

    def __init__(
        self,
        model: str | None = None,
        mock: bool | None = None,
        mock_responses: list[str] | None = None,
    ) -> None:
        self.model = model or settings.anthropic_model
        self.mock = mock if mock is not None else not bool(settings.anthropic_api_key)
        self._mock_responses: list[str] = list(mock_responses or [])
        self._client = None if self.mock else self._build_client()

    def _build_client(self):
        import anthropic

        return anthropic.Anthropic(
            api_key=settings.anthropic_api_key,
            timeout=settings.anthropic_timeout_seconds,
        )

    def queue_mock_response(self, text: str) -> None:
        """Append a canned response to be returned by the next call."""
        self._mock_responses.append(text)

    def complete(
        self,
        system: str,
        user: str,
        max_tokens: int = 4096,
        temperature: float = 0.4,
    ) -> str:
        """Send a single-turn text prompt and return the raw text response."""
        return self._complete_blocks(
            system=system,
            content=[{"type": "text", "text": user}],
            max_tokens=max_tokens,
            temperature=temperature,
        )

    def complete_with_images(
        self,
        system: str,
        user: str,
        images: list[ImageInput],
        max_tokens: int = 4096,
        temperature: float = 0.4,
    ) -> str:
        """Send a vision prompt (one or more images + text) and return the raw text response.

        Images are placed before the text block, per Anthropic's recommendation
        for multi-image / image+text prompts.
        """
        content: list[dict[str, Any]] = [img.to_content_block() for img in images]
        content.append({"type": "text", "text": user})
        return self._complete_blocks(
            system=system, content=content, max_tokens=max_tokens, temperature=temperature
        )

    @retry(
        retry=retry_if_exception_type(RetryableLLMError),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        reraise=True,
    )
    def _complete_blocks(
        self,
        system: str,
        content: list[dict[str, Any]],
        max_tokens: int,
        temperature: float,
    ) -> str:
        """Core call shared by text-only and vision prompts. Retries on transient errors."""
        if self.mock:
            return self._mock_complete()

        try:
            response = self._client.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                temperature=temperature,
                system=system,
                messages=[{"role": "user", "content": content}],
            )
        except Exception as exc:  # noqa: BLE001 - re-raised as our own error types
            if self._is_retryable(exc):
                logger.warning("llm_call_retryable_error", error=str(exc))
                raise RetryableLLMError(str(exc)) from exc
            logger.error("llm_call_failed", error=str(exc))
            raise LLMError(str(exc)) from exc

        return "".join(
            block.text for block in response.content if getattr(block, "type", None) == "text"
        )

    def complete_json(
        self,
        system: str,
        user: str,
        schema: type[T],
        max_tokens: int = 4096,
        temperature: float = 0.2,
    ) -> T:
        """Prompt the LLM for strict JSON and validate it against a Pydantic model.

        On the first parse/validation failure, retries once with an
        explicit "return valid JSON only" reminder appended to the prompt.
        Raises :class:`LLMError` if the second attempt also fails.
        """
        sender = lambda u: self.complete(  # noqa: E731
            system=system, user=u, max_tokens=max_tokens, temperature=temperature
        )
        return self._complete_json_core(sender, user, schema)

    def complete_json_with_images(
        self,
        system: str,
        user: str,
        images: list[ImageInput],
        schema: type[T],
        max_tokens: int = 4096,
        temperature: float = 0.2,
    ) -> T:
        """Same as :meth:`complete_json`, but for a vision prompt (image + text)."""
        sender = lambda u: self.complete_with_images(  # noqa: E731
            system=system, user=u, images=images, max_tokens=max_tokens, temperature=temperature
        )
        return self._complete_json_core(sender, user, schema)

    def _complete_json_core(self, send: Callable[[str], str], user: str, schema: type[T]) -> T:
        raw = send(user + _JSON_REMINDER)
        parsed = self._try_parse(raw, schema)
        if parsed is not None:
            return parsed

        logger.warning("llm_json_validation_failed_retrying")
        raw_retry = send(user + _JSON_REMINDER + _JSON_RETRY_SUFFIX)
        parsed = self._try_parse(raw_retry, schema)
        if parsed is not None:
            return parsed

        logger.error("llm_json_validation_failed_final", raw=raw_retry[:500])
        raise LLMError(f"LLM did not return valid JSON matching {schema.__name__} after retry")

    def _try_parse(self, raw: str, schema: type[T]) -> T | None:
        text = _strip_code_fences(raw)
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            return None
        try:
            return schema.model_validate(data)
        except ValidationError as exc:
            logger.warning("llm_json_schema_mismatch", error=str(exc))
            return None

    def _mock_complete(self) -> str:
        if self._mock_responses:
            return self._mock_responses.pop(0)
        return "{}"

    @staticmethod
    def _is_retryable(exc: Exception) -> bool:
        import anthropic

        return isinstance(
            exc,
            (
                anthropic.APITimeoutError,
                anthropic.APIConnectionError,
                anthropic.RateLimitError,
                anthropic.InternalServerError,
            ),
        )


def _strip_code_fences(text: str) -> str:
    """Strip ```json ... ``` / ``` ... ``` fences some models wrap JSON in."""
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        stripped = "\n".join(lines)
    return stripped.strip()
