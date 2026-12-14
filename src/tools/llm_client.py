# src/tools/llm_client.py
"""LLM istemcileri: Ollama (yerel), OpenAI-uyumlu API ve Null (LLM yok).

LLM yalnızca açıklama ve ikinci görüş üretir; skoru belirlemez.
Yanıtlar `data/results/llm_cache.json` dosyasında önbelleğe alınır.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import threading
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

import requests

import config

logger = logging.getLogger(__name__)


class LLMError(Exception):
    """LLM çağrısı başarısız olduğunda fırlatılır."""


def extract_json(text: str) -> dict[str, Any] | None:
    """Yanıttan JSON nesnesini ayıklar; doğrudan çözülemezse ilk {...} bloğunu dener."""
    if not text:
        return None
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        pass
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        return None
    try:
        data = json.loads(m.group(0))
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None


class LLMCache:
    """İstem özeti (SHA-256) → yanıt önbelleği (JSON dosyası)."""

    _lock = threading.Lock()

    def __init__(self, path: Path | str = config.LLM_CACHE_PATH) -> None:
        self.path = Path(path)
        self._data: dict[str, str] = {}
        if self.path.exists():
            try:
                self._data = json.loads(self.path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                logger.warning("LLM önbelleği okunamadı; boş önbellekle devam ediliyor.")

    @staticmethod
    def key(*parts: str) -> str:
        return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()

    def get(self, key: str) -> str | None:
        return self._data.get(key)

    def set(self, key: str, value: str) -> None:
        with self._lock:
            self._data[key] = value
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                self.path.write_text(json.dumps(self._data, ensure_ascii=False, indent=1), encoding="utf-8")
            except OSError as exc:
                logger.warning("LLM önbelleği yazılamadı: %s", exc)


class LLMClient(ABC):
    """Soyut LLM istemcisi."""

    name: str = "soyut"
    model: str = ""

    def __init__(self, cache: LLMCache | None = None) -> None:
        self.cache = cache
        self.call_count = 0  # gerçek (önbellek dışı) çağrı sayısı

    @abstractmethod
    def _call(self, system: str, user: str, json_mode: bool) -> str:
        """Sağlayıcıya özgü ham çağrı."""

    @abstractmethod
    def is_available(self) -> bool:
        """Sağlayıcıya erişilebiliyor mu?"""

    def generate(self, system: str, user: str, json_mode: bool = True) -> str:
        """Metin üretir; önbellekte varsa önbellekten döndürür."""
        key = LLMCache.key(self.name, self.model, system, user, str(json_mode))
        if self.cache:
            cached = self.cache.get(key)
            if cached is not None:
                return cached
        response = self._call(system, user, json_mode)
        self.call_count += 1
        if self.cache and response:
            self.cache.set(key, response)
        return response

    def generate_json(self, system: str, user: str, retry_suffix: str = "") -> tuple[dict[str, Any], str]:
        """JSON yanıt üretir. Bozuk JSON'da 1 kez yeniden ister; yine olmazsa LLMError fırlatır."""
        raw = self.generate(system, user, json_mode=True)
        data = extract_json(raw)
        if data is not None:
            return data, raw
        logger.warning("%s bozuk JSON döndürdü; yeniden isteniyor.", self.name)
        raw = self.generate(system, user + retry_suffix, json_mode=True)
        data = extract_json(raw)
        if data is None:
            raise LLMError("LLM geçerli JSON üretmedi.")
        return data, raw

    @property
    def display_name(self) -> str:
        return f"{self.name}:{self.model}" if self.model else self.name


def _norm_tag(name: str) -> str:
    """Ollama model adını tam etikete çevirir: etiketsiz ad "<ad>:latest" demektir."""
    name = name.strip()
    return name if ":" in name else f"{name}:latest"


class OllamaClient(LLMClient):
    """Yerel Ollama sunucusu üzerinden çalışan istemci (veri dışarı çıkmaz)."""

    name = "ollama"

    def __init__(self, host: str = config.OLLAMA_HOST, model: str = config.OLLAMA_MODEL,
                 cache: LLMCache | None = None) -> None:
        super().__init__(cache)
        self.host = host.rstrip("/")
        self.model = model
        self._available: bool | None = None
        self.status_message = ""

    def is_available(self) -> bool:
        if self._available is not None:
            return self._available
        try:
            resp = requests.get(f"{self.host}/api/tags", timeout=config.LLM_AVAILABILITY_TIMEOUT)
            resp.raise_for_status()
            models = [m.get("name", "") for m in resp.json().get("models", [])]
            # Tam etiketle karşılaştır: "llama3" ile "llama3:latest" aynıdır, "llama3:8b" değildir
            if _norm_tag(self.model) in {_norm_tag(m) for m in models}:
                self._available = True
                self.status_message = f"Ollama bağlı, model: {self.model}"
            else:
                self._available = False
                self.status_message = (
                    f"Ollama çalışıyor ama '{self.model}' modeli yüklü değil "
                    f"(ollama pull {self.model})."
                )
        except requests.RequestException as exc:
            self._available = False
            self.status_message = f"Ollama'ya bağlanılamadı ({self.host}): {exc.__class__.__name__}"
        return self._available

    def _call(self, system: str, user: str, json_mode: bool) -> str:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "stream": False,
            "options": {"temperature": config.LLM_TEMPERATURE, "seed": config.LLM_SEED},
        }
        if json_mode:
            payload["format"] = "json"
        try:
            resp = requests.post(f"{self.host}/api/chat", json=payload, timeout=config.LLM_TIMEOUT_SECONDS)
            resp.raise_for_status()
            return resp.json().get("message", {}).get("content", "")
        except requests.RequestException as exc:
            raise LLMError(f"Ollama çağrısı başarısız: {exc}") from exc


