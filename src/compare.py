# src/compare.py
"""İki sözleşmenin tarama sonuçlarını karşılaştırır (kural tabanlı, LLM'siz)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import config
from src.models import ScanResult


@dataclass
class ComparisonResult:
    """İki sözleşmenin karşılaştırma çıktısı."""

    name_a: str
    name_b: str
    score_a: float
    score_b: float
    level_a: str
    level_b: str
    score_diff: float
    category_rows: list[dict[str, Any]] = field(default_factory=list)
    only_in_a: list[str] = field(default_factory=list)
    only_in_b: list[str] = field(default_factory=list)
    summary: str = ""

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


def _risky_categories(result: ScanResult) -> set[str]:
    return {f.category for f in result.risky_findings}


def compare_results(a: ScanResult, b: ScanResult) -> ComparisonResult:
    """İki `ScanResult`'ı karşılaştırır."""
    rows = []
    for k in config.CATEGORIES:
        sa, sb = a.category_scores.get(k, 0.0), b.category_scores.get(k, 0.0)
        rows.append({
            "Kategori": config.CATEGORY_LABELS[k],
            "key": k,
            "A": sa,
            "B": sb,
            "Fark (B − A)": round(sb - sa, 1),
        })
    cats_a, cats_b = _risky_categories(a), _risky_categories(b)
    only_a = [config.CATEGORY_LABELS[k] for k in config.CATEGORIES if k in cats_a - cats_b]
    only_b = [config.CATEGORY_LABELS[k] for k in config.CATEGORIES if k in cats_b - cats_a]
    diff = round(b.total_score - a.total_score, 1)
    if abs(diff) < 5:
        summary = (
            f"İki sözleşmenin risk skorları birbirine yakın ({a.total_score:.1f} ve {b.total_score:.1f}). "
            "Karar verirken kategori bazındaki farklara bakmanız önerilir."
        )
    else:
        safer, riskier = (a, b) if diff > 0 else (b, a)
        summary = (
            f"Kural tabanlı skora göre '{safer.file_name}' ({safer.total_score:.1f}, {safer.level}) "
            f"sizin için '{riskier.file_name}' sözleşmesinden ({riskier.total_score:.1f}, {riskier.level}) "
            f"daha az riskli görünüyor (fark: {abs(diff):.1f} puan)."
        )
    return ComparisonResult(
        name_a=a.file_name, name_b=b.file_name,
        score_a=a.total_score, score_b=b.total_score,
        level_a=a.level, level_b=b.level, score_diff=diff,
        category_rows=rows, only_in_a=only_a, only_in_b=only_b, summary=summary,
    )


def format_comparison(cmp: ComparisonResult) -> str:
    """Karşılaştırmayı düz metin tablo olarak biçimlendirir (CLI için)."""
    lines = [
        f"A: {cmp.name_a} → {cmp.score_a:.1f} ({cmp.level_a})",
        f"B: {cmp.name_b} → {cmp.score_b:.1f} ({cmp.level_b})",
        f"Toplam skor farkı (B − A): {cmp.score_diff:+.1f}",
        "",
        f"{'Kategori':32s} {'A':>7s} {'B':>7s} {'Fark':>7s}",
    ]
    for r in cmp.category_rows:
        lines.append(f"{r['Kategori']:32s} {r['A']:7.1f} {r['B']:7.1f} {r['Fark (B − A)']:+7.1f}")
    lines.append("")
    lines.append("Yalnızca A'da riskli: " + (", ".join(cmp.only_in_a) or "—"))
    lines.append("Yalnızca B'de riskli: " + (", ".join(cmp.only_in_b) or "—"))
    lines.append("")
    lines.append(cmp.summary)
    return "\n".join(lines)
