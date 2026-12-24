# src/workflow/scorer.py
"""Kural tabanlı, deterministik 0–100 risk skoru.

Formül (README'de de belgelenmiştir):

Madde puanı (0–100):
    base = min(1.0, Σ(kural.ağırlık) / 2)          # 2 güçlü eşleşme = tam doygunluk
                                                    # (aynı kural bir maddede tek sayılır)
    amp  = min(0.5, Σ(artırıcı.bonus))              # "derhal", "gerekçesiz" vb.
    ext  = extracted_bonus(kategori, değerler)      # 0–0.3 arası
    neg  = 0.5 (negatif kural eşleştiyse) | 1.0
    madde_puanı = 100 * min(1.0, base + amp + ext) * neg

Kategori puanı:
    kat_puanı = min(100, max_s + 0.15 * Σ(diğer s))

Toplam skor:
    ağırlıklı_ortalama = Σ_k (ağırlık_k / 100 * kat_puanı_k)   # ağırlıklar risk_lexicon.json'da, toplam 100
    toplam = min(100, max(ağırlıklı_ortalama, 0.8 * en_yüksek_madde_puanı))

Sözleşme seviyesi:
    seviye = level_for(toplam); herhangi bir madde "kritik" ise seviye en az "yüksek".

LLM bu skoru belirlemez ve değiştirmez.
"""
from __future__ import annotations

import re

import config
from src.models import ExtractedValue, Finding
from src.workflow.cleaner import tr_lower, tr_upper
from src.workflow.extractor import to_try

_NOTICE_HINT = re.compile(r"bildirim|ihbar|önce(den)?|ihtar")
# Süre bonusunun rekabet yasağı sayılması için maddede bulunması gereken bağlam
_NONCOMPETE_HINT = re.compile(
    r"rekabet|rakip|çalışma(?:yacak|z)|çalışama(?:z|yacak)|faaliyet\w*\s+(?:bulunma|gösterme)"
    r"|ayrıl\w*\s+(?:sonra|itibaren)|ayrılış\w*"
)


def level_for(score: float) -> str:
    """0–100 skoru risk seviyesine eşler (`config.RISK_LEVELS`)."""
    level = config.RISK_LEVELS[0][2]
    for lower, _upper, name, _hint in config.RISK_LEVELS:
        if score >= lower:
            level = name
    return level


def level_hint(level: str) -> str:
    """Seviye için önerilen eylem metni."""
    for _l, _u, name, hint in config.RISK_LEVELS:
        if name == level:
            return hint
    return ""


def _annual_rate(v: ExtractedValue) -> float:
    rate = float(v.value)
    if v.unit == "%/ay":
        return rate * 12
    if v.unit == "%/gün":
        return rate * 365
    return rate


def extracted_bonus(category: str, values: list[ExtractedValue], clause_text: str = "") -> float:
    """Çıkarılan değerlere göre 0–0.3 arası ek puan hesaplar (eşikler `config` içinde)."""
    bonus = 0.0
    # Dövizli tutarlar config.FX_RATES_TRY'deki yaklaşık sabit kurla TL'ye çevrilir
    amounts = [
        tl for tl in (to_try(float(v.value), v.unit) for v in values if v.kind == "amount") if tl is not None
    ]
    multipliers = [float(v.value) for v in values if v.kind == "multiplier"]
    durations = [float(v.value) for v in values if v.kind == "duration"]
    rates = [_annual_rate(v) for v in values if v.kind == "percentage"]
    lowered = tr_lower(clause_text)

    if category == "cezai_sart":
        if amounts:
            top = max(amounts)
            if top >= config.PENALTY_HIGH_AMOUNT:
                bonus += 0.3
            elif top >= config.PENALTY_MID_AMOUNT:
                bonus += 0.2
        if multipliers and max(multipliers) >= config.PENALTY_RENT_MULTIPLE:
            bonus += 0.2
    if category in ("tek_tarafli_fesih", "otomatik_yenileme") and durations and _NOTICE_HINT.search(lowered):
        shortest = min(durations)
        if shortest <= config.NOTICE_VERY_SHORT_DAYS:
            bonus += 0.3
        elif shortest <= config.NOTICE_SHORT_DAYS:
            bonus += 0.15
    if category == "gizlilik_rekabet_yasagi" and durations and _NONCOMPETE_HINT.search(lowered):
        if max(durations) > config.NONCOMPETE_MAX_DAYS:
            bonus += 0.3
    if category in ("cezai_sart", "otomatik_yenileme") and rates:
        if max(rates) >= config.RATE_HIGH_PERCENT:
            bonus += 0.2
    return min(config.EXTRACTED_BONUS_CAP, round(bonus, 4))