class OpenAICompatibleClient(LLMClient):
    """OpenAI-uyumlu uç noktalar (OpenAI, Groq, LM Studio vb.).

    DİKKAT: Bu sağlayıcı seçildiğinde sözleşme metni harici bir API'ye gönderilir.
    """

    name = "openai"

    def __init__(self, base_url: str = config.OPENAI_BASE_URL, api_key: str = config.OPENAI_API_KEY,
                 model: str = config.OPENAI_MODEL, cache: LLMCache | None = None) -> None:
        super().__init__(cache)
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self._available: bool | None = None
        self.status_message = ""

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def is_available(self) -> bool:
        if self._available is not None:
            return self._available
        if "api.openai.com" in self.base_url and not self.api_key:
            self._available = False
            self.status_message = "OPENAI_API_KEY tanımlı değil."
            return False
        try:
            resp = requests.get(f"{self.base_url}/models", headers=self._headers(),
                                timeout=config.LLM_AVAILABILITY_TIMEOUT)
            self._available = resp.status_code < 400
            self.status_message = (
                f"OpenAI-uyumlu API bağlı, model: {self.model}" if self._available
                else f"API yanıtı: HTTP {resp.status_code}"
            )
        except requests.RequestException as exc:
            self._available = False
            self.status_message = f"API'ye bağlanılamadı: {exc.__class__.__name__}"
        return self._available

    def _call(self, system: str, user: str, json_mode: bool) -> str:
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        try:
            from openai import OpenAI  # type: ignore

            client = OpenAI(base_url=self.base_url, api_key=self.api_key or "yok",
                            timeout=config.LLM_TIMEOUT_SECONDS)
            kwargs: dict[str, Any] = {"model": self.model, "messages": messages,
                                      "temperature": config.LLM_TEMPERATURE, "seed": config.LLM_SEED}
            if json_mode:
                kwargs["response_format"] = {"type": "json_object"}
            completion = client.chat.completions.create(**kwargs)
            return completion.choices[0].message.content or ""
        except ImportError:
            pass
        except Exception as exc:  # noqa: BLE001
            raise LLMError(f"OpenAI-uyumlu çağrı başarısız: {exc}") from exc
        payload: dict[str, Any] = {"model": self.model, "messages": messages,
                                   "temperature": config.LLM_TEMPERATURE, "seed": config.LLM_SEED}
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        try:
            resp = requests.post(f"{self.base_url}/chat/completions", headers=self._headers(),
                                 json=payload, timeout=config.LLM_TIMEOUT_SECONDS)
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"] or ""
        except (requests.RequestException, KeyError, IndexError) as exc:
            raise LLMError(f"OpenAI-uyumlu çağrı başarısız: {exc}") from exc


class NullLLMClient(LLMClient):
    """LLM olmadığında kullanılan istemci; hazır açıklama metinlerine düşülür."""

    name = "none"

    def __init__(self, reason: str = "LLM devre dışı") -> None:
        super().__init__(None)
        self.status_message = reason

    def is_available(self) -> bool:
        return False

    def _call(self, system: str, user: str, json_mode: bool) -> str:
        raise LLMError("LLM kullanılamıyor (NullLLMClient).")


def get_llm_client(provider: str | None = None, use_cache: bool = True) -> LLMClient:
    """`LLM_PROVIDER` değerine göre istemci döndürür; erişilemezse NullLLMClient'a düşer."""
    provider = (provider or config.LLM_PROVIDER).lower().strip()
    cache = LLMCache() if use_cache else None
    client: LLMClient
    if provider == "ollama":
        client = OllamaClient(cache=cache)
    elif provider == "openai":
        client = OpenAICompatibleClient(cache=cache)
    else:
        return NullLLMClient("LLM_PROVIDER=none: hazır açıklama metinleri kullanılacak.")
    if not client.is_available():
        msg = getattr(client, "status_message", "")
        logger.warning("LLM sağlayıcısı '%s' kullanılamıyor (%s); hazır metinlere düşülüyor.", provider, msg)
        return NullLLMClient(f"{msg} Hazır açıklama metinleri kullanılacak.")
    return client


if __name__ == "__main__":
    config.setup_logging()
    c = get_llm_client()
    print(c.display_name, c.is_available(), getattr(c, "status_message", ""))
