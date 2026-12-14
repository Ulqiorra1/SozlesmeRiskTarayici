# src/agents/orchestrator.py
"""Orkestratör: Workflow'u çalıştırır, ardından ajanları sırayla çağırır.

Modlar:
    regex          → yalnızca workflow + hazır açıklamalar
    regex_rag      → + Araştırmacı (RAG)
    regex_rag_llm  → + Araştırmacı + Açıklayıcı (LLM) + Denetçi

Mimari garanti: Skor yalnızca workflow katmanında üretilir. Orkestratör,
ajanlar çalışmadan önceki ve sonraki skorların aynı olduğunu `assert` ile
doğrular.
"""
from __future__ import annotations

import logging
import time
from typing import Any

import config
from src.agents.base import BaseAgent
from src.agents.critic import CriticAgent, contract_level_warnings
from src.agents.explainer import ExplainerAgent, load_explanations
from src.agents.researcher import ResearcherAgent
from src.models import ScanResult
from src.tools.llm_client import LLMClient, get_llm_client
from src.tools.rag import KnowledgeBase
from src.workflow.perspective import validate_perspective
from src.workflow.pipeline import ProgressCallback, run_workflow
from src.workflow.reader import PathOrBytes
from src.workflow.scanner import RiskLexicon

logger = logging.getLogger(__name__)


class ArchitectureViolation(RuntimeError):
    """Bir ajan, yalnızca workflow katmanının üretebileceği risk skorunu değiştirdi."""


def score_snapshot(result: ScanResult) -> tuple:
    """Skorla ilgili tüm alanların değişmez bir görüntüsü."""
    return (
        result.total_score,
        result.level,
        tuple(sorted(result.category_scores.items())),
        tuple((f.clause.id, f.category, f.clause_score, f.severity) for f in result.findings),
    )


class Orchestrator:
    """Ajanları sırayla çalıştıran üst düzey sınıf."""

    def __init__(
        self,
        mode: str = "regex_rag_llm",
        lexicon: RiskLexicon | None = None,
        kb: KnowledgeBase | None = None,
        llm: LLMClient | None = None,
        explanations: dict[str, Any] | None = None,
        perspective: str = config.DEFAULT_PERSPECTIVE,
        allow_external_llm: bool = False,
    ) -> None:
        if mode not in config.MODES:
            raise ValueError(f"Geçersiz mod: {mode}. Seçenekler: {config.MODES}")
        self.mode = mode
        self.perspective = validate_perspective(perspective)
        # Harici (OpenAI-uyumlu) API'ye metin gönderimi için kullanıcının açık onayı
        self.allow_external_llm = allow_external_llm
        self.lexicon = lexicon or RiskLexicon()
        self.explanations = explanations or load_explanations()
        self.kb = kb if kb is not None or mode == "regex" else KnowledgeBase()
        if mode == "regex_rag_llm":
            self.llm = llm if llm is not None else get_llm_client()
        else:
            self.llm = None
        self.agents = self._build_agents()

    def _build_agents(self) -> list[BaseAgent]:
        agents: list[BaseAgent] = []
        if self.mode in ("regex_rag", "regex_rag_llm"):
            agents.append(ResearcherAgent(self.kb, self.explanations))
        use_llm = self.mode == "regex_rag_llm"
        agents.append(ExplainerAgent(self.llm, self.explanations, self.lexicon, use_llm=use_llm,
                                     allow_external=self.allow_external_llm))
        if use_llm:
            agents.append(CriticAgent())
        return agents

    def run_agents(self, result: ScanResult, progress: ProgressCallback | None = None) -> ScanResult:
        """Workflow sonucunu ajanlardan geçirir (skor değişmez)."""
        before = score_snapshot(result)
        context: dict[str, Any] = {"result": result, "trace": result.trace, "llm_calls": 0}
        for i, agent in enumerate(self.agents):
            if progress:
                progress(f"{agent.name} çalışıyor", 0.5 + 0.45 * i / max(1, len(self.agents)))
            started = time.perf_counter()
            try:
                agent.run(context)
            except Exception as exc:  # noqa: BLE001 - bir ajanın hatası akışı durdurmaz
                logger.exception("%s hata verdi", agent.name)
                result.warnings.append(f"⚠️ {agent.name} çalışırken hata oluştu: {exc}. Akış devam etti.")
                agent.add_trace(context, "HATA", started, str(exc))
        if not any(isinstance(a, CriticAgent) for a in self.agents):
            for w in contract_level_warnings(result):
                if w not in result.warnings:
                    result.warnings.append(w)
        result.llm_calls = context.get("llm_calls", 0)
        after = score_snapshot(result)
        if before != after:
            # assert değil: `python -O` ile de devre dışı kalmamalı
            raise ArchitectureViolation(
                "Mimari ihlal: ajanlar risk skorunu değiştirdi! Skoru yalnızca workflow katmanı üretebilir."
            )
        return result

    def scan(
        self,
        file: PathOrBytes | None = None,
        file_name: str | None = None,
        text: str | None = None,
        progress: ProgressCallback | None = None,
    ) -> ScanResult:
        """Bir sözleşmeyi uçtan uca tarar ve `ScanResult` döndürür."""
        t0 = time.perf_counter()
        result = run_workflow(
            file, self.lexicon, file_name=file_name, text=text, progress=progress, perspective=self.perspective
        )
        result.mode = self.mode
        self.run_agents(result, progress)
        result.elapsed_seconds = time.perf_counter() - t0
        if progress:
            progress("Tamamlandı", 1.0)
        return result


def scan(
    file: PathOrBytes,
    mode: str = "regex_rag_llm",
    file_name: str | None = None,
    perspective: str = config.DEFAULT_PERSPECTIVE,
) -> ScanResult:
    """Kısayol: varsayılan kaynaklarla tek bir dosyayı tarar."""
    return Orchestrator(mode, perspective=perspective).scan(file, file_name=file_name)


if __name__ == "__main__":
    import sys

    config.setup_logging()
    res = scan(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "regex_rag_llm")
    print(res.total_score, res.level, res.warnings)
