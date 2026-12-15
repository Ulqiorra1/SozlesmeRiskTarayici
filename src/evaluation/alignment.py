# src/evaluation/alignment.py
"""Sistem maddelerini bir referans metindeki karakter aralıklarına bağlar ve örtüşmeyi ölçer.

Neden gerekli: Bağımsız test etiketleri, HAM düz metin üzerindeki karakter aralıklarıdır
(start, end). Sistem ise metni temizleyip kendi bölücüsüyle maddelere ayırır; madde ofsetleri
temizlenmiş metne göredir. Her iki taraf da kelime düzeyinde hizalanarak (difflib) sistem
maddesinin referans metindeki yeri bulunur. Aynı yöntem, bir fotoğrafın OCR metni ile elle
yazılmış referans metin arasında da çalışır (OCR hataları birkaç kelimeyi değiştirse de
çevresindeki kelimeler eşleştiği için madde yerini bulur).
"""
from __future__ import annotations

import difflib
import re
from typing import Sequence

from src.models import Clause
from src.utils import norm

_WORD_RE = re.compile(r"\w+", re.UNICODE)
# Bir maddenin kelimelerinin en az bu oranı referansta bulunamazsa madde "yerleştirilemedi" sayılır
MIN_MATCHED_WORD_RATIO = 0.5


def _tokens(text: str) -> list[tuple[str, int, int]]:
    """(normalleştirilmiş kelime, başlangıç, bitiş) üçlüleri; yalnızca harf/rakam içeren kelimeler."""
    out = []
    for m in _WORD_RE.finditer(text):
        word = norm(m.group(0), alnum=True)
        if word:
            out.append((word, m.start(), m.end()))
    return out


def locate_clauses(reference: str, clauses: Sequence[Clause]) -> list[tuple[int, int] | None]:
    """Her sistem maddesinin `reference` içindeki (start, end) aralığını döndürür.

    Maddenin kelimelerinin %50'sinden azı referansla eşleşirse o madde için None döner
    (örn. OCR metni çok bozuksa ya da madde referansta hiç yoksa).
    """
    ref = _tokens(reference)
    ref_words = [t[0] for t in ref]
    sys_words: list[str] = []
    owner: list[int] = []  # her sistem kelimesinin ait olduğu madde sırası
    counts = [0] * len(clauses)
    for i, clause in enumerate(clauses):
        for w, _, _ in _tokens(clause.text):
            sys_words.append(w)
            owner.append(i)
            counts[i] += 1
    matched: list[list[int]] = [[] for _ in clauses]  # madde → eşleşen referans kelime indeksleri
    sm = difflib.SequenceMatcher(None, ref_words, sys_words, autojunk=False)
    for a, b, size in sm.get_matching_blocks():
        for k in range(size):
            matched[owner[b + k]].append(a + k)
    spans: list[tuple[int, int] | None] = []
    for i in range(len(clauses)):
        n_words = counts[i]
        pos = sorted(matched[i])
        if not n_words or len(pos) / n_words < MIN_MATCHED_WORD_RATIO:
            spans.append(None)
            continue
        # Tek tük uzak eşleşmeleri (ör. "ve", "bir") ayıkla: medyana yakın olanları tut
        median = pos[len(pos) // 2]
        near = [p for p in pos if abs(p - median) <= 2 * n_words]
        spans.append((ref[near[0]][1], ref[near[-1]][2]))
    return spans


def overlap_ratio(a: tuple[int, int], b: tuple[int, int]) -> float:
    """İki aralığın kesişiminin KISA olan aralığın uzunluğuna oranı (0–1).

    Neden "kısa olana göre": Gold birimi bir cümle, sistem maddesi onu içeren paragraf olabilir
    (ya da tersi). Bölme ayrıntı düzeyi farkı tek başına "kaçırma"ya sayılmasın; ama iki aralık
    ancak biri diğerinin yarısından fazlasını kapsarsa eşleşir.
    """
    inter = min(a[1], b[1]) - max(a[0], b[0])
    shorter = min(a[1] - a[0], b[1] - b[0])
    return max(0, inter) / shorter if shorter > 0 else 0.0
