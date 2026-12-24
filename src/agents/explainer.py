# src/agents/explainer.py
"""Açıklayıcı ajan: bulguları sade Türkçe ile açıklar.

Her bulgu için önce kural tabanlı açıklama (`data/explanations.json` hazır metinleri,
çıkarılan değerlerle doldurulmuş) üretilir; bu açıklama HİÇBİR durumda LLM çıktısıyla
ezilmez. LLM erişilebilirse ve bulgu puanı eşik (25) üzerindeyse LLM'den JSON biçiminde
ayrı bir "yapay zekâ görüşü" (`finding.llm_opinion`) alınır; arayüz ve rapor ikisini yan yana gösterir.

Koruma önlemleri:
- Harici API (OpenAI-uyumlu) için kullanıcının açık onayı gerekir (`allow_external`).
- Toplam zaman bütçesi (`config.LLM_TOTAL_BUDGET_SECONDS`): aşılırsa kalan maddeler hazır metinle kalır;
  her isteğin zaman aşımı kalan bütçeyi geçmez.
- Devre kesici: `config.LLM_MAX_CONSECUTIVE_FAILURES` ardışık hatadan sonra LLM'e başka istek gönderilmez.
Bu ajan SKORU DEĞİŞTİRMEZ.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Callable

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


def parse_opinion(data: dict[str, Any] | None, raw: str, provider: str) -> LLMOpinion | None:
    """LLM JSON çıktısını şemaya göre doğrular; geçersizse None döndürür."""
    if not isinstance(data, dict):
        return None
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


BUDGET_WARNING = (
    "⚠️ Yapay zekâ için ayrılan toplam süre ({budget} sn) doldu; kalan {n} madde için yapay zekâ "
    "görüşü alınmadı, kural tabanlı açıklamalar gösteriliyor."
)
BREAKER_WARNING = (
    "⚠️ Yapay zekâ {n} ardışık istekte hata verdi; devre kesici açıldı ve kalan maddeler için "
    "hazır (kural tabanlı) açıklamalar kullanıldı. Son hata: {error}"
)
CONSENT_WARNING = (
    "ℹ️ Harici API'ye (OpenAI-uyumlu) metin gönderimi için açık onay verilmedi; yapay zekâ görüşü "
    "alınmadı, kural tabanlı açıklamalar gösteriliyor."
)


class ExplainerAgent(BaseAgent):
    """Kural tabanlı açıklamayı yazan ve (varsa) LLM'den ayrı bir ikinci görüş alan ajan."""

    name = "Açıklayıcı (LLM)"

    def __init__(
        self,
        llm: LLMClient | None,
        explanations: dict[str, Any],
        lexicon=None,
        use_llm: bool = True,
        threshold: float = config.LLM_CALL_THRESHOLD,
        allow_external: bool = False,
        clock: Callable[[], float] = time.monotonic,
        budget_seconds: float = config.LLM_TOTAL_BUDGET_SECONDS,
        max_consecutive_failures: int = config.LLM_MAX_CONSECUTIVE_FAILURES,
    ) -> None:
        super().__init__()
        self.llm = llm or NullLLMClient()
        self.explanations = explanations
        self.lexicon = lexicon
        self.use_llm = use_llm
        self.threshold = threshold
        self.allow_external = allow_external
        self.clock = clock
        self.budget_seconds = budget_seconds
        self.max_consecutive_failures = max_consecutive_failures
        if not use_llm:
            self.name = "Açıklayıcı (hazır metin)"

    def _category_description(self, category: str) -> str:
        if self.lexicon and category in self.lexicon.categories:
            return self.lexicon.categories[category].description
        return ""

    def build_prompt(self, finding: Finding, contract_type: str) -> tuple[str, str]:
        """Bir bulgu için (sistem, kullanıcı) istemi."""
        return build_explainer_prompt(
            category_label=config.CATEGORY_LABELS.get(finding.category, finding.category),
            category_description=self._category_description(finding.category),
            clause_label=finding.clause.label,
            clause_text=finding.clause.text,
            extracted=finding.extracted,
            notes=finding.legal_notes,
            contract_type=contract_type,
        )

    def ask_llm(self, finding: Finding, contract_type: str) -> LLMOpinion:
        """LLM'den şemaya uygun bir görüş alır; alamazsa LLMError fırlatır."""
        system, user = self.build_prompt(finding, contract_type)
        provider = self.llm.display_name
        opinion, _ = self.llm.generate_validated(
            system, user, lambda data, raw: parse_opinion(data, raw, provider), RETRY_SUFFIX
        )
        return opinion

    def run(self, context: dict[str, Any]) -> dict[str, Any]:
        started = time.perf_counter()
        result = context["result"]
        for finding in result.findings:  # kural tabanlı açıklama her zaman yazılır ve korunur
            finding.explanation, finding.suggestion = template_explanation(
                finding, result.contract_type, self.explanations
            )
        llm_ok = self.use_llm and self.llm.is_available()
        consent_missing = llm_ok and getattr(self.llm, "external", False) and not self.allow_external
        if consent_missing:
            llm_ok = False
            result.warnings.append(CONSENT_WARNING)
        eligible = [f for f in result.findings if f.clause_score >= self.threshold] if llm_ok else []
        asked = failed = consecutive = 0
        stop_note = ""
        budget_start = self.clock()
        default_timeout = self.llm.timeout
        try:
            for i, finding in enumerate(eligible):
                remaining = self.budget_seconds - (self.clock() - budget_start)
                if remaining <= 0:
                    result.warnings.append(BUDGET_WARNING.format(budget=self.budget_seconds, n=len(eligible) - i))
                    stop_note = "; zaman bütçesi doldu"
                    break
                self.llm.timeout = min(default_timeout, remaining)
                asked += 1
                try:
                    finding.llm_opinion = self.ask_llm(finding, result.contract_type)
                    consecutive = 0
                except LLMError as exc:
                    failed += 1
                    consecutive += 1
                    self.logger.warning("LLM görüşü alınamadı (%s); kural açıklaması kullanılıyor.", exc)
                    if consecutive >= self.max_consecutive_failures:
                        result.warnings.append(BREAKER_WARNING.format(n=consecutive, error=exc))
                        stop_note = "; devre kesici açıldı"
                        break
        finally:
            self.llm.timeout = default_timeout
        context["llm_calls"] = context.get("llm_calls", 0) + asked
        if self.use_llm and not self.llm.is_available():
            note = "LLM erişilemez; tüm bulgular için hazır açıklama metinleri kullanıldı"
            msg = getattr(self.llm, "status_message", "")
            result.warnings.append(f"ℹ️ Yapay zekâ (LLM) kullanılamadı, hazır açıklamalar gösteriliyor. {msg}".strip())
        elif consent_missing:
            note = "Harici API için onay yok; LLM çağrılmadı"
        elif self.use_llm:
            note = (f"{asked} bulgu LLM'e soruldu ({failed} hata → hazır metin), "
                    f"sağlayıcı: {self.llm.display_name}{stop_note}")
        else:
            note = f"{len(result.findings)} bulgu için hazır açıklama metni kullanıldı"
        self.add_trace(context, "Sade dille açıklama", started, note)
        return context
