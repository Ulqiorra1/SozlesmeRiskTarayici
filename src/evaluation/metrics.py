# src/evaluation/metrics.py
"""Madde düzeyi çok etiketli değerlendirme metrikleri (P / R / F1).

Her madde için gerçek (gold) ve tahmin edilen kategori kümeleri karşılaştırılır
(Lippi vd., 2019; Lagioia vd., 2022'deki cümle/madde düzeyi yaklaşım).
"Kaçırma oranı" = FN / (TP + FN): gerçekte riskli olup sistemin "risk yok"
dediği maddelerin oranı (Liu vd., 2025'teki "yanlış 'ilgili madde yok'" analizi).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Iterable


@dataclass
class CategoryMetrics:
    """Tek kategori (veya mikro toplam) için karışıklık sayıları ve metrikler."""

    category: str
    tp: int = 0
    fp: int = 0
    fn: int = 0
    tn: int = 0

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if (self.tp + self.fp) else 0.0

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if (self.tp + self.fn) else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if (p + r) else 0.0

    @property
    def miss_rate(self) -> float:
        """Yanlış "risk yok" oranı: FN / (TP + FN)."""
        return self.fn / (self.tp + self.fn) if (self.tp + self.fn) else 0.0

    @property
    def support(self) -> int:
        return self.tp + self.fn

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d.update(
            precision=round(self.precision, 4),
            recall=round(self.recall, 4),
            f1=round(self.f1, 4),
            miss_rate=round(self.miss_rate, 4),
            support=self.support,
        )
        return d


def compute_metrics(
    gold: list[set[str]], pred: list[set[str]], categories: Iterable[str]
) -> dict[str, Any]:
    """Kategori bazlı, mikro ve makro metrikleri hesaplar.

    Args:
        gold: Her madde için gerçek kategori kümesi.
        pred: Her madde için tahmin edilen kategori kümesi (aynı sırada).
        categories: Değerlendirilecek kategoriler.

    Returns:
        {"per_category": {...}, "micro": {...}, "macro": {...}, "confusion": [...]}
    """
    if len(gold) != len(pred):
        raise ValueError("gold ve pred uzunlukları eşit olmalı.")
    cats = list(categories)
    per_cat = {c: CategoryMetrics(c) for c in cats}
    for g, p in zip(gold, pred):
        for c in cats:
            in_g, in_p = c in g, c in p
            m = per_cat[c]
            if in_g and in_p:
                m.tp += 1
            elif in_p:
                m.fp += 1
            elif in_g:
                m.fn += 1
            else:
                m.tn += 1
    micro = CategoryMetrics(
        "mikro",
        tp=sum(m.tp for m in per_cat.values()),
        fp=sum(m.fp for m in per_cat.values()),
        fn=sum(m.fn for m in per_cat.values()),
        tn=sum(m.tn for m in per_cat.values()),
    )
    # Makro ortalama YALNIZCA desteği (gold pozitif sayısı) > 0 olan kategorilerle alınır:
    # hiç pozitifi olmayan bir kategorinin recall'u tanımsızdır, 0 sayılması ortalamayı haksız düşürür.
    macro_cats = [c for c, m in per_cat.items() if m.support > 0]
    n = len(macro_cats) or 1
    macro = {
        key: round(sum(getattr(per_cat[c], attr) for c in macro_cats) / n, 4)
        for key, attr in (("precision", "precision"), ("recall", "recall"), ("f1", "f1"), ("miss_rate", "miss_rate"))
    }
    macro["categories"] = macro_cats
    macro["excluded_zero_support"] = [c for c in cats if c not in macro_cats]
    confusion = [
        {"Kategori": c, "TP": m.tp, "FP": m.fp, "FN": m.fn, "TN": m.tn} for c, m in per_cat.items()
    ]
    return {
        "per_category": {c: m.to_dict() for c, m in per_cat.items()},
        "micro": micro.to_dict(),
        "macro": macro,
        "confusion": confusion,
        "n_clauses": len(gold),
    }


if __name__ == "__main__":
    g = [{"a"}, {"a", "b"}, set(), {"b"}]
    p = [{"a"}, {"a"}, {"b"}, {"b"}]
    import json

    print(json.dumps(compute_metrics(g, p, ["a", "b"]), indent=2))
