# tests/test_llm_clients.py
"""Ollama ve OpenAI-uyumlu istemciler için sahte HTTP (unittest.mock) testleri. Ağa çıkılmaz."""
from __future__ import annotations

import sys
from unittest import mock

import pytest
import requests

import config
from src.tools import llm_client
from src.tools.llm_client import (
    LLMError,
    NullLLMClient,
    OllamaClient,
    OpenAICompatibleClient,
    get_llm_client,
)


def _resp(status=200, payload=None):
    r = mock.Mock()
    r.status_code = status
    r.json.return_value = payload or {}
    if status >= 400:
        r.raise_for_status.side_effect = requests.HTTPError(f"HTTP {status}")
    else:
        r.raise_for_status.return_value = None
    return r


# --------------------------------------------------------------------------
# Ollama
# --------------------------------------------------------------------------
def test_ollama_chat_payload_and_response():
    client = OllamaClient(host="http://ollama.test:11434/", model="qwen2.5:7b-instruct")
    client.timeout = 12.5
    with mock.patch.object(llm_client.requests, "post", return_value=_resp(payload={"message": {"content": '{"a":1}'}})) as post:
        assert client.generate("sis", "kul", json_mode=True) == '{"a":1}'
    url = post.call_args.args[0]
    kw = post.call_args.kwargs
    assert url == "http://ollama.test:11434/api/chat"
    assert kw["timeout"] == 12.5
    body = kw["json"]
    assert body["model"] == "qwen2.5:7b-instruct" and body["format"] == "json" and body["stream"] is False
    assert body["options"] == {"temperature": config.LLM_TEMPERATURE, "seed": config.LLM_SEED}
    assert body["messages"][0] == {"role": "system", "content": "sis"}


def test_ollama_http_error_becomes_llm_error():
    client = OllamaClient(host="http://ollama.test", model="m")
    with mock.patch.object(llm_client.requests, "post", return_value=_resp(500)):
        with pytest.raises(LLMError, match="Ollama"):
            client.generate("s", "u")
    with mock.patch.object(llm_client.requests, "post", side_effect=requests.Timeout("yavaş")):
        with pytest.raises(LLMError):
            client.generate("s", "u")


def test_ollama_unreachable_is_unavailable():
    client = OllamaClient(host="http://ollama.test", model="m")
    with mock.patch.object(llm_client.requests, "get", side_effect=requests.ConnectionError("yok")):
        assert client.is_available() is False
    assert "bağlanılamadı" in client.status_message
    assert client.external is False


# --------------------------------------------------------------------------
# OpenAI-uyumlu (SDK yokken requests yolu)
# --------------------------------------------------------------------------
@pytest.fixture()
def no_openai_sdk(monkeypatch):
    monkeypatch.setitem(sys.modules, "openai", None)  # import openai → ImportError


def test_openai_requires_key_for_official_endpoint():
    client = OpenAICompatibleClient(base_url="https://api.openai.com/v1", api_key="", model="gpt")
    with mock.patch.object(llm_client.requests, "get") as get:
        assert client.is_available() is False
        get.assert_not_called()
    assert "OPENAI_API_KEY" in client.status_message
    assert client.external is True


def test_openai_chat_payload_and_headers(no_openai_sdk):
    client = OpenAICompatibleClient(base_url="https://llm.test/v1/", api_key="gizli-anahtar", model="m1")
    payload = {"choices": [{"message": {"content": '{"ok": true}'}}]}
    with mock.patch.object(llm_client.requests, "post", return_value=_resp(payload=payload)) as post:
        assert client.generate("s", "u") == '{"ok": true}'
    assert post.call_args.args[0] == "https://llm.test/v1/chat/completions"
    kw = post.call_args.kwargs
    assert kw["headers"]["Authorization"] == "Bearer gizli-anahtar"
    assert kw["json"]["response_format"] == {"type": "json_object"}
    assert kw["json"]["temperature"] == config.LLM_TEMPERATURE and kw["json"]["seed"] == config.LLM_SEED
    assert kw["timeout"] == config.LLM_TIMEOUT_SECONDS


def test_openai_bad_response_becomes_llm_error(no_openai_sdk):
    client = OpenAICompatibleClient(base_url="https://llm.test/v1", api_key="k", model="m")
    with mock.patch.object(llm_client.requests, "post", return_value=_resp(payload={"choices": []})):
        with pytest.raises(LLMError):
            client.generate("s", "u")
    with mock.patch.object(llm_client.requests, "post", return_value=_resp(429)):
        with pytest.raises(LLMError):
            client.generate("s", "u")


def test_openai_availability_via_models_endpoint():
    client = OpenAICompatibleClient(base_url="https://llm.test/v1", api_key="k", model="m")
    with mock.patch.object(llm_client.requests, "get", return_value=_resp(200)) as get:
        assert client.is_available() is True
    assert get.call_args.args[0] == "https://llm.test/v1/models"


# --------------------------------------------------------------------------
# Fabrika
# --------------------------------------------------------------------------
def test_factory_falls_back_to_null_and_creates_no_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "LLM_CACHE_PATH", tmp_path / "c.sqlite3")
    with mock.patch.object(llm_client.requests, "get", side_effect=requests.ConnectionError("yok")):
        client = get_llm_client("ollama")
    assert isinstance(client, NullLLMClient) and "Hazır açıklama" in client.status_message
    assert not (tmp_path / "c.sqlite3").exists()
    assert isinstance(get_llm_client("none"), NullLLMClient)
