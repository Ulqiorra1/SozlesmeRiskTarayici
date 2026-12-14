# src/agents/critic.py
"""Denetçi (Critic) ajan: kural tabanlı görüş ile LLM görüşünü karşılaştırır.

Wong vd. (2023) self-consistency ve Raptopoulos vd. (2025) PAKTON'daki
sorgulayıcı (Interrogator) fikrinden esinlenilmiştir. Denetçi SKORU
DEĞİŞTİRMEZ; yalnızca uyarı üretir.
"""
from __future__ import annotations

import re
import time
from typing import Any

import config
from src.agents.base import BaseAgent
from src.models import Finding, LegalNote, ScanResult
from src.utils import norm

STRONG_DIVERGENCE = (
    "⚠️ Kural tabanlı tarayıcı ile yapay zekâ görüşü belirgin şekilde ayrışıyor. "
    "Bu maddeyi dikkatle okuyun ve gerekirse uzmana danışın."
)
MILD_DIVERGENCE = (
    "ℹ️ Kural tabanlı seviye ({rule}) ile yapay zekâ seviyesi ({llm}) arasında bir kademe fark var."
)
POSSIBLE_FALSE_ALARM = (
    "⚠️ Olası yanlış alarm veya bağlama bağlı risk: kurallar maddeyi riskli buldu, "
    "yapay zekâ riskli görmedi. Maddeyi bağlamıyla birlikte değerlendirin."
)
# Kural puanı eşiğin altındayken LLM'in riskli bulduğu maddeler. LLM şu an yalnızca puanı
# LLM_CALL_THRESHOLD (25) üzerindeki maddelere sorulduğundan bu dal ancak C modunda tüm maddeler
# LLM'e gönderildiğinde (planlanan değişiklik) tetiklenir; o değişiklik için korunuyor.
LLM_MORE_RISKY = (
    "⚠️ Yapay zekâ bu maddeyi riskli buldu ancak kural puanı düşük. Kural setinin kaçırdığı bir risk olabilir."
)
UNKNOWN_SOURCE = (
    "⚠️ Yapay zekâ, bilgi tabanında bulunmayan bir kaynağa atıf yaptı ({sources}); doğrulanmamış olabilir."
)
UNKNOWN_NUMBER = (
    "⚠️ Yapay zekâ açıklamasında madde metninde geçmeyen sayı(lar) var ({numbers}); açıklamayı metinle karşılaştırın."
)
LAWYER_WARNING = (
    "⚖️ Bu sözleşmede {n} adet yüksek veya kritik riskli madde bulundu. İmzalamadan önce bir avukata danışmanız önerilir."
)
AMBIGUOUS_WARNING = (
    "❓ {n} maddede kural ve yapay zekâ görüşleri ayrışıyor; belirsiz maddeler için avukata danışmanız önerilir."
)

_NUM_RE = re.compile(r"\d+(?:[.,]\d+)*")


def _numbers(text: str) -> set[str]:
    """Metindeki sayıları normalleştirilmiş (ayırıcısız) hâlde döndürür; aralıkları (179–182) açar."""
    nums: set[str] = set()
    for raw in _NUM_RE.findall(text):
        cleaned = raw.replace(".", "").split(",")[0].lstrip("0") or "0"
        nums.add(cleaned)
    for a, b in re.findall(r"(\d+)\s*[–-]\s*(\d+)", text):
        lo, hi = int(a), int(b)
        if 0 < hi - lo <= 20:
            nums.update(str(i) for i in range(lo, hi + 1))
    return nums


def unknown_sources(cited: list[str], notes: list[LegalNote]) -> list[str]:
    """LLM'in atıf yaptığı ama getirilen notlarda olmayan kaynakları döndürür."""
    note_nums = set().union(*[_numbers(n.source) for n in notes]) if notes else set()
    note_texts = [norm(n.source + " " + n.title, alnum=True) for n in notes]
    bad: list[str] = []
    for src in cited:
        nums = _numbers(src)
        # Kanun numarası (6098 vb.) dışındaki madde numaraları notlarda geçmeli
        if nums:
            if not nums.issubset(note_nums):
                bad.append(src)
        elif not any(norm(src, alnum=True) and norm(src, alnum=True) in t for t in note_texts):
            bad.append(src)
    return bad


