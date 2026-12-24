# src/models.py
"""Projede kullanılan veri modelleri (dataclass'lar)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


@dataclass
class Clause:
    """Sözleşmeden ayrıştırılmış tek bir madde."""

    id: int
    number: str | None
    title: str | None
    text: str
    start: int
    end: int
    page: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "number": self.number,
            "title": self.title,
            "text": self.text,
            "start": self.start,
            "end": self.end,
            "page": self.page,
        }

    @property
    def label(self) -> str:
        """Arayüzde gösterilecek kısa etiket."""
        parts = [p for p in (self.number, self.title) if p]
        return " – ".join(parts) if parts else f"Paragraf {self.id + 1}"


@dataclass
class RuleMatch:
    """Bir regex kuralının madde içindeki eşleşmesi."""

    category: str
    rule_id: str
    pattern: str
    matched_text: str
    span: tuple[int, int]
    weight: float
    kind: Literal["positive", "negative", "amplifier"] = "positive"

    def to_dict(self) -> dict[str, Any]:
        return {
            "category": self.category,
            "rule_id": self.rule_id,
            "pattern": self.pattern,
            "matched_text": self.matched_text,
            "span": list(self.span),
            "weight": self.weight,
            "kind": self.kind,
        }


@dataclass
class ExtractedValue:
    """Maddeden çıkarılan yapılandırılmış değer (tutar/süre/tarih/yüzde)."""

    kind: Literal["amount", "duration", "date", "percentage", "multiplier"]
    raw: str
    value: float | str
    unit: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "raw": self.raw, "value": self.value, "unit": self.unit}

    def display(self) -> str:
        """Kullanıcıya gösterilecek Türkçe biçim."""
        if self.kind == "amount" and isinstance(self.value, (int, float)):
            return f"{format_tr_number(self.value)} {self.unit or ''}".strip()
        if self.kind == "duration" and isinstance(self.value, (int, float)):
            return f"{int(self.value)} gün"
        if self.kind == "percentage" and isinstance(self.value, (int, float)):
            return f"%{format_tr_number(self.value)}"
        if self.kind == "multiplier" and isinstance(self.value, (int, float)):
            return f"{format_tr_number(self.value)} × {self.unit or 'bedel'}"
        return str(self.value)


KIND_LABELS = {
    "amount": "Tutar",
    "duration": "Süre",
    "date": "Tarih",
    "percentage": "Oran",
    "multiplier": "Bedel katı",
}


def format_tr_number(value: float) -> str:
    """Sayıyı Türk biçiminde yazar (binlik nokta, ondalık virgül)."""
    if float(value).is_integer():
        return f"{int(value):,}".replace(",", ".")
    text = f"{value:,.2f}"
    return text.replace(",", "X").replace(".", ",").replace("X", ".")


@dataclass
class LegalNote:
    """RAG bilgi tabanından getirilen hukuki not."""

    doc_id: str
    title: str
    source: str
    text: str
    score: float
    categories: list[str] = field(default_factory=list)
    # Kategori / sözleşme türü bonusları EKLENMEDEN önceki hibrit TF-IDF kosinüs benzerliği.
    # `score` sıralama içindir (bonuslu); notun maddeye gerçekten ne kadar benzediğini bu alan söyler.
    raw_similarity: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "doc_id": self.doc_id,
            "title": self.title,
            "source": self.source,
            "text": self.text,
            "score": round(self.score, 4),
            "categories": list(self.categories),
            "raw_similarity": round(self.raw_similarity, 4),
        }


@dataclass
class LLMOpinion:
    """LLM'in bir bulgu hakkındaki ikinci görüşü (skoru etkilemez)."""

    level: str
    is_risky: bool
    explanation: str
    suggestion: str
    raw_response: str
    provider: str
    cited_sources: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "level": self.level,
            "is_risky": self.is_risky,
            "explanation": self.explanation,
            "suggestion": self.suggestion,
            "raw_response": self.raw_response,
            "provider": self.provider,
            "cited_sources": list(self.cited_sources),
        }


