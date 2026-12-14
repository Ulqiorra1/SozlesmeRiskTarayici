# src/evaluation/evaluate.py
"""Üç yapıyı elle etiketlenmiş maddeler üzerinde karşılaştıran değerlendirme betiği.

Yapılar:
    (A) regex          : kategori eşleşmesi ve madde puanı ≥ 25 → pozitif
    (B) regex_rag      : (A) + RAG tutarlılığı: getirilen en iyi notun kategorileri
                         bulgu kategorisini içermiyorsa VE puan < 40 ise → negatif
    (C) regex_rag_llm  : (B)'nin pozitifleri için LLM is_risky=false VE puan < 50 → negatif

ÖNEMLİ: (B) ve (C)'deki ayarlamalar YALNIZCA bu değerlendirmedeki tahmin
kuralıdır. Kullanıcıya gösterilen risk skoru hiçbir modda değişmez.

Kullanım:
    python -m src.evaluation.evaluate --modes regex regex_rag regex_rag_llm
"""
from __future__ import annotations

import argparse
import csv
import difflib
import logging
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import config
from src.agents.explainer import load_explanations
from src.agents.orchestrator import Orchestrator
from src.evaluation.metrics import compute_metrics
from src.models import Clause, ScanResult
from src.tools.llm_client import LLMClient, get_llm_client
from src.tools.rag import KnowledgeBase
from src.workflow.scanner import RiskLexicon

logger = logging.getLogger(__name__)

CATS = config.CATEGORIES_ORDER_FOR_LABELS
RAG_KEEP_SCORE = 40.0
LLM_KEEP_SCORE = 50.0
FUZZY_THRESHOLD = 0.85


def load_gold(path: Path | str = config.LABELS_PATH) -> dict[str, list[dict[str, Any]]]:
    """gold_labels.csv dosyasını dosya adına göre gruplanmış satırlar olarak okur."""
    by_file: dict[str, list[dict[str, Any]]] = {}
    with Path(path).open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            row["labels"] = {c for c in CATS if str(row.get(c, "0")).strip() == "1"}
            by_file.setdefault(row["file_name"], []).append(row)
    return by_file


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def align(clauses: list[Clause], gold_rows: list[dict[str, Any]]) -> list[Clause | None]:
    """Her gold satırı için eşleşen maddeyi bulur.

    Önce madde numarası + metin öneki birlikte denenir; numara eşleşmezse metin
    önekiyle bulanık eşleştirme yapılır (difflib.SequenceMatcher ≥ 0,85).
    """
    matched: list[Clause | None] = []
    used: set[int] = set()
    for row in gold_rows:
        prefix = _norm(row["clause_text_prefix"])
        number = row["clause_number"].strip()
        best: Clause | None = None
        candidates = [c for c in clauses if c.id not in used and number and (c.number or "") == number]
        for c in candidates:
            if difflib.SequenceMatcher(None, prefix, _norm(c.text)[: len(prefix)]).ratio() >= FUZZY_THRESHOLD:
                best = c
                break
        if best is None:
            best_ratio = 0.0
            for c in clauses:
                if c.id in used:
                    continue
                ratio = difflib.SequenceMatcher(None, prefix, _norm(c.text)[: len(prefix)]).ratio()
                if ratio > best_ratio:
                    best_ratio, best = ratio, c
            if best_ratio < FUZZY_THRESHOLD:
                best = None
        if best is not None:
            used.add(best.id)
        matched.append(best)
    return matched


def predict(result: ScanResult, clause: Clause | None, mode: str) -> set[str]:
    """Bir madde için değerlendirme tahminini (kategori kümesi) üretir."""
    if clause is None:
        return set()
    pred: set[str] = set()
    for f in result.findings:
        if f.clause.id != clause.id or f.clause_score < config.CLAUSE_RISK_THRESHOLD:
            continue
        keep = True
        if mode in ("regex_rag", "regex_rag_llm") and f.legal_notes:
            top = f.legal_notes[0]
            if f.category not in top.categories and f.clause_score < RAG_KEEP_SCORE:
                keep = False
        if keep and mode == "regex_rag_llm" and f.llm_opinion is not None:
            if not f.llm_opinion.is_risky and f.clause_score < LLM_KEEP_SCORE:
                keep = False
        if keep:
            pred.add(f.category)
    return pred


def evaluate_mode(
    mode: str,
    gold: dict[str, list[dict[str, Any]]],
    contracts_dir: Path,
    lexicon: RiskLexicon,
    kb: KnowledgeBase | None,
    llm: LLMClient | None,
    explanations: dict[str, Any],
) -> dict[str, Any]:
    """Tek bir yapıyı tüm etiketli sözleşmelerde değerlendirir."""
    orch = Orchestrator(mode, lexicon=lexicon, kb=kb, llm=llm, explanations=explanations)
    gold_sets: list[set[str]] = []
    pred_sets: list[set[str]] = []
    times: list[float] = []
    llm_calls = 0
    unmatched = 0
    for file_name, rows in sorted(gold.items()):
        path = contracts_dir / file_name
        if not path.exists():
            logger.warning("Etiketli dosya bulunamadı, atlanıyor: %s", path)
            continue
        t0 = time.perf_counter()
        result = orch.scan(path)
        times.append(time.perf_counter() - t0)
        llm_calls += result.llm_calls
        for row, clause in zip(rows, align(result.clauses, rows)):
            unmatched += clause is None
            gold_sets.append(row["labels"])
            pred_sets.append(predict(result, clause, mode))
    metrics = compute_metrics(gold_sets, pred_sets, CATS)
    metrics.update(
        mode=mode,
        avg_seconds=round(sum(times) / len(times), 3) if times else 0.0,
        llm_calls=llm_calls,
        unmatched=unmatched,
        llm_available=bool(llm and llm.is_available()) if mode == "regex_rag_llm" else None,
    )
    return metrics