def unknown_numbers(explanation: str, finding: Finding) -> list[str]:
    """Açıklamada geçen ama madde metni / notlar / çıkarılan değerlerde olmayan sayılar."""
    allowed = _numbers(finding.clause.text)
    for n in finding.legal_notes:
        allowed |= _numbers(n.source) | _numbers(n.text)
    for v in finding.extracted:
        allowed |= _numbers(str(v.value)) | _numbers(v.raw)
    allowed |= {str(i) for i in range(0, 11)}  # küçük sayılar (cümle içi sayım) göz ardı edilir
    return sorted(n for n in _numbers(explanation) if n not in allowed)


def review_finding(finding: Finding) -> list[str]:
    """Tek bir bulgu için Denetçi uyarılarını üretir."""
    op = finding.llm_opinion
    if op is None:
        return []
    warnings: list[str] = []
    rule_level = config.LEVEL_ORDER.get(finding.severity, 0)
    llm_level = config.LEVEL_ORDER.get(op.level, 0)
    diff = abs(rule_level - llm_level)
    rule_risky = finding.clause_score >= config.CLAUSE_RISK_THRESHOLD
    if diff >= 2:
        warnings.append(STRONG_DIVERGENCE)
    elif diff == 1:
        warnings.append(MILD_DIVERGENCE.format(rule=finding.severity, llm=op.level))
    if rule_risky and not op.is_risky:
        warnings.append(POSSIBLE_FALSE_ALARM)
    elif not rule_risky and op.is_risky:
        warnings.append(LLM_MORE_RISKY)
    bad_sources = unknown_sources(op.cited_sources, finding.legal_notes)
    if bad_sources:
        warnings.append(UNKNOWN_SOURCE.format(sources=", ".join(bad_sources)))
    bad_numbers = unknown_numbers(op.explanation + " " + op.suggestion, finding)
    if bad_numbers:
        warnings.append(UNKNOWN_NUMBER.format(numbers=", ".join(bad_numbers)))
    return warnings


def is_ambiguous(finding: Finding) -> bool:
    """Kural ve LLM görüşü belirgin şekilde ayrışıyor mu?"""
    op = finding.llm_opinion
    if op is None:
        return False
    diff = abs(config.LEVEL_ORDER.get(finding.severity, 0) - config.LEVEL_ORDER.get(op.level, 0))
    rule_risky = finding.clause_score >= config.CLAUSE_RISK_THRESHOLD
    return diff >= 2 or rule_risky != op.is_risky


def contract_level_warnings(result: ScanResult) -> list[str]:
    """Sözleşme düzeyinde uyarılar (kural tabanlı; tüm modlarda kullanılabilir)."""
    warnings: list[str] = []
    high = {f.clause.id for f in result.findings if f.severity in ("yüksek", "kritik")}
    if len(high) >= 3:
        warnings.append(LAWYER_WARNING.format(n=len(high)))
    ambiguous = sum(1 for f in result.findings if is_ambiguous(f))
    if ambiguous:
        warnings.append(AMBIGUOUS_WARNING.format(n=ambiguous))
    return warnings


class CriticAgent(BaseAgent):
    """Kural seviyesi ile LLM görüşünü karşılaştıran denetçi ajan."""

    name = "Denetçi (Critic)"

    def run(self, context: dict[str, Any]) -> dict[str, Any]:
        started = time.perf_counter()
        result: ScanResult = context["result"]
        reviewed = flagged = 0
        for finding in result.findings:
            if finding.llm_opinion is None:
                continue
            reviewed += 1
            warnings = review_finding(finding)
            if warnings:
                flagged += 1
                finding.critic_warning = " ".join(warnings)
                for w in warnings:
                    if w.startswith("⚠️"):
                        result.warnings.append(
                            f"{finding.clause.label} ({config.CATEGORY_LABELS.get(finding.category, finding.category)}): {w}"
                        )
        for w in contract_level_warnings(result):
            if w not in result.warnings:
                result.warnings.append(w)
        self.add_trace(context, "Tutarlılık denetimi", started, f"{reviewed} görüş incelendi, {flagged} bulguda uyarı")
        return context
