# src/workflow/pipeline.py
"""Workflow katmanını uçtan uca çalıştırır: oku → temizle → böl → tara → çıkar → skorla.

Bu katman skoru üreten TEK katmandır; ajanlar skoru değiştirmez.
"""
from __future__ import annotations

import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Callable

import config
from config import DISCLAIMER
from src.models import ScanResult
from src.workflow.cleaner import clean_text
from src.workflow.extractor import extract_values
from src.workflow.reader import (
    MultiSource,
    PathOrBytes,
    ReadResult,
    is_multi_source,
    multi_source_names,
    read_document_ex,
)
from src.workflow.scanner import RiskLexicon, detect_contract_type, scan_clauses
from src.workflow.scorer import explain_score, score_all
from src.workflow.segmenter import segment

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[str, float], None]


def _step(trace: list[dict], name: str, started: float, note: str = "") -> float:
    ms = (time.perf_counter() - started) * 1000
    trace.append({"agent": "Workflow", "step": name, "duration_ms": round(ms, 2), "note": note})
    logger.info("Workflow adımı '%s' %.1f ms (%s)", name, ms, note)
    return time.perf_counter()


def _display_name(file: PathOrBytes | MultiSource) -> str:
    """Dosya adı verilmediğinde görünen adı türetir (çoklu fotoğrafta ilk dosya + sayfa sayısı)."""
    if is_multi_source(file):
        names = multi_source_names(file)
        if len(names) == 1:
            return names[0]
        first = Path(names[0])
        return f"{first.stem} (+{len(names) - 1} sayfa){first.suffix}"
    return Path(str(getattr(file, "name", file))).name


def run_workflow(
    file: PathOrBytes | MultiSource | None,
    lexicon: RiskLexicon,
    file_name: str | None = None,
    text: str | None = None,
    progress: ProgressCallback | None = None,
    perspective: str = config.DEFAULT_PERSPECTIVE,
) -> ScanResult:
    """Workflow'u çalıştırır ve (henüz ajan çıktısı olmadan) `ScanResult` döndürür.

    Args:
        file: Dosya yolu, bayt dizisi, yüklenen dosya veya (çok sayfalı sözleşme fotoğrafları için)
            bunların listesi. `text` verilirse yok sayılır.
        lexicon: Yüklenmiş risk sözlüğü.
        file_name: Görünen dosya adı (bayt girdisinde uzantı için gerekli).
        text: Doğrudan yapıştırılmış metin (dosya yerine).
        progress: (adım_adı, oran) alan isteğe bağlı ilerleme fonksiyonu.
        perspective: Kullanıcının tarafı ("zayif": kiracı/çalışan/abone, "guclu": karşı taraf).
    """
    def report(name: str, ratio: float) -> None:
        if progress:
            progress(name, ratio)

    trace: list[dict] = []
    t0 = time.perf_counter()
    t = t0
    report("Dosya okunuyor", 0.05)
    if text is not None:
        read = ReadResult(text=text, page_spans=[(0, len(text))])
        file_name = file_name or "yapistirilan_metin.txt"
    else:
        if file is None:
            raise ValueError("Dosya veya metin verilmelidir.")
        read = read_document_ex(file, file_name)
        file_name = file_name or _display_name(file)
    raw, spans = read.text, read.page_spans
    note = f"{len(raw)} karakter, {len(spans)} sayfa"
    if read.used_ocr:
        note += f", OCR: sayfa {', '.join(map(str, read.ocr_pages))} (ortalama güven %{read.ocr_confidence:.0f})"
    t = _step(trace, "Dosya okuma", t, note)

    report("Metin temizleniyor", 0.12)
    cleaned, clean_spans = clean_text(raw, spans, ocr=read.used_ocr)
    t = _step(trace, "Temizleme ve bölme (temizlik)", t, f"{len(cleaned)} karakter")

    report("Maddelere bölünüyor", 0.2)
    clauses = segment(cleaned, clean_spans)
    t = _step(trace, "Maddelere bölme", t, f"{len(clauses)} madde")

    report("Kategori taraması", 0.3)
    findings = scan_clauses(clauses, lexicon, perspective)
    contract_type = detect_contract_type(cleaned)
    t = _step(trace, "Kategori taraması", t, f"{len(findings)} aday bulgu, tür: {contract_type}")

    report("Tutar / süre / tarih çıkarımı", 0.38)
    for f in findings:
        f.extracted = extract_values(f.clause.text)
    t = _step(trace, "Tutar/süre/tarih çıkarımı", t)

    report("Risk skoru hesaplanıyor", 0.45)
    weights = lexicon.weights
    total, level, cats = score_all(findings, weights)
    findings.sort(key=lambda f: (-f.clause_score, f.clause.id))
    t = _step(trace, "Risk skoru", t, f"toplam {total} ({level})")

    return ScanResult(
        file_name=file_name or "belge",
        contract_type=contract_type,
        clauses=clauses,
        findings=findings,
        total_score=total,
        level=level,
        category_scores=cats,
        warnings=list(read.warnings),
        mode="regex",
        elapsed_seconds=time.perf_counter() - t0,
        timestamp=datetime.now().isoformat(timespec="seconds"),
        disclaimer=DISCLAIMER,
        full_text=cleaned,
        trace=trace,
        score_explanation=explain_score(findings, cats, total, weights, level),
        used_ocr=read.used_ocr,
        ocr_confidence=read.ocr_confidence,
        ocr_pages=list(read.ocr_pages),
        ocr_raw_text=read.ocr_text,
        category_weights=dict(weights),
        perspective=perspective,
        lexicon_version=lexicon.version,
    )


if __name__ == "__main__":
    import sys

    config.setup_logging()
    res = run_workflow(sys.argv[1], RiskLexicon())
    print(res.file_name, res.contract_type, res.total_score, res.level)
    for f in res.findings[:10]:
        print(f"  {f.clause_score:5.1f} {f.severity:7s} {f.category:25s} {f.clause.label}")
