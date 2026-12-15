# src/evaluation/stats.py
"""Güven aralığı (bootstrap) ve yapılar arası karşılaştırma (McNemar) hesapları.

Girdi: G ve P — (birim sayısı × kategori sayısı) boolean matrisleri; G gold, P tahmin.
Tüm yapılar AYNI birimler üzerinde değerlendirildiği için örneklem indeksleri yapılar arasında
ortaktır (eşleştirilmiş bootstrap) ve McNemar testi birim × kategori hücreleri üzerinde eşleştirilir.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


@dataclass
class Estimate:
    """Nokta tahmini ve %95 yüzdelik (percentile) bootstrap aralığı."""

    value: float
    low: float
    high: float

    def fmt(self) -> str:
        return f"{self.value:.3f} [{self.low:.3f}–{self.high:.3f}]"


def _prf(tp: np.ndarray, fp: np.ndarray, fn: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Elementwise P/R/F1; payda 0 ise 0 (metrics.py ile aynı kural)."""
    with np.errstate(divide="ignore", invalid="ignore"):
        p = np.where(tp + fp > 0, tp / (tp + fp), 0.0)
        r = np.where(tp + fn > 0, tp / (tp + fn), 0.0)
        f = np.where(p + r > 0, 2 * p * r / (p + r), 0.0)
    return p, r, f


def metric_vector(G: np.ndarray, P: np.ndarray) -> dict[str, np.ndarray | float]:
    """Tek örneklem için tüm metrikler. Makro: yalnızca bu örneklemde desteği > 0 olan kategoriler."""
    tp = (G & P).sum(axis=0).astype(float)
    fp = (~G & P).sum(axis=0).astype(float)
    fn = (G & ~P).sum(axis=0).astype(float)
    p, r, f = _prf(tp, fp, fn)
    support = tp + fn
    has = support > 0
    mp, mr, mf = _prf(tp.sum(keepdims=True), fp.sum(keepdims=True), fn.sum(keepdims=True))
    return {
        "cat_p": np.where(has, p, np.nan), "cat_r": np.where(has, r, np.nan), "cat_f1": np.where(has, f, np.nan),
        "micro_p": float(mp[0]), "micro_r": float(mr[0]), "micro_f1": float(mf[0]),
        "macro_p": float(p[has].mean()) if has.any() else float("nan"),
        "macro_r": float(r[has].mean()) if has.any() else float("nan"),
        "macro_f1": float(f[has].mean()) if has.any() else float("nan"),
    }


def bootstrap_indices(n_units: int, n_samples: int, seed: int) -> np.ndarray:
    """(n_samples × n_units) örneklem indeksleri (yerine koyarak). Yapılar arasında paylaşılır."""
    return np.random.default_rng(seed).integers(0, n_units, size=(n_samples, n_units))


def bootstrap_metrics(G: np.ndarray, P: np.ndarray, indices: np.ndarray, level: float = 0.95) -> dict[str, object]:
    """Her metrik için nokta tahmini + yüzdelik bootstrap aralığı.

    Dönüş: {"micro_p": Estimate, ..., "cat_p": [Estimate|None]*K, ...}. Desteği 0 olan kategori
    için None. Bir örneklemde kategorinin desteği 0 ise o örneklem o kategorinin aralığına girmez.
    """
    point = metric_vector(G, P)
    samples = [metric_vector(G[idx], P[idx]) for idx in indices]
    alpha = (1 - level) / 2 * 100
    out: dict[str, object] = {}
    for key, val in point.items():
        stack = np.array([s[key] for s in samples], dtype=float)
        if isinstance(val, np.ndarray):
            ests: list[Estimate | None] = []
            for k in range(len(val)):
                col = stack[:, k]
                col = col[~np.isnan(col)]
                if np.isnan(val[k]) or len(col) == 0:
                    ests.append(None)
                else:
                    ests.append(Estimate(float(val[k]), float(np.percentile(col, alpha)),
                                         float(np.percentile(col, 100 - alpha))))
            out[key] = ests
        else:
            col = stack[~np.isnan(stack)]
            out[key] = (Estimate(val, float(np.percentile(col, alpha)), float(np.percentile(col, 100 - alpha)))
                        if len(col) and not math.isnan(val) else None)
    return out


def mcnemar(G: np.ndarray, P_a: np.ndarray, P_b: np.ndarray) -> dict[str, float | int]:
    """Eşleştirilmiş McNemar testi (tam iki yanlı binom; sürekli düzeltme gerekmez).

    Birim: (birim, kategori) hücresi; sonuç: tahmin gold'a eşit mi? b = yalnızca A doğru,
    c = yalnızca B doğru. H0: iki yapının hata oranı eşit.
    """
    ok_a, ok_b = (P_a == G), (P_b == G)
    b = int((ok_a & ~ok_b).sum())
    c = int((~ok_a & ok_b).sum())
    n = b + c
    if n == 0:
        return {"only_a_correct": b, "only_b_correct": c, "discordant": 0, "p_value": 1.0}
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2**n
    return {"only_a_correct": b, "only_b_correct": c, "discordant": n, "p_value": min(1.0, 2 * tail)}