def _per_rule_max(finding: Finding, kind: str) -> dict[str, float]:
    """Aynı kuralın bir maddede birden çok eşleşmesi tek sayılır (kural başına en yüksek ağırlık)."""
    best: dict[str, float] = {}
    for m in finding.matches:
        if m.kind == kind:
            best[m.rule_id] = max(best.get(m.rule_id, 0.0), m.weight)
    return best


def score_finding(finding: Finding) -> float:
    """Bulgunun madde puanını hesaplar, `finding` üzerine yazar ve döndürür."""
    pos_sum = sum(_per_rule_max(finding, "positive").values())
    amp_sum = sum(_per_rule_max(finding, "amplifier").values())
    base = min(1.0, pos_sum / config.RULE_SATURATION)
    amp = min(config.AMPLIFIER_CAP, amp_sum)
    ext = extracted_bonus(finding.category, finding.extracted, finding.clause.text)
    neg = config.NEGATIVE_FACTOR if finding.has_negative else 1.0
    score = round(100.0 * min(1.0, base + amp + ext) * neg, 1)
    finding.clause_score = score
    finding.severity = level_for(score)
    finding.score_breakdown = {
        "base": round(base, 4),
        "amp": round(amp, 4),
        "ext": round(ext, 4),
        "neg": neg,
        "score": score,
    }
    return score


def counts_toward_score(finding: Finding) -> bool:
    """Bulgu skora girer mi? Yalnızca madde puanı `config.CLAUSE_RISK_THRESHOLD` ve üstüyse (eşik tek yerden okunur).

    Eşiğin altındaki bulgular "düşük puanlı eşleşme"dir: listede ve raporda görünür, kategori ve toplam skora girmez.
    """
    return finding.clause_score >= config.CLAUSE_RISK_THRESHOLD


def scoring_findings(findings: list[Finding]) -> list[Finding]:
    """Skora giren (eşik ve üstü) bulgular."""
    return [f for f in findings if counts_toward_score(f)]


def category_scores(findings: list[Finding]) -> dict[str, float]:
    """Her kategori için kat_puanı = min(100, max + 0.15 * Σ diğerleri); yalnızca eşik ve üstü bulgularla."""
    return category_scores_all(scoring_findings(findings))


def category_scores_all(findings: list[Finding]) -> dict[str, float]:
    """Verilen TÜM bulgularla kategori puanı (eşik filtresi YOK). Skorlama bunu doğrudan kullanmaz; `category_scores`
    filtreleyip buraya verir. Eski (B öncesi) hesabı yeniden üretmek için de kullanılır (src/evaluation/skor_ornegi.py)."""
    result: dict[str, float] = {}
    for cat in config.CATEGORIES:
        scores = sorted((f.clause_score for f in findings if f.category == cat), reverse=True)
        if not scores:
            result[cat] = 0.0
            continue
        value = scores[0] + config.OTHER_CLAUSE_CONTRIB * sum(scores[1:])
        result[cat] = round(min(100.0, value), 1)
    return result


def weighted_average(cat_scores: dict[str, float], weights: dict[str, float]) -> float:
    """Kategori puanlarının ağırlıklı ortalaması (ağırlıklar risk sözlüğünden, toplam 100)."""
    return sum(weights[k] / 100.0 * cat_scores.get(k, 0.0) for k in config.CATEGORIES)


def total_score(cat_scores: dict[str, float], weights: dict[str, float], max_clause_score: float = 0.0) -> float:
    """Toplam skor = min(100, max(ağırlıklı ortalama, 0,8 × en yüksek madde puanı)).

    İkinci terim, tek bir felaket maddenin (ör. 5 milyon TL cezai şart) beş kategoriye
    bölünerek "düşük risk" görünmesini engeller.
    """
    floor = config.TOTAL_MAX_CLAUSE_FACTOR * max_clause_score
    return round(min(100.0, max(weighted_average(cat_scores, weights), floor)), 1)


def contract_level(total: float, findings: list[Finding]) -> str:
    """Sözleşme seviyesi: skora göre seviye; herhangi bir madde kritikse en az `CRITICAL_CLAUSE_MIN_LEVEL`."""
    level = level_for(total)
    floor = config.CRITICAL_CLAUSE_MIN_LEVEL
    if any(f.severity == "kritik" for f in findings) and config.LEVEL_ORDER[level] < config.LEVEL_ORDER[floor]:
        return floor
    return level


