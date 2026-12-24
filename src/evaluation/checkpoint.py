# src/evaluation/checkpoint.py
"""LLM ölçümünün ara sonuçları: her çağrı biter bitmez JSONL dosyasına yazılır, yarıda kesilirse kaldığı yerden sürer.

Uygulamanın LLM önbelleğinden AYRIDIR ve farklı olarak başarısız sonuçları da saklar: zaman aşımı ve bozuk cevap,
yeniden başlatınca sessizce tekrar denenmez; sayılır. (Sınıfı "error" olan geçici sunucu hataları yeniden denenir;
bağlantı hatası hiç yazılmaz, ölçümü durdurur.) Anahtar: model, sıcaklık, tohum ve istemler; istem değişirse kayıt
kullanılmaz. Baştan ölçmek için dosyayı silin.
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, TypeVar

from src.tools.llm_client import (LLMClient, LLMConnectionError, LLMError, LLMInvalidResponse, LLMTimeout,
                                  extract_json)

T = TypeVar("T")


class Checkpoint:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.records: dict[str, dict[str, Any]] = {}
        self.seconds = 0.0  # bu nesneden istenen kayıtların ölçülen çağrı süreleri (diskten okunanlar dahil)
        if self.path.exists():
            text = self.path.read_text(encoding="utf-8")
            for line in text.splitlines():
                try:
                    rec = json.loads(line)
                    self.records[rec["key"]] = rec
                except (json.JSONDecodeError, KeyError, TypeError):
                    continue  # kesinti sırasında yarım kalmış satır: o çağrı yeniden yapılır
            if text and not text.endswith("\n"):
                with self.path.open("a", encoding="utf-8", newline="\n") as fh:
                    fh.write("\n")

    def _write(self, rec: dict[str, Any]) -> None:
        with self.path.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        self.records[rec["key"]] = rec

    def ask(self, llm: LLMClient, kind: str, system: str, user: str,
            validate: Callable[[dict[str, Any], str], T | None], retry_suffix: str = "") -> T:
        """`LLMClient.generate_validated` ile aynı davranış (bozuk cevapta 1 yeniden istek) + kayıt."""
        key = llm.cache_key(system, user, True)
        rec = self.records.get(key)
        if rec is None or rec["status"] == "error":
            rec = self._call(llm, key, kind, system, user, validate, retry_suffix)
        self.seconds += rec["seconds"]
        if rec["status"] == "timeout":
            raise LLMTimeout(rec["error"])
        if rec["status"] == "error":
            raise LLMError(rec["error"])
        raw = rec["raws"][-1]
        data = extract_json(raw)
        value = validate(data, raw) if data is not None else None
        if rec["status"] == "invalid" or value is None:
            raise LLMInvalidResponse("LLM şemaya uyan geçerli bir JSON üretmedi.")
        return value

    def _call(self, llm, key, kind, system, user, validate, retry_suffix) -> dict[str, Any]:
        raws: list[str] = []
        status, error = "invalid", ""
        started = time.perf_counter()
        for prompt in (user, user + retry_suffix):
            try:
                raw = llm.generate(system, prompt, json_mode=True)
            except LLMConnectionError:
                raise
            except LLMTimeout as exc:
                status, error = "timeout", str(exc)
                break
            except LLMError as exc:
                status, error = "error", str(exc)
                break
            raws.append(raw)
            data = extract_json(raw)
            if data is not None and validate(data, raw) is not None:
                status = "ok"
                break
        rec = {"key": key, "kind": kind, "status": status, "raws": raws, "error": error,
               "seconds": round(time.perf_counter() - started, 3), "model": llm.model,
               "at": datetime.now().isoformat(timespec="seconds")}
        self._write(rec)
        return rec
