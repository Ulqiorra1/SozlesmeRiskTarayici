# src/tools/llm_client.py
"""LLM istemcileri: Ollama (yerel), OpenAI-uyumlu API ve Null (LLM yok).

LLM yalnızca açıklama ve ikinci görüş üretir; skoru belirlemez.

Önbellek (`data/results/llm_cache.sqlite3`, SQLite):
- Yalnızca doğrulayıcıdan (şema kontrolü) geçen yanıtlar yazılır; bozuk yanıt önbelleği kirletmez.
- Anahtar: sağlayıcı + model + temperature + seed + json_mode + istemler. İstemdeki rastgele veri
  etiketi (<madde_xxxxxxxxxxxx>) anahtardan çıkarılır; böylece aynı madde tekrar sorulduğunda önbellek çalışır.
- SQLite yazımları atomiktir (yarım yazılmış dosya oluşmaz) ve iş parçacıkları arasında güvenlidir.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import sqlite3
import threading
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Callable, TypeVar

import requests

import config

logger = logging.getLogger(__name__)

T = TypeVar("T")
# Her çağrıda değişen veri etiketi; önbellek anahtarına girmez
_DATA_TAG_RE = re.compile(r"madde_[0-9a-f]{12}")


class LLMError(Exception):
    """LLM çağrısı başarısız olduğunda fırlatılır."""


class LLMTimeout(LLMError):
    """Tek bir çağrı zaman aşımına uğradı."""


class LLMConnectionError(LLMError):
    """Sağlayıcıya bağlanılamadı (modelin cevabıyla ilgili değil)."""


class LLMInvalidResponse(LLMError):
    """Model yanıt verdi ama şemaya uyan JSON üretmedi."""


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
    """Anahtar (SHA-256) → doğrulanmış yanıt önbelleği (SQLite).

    Dosya açılamaz veya bozuksa önbellek sessizce devre dışı kalır (yalnızca uyarı loglanır).
    """

    def __init__(self, path: Path | str = config.LLM_CACHE_PATH) -> None:
        self.path = Path(path)
        self._lock = threading.Lock()
        self._con: sqlite3.Connection | None = None
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            con = sqlite3.connect(self.path, timeout=10, check_same_thread=False)
            con.execute("CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            con.commit()
            self._con = con
        except (sqlite3.Error, OSError) as exc:
            logger.warning("LLM önbelleği açılamadı (%s); önbelleksiz devam ediliyor.", exc)

    @staticmethod
    def key(*parts: str) -> str:
        return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()

    def get(self, key: str) -> str | None:
        if self._con is None:
            return None
        try:
            with self._lock:
                row = self._con.execute("SELECT value FROM cache WHERE key = ?", (key,)).fetchone()
        except sqlite3.Error as exc:
            logger.warning("LLM önbelleği okunamadı: %s", exc)
            return None
        return row[0] if row else None

    def set(self, key: str, value: str) -> None:
        if self._con is None:
            return
        try:
            with self._lock, self._con:  # işlem: ya tamamen yazılır ya hiç
                self._con.execute("INSERT OR REPLACE INTO cache (key, value) VALUES (?, ?)", (key, value))
        except sqlite3.Error as exc:
            logger.warning("LLM önbelleği yazılamadı: %s", exc)

    def __len__(self) -> int:
        if self._con is None:
            return 0
        with self._lock:
            return int(self._con.execute("SELECT COUNT(*) FROM cache").fetchone()[0])


class LLMClient(ABC):
    """Soyut LLM istemcisi."""

    name: str = "soyut"
    model: str = ""
    # True: metin kullanıcının makinesinden çıkıp dış bir sunucuya gider (açık onay gerekir)
    external: bool = False

    def __init__(self, cache: LLMCache | None = None) -> None:
        self.cache = cache
        self.temperature: float = config.LLM_TEMPERATURE
        self.seed: int = config.LLM_SEED
        # Tek isteğin zaman aşımı (sn); Açıklayıcı ajan kalan zaman bütçesine göre düşürür
        self.timeout: float = config.LLM_TIMEOUT_SECONDS

    @abstractmethod
    def _call(self, system: str, user: str, json_mode: bool) -> str:
        """Sağlayıcıya özgü ham çağrı."""

    @abstractmethod
    def is_available(self) -> bool:
        """Sağlayıcıya erişilebiliyor mu?"""

    def cache_key(self, system: str, user: str, json_mode: bool) -> str:
        """Önbellek anahtarı: sağlayıcı, model, temperature, seed, json_mode ve istemler."""
        return LLMCache.key(
            self.name, self.model, repr(float(self.temperature)), str(self.seed), str(json_mode),
            _DATA_TAG_RE.sub("madde_ETIKET", system), _DATA_TAG_RE.sub("madde_ETIKET", user),
        )

    def generate(self, system: str, user: str, json_mode: bool = True) -> str:
        """Önbelleğe bakmadan ham metin üretir."""
        return self._call(system, user, json_mode)

    def generate_validated(
        self,
        system: str,
        user: str,
        validate: Callable[[dict[str, Any], str], T | None],
        retry_suffix: str = "",
    ) -> tuple[T, str]:
        """JSON yanıt üretir ve `validate(veri, ham)` ile doğrular.

        - Önbellekte geçerli bir yanıt varsa onu döndürür.
        - Bozuk JSON veya şema hatasında 1 kez (`retry_suffix` eklenerek) yeniden ister.
        - Yalnızca doğrulamadan geçen yanıt önbelleğe yazılır; iki deneme de başarısızsa LLMError.
        """
        key = self.cache_key(system, user, True)
        if self.cache is not None:  # boş önbellek de geçerlidir (LLMCache.__len__ == 0 → falsy)
            cached = self.cache.get(key)
            if cached is not None:
                data = extract_json(cached)
                value = validate(data, cached) if data is not None else None
                if value is not None:
                    return value, cached
        prompts = (user, user + retry_suffix)
        for attempt, prompt in enumerate(prompts):
            raw = self.generate(system, prompt, json_mode=True)
            data = extract_json(raw)
            value = validate(data, raw) if data is not None else None
            if value is not None:
                if self.cache is not None:
                    self.cache.set(key, raw)
                return value, raw
            if attempt == 0:
                logger.warning("%s şemaya uymayan yanıt döndürdü; 1 kez yeniden isteniyor.", self.name)
        raise LLMInvalidResponse("LLM şemaya uyan geçerli bir JSON üretmedi.")

    def generate_json(self, system: str, user: str, retry_suffix: str = "") -> tuple[dict[str, Any], str]:
        """Herhangi bir JSON nesnesi üretir (şema kontrolü olmadan)."""
        return self.generate_validated(system, user, lambda data, raw: data, retry_suffix)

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
        # Düşünme modu kapalı istenir (yavaş ve JSON çıktısı için gereksiz). Sunucu/model parametreyi
        # reddederse bir kez parametresiz yinelenir ve bu istemcide bir daha gönderilmez.
        self._send_think = True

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
            "options": {"temperature": self.temperature, "seed": self.seed},
        }
        if json_mode:
            payload["format"] = "json"
        if self._send_think:
            payload["think"] = False
        try:
            resp = requests.post(f"{self.host}/api/chat", json=payload, timeout=self.timeout)
            if "think" in payload and resp.status_code == 400 and "think" in resp.text.lower():
                logger.warning("Ollama '%s' için think parametresini reddetti; parametresiz yineleniyor.", self.model)
                self._send_think = False
                payload.pop("think")
                resp = requests.post(f"{self.host}/api/chat", json=payload, timeout=self.timeout)
            resp.raise_for_status()
            return resp.json().get("message", {}).get("content", "")
        except requests.ConnectionError as exc:
            raise LLMConnectionError(f"Ollama çağrısı başarısız: {exc}") from exc
        except requests.Timeout as exc:
            raise LLMTimeout(f"Ollama çağrısı zaman aşımına uğradı ({self.timeout:.0f} sn): {exc}") from exc
        except requests.RequestException as exc:
            raise LLMError(f"Ollama çağrısı başarısız: {exc}") from exc


class OpenAICompatibleClient(LLMClient):
    """OpenAI-uyumlu uç noktalar (OpenAI, Groq, LM Studio vb.).

    DİKKAT: Bu sağlayıcı seçildiğinde sözleşme metni dış bir sunucuya gönderilir (config.EXTERNAL_API_WARNING).
    """

    name = "openai"
    external = True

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

            client = OpenAI(base_url=self.base_url, api_key=self.api_key or "yok", timeout=self.timeout)
            kwargs: dict[str, Any] = {"model": self.model, "messages": messages,
                                      "temperature": self.temperature, "seed": self.seed}
            if json_mode:
                kwargs["response_format"] = {"type": "json_object"}
            completion = client.chat.completions.create(**kwargs)
            return completion.choices[0].message.content or ""
        except ImportError:
            pass
        except Exception as exc:  # noqa: BLE001
            raise LLMError(f"OpenAI-uyumlu çağrı başarısız: {exc}") from exc
        payload: dict[str, Any] = {"model": self.model, "messages": messages,
                                   "temperature": self.temperature, "seed": self.seed}
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        try:
            resp = requests.post(f"{self.base_url}/chat/completions", headers=self._headers(),
                                 json=payload, timeout=self.timeout)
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
    client: LLMClient
    if provider == "ollama":
        client = OllamaClient()
    elif provider == "openai":
        client = OpenAICompatibleClient()
    else:
        return NullLLMClient("LLM_PROVIDER=none: hazır açıklama metinleri kullanılacak.")
    if not client.is_available():
        msg = getattr(client, "status_message", "")
        logger.warning("LLM sağlayıcısı '%s' kullanılamıyor (%s); hazır metinlere düşülüyor.", provider, msg)
        return NullLLMClient(f"{msg} Hazır açıklama metinleri kullanılacak.")
    if use_cache:  # önbellek dosyası yalnızca gerçekten bir LLM kullanılacaksa açılır
        client.cache = LLMCache()
    return client


if __name__ == "__main__":
    config.setup_logging()
    c = get_llm_client()
    print(c.display_name, c.is_available(), getattr(c, "status_message", ""))
