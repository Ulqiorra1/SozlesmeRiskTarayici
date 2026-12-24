# src/agents/researcher.py
"""Araştırmacı ajan: her bulgu için RAG bilgi tabanından hukuki not getirir."""
from __future__ import annotations

import time
from typing import Any

import config
from src.agents.base import BaseAgent
from src.models import Finding, LegalNote
from src.tools.rag import KnowledgeBase


CONTRACT_TYPE_HINTS = {
    "kira": "kira sözleşmesi kiracı kiraya veren",
    "iş": "iş sözleşmesi işçi işveren",
    "abonelik": "abonelik tüketici abone",
}


def build_query(finding: Finding, contract_type: str = "bilinmiyor") -> str:
    """Sorgu = kategori etiketi + madde metninin ilk 300 karakteri + eşleşen anahtar ifadeler.

    Sözleşme türü biliniyorsa kısa bir tür ipucu da eklenir (ör. kira → TBK kira hükümleri).
    """
    label = config.CATEGORY_LABELS.get(finding.category, finding.category)
    phrases = " ".join(m.matched_text for m in finding.positive_matches)
    hint = CONTRACT_TYPE_HINTS.get(contract_type, "")
    return f"{label}. {finding.clause.text[:300]} {phrases} {hint}".strip()


def default_note(category: str, explanations: dict[str, Any]) -> LegalNote | None:
    """Kategori için `explanations.json` içindeki varsayılan hukuki notu döndürür."""
    note = explanations.get("categories", {}).get(category, {}).get("default_legal_note")
    if not note:
        return None
    return LegalNote(
        doc_id=f"varsayilan_{category}", title=note["title"], source=note["source"],
        text=note["text"], score=0.0, categories=[category],
    )


class ResearcherAgent(BaseAgent):
    """RAG ile hukuki dayanak bulan ajan."""

    name = "Araştırmacı (RAG)"

    def __init__(self, kb: KnowledgeBase, explanations: dict[str, Any], k: int = config.RAG_TOP_K) -> None:
        super().__init__()
        self.kb = kb
        self.explanations = explanations
        self.k = k

    def research(self, finding: Finding, contract_type: str = "bilinmiyor") -> list[LegalNote]:
        notes = self.kb.retrieve(build_query(finding, contract_type), finding.category, self.k, contract_type,
                                 context_text=finding.clause.text)
        if not notes:
            fallback = default_note(finding.category, self.explanations)
            notes = [fallback] if fallback else []
        return notes

    def run(self, context: dict[str, Any]) -> dict[str, Any]:
        started = time.perf_counter()
        result = context["result"]
        fallback_count = 0
        for finding in result.findings:
            finding.legal_notes = self.research(finding, result.contract_type)
            if finding.legal_notes and finding.legal_notes[0].doc_id.startswith("varsayilan_"):
                fallback_count += 1
        self.add_trace(
            context, "Hukuki dayanak getirme", started,
            f"{len(result.findings)} bulgu için not getirildi ({fallback_count} varsayılan not)",
        )
        return context