def summary_rows(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for r in results:
        note = ""
        if r["mode"] == "regex_rag_llm" and not r.get("llm_available"):
            note = "LLM erişilemedi; hazır metinlerle çalıştı (sonuç Regex + RAG ile aynıdır)"
        rows.append({
            "Yapı": config.MODE_LABELS[r["mode"]].replace(" (önerilen)", ""),
            "mode": r["mode"],
            "Precision": r["micro"]["precision"],
            "Recall": r["micro"]["recall"],
            "F1 (mikro)": r["micro"]["f1"],
            "F1 (makro)": r["macro"]["f1"],
            "Kaçırma oranı": r["micro"]["miss_rate"],
            "Ort. süre (sn)": r["avg_seconds"],
            "LLM çağrısı": r["llm_calls"],
            "Madde sayısı": r["n_clauses"],
            "Not": note,
        })
    return rows


def detail_rows(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for r in results:
        for cat, m in r["per_category"].items():
            rows.append({
                "mode": r["mode"], "Kategori": config.CATEGORY_LABELS[cat],
                "TP": m["tp"], "FP": m["fp"], "FN": m["fn"], "TN": m["tn"],
                "Precision": m["precision"], "Recall": m["recall"], "F1": m["f1"],
                "Kaçırma oranı": m["miss_rate"], "Destek": m["support"],
            })
    return rows


def to_markdown(rows: list[dict[str, Any]], columns: list[str]) -> str:
    def fmt(v: Any) -> str:
        return f"{v:.3f}" if isinstance(v, float) else str(v)

    lines = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    for r in rows:
        lines.append("| " + " | ".join(fmt(r.get(c, "")) for c in columns) + " |")
    return "\n".join(lines)


SUMMARY_COLUMNS = ["Yapı", "Precision", "Recall", "F1 (mikro)", "F1 (makro)", "Kaçırma oranı", "Ort. süre (sn)"]


def save_results(results: list[dict[str, Any]], out_dir: Path) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    paths = {
        "summary": out_dir / f"evaluation_{stamp}.csv",
        "detail": out_dir / f"evaluation_detail_{stamp}.csv",
        "markdown": out_dir / f"evaluation_{stamp}.md",
    }
    srows, drows = summary_rows(results), detail_rows(results)
    for key, rows in (("summary", srows), ("detail", drows)):
        with paths[key].open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
    md = [
        "# Değerlendirme Sonuçları",
        "",
        f"Tarih: {datetime.now().isoformat(timespec='seconds')} · Madde sayısı: {results[0]['n_clauses']}",
        "",
        to_markdown(srows, SUMMARY_COLUMNS + ["LLM çağrısı", "Not"]),
        "",
        "## Kategori bazlı sonuçlar",
        "",
        to_markdown(drows, ["mode", "Kategori", "TP", "FP", "FN", "Precision", "Recall", "F1", "Kaçırma oranı"]),
        "",
        "> Not: Regex + RAG ve Regex + RAG + LLM yapılarındaki ayarlamalar yalnızca değerlendirme "
        "tahminidir; kullanıcıya gösterilen risk skoru değişmez. Etiketler proje ekibi tarafından elle "
        "gözden geçirilmelidir.",
    ]
    paths["markdown"].write_text("\n".join(md), encoding="utf-8")
    return paths


def run_evaluation(
    modes: list[str] | None = None,
    contracts_dir: Path = config.CONTRACTS_DIR,
    labels_path: Path = config.LABELS_PATH,
    out_dir: Path | None = config.RESULTS_DIR,
    llm: LLMClient | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Path]]:
    """Değerlendirmeyi çalıştırır; (sonuçlar, kaydedilen_dosyalar) döndürür."""
    modes = modes or list(config.MODES)
    gold = load_gold(labels_path)
    lexicon = RiskLexicon()
    explanations = load_explanations()
    kb = KnowledgeBase() if any(m != "regex" for m in modes) else None
    if "regex_rag_llm" in modes and llm is None:
        llm = get_llm_client()
    results = [evaluate_mode(m, gold, Path(contracts_dir), lexicon, kb, llm, explanations) for m in modes]
    paths = save_results(results, Path(out_dir)) if out_dir else {}
    return results, paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Üç yapıyı P/R/F1 ile karşılaştırır.")
    parser.add_argument("--modes", nargs="+", default=config.MODES, choices=config.MODES)
    parser.add_argument("--contracts", type=Path, default=config.CONTRACTS_DIR)
    parser.add_argument("--labels", type=Path, default=config.LABELS_PATH)
    args = parser.parse_args(argv)
    config.setup_logging()
    results, paths = run_evaluation(args.modes, args.contracts, args.labels)
    print(to_markdown(summary_rows(results), SUMMARY_COLUMNS + ["LLM çağrısı", "Not"]))
    for key, p in paths.items():
        print(f"{key}: {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
