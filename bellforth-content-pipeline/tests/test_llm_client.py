"""Tests for the LLM client, including the vision (image) call path.

The non-mock tests here construct an ``LLMClient(mock=False)`` and swap in
a fake ``_client`` object that records what it was called with -- this lets
us verify the actual request payload (e.g. that image content blocks are
built correctly) without a real API key or any network call.
"""

from __future__ import annotations

import base64
import json
from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from pipeline.llm.client import ImageInput, LLMClient, LLMError


class _Schema(BaseModel):
    value: str = ""


class _FakeMessages:
    def __init__(self, response_text: str) -> None:
        self.response_text = response_text
        self.calls: list[dict] = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=self.response_text)])


class _FakeAnthropicClient:
    def __init__(self, response_text: str) -> None:
        self.messages = _FakeMessages(response_text)


def _make_non_mock_client(response_text: str) -> tuple[LLMClient, _FakeAnthropicClient]:
    client = LLMClient(model="test-model", mock=True)  # cheap init, no real API key needed
    client.mock = False  # flip after construction so we can inject a fake _client
    fake = _FakeAnthropicClient(response_text)
    client._client = fake
    return client, fake


# --- ImageInput ----------------------------------------------------------------


def test_image_input_from_file_base64_round_trips(tmp_path):
    raw_bytes = b"not-really-a-png-but-bytes-are-bytes"
    path = tmp_path / "slide.png"
    path.write_bytes(raw_bytes)

    image = ImageInput.from_file(path, media_type="image/png")

    assert image.media_type == "image/png"
    assert base64.b64decode(image.data_base64) == raw_bytes


def test_image_input_content_block_shape(tmp_path):
    path = tmp_path / "slide.png"
    path.write_bytes(b"data")
    image = ImageInput.from_file(path, media_type="image/png")

    block = image.to_content_block()

    assert block == {
        "type": "image",
        "source": {"type": "base64", "media_type": "image/png", "data": image.data_base64},
    }


# --- complete_with_images: verifies the actual request payload -----------------


def test_complete_with_images_sends_image_before_text_block(tmp_path):
    path = tmp_path / "slide.png"
    path.write_bytes(b"fake-image-bytes")
    image = ImageInput.from_file(path, media_type="image/png")

    client, fake = _make_non_mock_client("hello from vision")
    result = client.complete_with_images(system="sys", user="describe this", images=[image])

    assert result == "hello from vision"
    assert len(fake.messages.calls) == 1
    sent = fake.messages.calls[0]
    assert sent["system"] == "sys"
    content = sent["messages"][0]["content"]
    assert content[0]["type"] == "image"
    assert content[0]["source"]["media_type"] == "image/png"
    assert content[-1] == {"type": "text", "text": "describe this"}


def test_complete_json_with_images_parses_valid_response(tmp_path):
    path = tmp_path / "slide.jpg"
    path.write_bytes(b"fake-jpeg-bytes")
    image = ImageInput.from_file(path, media_type="image/jpeg")

    client, fake = _make_non_mock_client(json.dumps({"value": "extracted"}))
    parsed = client.complete_json_with_images(
        system="sys", user="extract", images=[image], schema=_Schema
    )

    assert parsed.value == "extracted"
    assert len(fake.messages.calls) == 1  # no retry needed, valid JSON on first try


def test_complete_json_with_images_retries_once_on_invalid_json(tmp_path):
    path = tmp_path / "slide.jpg"
    path.write_bytes(b"fake-jpeg-bytes")
    image = ImageInput.from_file(path, media_type="image/jpeg")

    client, fake = _make_non_mock_client("not json")
    with pytest.raises(LLMError):
        client.complete_json_with_images(
            system="sys", user="extract", images=[image], schema=_Schema
        )
    assert len(fake.messages.calls) == 2  # original attempt + one retry


# --- mock mode: unaffected by which method is called ----------------------------


def test_mock_mode_serves_queued_responses_for_vision_calls(tmp_path):
    path = tmp_path / "slide.png"
    path.write_bytes(b"data")
    image = ImageInput.from_file(path, media_type="image/png")

    client = LLMClient(mock=True)
    client.queue_mock_response(json.dumps({"value": "mocked"}))

    parsed = client.complete_json_with_images(
        system="sys", user="extract", images=[image], schema=_Schema
    )
    assert parsed.value == "mocked"
