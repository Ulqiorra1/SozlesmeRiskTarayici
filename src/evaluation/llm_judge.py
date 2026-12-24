# src/evaluation/llm_judge.py
"""Yapı C için LLM sınıflandırıcısı: TÜM maddelere uygulanır (kural eşleşmeyenler dahil).

LLM'e kural puanı, regex eşleşmesi ve RAG notu VERİLMEZ; madde ve kategori tanımlarına bakarak
bağımsız karar verir. Bu karar, B tahminine göre hem silme hem ekleme için kullanılır
(bkz. `evaluate.predict_c`).

Değerlendirme modunda LLM yanıt önbelleği KAPALIDIR: aynı madde daha önce sorulmuş olsa bile
her çalıştırmada model yeniden çağrılır; böylece raporlanan sayı o anki modelin gerçek çıktısıdır.
"""
from __future__ import annotations

import copy
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Sequence

import config
from src.evaluation.checkpoint import Checkpoint
from src.models import Clause
from src.tools.llm_client import LLMClient, LLMConnectionError, LLMError, LLMInvalidResponse, LLMTimeout
from src.tools.prompts import RETRY_SUFFIX, build_classifier_prompt
from src.workflow.cleaner import tr_lower

logger = logging.getLogger(__name__)


def parse_categories(data: dict[str, Any] | None, raw: str = "") -> set[str] | None:
    """`{"risky_categories": [...]}` yanıtını doğrular; şema dışıysa None (→ yeniden istenir).

    Tanımsız bir kategori adı yanıtı geçersiz kılar (LLM'in uydurduğu kategori sessizce atılmaz).
    Kategori etiketi (ör. "Cezai Şart") de anahtara çevrilir.
    """
    if not isinstance(data, dict) or not isinstance(data.get("risky_categories"), list):
        return None
    by_label = {tr_lower(lbl): key for key, lbl in config.CATEGORY_LABELS.items()}
    out: set[str] = set()
    for item in data["risky_categories"]:
        name = str(item).strip()
        key = name if name in config.CATEGORIES else by_label.get(tr_lower(name))
        if key is None:
            return None
        out.add(key)
    return out


@dataclass
class JudgeRun:
    """Bir sözleşme için LLM yargı sonucu."""

    verdicts: dict[int, set[str]] = field(default_factory=dict)  # madde id → LLM'in riskli bulduğu kategoriler
    failed: list[int] = field(default_factory=list)              # LLM yanıtı alınamayan madde id'leri
    calls: int = 0
    seconds: float = 0.0
    aborted: bool = False                                        # devre kesici açıldı
    errors: dict[int, str] = field(default_factory=dict)         # madde id → "timeout" | "invalid" | "error"


class LLMJudge:
    """Maddeleri tek tek LLM'e sorar."""

    def __init__(self, llm: LLMClient, max_consecutive_failures: int | None = None,
                 checkpoint: Checkpoint | None = None) -> None:
        """Ölçümde devre kesici KAPALIDIR (`max_consecutive_failures=None`): her madde sorulur. Çağrı başına
        zaman aşımı (`llm.timeout`) geçerlidir. `checkpoint` verilirse yanıtlar diske yazılır ve yeniden kullanılır."""
        self.checkpoint = checkpoint
        # Kopya: çağıranın (örn. arayüzün) paylaşılan istemcisinin önbelleği kapanmasın
        self.llm = copy.copy(llm)
        self.llm.cache = None  # değerlendirme modunda önbellek KAPALI
        self.max_consecutive_failures = max_consecutive_failures
        self.categories = {c: self._describe(c) for c in config.CATEGORIES}

    @staticmethod
    def _describe(category: str) -> str:
        from src.workflow.scanner import RiskLexicon

        return RiskLexicon().categories[category].description

    def classify(self, clause: Clause, contract_type: str) -> set[str]:
        system, user = build_classifier_prompt(self.categories, clause.label, clause.text, contract_type)
        if self.checkpoint is not None:
            return self.checkpoint.ask(self.llm, "classify", system, user, parse_categories, RETRY_SUFFIX)
        value, _ = self.llm.generate_validated(
            system, user, lambda data, raw: parse_categories(data, raw), RETRY_SUFFIX
        )
        return value

    def run(self, clauses: Sequence[Clause], contract_type: str) -> JudgeRun:
        run = JudgeRun()
        consecutive = 0
        t0 = time.perf_counter()
        recorded = self.checkpoint.seconds if self.checkpoint else 0.0
        for i, clause in enumerate(clauses):
            if run.aborted:
                run.failed.append(clause.id)
                continue
            run.calls += 1
            try:
                run.verdicts[clause.id] = self.classify(clause, contract_type)
                consecutive = 0
            except LLMConnectionError:
                raise  # sunucu yoksa ölçüm durur; maddeler sessizce "cevapsız" sayılmaz
            except LLMError as exc:
                run.errors[clause.id] = ("timeout" if isinstance(exc, LLMTimeout)
                                         else "invalid" if isinstance(exc, LLMInvalidResponse) else "error")
                run.failed.append(clause.id)
                consecutive += 1
                logger.warning("LLM yargısı alınamadı (madde %s): %s", clause.id, exc)
                if self.max_consecutive_failures is not None and consecutive >= self.max_consecutive_failures:
                    run.aborted = True
                    logger.error("Ardışık %d LLM hatası; kalan maddeler için LLM çağrılmayacak.", consecutive)
        # Kontrol noktasında süre, okuma süresi değil kayıtlı çağrı süresidir
        run.seconds = self.checkpoint.seconds - recorded if self.checkpoint else time.perf_counter() - t0
        return run