@dataclass
class Finding:
    """Bir maddede bir risk kategorisine ait bulgu."""

    clause: Clause
    category: str
    matches: list[RuleMatch] = field(default_factory=list)
    extracted: list[ExtractedValue] = field(default_factory=list)
    clause_score: float = 0.0
    severity: str = "düşük"
    legal_notes: list[LegalNote] = field(default_factory=list)
    explanation: str = ""
    suggestion: str = ""
    llm_opinion: LLMOpinion | None = None
    critic_warning: str | None = None
    user_feedback: str | None = None
    score_breakdown: dict[str, float] = field(default_factory=dict)

    @property
    def positive_matches(self) -> list[RuleMatch]:
        return [m for m in self.matches if m.kind == "positive"]

    @property
    def counts_toward_score(self) -> bool:
        """Madde puanı eşik ve üstüyse skora girer (eşik: config.CLAUSE_RISK_THRESHOLD)."""
        from config import CLAUSE_RISK_THRESHOLD

        return self.clause_score >= CLAUSE_RISK_THRESHOLD

    @property
    def has_negative(self) -> bool:
        return any(m.kind == "negative" for m in self.matches)

    def to_dict(self) -> dict[str, Any]:
        return {
            "clause": self.clause.to_dict(),
            "category": self.category,
            "matches": [m.to_dict() for m in self.matches],
            "extracted": [e.to_dict() for e in self.extracted],
            "clause_score": self.clause_score,
            "counts_toward_score": self.counts_toward_score,
            "severity": self.severity,
            "score_breakdown": dict(self.score_breakdown),
            "legal_notes": [n.to_dict() for n in self.legal_notes],
            "explanation": self.explanation,
            "suggestion": self.suggestion,
            "llm_opinion": self.llm_opinion.to_dict() if self.llm_opinion else None,
            "critic_warning": self.critic_warning,
            "user_feedback": self.user_feedback,
        }


@dataclass
class ScanResult:
    """Bir sözleşmenin tam tarama sonucu."""

    file_name: str
    contract_type: str
    clauses: list[Clause]
    findings: list[Finding]
    total_score: float
    level: str
    category_scores: dict[str, float]
    warnings: list[str]
    mode: str
    elapsed_seconds: float
    timestamp: str
    disclaimer: str
    full_text: str = ""
    trace: list[dict[str, Any]] = field(default_factory=list)
    score_explanation: str = ""
    llm_calls: int = 0
    # OCR bilgisi (taranmış PDF / fotoğraf)
    used_ocr: bool = False
    ocr_confidence: float | None = None
    ocr_pages: list[int] = field(default_factory=list)
    ocr_raw_text: str = ""
    # Skorda kullanılan kategori ağırlıkları (kaynak: risk_lexicon.json) ve kullanıcının tarafı
    category_weights: dict[str, float] = field(default_factory=dict)
    perspective: str = "zayif"
    lexicon_version: str = ""

    @property
    def risky_findings(self) -> list[Finding]:
        """Eşiği geçen (riskli sayılan) bulgular."""
        from config import CLAUSE_RISK_THRESHOLD

        return [f for f in self.findings if f.clause_score >= CLAUSE_RISK_THRESHOLD]

    @property
    def low_score_findings(self) -> list[Finding]:
        """Eşik altı ("düşük puanlı eşleşme") bulgular: listede görünür, skora girmez."""
        return [f for f in self.findings if not f.counts_toward_score]

    def to_dict(self) -> dict[str, Any]:
        return {
            "file_name": self.file_name,
            "contract_type": self.contract_type,
            "total_score": self.total_score,
            "level": self.level,
            "category_scores": dict(self.category_scores),
            "category_weights": dict(self.category_weights),
            "perspective": self.perspective,
            "lexicon_version": self.lexicon_version,
            "mode": self.mode,
            "elapsed_seconds": round(self.elapsed_seconds, 3),
            "timestamp": self.timestamp,
            "warnings": list(self.warnings),
            "disclaimer": self.disclaimer,
            "score_explanation": self.score_explanation,
            "llm_calls": self.llm_calls,
            "low_score_match_count": len(self.low_score_findings),
            "used_ocr": self.used_ocr,
            "ocr_confidence": self.ocr_confidence,
            "ocr_pages": list(self.ocr_pages),
            "trace": list(self.trace),
            "clauses": [c.to_dict() for c in self.clauses],
            "findings": [f.to_dict() for f in self.findings],
        }
