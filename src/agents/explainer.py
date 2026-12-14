# src/agents/explainer.py
"""Açıklayıcı ajan: bulguları sade Türkçe ile açıklar.

LLM erişilebilirse ve bulgu puanı eşik (25) üzerindeyse LLM'den JSON biçiminde
ikinci görüş alınır. LLM yoksa veya hata verirse `data/explanations.json`
içindeki hazır metinler kullanılır. Bu ajan SKORU DEĞİŞTİRMEZ.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import config
from src.agents.base import BaseAgent
from src.models import Finding, LLMOpinion
from src.tools.llm_client import LLMClient, LLMError, NullLLMClient
from src.tools.prompts import RETRY_SUFFIX, build_explainer_prompt
from src.workflow.cleaner import tr_lower

LEVEL_ALIASES = {
    "düşük": "düşük", "dusuk": "düşük", "low": "düşük",
    "orta": "orta", "medium": "orta", "moderate": "orta",
    "yüksek": "yüksek", "yuksek": "yüksek", "high": "yüksek",
    "kritik": "kritik", "critical": "kritik",
}
TYPE_KEYS = {"kira": "kira", "iş": "iş", "abonelik": "abonelik"}


def load_explanations(path: Path | str = config.EXPLANATIONS_PATH) -> dict[str, Any]:
    """Hazır açıklama dosyasını yükler."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _first(finding: Finding, kind: str):
    return next((v for v in finding.extracted if v.kind == kind), None)


def template_explanation(finding: Finding, contract_type: str, explanations: dict[str, Any]) -> tuple[str, str]:
    """Kategori + sözleşme türüne özel hazır açıklama ve öneriyi, çıkarılan değerlerle doldurur."""
    cat = explanations.get("categories", {}).get(finding.category, {})
    entry = cat.get(TYPE_KEYS.get(contract_type, "genel")) or cat.get("genel") or {}
    explanation = entry.get("explanation", "Bu madde risk sözlüğündeki bir kuralla eşleşti.")
    suggestion = entry.get("suggestion", "Maddeyi dikkatle okuyun ve gerekirse uzmana danışın.")
    sentences = explanations.get("value_sentences", {})
    fills = {
        "amount": _first(finding, "amount"),
        "multiplier": _first(finding, "multiplier"),
        "duration": _first(finding, "duration"),
        "date": _first(finding, "date"),
        "percentage": _first(finding, "percentage"),
    }
    extra: list[str] = []
    for kind, value in fills.items():
        if value is None or kind not in sentences:
            continue
        if kind == "amount":
            text = value.display()
        elif kind == "date":
            text = f"{value.raw} ({value.value})"
        elif kind == "percentage":
            text = value.display().lstrip("%")
        else:
            text = value.raw
        extra.append(sentences[kind].replace("{" + kind + "}", text))
    if extra:
        explanation = explanation + " " + " ".join(extra)
    return explanation, suggestion


def normalize_level(level: Any) -> str | None:
    if not isinstance(level, str):
        return None
    return LEVEL_ALIASES.get(tr_lower(level).strip())


def _to_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and tr_lower(value).strip() in ("true", "evet", "false", "hayır", "hayir"):
        return tr_lower(value).strip() in ("true", "evet")
    return None


def parse_opinion(data: dict[str, Any], raw: str, provider: str) -> LLMOpinion | None:
    """LLM JSON çıktısını doğrular; geçersizse None döndürür."""
    level = normalize_level(data.get("level"))
    is_risky = _to_bool(data.get("is_risky"))
    explanation = str(data.get("explanation", "")).strip()
    suggestion = data.get("suggestion", "")
    if isinstance(suggestion, list):
        suggestion = " ".join(f"• {s}" for s in suggestion)
    suggestion = str(suggestion).strip()
    if level is None or is_risky is None or not explanation:
        return None
    cited = data.get("cited_sources", [])
    if isinstance(cited, str):
        cited = [cited]
    cited = [str(c).strip() for c in cited if str(c).strip()]
    return LLMOpinion(level=level, is_risky=is_risky, explanation=explanation,
                      suggestion=suggestion, raw_response=raw, provider=provider, cited_sources=cited)


class ExplainerAgent(BaseAgent):
    """LLM (varsa) veya hazır metinlerle açıklama üreten ajan."""

    name = "Açıklayıcı (LLM)"

    def __init__(self, llm: LLMClient | None, explanations: dict[str, Any], lexicon=None,
                 use_llm: bool = True, threshold: float = config.LLM_CALL_THRESHOLD) -> None:
        super().__init__()
        self.llm = llm or NullLLMClient()
        self.explanations = explanations
        self.lexicon = lexicon
        self.use_llm = use_llm
        self.threshold = threshold
        if not use_llm:
            self.name = "Açıklayıcı (hazır metin)"

    def _category_description(self, category: str) -> str:
        if self.lexicon and category in self.lexicon.categories:
            return self.lexicon.categories[category].description
        return ""

    def ask_llm(self, finding: Finding, contract_type: str) -> LLMOpinion | None:
        system, user = build_explainer_prompt(
            category_label=config.CATEGORY_LABELS.get(finding.category, finding.category),
            category_description=self._category_description(finding.category),
            clause_label=finding.clause.label,
            clause_text=finding.clause.text,
            extracted=finding.extracted,
            notes=finding.legal_notes,
            contract_type=contract_type,
        )
        data, raw = self.llm.generate_json(system, user, RETRY_SUFFIX)
        opinion = parse_opinion(data, raw, self.llm.display_name)
        if opinion is None:
            raise LLMError("LLM yanıtı şemaya uymuyor.")
        return opinion

    def run(self, context: dict[str, Any]) -> dict[str, Any]:
        started = time.perf_counter()
        result = context["result"]
        llm_ok = self.use_llm and self.llm.is_available()
        asked = failed = 0
        for finding in result.findings:
            finding.explanation, finding.suggestion = template_explanation(
                finding, result.contract_type, self.explanations
            )
            if not llm_ok or finding.clause_score < self.threshold:
                continue
            asked += 1
            try:
                opinion = self.ask_llm(finding, result.contract_type)
            except LLMError as exc:
                failed += 1
                self.logger.warning("LLM açıklaması alınamadı (%s); hazır metin kullanılıyor.", exc)
                continue
            finding.llm_opinion = opinion
            finding.explanation = opinion.explanation
            finding.suggestion = opinion.suggestion or finding.suggestion
        context["llm_calls"] = context.get("llm_calls", 0) + asked
        if self.use_llm and not llm_ok:
            note = "LLM erişilemez; tüm bulgular için hazır açıklama metinleri kullanıldı"
            msg = getattr(self.llm, "status_message", "")
            result.warnings.append(f"ℹ️ Yapay zekâ (LLM) kullanılamadı, hazır açıklamalar gösteriliyor. {msg}".strip())
        elif self.use_llm:
            note = f"{asked} bulgu LLM'e soruldu ({failed} hata → hazır metin), sağlayıcı: {self.llm.display_name}"
        else:
            note = f"{len(result.findings)} bulgu için hazır açıklama metni kullanıldı"
        self.add_trace(context, "Sade dille açıklama", started, note)
        return context
