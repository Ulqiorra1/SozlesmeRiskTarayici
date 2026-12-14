# src/agents/base.py
"""Tüm ajanların türediği soyut temel sınıf."""
from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod
from typing import Any


class BaseAgent(ABC):
    """Soyut ajan.

    Her ajan `run(context)` ile çalışır, `context` sözlüğünü günceller ve
    döndürür. Ajanlar skoru DEĞİŞTİRMEZ; yalnızca açıklama, hukuki dayanak ve
    uyarı üretir. Her çalışma `context["trace"]` listesine kaydedilir
    (raporda "Ajan izi" olarak gösterilir).
    """

    name: str = "Ajan"

    def __init__(self) -> None:
        self.logger = logging.getLogger(f"agent.{self.__class__.__name__}")

    @abstractmethod
    def run(self, context: dict[str, Any]) -> dict[str, Any]:
        """Ajanı çalıştırır ve güncellenmiş bağlamı döndürür."""

    def add_trace(self, context: dict[str, Any], step: str, started: float, note: str = "") -> None:
        """Ajan izine bir kayıt ekler."""
        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        context.setdefault("trace", []).append(
            {"agent": self.name, "step": step, "duration_ms": duration_ms, "note": note}
        )
        self.logger.info("%s / %s: %.1f ms %s", self.name, step, duration_ms, note)