def score_all(findings: list[Finding], weights: dict[str, float]) -> tuple[float, str, dict[str, float]]:
    """Tüm bulguları puanlar; kategori ve toplam skoru YALNIZCA eşik ve üstü bulgulardan hesaplar.

    Döndürür: (toplam, seviye, kategori_puanları). Riskli (eşik üstü) bulgu yoksa toplam ve tüm kategori puanları 0'dır.

    `weights`: kategori ağırlıkları (`RiskLexicon.weights`, tek kaynak risk_lexicon.json).
    """
    for f in findings:
        score_finding(f)
    scoring = scoring_findings(findings)           # eşik altı bulgular skora girmez
    cats = category_scores(scoring)
    top = max((f.clause_score for f in scoring), default=0.0)
    total = total_score(cats, weights, top)
    return total, contract_level(total, scoring), cats


def _tr_num(value: float) -> str:
    return f"{value:g}".replace(".", ",")


def explain_score(
    findings: list[Finding],
    cat_scores: dict[str, float],
    total: float,
    weights: dict[str, float],
    level: str | None = None,
) -> str:
    """Skorun nasıl oluştuğunu adım adım Türkçe metin olarak açıklar."""
    factor = _tr_num(config.TOTAL_MAX_CLAUSE_FACTOR)
    level = level or level_for(total)
    all_findings, findings = findings, scoring_findings(findings)
    n_low = len(all_findings) - len(findings)
    thr = _tr_num(config.CLAUSE_RISK_THRESHOLD)
    avg = weighted_average(cat_scores, weights)
    top = max((f.clause_score for f in findings), default=0.0)
    lines = [
        "Skor nasıl hesaplandı?",
        "1) Her madde, risk sözlüğündeki kurallarla tarandı. Madde puanı = "
        "100 × min(1, taban + artırıcı + değer_bonusu) × negatif_çarpan.",
        "   taban = min(1, Σ kural ağırlığı / 2); artırıcı ≤ 0,5; değer bonusu ≤ 0,3; "
        "aynı cümlede karşılıklılık gibi negatif bir ifade varsa çarpan 0,5.",
        f"2) Kategori puanı = en yüksek madde puanı + 0,15 × diğer maddelerin puanları (en fazla 100). "
        f"YALNIZCA {thr} ve üzeri puanlı maddeler hesaba girer; eşik altı bulgular (düşük puanlı eşleşme) listede görünür ama skora girmez.",
        "3) Ağırlıklı ortalama = Σ (kategori ağırlığı / 100 × kategori puanı); ağırlıklar risk_lexicon.json'dan.",
        f"4) Toplam skor = max(ağırlıklı ortalama, {factor} × en yüksek madde puanı), en fazla 100.",
        f"5) Herhangi bir madde kritikse sözleşme seviyesi en az {tr_upper(config.CRITICAL_CLAUSE_MIN_LEVEL)} olur.",
        "",
        "Kategori katkıları:",
    ]
    for cat in config.CATEGORIES:
        w = weights.get(cat, 0.0)
        cs = cat_scores.get(cat, 0.0)
        n = sum(1 for f in findings if f.category == cat)
        lines.append(
            f"  • {config.CATEGORY_LABELS[cat]} (ağırlık {w:g}): kategori puanı {cs:.1f}, "
            f"{n} madde → katkı {w / 100 * cs:.1f}"
        )
    ranked = sorted(findings, key=lambda f: -f.clause_score)[:5]
    if ranked:
        lines.append("")
        lines.append("En yüksek puanlı maddeler:")
        for f in ranked:
            b = f.score_breakdown
            lines.append(
                f"  • {f.clause.label} / {config.CATEGORY_LABELS.get(f.category, f.category)}: "
                f"taban {b.get('base', 0):.2f} + artırıcı {b.get('amp', 0):.2f} + değer {b.get('ext', 0):.2f}, "
                f"çarpan {b.get('neg', 1):.1f} → {f.clause_score:.1f}"
            )
    floor = config.TOTAL_MAX_CLAUSE_FACTOR * top
    lines.append("")
    if n_low:
        lines.append(f"Düşük puanlı eşleşme (< {thr} puan): {n_low} — skora dahil edilmedi.")
    if not findings:
        lines.append(f"{thr} puan ve üzeri riskli madde yok: tüm kategori puanları ve toplam skor 0.")
    lines.append(f"Ağırlıklı ortalama: {round(avg, 1):.1f}")
    lines.append(f"{factor} × en yüksek madde puanı: {factor} × {top:.1f} = {round(floor, 1):.1f}")
    note = ""
    if level != level_for(total):
        note = f" — kritik madde bulunduğu için seviye en az {tr_upper(config.CRITICAL_CLAUSE_MIN_LEVEL)}"
    lines.append(f"Toplam skor: {total:.1f} / 100 → seviye: {tr_upper(level)} ({level_hint(level)}){note}")
    return "\n".join(lines)


if __name__ == "__main__":
    for s in (0, 24, 24.9, 25, 49, 50, 74, 75, 100):
        print(s, level_for(s))
