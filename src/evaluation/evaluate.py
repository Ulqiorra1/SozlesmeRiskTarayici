# src/evaluation/evaluate.py
"""Üç yapıyı iki ayrı etiketli küme üzerinde karşılaştıran değerlendirme.

KÜMELER
    dev  : 6 sentetik sözleşme + `data/labels/gold_labels.csv` (madde düzeyi). Eşikler YALNIZCA
           burada seçilir (`--tune`) ve `data/labels/eval_thresholds.json` içinde dondurulur.
    test : `data/labels/test_set/` — bağımsız etiketlenmiş düz metin + karakter aralıklı CSV
           (bkz. testset.py ve o klasörün README.md'si). Test kümesinde eşik/sözlük AYARLANMAZ;
           `--tune` test için reddedilir, eşikler dondurulmuş dosyadan okunur.

YAPILAR (hepsi aynı kural bulgularından başlar; skor hiçbir yapıda değişmez)
    A regex          : kategori eşleşmesi ve madde puanı ≥ 25.
    B regex_rag      : A'nın tahminlerinden, RAG'in getirdiği ilk notun BONUSSUZ ham benzerliği
                       eşiğin (τ) altında kalanlar düşürülür.
    C regex_rag_llm  : B'nin tahmini üstüne, LLM'in TÜM maddeler için verdiği kategori kararı:
                       LLM, puanı `llm_veto_max_score`'un altındaki bir tahmini SİLEBİLİR ve kuralın
                       bulmadığı bir kategoriyi EKLEYEBİLİR. LLM önbelleği kapalıdır; Ollama (veya
                       başka bir LLM) yoksa C "ölçülmedi" olarak raporlanır, B'nin kopyası olarak değil.

HİZALAMA VE SAYIM
    Etiket birimi = gold satırı (dev) / gold aralığı (test). Sistem maddesi, gold aralığıyla ≥ %50
    örtüşürse o birime bağlanır. Hiçbir gold birimiyle eşleşmeyen (ya da eşleştiği birimlerde o
    kategori gold olmayan) sistem tahmini YANLIŞ ALARM (FP) sayılır.

Kullanım:
    python cli.py evaluate --set dev --tune           # eşikleri dev'de seç ve dondur
    python cli.py evaluate --set dev --update-readme  # sonuçları README'ye yaz
    python cli.py evaluate --set test                 # bağımsız test (eşik ayarı yok)
"""
from __future__ import annotations

import argparse
import csv
import difflib
import json
import logging
import statistics
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Sequence

import numpy as np

import config
from src.agents.explainer import load_explanations
from src.agents.orchestrator import Orchestrator
from src.evaluation import c_freeze, freeze, stats
from src.evaluation.checkpoint import Checkpoint
from src.evaluation.alignment import locate_clauses, overlap_ratio
from src.evaluation.llm_judge import JudgeRun, LLMJudge
from src.evaluation.metrics import compute_metrics
from src.evaluation.testset import TestDoc, TestSetError, load_test_set, support_by_category
from src.models import Clause, Finding, ScanResult
from src.tools.llm_client import LLMClient, NullLLMClient, OllamaClient, get_llm_client
from src.tools.rag import KnowledgeBase
from src.utils import norm, utf8_stdout
from src.workflow.scanner import RiskLexicon

logger = logging.getLogger(__name__)

CATS = config.CATEGORIES
FUZZY_THRESHOLD = 0.85
# Dev'de aranan eşik ızgaraları (seçim ölçütü: en yüksek dev mikro-F1, eşitlikte KÜÇÜK değer)
RAG_TAU_GRID = [round(0.02 * i, 2) for i in range(0, 26)]          # 0,00 … 0,50 (τ=0: B ≡ A)
LLM_VETO_GRID = [0.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0, 101.0]  # 0: hiç silme, 101: her zaman silebilir
MODE_ORDER = ["regex", "regex_rag", "regex_rag_llm"]
SHORT = {"regex": "A", "regex_rag": "B", "regex_rag_llm": "C"}


# Test kümesinin ne olduğu (ayrıntı: data/labels/test_set/annotators/uyum.md)
TEST_SCOPE_NOTE = (
    "> **Kapsam:** test sözleşmeleri **sentetiktir** (yapay zekâ üretti), etiketler **yapay zekâ desteklidir** (iki "
    "yapay zekâ ayrı ayrı etiketledi, ayrıştıkları birimlerde kararı öğrenci verdi). Küme sözlük ve eşikler için "
    "kullanılmadı; yine de sonuçlar **gerçek sözleşmelere genellenemez** ve bağımsız insan etiketlemesi değildir."
)


def mode_label(mode: str) -> str:
    return config.MODE_LABELS[mode]


# ==========================================================================
# Dondurulmuş eşikler
# ==========================================================================
def lexicon_sha256(path: Path = config.LEXICON_PATH) -> str:
    """Sözlüğün sha256'sı (satır sonlarından bağımsız; bkz. freeze.file_sha256)."""
    return freeze.file_sha256(Path(path))


@dataclass
class Thresholds:
    """Dev'de seçilip dondurulan değerlendirme eşikleri."""

    rag_min_raw_similarity: float
    llm_veto_max_score: float | None = None   # None: dev'de LLM ile seçilmedi → C ölçülemez
    meta: dict[str, Any] = field(default_factory=dict)

    def to_json(self) -> dict[str, Any]:
        return {"rag_min_raw_similarity": self.rag_min_raw_similarity,
                "llm_veto_max_score": self.llm_veto_max_score, **self.meta}


def load_thresholds(path: Path | str = config.EVAL_THRESHOLDS_PATH) -> Thresholds | None:
    path = Path(path)
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    meta = {k: v for k, v in data.items() if k not in ("rag_min_raw_similarity", "llm_veto_max_score")}
    return Thresholds(float(data["rag_min_raw_similarity"]), data.get("llm_veto_max_score"), meta)


def save_thresholds(th: Thresholds, path: Path | str = config.EVAL_THRESHOLDS_PATH) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(th.to_json(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ==========================================================================
# Etiketli birimler (dev ve test için ortak)
# ==========================================================================
@dataclass
class Unit:
    """Değerlendirme birimi: bir gold birimi ya da hiçbir gold ile eşleşmeyen bir sistem maddesi."""

    gold: set[str]
    kind: str  # "gold" | "orphan"


@dataclass
class DocEval:
    """Bir sözleşmenin taraması ve birimleri."""

    name: str
    result: ScanResult
    units: list[Unit]
    clause_units: dict[int, list[int]]            # madde id → bağlı birimler (en iyi örtüşme önce)
    findings: dict[int, dict[str, Finding]]       # madde id → kategori → bulgu (puan ≥ 25)
    unmatched_gold: int = 0                       # hiçbir sistem maddesi bağlanmayan gold birimi
    unplaced_clauses: int = 0                     # referansta yeri bulunamayan sistem maddesi


def _rule_findings(result: ScanResult) -> dict[int, dict[str, Finding]]:
    out: dict[int, dict[str, Finding]] = {}
    for f in result.findings:
        if f.clause_score >= config.CLAUSE_RISK_THRESHOLD:
            out.setdefault(f.clause.id, {})[f.category] = f
    return out


def load_gold(path: Path | str = config.LABELS_PATH) -> dict[str, list[dict[str, Any]]]:
    """gold_labels.csv (dev) dosyasını dosya adına göre gruplanmış satırlar olarak okur."""
    by_file: dict[str, list[dict[str, Any]]] = {}
    with Path(path).open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            row["labels"] = {c for c in CATS if str(row.get(c, "0")).strip() == "1"}
            by_file.setdefault(row["file_name"], []).append(row)
    return by_file


def align(clauses: list[Clause], gold_rows: list[dict[str, Any]]) -> list[Clause | None]:
    """Her gold satırı için eşleşen maddeyi bulur (dev kümesi, madde numarası + metin önekiyle).

    Önce madde numarası + metin öneki birlikte denenir; numara eşleşmezse metin
    önekiyle bulanık eşleştirme yapılır (difflib.SequenceMatcher ≥ 0,85).
    """
    matched: list[Clause | None] = []
    used: set[int] = set()
    for row in gold_rows:
        prefix = norm(row["clause_text_prefix"])
        number = row["clause_number"].strip()
        best: Clause | None = None
        candidates = [c for c in clauses if c.id not in used and number and (c.number or "") == number]
        for c in candidates:
            if difflib.SequenceMatcher(None, prefix, norm(c.text)[: len(prefix)]).ratio() >= FUZZY_THRESHOLD:
                best = c
                break
        if best is None:
            best_ratio = 0.0
            for c in clauses:
                if c.id in used:
                    continue
                ratio = difflib.SequenceMatcher(None, prefix, norm(c.text)[: len(prefix)]).ratio()
                if ratio > best_ratio:
                    best_ratio, best = ratio, c
            if best_ratio < FUZZY_THRESHOLD:
                best = None
        if best is not None:
            used.add(best.id)
        matched.append(best)
    return matched


def _finish_doc(name: str, result: ScanResult, units: list[Unit], links: dict[int, list[tuple[float, int]]],
                unplaced: int = 0) -> DocEval:
    """Bağlantısı olmayan her sistem maddesi için bir "orphan" birim ekler ve DocEval kurar."""
    clause_units: dict[int, list[int]] = {}
    for clause in result.clauses:
        linked = sorted(links.get(clause.id, []), key=lambda t: (-t[0], t[1]))
        if linked:
            clause_units[clause.id] = [u for _, u in linked]
        else:
            units.append(Unit(set(), "orphan"))
            clause_units[clause.id] = [len(units) - 1]
    covered = {u for us in clause_units.values() for u in us}
    unmatched = sum(1 for i, u in enumerate(units) if u.kind == "gold" and i not in covered)
    return DocEval(name, result, units, clause_units, _rule_findings(result), unmatched, unplaced)


def build_dev_doc(name: str, result: ScanResult, rows: list[dict[str, Any]]) -> DocEval:
    units = [Unit(set(r["labels"]), "gold") for r in rows]
    links: dict[int, list[tuple[float, int]]] = {}
    for i, clause in enumerate(align(result.clauses, rows)):
        if clause is not None:
            links[clause.id] = [(1.0, i)]
    return _finish_doc(name, result, units, links)


def build_test_doc(doc: TestDoc, result: ScanResult) -> DocEval:
    """Gold aralıklarını sistem maddeleriyle ≥ %50 örtüşmeye göre bağlar."""
    units = [Unit(set(s.labels), "gold") for s in doc.spans]
    spans = locate_clauses(doc.text, result.clauses)
    links: dict[int, list[tuple[float, int]]] = {}
    for clause, span in zip(result.clauses, spans):
        if span is None:
            continue
        for i, gold in enumerate(doc.spans):
            ratio = overlap_ratio(span, gold.span)
            if ratio >= config.EVAL_OVERLAP_MIN:
                links.setdefault(clause.id, []).append((ratio, i))
    return _finish_doc(doc.doc_id, result, units, links, unplaced=sum(1 for s in spans if s is None))


# ==========================================================================
# Tahmin kuralları (A / B / C)
# ==========================================================================
def top_raw_similarity(finding: Finding) -> float:
    """Bulgunun ilk (en iyi sıralanan) hukuki notunun BONUSSUZ ham benzerliği; not yoksa 0."""
    return finding.legal_notes[0].raw_similarity if finding.legal_notes else 0.0


def predict_b(findings: dict[str, Finding], tau: float) -> set[str]:
    """A tahminlerinden ham benzerliği τ'nun altında kalanları düşürür."""
    return {c for c, f in findings.items() if top_raw_similarity(f) >= tau}


def predict_c(base: set[str], findings: dict[str, Finding], verdict: set[str] | None,
              veto_max_score: float) -> set[str]:
    """B tahminine LLM kararını uygular.

    - SİLME: B'nin tahmin ettiği bir kategoriyi LLM riskli bulmadıysa VE kuralın madde puanı
      `veto_max_score`'un altındaysa silinir (güçlü kural kanıtı tek başına LLM'e yenilmez).
    - EKLEME: LLM'in riskli bulduğu ama B'de olmayan kategoriler (kural hiç eşleşmemiş maddeler
      dahil) eklenir.
    - `verdict` None ise (LLM o madde için yanıt vermedi) B tahmini aynen korunur.
    """
    if verdict is None:
        return set(base)
    out = {c for c in base if c in verdict or findings[c].clause_score >= veto_max_score}
    return out | verdict


def clause_prediction(doc: DocEval, clause_id: int, mode: str, th: Thresholds,
                      judge: JudgeRun | None) -> set[str]:
    fs = doc.findings.get(clause_id, {})
    if mode == "regex":
        return set(fs)
    base = predict_b(fs, th.rag_min_raw_similarity)
    if mode == "regex_rag":
        return base
    verdict = judge.verdicts.get(clause_id) if judge else None
    return predict_c(base, fs, verdict, th.llm_veto_max_score if th.llm_veto_max_score is not None else 0.0)


def doc_matrices(doc: DocEval, preds: dict[int, set[str]]) -> tuple[np.ndarray, np.ndarray]:
    """(G, P): birim × kategori boolean matrisleri.

    Tahmin (madde k, kategori c): bağlı birimlerden c'yi gold'unda taşıyanlara KREDİ verilir (TP);
    hiçbiri taşımıyorsa tek bir yanlış alarm olarak en iyi örtüşen birime yazılır.
    """
    n, idx = len(doc.units), {c: j for j, c in enumerate(CATS)}
    G = np.zeros((n, len(CATS)), bool)
    P = np.zeros_like(G)
    for i, u in enumerate(doc.units):
        for c in u.gold:
            G[i, idx[c]] = True
    for k, cats in preds.items():
        linked = doc.clause_units[k]
        for c in cats:
            credited = [u for u in linked if G[u, idx[c]]]
            for u in credited or linked[:1]:
                P[u, idx[c]] = True
    return G, P


def pair_outcome(doc: DocEval, clause_id: int, category: str) -> str:
    """Tahmin (madde, kategori) doğru bir gold birimine mi denk geliyor? "tp" | "fp"."""
    return "tp" if any(category in doc.units[u].gold for u in doc.clause_units[clause_id]) else "fp"


# ==========================================================================
# Eşik seçimi (YALNIZCA dev)
# ==========================================================================
def _stack(docs: Sequence[DocEval], preds_fn) -> tuple[np.ndarray, np.ndarray]:
    gs, ps = [], []
    for d in docs:
        g, p = doc_matrices(d, {c.id: preds_fn(d, c.id) for c in d.result.clauses})
        gs.append(g)
        ps.append(p)
    return np.vstack(gs), np.vstack(ps)


def _micro(G: np.ndarray, P: np.ndarray) -> dict[str, float]:
    v = stats.metric_vector(G, P)
    return {"precision": v["micro_p"], "recall": v["micro_r"], "f1": v["micro_f1"], "n_pred": int(P.sum())}


def tune_thresholds(docs: Sequence[DocEval], judges: dict[str, JudgeRun] | None, llm_model: str = "") -> Thresholds:
    """τ (ve LLM verilmişse silme eşiğini) dev kümesinde seçer. Ölçüt: en yüksek mikro-F1; eşitlikte küçük değer."""
    rag_grid = []
    for tau in RAG_TAU_GRID:
        G, P = _stack(docs, lambda d, k, t=tau: predict_b(d.findings.get(k, {}), t))
        rag_grid.append({"tau": tau, **_micro(G, P)})
    best = max(rag_grid, key=lambda r: (round(r["f1"], 6), -r["tau"]))
    tau = best["tau"]
    llm_grid, shield = None, None
    if judges is not None:
        llm_grid = []
        for s in LLM_VETO_GRID:
            th = Thresholds(tau, s)
            G, P = _stack(docs, lambda d, k, th=th: clause_prediction(d, k, "regex_rag_llm", th, judges[d.name]))
            llm_grid.append({"veto_max_score": s, **_micro(G, P)})
        shield = max(llm_grid, key=lambda r: (round(r["f1"], 6), -r["veto_max_score"]))["veto_max_score"]
    meta = {
        "selected_on": "dev",
        "selected_at": datetime.now().isoformat(timespec="seconds"),
        "criterion": "dev kümesinde en yüksek mikro-F1; eşitlikte daha küçük eşik (daha az müdahale)",
        "dev_units": int(sum(len(d.units) for d in docs)),
        "lexicon_sha256": lexicon_sha256(),
        "rag_grid": rag_grid,
        "llm_grid": llm_grid,
        "llm_model": llm_model if judges is not None else None,
    }
    return Thresholds(tau, shield, meta)


# ==========================================================================
# Bir kümenin değerlendirmesi
# ==========================================================================
def _estimate_dict(e: stats.Estimate | None) -> dict[str, float] | None:
    return None if e is None else {"value": e.value, "low": e.low, "high": e.high}


def _mode_result(mode: str, G: np.ndarray, P: np.ndarray, idx: np.ndarray) -> dict[str, Any]:
    """Tek yapının metrikleri (compute_metrics) + bootstrap güven aralıkları."""
    to_sets = lambda M: [{CATS[j] for j in range(len(CATS)) if row[j]} for row in M]  # noqa: E731
    m = compute_metrics(to_sets(G), to_sets(P), CATS)
    boot = stats.bootstrap_metrics(G, P, idx, config.EVAL_CI_LEVEL)
    m["ci"] = {k: ([_estimate_dict(e) for e in v] if isinstance(v, list) else _estimate_dict(v))
               for k, v in boot.items()}
    m["mode"] = mode
    return m


def rag_diagnostics(docs: Sequence[DocEval], tau: float) -> dict[str, Any]:
    """B'nin A'dan neden farklı (ya da aynı) çıktığını gösteren sayılar."""
    rows = []  # (ham benzerlik, tp/fp, ilk not bulgu kategorisini içeriyor mu)
    for d in docs:
        for k, fs in d.findings.items():
            for c, f in fs.items():
                top = f.legal_notes[0] if f.legal_notes else None
                rows.append((top_raw_similarity(f), pair_outcome(d, k, c), bool(top and c in top.categories)))
    out: dict[str, Any] = {"tau": tau, "n_a_predictions": len(rows)}
    for kind in ("tp", "fp"):
        sims = [r[0] for r in rows if r[1] == kind]
        out[f"sim_{kind}"] = ({"n": len(sims), "min": min(sims), "median": statistics.median(sims),
                               "mean": statistics.fmean(sims), "max": max(sims)} if sims else {"n": 0})
    dropped = [r for r in rows if r[0] < tau]
    out["dropped"] = len(dropped)
    out["dropped_tp"] = sum(1 for r in dropped if r[1] == "tp")
    out["dropped_fp"] = sum(1 for r in dropped if r[1] == "fp")
    out["min_raw_similarity"] = min((r[0] for r in rows), default=None)
    out["top_note_category_match_rate"] = (sum(1 for r in rows if r[2]) / len(rows)) if rows else None
    return out


def llm_diagnostics(docs: Sequence[DocEval], th: Thresholds, judges: dict[str, JudgeRun]) -> dict[str, Any]:
    """C'nin B'den farkı: LLM'in sildiği / eklediği tahminler ve bunların doğruluğu."""
    out = {"removed": 0, "removed_tp": 0, "removed_fp": 0, "added": 0, "added_tp": 0, "added_fp": 0,
           "added_on_clauses_without_rule_match": 0, "clauses": 0}
    for d in docs:
        judge = judges[d.name]
        for clause in d.result.clauses:
            out["clauses"] += 1
            b = clause_prediction(d, clause.id, "regex_rag", th, None)
            c = clause_prediction(d, clause.id, "regex_rag_llm", th, judge)
            for cat in b - c:
                out["removed"] += 1
                out[f"removed_{pair_outcome(d, clause.id, cat)}"] += 1
            for cat in c - b:
                out["added"] += 1
                out[f"added_{pair_outcome(d, clause.id, cat)}"] += 1
                if not d.findings.get(clause.id):
                    out["added_on_clauses_without_rule_match"] += 1
    return out


def evaluate_docs(
    docs: Sequence[DocEval],
    modes: Sequence[str],
    th: Thresholds,
    judges: dict[str, JudgeRun] | None,
    c_status: dict[str, Any],
    n_boot: int,
    seed: int,
) -> dict[str, Any]:
    """Bir kümedeki tüm belgeler için yapıların metriklerini, CI'larını ve McNemar sonuçlarını üretir."""
    matrices: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    for mode in modes:
        if mode == "regex_rag_llm" and not c_status["measured"]:
            continue
        matrices[mode] = _stack(docs, lambda d, k, m=mode: clause_prediction(
            d, k, m, th, judges.get(d.name) if judges else None))
    out: dict[str, Any] = {"modes": {}, "mcnemar": {}}
    if not matrices:
        return out
    G = next(iter(matrices.values()))[0]
    idx = stats.bootstrap_indices(len(G), n_boot, seed)
    for mode, (g, p) in matrices.items():
        out["modes"][mode] = _mode_result(mode, g, p, idx)
    for a, b in (("regex", "regex_rag"), ("regex", "regex_rag_llm")):
        if a in matrices and b in matrices:
            out["mcnemar"][f"{SHORT[a]}–{SHORT[b]}"] = stats.mcnemar(G, matrices[a][1], matrices[b][1])
    out["n_units"] = int(len(G))
    out["n_gold_units"] = int(sum(1 for d in docs for u in d.units if u.kind == "gold"))
    out["n_orphan_units"] = int(sum(1 for d in docs for u in d.units if u.kind == "orphan"))
    out["unmatched_gold"] = int(sum(d.unmatched_gold for d in docs))
    out["unplaced_clauses"] = int(sum(d.unplaced_clauses for d in docs))
    out["n_docs"] = len(docs)
    out["n_ek_dev_docs"] = sum(1 for d in docs if d.name.startswith("ek_dev_"))
    if "regex_rag" in matrices:
        out["rag"] = rag_diagnostics(docs, th.rag_min_raw_similarity)
    if "regex_rag_llm" in matrices and judges:
        out["llm"] = llm_diagnostics(docs, th, judges)
    return out


# ==========================================================================
# LLM durumu
# ==========================================================================
def _llm_info(llm: LLMClient | None, allow_external: bool) -> dict[str, Any]:
    """C'nin çalışıp çalışamayacağı ve kullanılan model adı (sonuç dosyasına yazılır)."""
    configured = (f"{config.LLM_PROVIDER}:{config.OLLAMA_MODEL}" if config.LLM_PROVIDER == "ollama"
                  else f"{config.LLM_PROVIDER}:{config.OPENAI_MODEL}")
    info: dict[str, Any] = {"requires": "Ollama (yerel) ya da OpenAI-uyumlu bir LLM", "cache": "kapalı",
                            "temperature": config.LLM_TEMPERATURE, "seed": config.LLM_SEED, "think": False,
                            "configured_model": configured, "model": None, "measured": False, "reason": ""}
    if llm is None or isinstance(llm, NullLLMClient) or not llm.is_available():
        status = getattr(llm, "status_message", "") if llm is not None else ""
        info["reason"] = f"LLM erişilemedi → C ölçülmedi. Ollama gerekir (model: {configured}). {status}".strip()
        return info
    info["model"] = llm.display_name
    if getattr(llm, "external", False) and not allow_external:
        info["reason"] = ("Harici API: maddeler üçüncü taraf sunucuya gidecek; açık onay (--allow-external-llm) "
                          "verilmedi → C ölçülmedi.")
        return info
    info["measured"] = True
    return info


# ==========================================================================
# OCR
# ==========================================================================
def evaluate_photos(
    test_docs: list[TestDoc], orch: Orchestrator, modes: Sequence[str], th: Thresholds,
    judge: LLMJudge | None, c_ok: bool,
) -> dict[str, Any]:
    """`test_set/photos/` altındaki GERÇEK fotoğrafların (OCR) ayrı raporu. Fotoğraf yoksa "ölçülmedi"."""
    from src.workflow.ocr import is_ocr_available

    with_photos = [d for d in test_docs if d.photos]
    known = {p.name for d in test_docs for p in d.photos}
    photos_dir = config.TEST_PHOTOS_DIR
    stray = sorted(p.name for p in photos_dir.iterdir()
                   if p.suffix.lower() in config.IMAGE_EXTENSIONS and p.name not in known) if photos_dir.is_dir() else []
    out: dict[str, Any] = {"measured": False, "stray_photos": stray, "n_docs": len(with_photos),
                           "n_photos": sum(len(d.photos) for d in with_photos)}
    if not with_photos:
        out["reason"] = "test_set/photos/ altında etiketli bir sözleşmeye ait fotoğraf yok"
        return out
    if not is_ocr_available():
        out["reason"] = "Tesseract OCR kurulu değil"
        return out
    photo_docs, digital_docs, confs, ocr_failures = [], [], [], []
    for td in with_photos:
        try:
            result = orch.scan(file=[str(p) for p in td.photos], file_name=td.doc_id)
        except Exception as exc:  # noqa: BLE001 - bir fotoğraf başarısız olsa da diğerleri ölçülür
            ocr_failures.append(f"{td.doc_id}: {exc}")
            continue
        photo_docs.append(build_test_doc(td, result))
        digital_docs.append(build_test_doc(td, orch.scan(text=td.text, file_name=td.doc_id)))
        if result.ocr_confidence is not None:
            confs.append(result.ocr_confidence)
    out["failures"] = ocr_failures
    if not photo_docs:
        out["reason"] = "Hiçbir fotoğraf okunamadı: " + "; ".join(ocr_failures)
        return out
    judges: dict[str, dict[str, JudgeRun]] = {"photo": {}, "digital": {}}
    if c_ok and judge:
        for tag, docs in (("photo", photo_docs), ("digital", digital_docs)):
            for d in docs:
                judges[tag][d.name] = judge.run(d.result.clauses, d.result.contract_type)
    rows = []
    for mode in modes:
        if mode == "regex_rag_llm" and not (c_ok and judge):
            continue
        row: dict[str, Any] = {"mode": mode}
        for tag, docs in (("photo", photo_docs), ("digital", digital_docs)):
            G, P = _stack(docs, lambda d, k, m=mode, t=tag: clause_prediction(d, k, m, th, judges[t].get(d.name)))
            row[tag] = _micro(G, P)
            row[tag]["unmatched_gold"] = sum(d.unmatched_gold for d in docs)
            row[tag]["unplaced_clauses"] = sum(d.unplaced_clauses for d in docs)
        rows.append(row)
    out.update(measured=True, rows=rows, n_docs=len(photo_docs), mean_ocr_confidence=
               round(statistics.fmean(confs), 1) if confs else None)
    return out


OCR_PAIRS: list[tuple[str, str]] = [("kira_sozlesmesi_1.docx", "kira_sozlesmesi_taranmis.pdf")]


def evaluate_synthetic_ocr(
    modes: Sequence[str], gold: dict[str, list[dict[str, Any]]], contracts_dir: Path, orch: Orchestrator,
    th: Thresholds, judge: LLMJudge | None, c_ok: bool,
) -> list[dict[str, Any]]:
    """SENTETİK taranmış PDF (yazıcı çıktısı + yapay gürültü): dijital sürümle yan yana. Gerçek fotoğraf DEĞİLDİR."""
    from src.workflow.ocr import is_ocr_available

    if not is_ocr_available():
        logger.warning("Tesseract OCR kurulu değil; sentetik OCR karşılaştırması atlanıyor.")
        return []
    rows: list[dict[str, Any]] = []
    for digital, scanned in OCR_PAIRS:
        gold_rows = gold.get(digital)
        paths = {"Dijital": contracts_dir / digital, "Taranmış (OCR, sentetik)": contracts_dir / scanned}
        if not gold_rows or not all(p.exists() for p in paths.values()):
            logger.warning("OCR karşılaştırması için dosya/etiket eksik: %s / %s", digital, scanned)
            continue
        for version, path in paths.items():
            t0 = time.perf_counter()
            result = orch.scan(path)
            doc = build_dev_doc(path.name, result, gold_rows)
            run = judge.run(result.clauses, result.contract_type) if (c_ok and judge) else None
            for mode in modes:
                if mode == "regex_rag_llm" and run is None:
                    continue
                G, P = _stack([doc], lambda d, k, m=mode: clause_prediction(d, k, m, th, run))
                met = _micro(G, P)
                rows.append({"Yapı": mode_label(mode), "mode": mode, "Sürüm": version, "Dosya": path.name,
                             "Precision": round(met["precision"], 3), "Recall": round(met["recall"], 3),
                             "F1 (mikro)": round(met["f1"], 3), "Eşleşmeyen madde": doc.unmatched_gold,
                             "Risk skoru": result.total_score,
                             "OCR güveni": result.ocr_confidence if result.used_ocr else "",
                             "Süre (sn)": round(time.perf_counter() - t0, 2)})
    return rows


# ==========================================================================
# Biçimlendirme
# ==========================================================================
def to_markdown(rows: list[dict[str, Any]], columns: list[str]) -> str:
    def fmt(v: Any) -> str:
        return f"{v:.3f}" if isinstance(v, float) else str(v)

    lines = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    for r in rows:
        lines.append("| " + " | ".join(fmt(r.get(c, "")) for c in columns) + " |")
    return "\n".join(lines)


def _ci(est: dict[str, float] | None) -> str:
    return "—" if est is None else f"{est['value']:.3f} [{est['low']:.3f}–{est['high']:.3f}]"


def _p(p: float) -> str:
    return "<0,001" if p < 0.001 else f"{p:.3f}".replace(".", ",")


def summary_rows(report: dict[str, Any]) -> list[dict[str, Any]]:
    """Genel tablo satırları (yalnızca ölçülen yapılar)."""
    rows = []
    for mode, m in report["results"]["modes"].items():
        ci = m["ci"]
        rows.append({
            "Yapı": mode_label(mode), "mode": mode,
            "Precision": m["micro"]["precision"], "Recall": m["micro"]["recall"],
            "F1 (mikro)": m["micro"]["f1"], "F1 (makro)": m["macro"]["f1"],
            "Precision GA": _ci(ci["micro_p"]), "Recall GA": _ci(ci["micro_r"]),
            "F1 (mikro) GA": _ci(ci["micro_f1"]), "F1 (makro) GA": _ci(ci["macro_f1"]),
            "Kaçırma oranı": m["micro"]["miss_rate"], "Birim sayısı": report["results"]["n_units"],
        })
    return rows


def detail_rows(report: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for mode, m in report["results"]["modes"].items():
        for j, cat in enumerate(CATS):
            pc = m["per_category"][cat]
            rows.append({
                "mode": mode, "Kategori": config.CATEGORY_LABELS[cat], "Destek": pc["support"],
                "TP": pc["tp"], "FP": pc["fp"], "FN": pc["fn"],
                "Precision": pc["precision"], "Recall": pc["recall"], "F1": pc["f1"],
                "Precision GA": _ci(m["ci"]["cat_p"][j]), "Recall GA": _ci(m["ci"]["cat_r"][j]),
                "F1 GA": _ci(m["ci"]["cat_f1"][j]),
                "Makroya dahil": cat in m["macro"]["categories"],
            })
    return rows


def render_markdown(report: dict[str, Any], level: int = 1) -> str:
    """Sonuç raporu (Markdown). TÜM sayılar `report` içinden gelir; elle yazılmış sayı yoktur."""
    h = lambda n, t: f"{'#' * (level + n)} {t}"  # noqa: E731
    res, meta = report["results"], report["meta"]
    is_dev = report["set"] == "dev"
    th = meta["thresholds"]
    veto = th["llm_veto_max_score"]
    veto_txt = str(veto) if veto is not None else "seçilmedi (dev'de LLM yoktu)"
    bs = meta["bootstrap"]
    lines = [h(0, f"Değerlendirme sonuçları — {'DEV (geliştirme, sentetik)' if is_dev else 'TEST (ayrı tutulan, sentetik)'} kümesi"), ""]
    if not is_dev and res.get("n_docs"):
        lines += [TEST_SCOPE_NOTE, ""]
    lines += [
        f"Tarih: {meta['timestamp']} · Belge: {res.get('n_docs', 0)} · Etiketli birim: {res.get('n_gold_units', 0)} · "
        f"Hiçbir gold ile eşleşmeyen sistem maddesi (yanlış alarm havuzu): {res.get('n_orphan_units', 0)} · "
        f"Sistem maddesi bağlanamayan gold birimi: {res.get('unmatched_gold', 0)}",
        "",
        f"- **Hizalama:** sistem maddesi ile gold aralığı ≥ %{int(config.EVAL_OVERLAP_MIN * 100)} örtüşürse eşleşir "
        "(kesişim / kısa olan aralığın uzunluğu); gold ile eşleşmeyen tahmin = yanlış alarm (FP).",
        f"- **Eşikler (dev'de seçildi, dondurulmuş):** B için ham benzerlik τ = {th['rag_min_raw_similarity']}; "
        f"C için LLM silme eşiği = {veto_txt}. "
        f"Seçim ölçütü: {th.get('criterion', '—')}.",
        f"- **Güven aralığı:** {bs['n']} örneklemli yüzdelik bootstrap, %{int(bs['level'] * 100)}, "
        f"birimler üzerinden yerine koyarak (tohum {bs['seed']}); "
        "yapılar aynı örneklemleri paylaşır. Makro ortalamaya yalnızca desteği > 0 olan kategoriler girer.",
        f"- **Sözlük:** sürüm {meta['lexicon_version']} (sha256 {meta['lexicon_sha256'][:12]}…)",
        "- **Dondurulan sürüm:** " + (freeze.render_line(meta["freeze"]) if meta.get("freeze") else "bilgi yok (eski rapor)"),
    ]
    if meta.get("lexicon_changed_since_tuning"):
        lines.append("- ⚠️ **Sözlük, eşiklerin dev'de seçildiği andan sonra değişmiş.** Test kümesi sonuçları bu "
                     "yüzden bağımsız sayılamaz; eşikleri dev'de yeniden dondurun (`--set dev --tune`).")
    lines.append("")
    modes = res["modes"]
    if not modes:
        lines += [("Bu kümede etiketli sözleşme yok; **hiçbir yapı ölçülmedi**." if not res.get("n_docs")
                   else "Hiçbir yapı ölçülemedi."), ""]
    else:
        lines += [h(1, "Genel sonuçlar (mikro; makro = desteği > 0 kategorilerin ortalaması)"), ""]
        lines += ["| Yapı | Precision | Recall | F1 (mikro) | F1 (makro) |", "|---|---|---|---|---|"]
        for mode in MODE_ORDER:
            if mode in modes:
                ci = modes[mode]["ci"]
                lines.append(f"| {SHORT[mode]}: {mode_label(mode)} | {_ci(ci['micro_p'])} | {_ci(ci['micro_r'])} | "
                             f"{_ci(ci['micro_f1'])} | {_ci(ci['macro_f1'])} |")
        if "regex_rag_llm" not in modes and "regex_rag_llm" in report["requested_modes"]:
            lines.append(f"| C: {mode_label('regex_rag_llm')} | **ölçülmedi** | **ölçülmedi** | **ölçülmedi** | **ölçülmedi** |")
        lines += ["", "Hücre biçimi: nokta tahmini [%95 aralık].", ""]
        lines += [h(1, "Kategori bazlı sonuçlar (destek = gold pozitif birim sayısı)"), ""]
        lines += ["| Kategori | Destek | Yapı | TP | FP | FN | Precision | Recall | F1 |", "|---|---|---|---|---|---|---|---|---|"]
        for j, cat in enumerate(CATS):
            for mode in MODE_ORDER:
                if mode not in modes:
                    continue
                pc, ci = modes[mode]["per_category"][cat], modes[mode]["ci"]
                if pc["support"] == 0:
                    lines.append(f"| {config.CATEGORY_LABELS[cat]} | 0 | {SHORT[mode]} | – | {pc['fp']} | – | "
                                 "— | — | — (makroya girmez) |")
                else:
                    lines.append(f"| {config.CATEGORY_LABELS[cat]} | {pc['support']} | {SHORT[mode]} | {pc['tp']} | "
                                 f"{pc['fp']} | {pc['fn']} | {_ci(ci['cat_p'][j])} | {_ci(ci['cat_r'][j])} | "
                                 f"{_ci(ci['cat_f1'][j])} |")
        excluded = next(iter(modes.values()))["macro"]["excluded_zero_support"]
        lines += ["", "Desteği 0 olan kategoriler (makroya katılmadı): "
                  + (", ".join(config.CATEGORY_LABELS[c] for c in excluded) if excluded else "yok"), ""]
        lines += [h(1, "Yapılar arası karşılaştırma (McNemar, tam iki yanlı)"), ""]
        lines += ["| Karşılaştırma | Yalnızca ilki doğru | Yalnızca ikincisi doğru | p |", "|---|---|---|---|"]
        for name in ("A–B", "A–C"):
            r = res["mcnemar"].get(name)
            lines.append(f"| {name} | {r['only_a_correct']} | {r['only_b_correct']} | {_p(r['p_value'])} |" if r
                         else f"| {name} | – | – | ölçülmedi |")
        lines += ["", "Birim: (etiket birimi × kategori) hücresi; sonuç = tahminin gold'a eşit olup olmaması. "
                  "Aynı belgedeki hücreler bağımsız değildir; p değerleri yol göstericidir.", ""]
    rag = res.get("rag")
    if rag:
        lines += [h(1, "B yapısı: A'dan neden farklı / aynı?"), ""]
        lines.append(f"B, A'nın {rag['n_a_predictions']} tahmininden her birine, getirilen ilk notun **bonussuz ham benzerliğine** "
                     f"bakar; τ = {rag['tau']} altında kalanı düşürür.")
        for kind, name in (("tp", "doğru (TP) tahminler"), ("fp", "yanlış alarm (FP) tahminler")):
            s = rag[f"sim_{kind}"]
            lines.append(f"- Ham benzerlik, {name}: " + (f"n={s['n']}, min {s['min']:.3f}, medyan {s['median']:.3f}, "
                                                      f"ort. {s['mean']:.3f}, maks {s['max']:.3f}" if s["n"] else "n=0"))
        lines.append(f"- τ altında kalıp düşürülen: **{rag['dropped']}** (bunların {rag['dropped_tp']}'i doğru tahmin, "
                     f"{rag['dropped_fp']}'i yanlış alarm).")
        if rag["dropped"] == 0:
            lines.append(f"- **B, A ile aynı çıktı:** hiçbir tahminin ham benzerliği τ'nun altında değil "
                         f"(en düşük = {rag['min_raw_similarity']:.3f}). RAG bu veride ayırt edici bilgi eklemiyor.")
        else:
            lines.append(f"- **B, A'dan farklı:** düşürülen {rag['dropped']} tahminden {rag['dropped_fp']}'i yanlış alarm, "
                         f"{rag['dropped_tp']}'i doğru tahmindi → B yanlış alarmı "
                         f"{'azaltıyor' if rag['dropped_fp'] > rag['dropped_tp'] else 'azaltmıyor; doğru tahminleri de siliyor'}.")
        if rag["top_note_category_match_rate"] is not None:
            lines.append(f"- İlk notun kategorisi bulgu kategorisiyle uyumlu: %{rag['top_note_category_match_rate'] * 100:.0f} "
                         "(kategori bonusu sıralamayı zaten bu yöne çektiği için bu uyum ayırt edici değildir; bu yüzden "
                         "B'de bonussuz ham benzerlik kullanılır).")
        lines.append("")
    c = report["llm"]
    lines += [h(1, "C yapısı: LLM"), ""]
    lines.append(f"- **Ollama (veya başka bir LLM) gereklidir.** Yapılandırılmış model: `{c['configured_model']}`; "
                 f"çalışan model: `{c['model'] or 'yok (erişilemedi)'}`. Önbellek: {c['cache']}; "
                 f"sıcaklık {c['temperature']}, tohum {c['seed']}.")
    if not c["measured"]:
        lines.append(f"- **C ölçülmedi.** {c['reason']}")
    else:
        llm = res.get("llm", {})
        lines.append(f"- Bu sonuç yalnızca `{c['model']}` modeline aittir; başka LLM'lere genellenemez.")
        if c.get("settings_differences"):
            lines.append("- ⚠️ **C ayarları dondurulan kayıttan FARKLI:** " + ", ".join(c["settings_differences"])
                         + ". Test ölçümü bu hâliyle bağımsız sayılamaz.")
        lines.append(f"- LLM, **tüm** maddelere uygulandı ({llm.get('clauses', '?')} madde; {c.get('calls', 0)} çağrı, "
                     f"{c.get('seconds', 0):.0f} sn); yanıt alınamayan madde: {c.get('failed', 0)} "
                     f"(zaman aşımı {c.get('timeouts', 0)}, bozuk cevap {c.get('invalid', 0)})"
                     f"{' (devre kesici açıldı)' if c.get('aborted') else ''}.")
        if llm:
            lines.append(f"- LLM'in sildiği tahmin: {llm['removed']} (doğru olan {llm['removed_tp']}, yanlış alarm {llm['removed_fp']}); "
                         f"eklediği: {llm['added']} (doğru {llm['added_tp']}, yanlış alarm {llm['added_fp']}); "
                         f"kuralın hiç eşleşmediği maddelerde eklenen: {llm['added_on_clauses_without_rule_match']}.")
    lines.append("")
    lines += [h(1, "OCR: gerçek telefon fotoğrafları"), ""]
    ph = report["ocr_photos"]
    lines += ["| Satır | Sonuç |", "|---|---|"]
    if not ph["measured"]:
        lines.append(f"| OCR (gerçek telefon fotoğrafı) | **ölçülmedi** — {ph['reason']} |")
    else:
        lines.append(f"| OCR (gerçek telefon fotoğrafı) | {ph['n_docs']} belge, {ph['n_photos']} fotoğraf; "
                     f"ortalama OCR güveni %{ph['mean_ocr_confidence']} |")
        lines += ["", "| Yapı | Fotoğraf: P / R / F1 | Aynı belgelerin dijital metni: P / R / F1 | Fotoğrafta bağlanamayan gold |", "|---|---|---|---|"]
        for r in ph["rows"]:
            f, d = r["photo"], r["digital"]
            lines.append(f"| {SHORT[r['mode']]}: {mode_label(r['mode'])} | {f['precision']:.3f} / {f['recall']:.3f} / {f['f1']:.3f} | "
                         f"{d['precision']:.3f} / {d['recall']:.3f} / {d['f1']:.3f} | {f['unmatched_gold']} |")
        lines += ["", f"> N = {ph['n_docs']} belge: bu satır **genelleme için yetersizdir**; yalnızca bu fotoğraflar için "
                      "OCR kaynaklı kaybı gösterir. Güven aralığı verilmedi."]
    if ph.get("stray_photos"):
        lines += ["", f"⚠️ Eşleşen sözleşmesi (`<id>.txt` + `<id>.csv`) olmayan fotoğraflar değerlendirilmedi: {', '.join(ph['stray_photos'])}"]
    lines.append("")
    if report.get("synthetic_ocr"):
        lines += [h(1, "OCR: sentetik taranmış PDF (gerçek fotoğraf DEĞİL)"), "",
                  to_markdown(report["synthetic_ocr"], ["Yapı", "Sürüm", "Dosya", "Precision", "Recall", "F1 (mikro)",
                                                         "Eşleşmeyen madde", "Risk skoru", "OCR güveni"]),
                  "", "> Temiz yazıcı çıktısından üretilmiş ve yapay gürültü eklenmiş tek belge; telefon fotoğrafı başarısını temsil etmez.", ""]
    lines += [h(1, "Sınırlılıklar"), ""]
    supports = ([m["per_category"][c]["support"] for m in [next(iter(modes.values()))] for c in CATS] if modes else [])
    support_txt = ", ".join(f"{config.CATEGORY_LABELS[c]} {n}" for c, n in zip(CATS, supports)) or "—"
    if is_dev:
        lines += [
            f"- **Küçük örneklem, sentetik dev kümesi:** {res.get('n_docs', 0)} kurgusal sözleşme, {res.get('n_gold_units', 0)} etiketli birim; "
            f"kategori başına pozitif sayısı {support_txt} (yukarıdaki *Destek* sütunu). Güven aralıkları geniştir; "
            "aralıklar örtüşen yapılar arasındaki farklar anlamlı sayılamaz.",
            *(["- **Ek sentetik dev örnekleri** (`ek_dev_*_sentetik.txt`, " + str(res["n_ek_dev_docs"]) + " dosya): cümleleri ve ilk etiketleri yapay zekâ önerdi, öğrenci gözden geçirip onayladı; "
               "**bağımsız etiketleme değildir.** Etiketler sözlük değişmeden önce donduruldu ve sonuca bakılarak değiştirilmedi. "
               "Sözlük bu örneklere (hoca değerlendirmesindeki hatalara) bakılarak geliştirildiği için bu satırlar iyimserdir ve genellenemez."]
              if res.get("n_ek_dev_docs") else []),
            "- Dev etiketleri, sistemin kendi bölücüsünün ürettiği maddelerle hizalanarak üretilmiştir (etiket birimi = sistem birimi). "
            "Bu, hizalama hatasını yapay olarak sıfıra yaklaştırır; bağımsız test kümesi bu yüzden ayrıdır.",
            "- Sözlük kuralları ve eşikler bu kümeye bakılarak geliştirilmiştir; bu sayılar genellenebilir performans değil, "
            "**geliştirme (iyimser) sonuçlarıdır**.",
            "- Birimler aynı sözleşmelerden geldiği için bootstrap aralıkları (birim düzeyinde yeniden örnekleme) gerçek belirsizlikten dar gösterir.",
        ]
    else:
        lines += [
            f"- Örneklem: {res.get('n_docs', 0)} belge, {res.get('n_gold_units', 0)} etiketli birim; kategori destekleri yukarıda. "
            "Desteği küçük kategorilerin aralıkları geniştir.",
            "- Eşikler dev'de seçilip dondurulmuştur; bu kümede hiçbir eşik ya da sözlük kuralı ayarlanmamalıdır.",
            "- Bootstrap birim düzeyindedir; aynı belgedeki birimler ilişkili olduğundan aralıklar gerçek belirsizlikten dar çıkabilir.",
        ]
    return "\n".join(lines) + "\n"


# ==========================================================================
# Kaydetme / README
# ==========================================================================
def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _json_default(o: Any) -> Any:
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, set):
        return sorted(o)
    raise TypeError(type(o))


def save_report(report: dict[str, Any], out_dir: Path) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp, name = datetime.now().strftime("%Y%m%d_%H%M%S"), report["set"]
    paths = {
        "summary": out_dir / f"evaluation_{name}_{stamp}.csv",
        "detail": out_dir / f"evaluation_detail_{name}_{stamp}.csv",
        "markdown": out_dir / f"evaluation_{name}_{stamp}.md",
        "json": out_dir / f"evaluation_{name}_{stamp}.json",
    }
    _write_csv(paths["summary"], summary_rows(report))
    _write_csv(paths["detail"], detail_rows(report))
    paths["markdown"].write_text(render_markdown(report), encoding="utf-8")
    paths["json"].write_text(json.dumps(report, ensure_ascii=False, indent=2, default=_json_default), encoding="utf-8")
    paths = {k: v for k, v in paths.items() if v.exists()}  # boş rapor için CSV yazılmaz
    if report.get("synthetic_ocr"):
        paths["ocr"] = out_dir / f"ocr_evaluation_{stamp}.csv"  # "evaluation_" ile başlamaz: arayüzdeki ana dosya aramasına karışmaz
        _write_csv(paths["ocr"], report["synthetic_ocr"])
    return paths


def readme_markers(name: str) -> tuple[str, str]:
    """README'deki otomatik blok işaretleri. `name`: "dev", "test" ya da "thresholds"."""
    tag = name.upper()
    cmd = {"thresholds": "--set dev --tune --update-readme"}.get(name, f"--set {name} --update-readme")
    return f"<!-- EVAL-{tag}:BEGIN (otomatik üretilir: python cli.py evaluate {cmd}) -->", f"<!-- EVAL-{tag}:END -->"


def render_thresholds(th: dict[str, Any], level: int = 3) -> str:
    """Dondurulmuş eşikler ve dev ızgarası (Markdown). Sayılar eval_thresholds.json'dan gelir."""
    h = "#" * level
    tau, veto = th["rag_min_raw_similarity"], th["llm_veto_max_score"]
    veto_txt = str(veto) if veto is not None else "seçilmedi (dev'de LLM yoktu)"
    lines = [f"{h} Dev'de seçilen eşikler", "",
             f"Seçim tarihi: {th.get('selected_at', '—')} · dev birim sayısı: {th.get('dev_units', '—')} · "
             f"ölçüt: {th.get('criterion', '—')}.", "",
             "| Eşik | Değer |", "|---|---|",
             f"| B: ilk notun ham benzerliği ≥ τ | **{tau}** |",
             f"| C: LLM, puanı bu değerin altındaki tahmini silebilir | **{veto_txt}** |",
             "", f"**B için τ ızgarası** (dev; her satır o τ ile B'nin mikro ölçüleri):", "",
             "| τ | Precision | Recall | F1 (mikro) | Tahmin sayısı |", "|---|---|---|---|---|"]
    for r in th.get("rag_grid", []):
        if r["tau"] == tau or round(r["tau"] * 100) % 4 == 0:
            mark = " ← seçilen" if r["tau"] == tau else ""
            lines.append(f"| {r['tau']:.2f}{mark} | {r['precision']:.3f} | {r['recall']:.3f} | {r['f1']:.3f} | {r['n_pred']} |")
    if th.get("llm_grid"):
        lines += ["", f"**C için silme eşiği ızgarası** (LLM: `{th.get('llm_model')}`):", "",
                  "| Silme eşiği | Precision | Recall | F1 (mikro) | Tahmin sayısı |", "|---|---|---|---|---|"]
        for r in th["llm_grid"]:
            mark = " ← seçilen" if r["veto_max_score"] == veto else ""
            lines.append(f"| {r['veto_max_score']:g}{mark} | {r['precision']:.3f} | {r['recall']:.3f} | {r['f1']:.3f} | {r['n_pred']} |")
    else:
        lines += ["", "C'nin silme eşiği, dev'de LLM gerektirdiğinden bu çalıştırmada seçilemedi; "
                      "Ollama'lı bir makinede `python cli.py evaluate --set dev --tune` ile seçilmelidir."]
    return "\n".join(lines) + "\n"


def _replace_block(text: str, name: str, body: str) -> str | None:
    begin, end = readme_markers(name)
    i, j = text.find(begin.split(" (")[0]), text.find(end)
    if i < 0 or j < 0 or j < i:
        return None
    return text[:i] + begin + "\n\n" + body + "\n" + text[j:]


def update_readme(report: dict[str, Any], readme: Path = config.BASE_DIR / "README.md") -> list[str]:
    """README'deki işaretli blokları bu rapordan yeniden üretir; güncellenen blok adlarını döndürür.

    README'deki sonuç sayıları elle yazılmaz: yalnızca bu fonksiyon (evaluate çıktısı) yazar.
    """
    text = readme.read_text(encoding="utf-8")
    blocks = {report["set"]: render_markdown(report, level=4)}
    if report["set"] == "dev":
        blocks["thresholds"] = render_thresholds(report["meta"]["thresholds"], level=4)
    updated = []
    for name, body in blocks.items():
        new = _replace_block(text, name, body)
        if new is not None:
            text, updated = new, updated + [name]
    readme.write_text(text, encoding="utf-8")
    return updated


# ==========================================================================
# Ana akış
# ==========================================================================
def run_evaluation(
    modes: list[str] | None = None,
    contracts_dir: Path = config.CONTRACTS_DIR,
    labels_path: Path = config.LABELS_PATH,
    out_dir: Path | None = config.RESULTS_DIR,
    llm: LLMClient | None = None,
    include_ocr: bool = False,
    eval_set: str = "dev",
    tune: bool = False,
    test_dir: Path = config.TEST_SET_DIR,
    thresholds_path: Path = config.EVAL_THRESHOLDS_PATH,
    n_boot: int = config.EVAL_BOOTSTRAP_SAMPLES,
    seed: int = config.EVAL_BOOTSTRAP_SEED,
    allow_external_llm: bool = False,
    update_readme_flag: bool = False,
    llm_checkpoint: Path | None = None,
) -> tuple[dict[str, Any], dict[str, Path]]:
    """Değerlendirmeyi çalıştırır; (rapor, kaydedilen_dosyalar) döndürür."""
    if eval_set not in ("dev", "test"):
        raise ValueError("eval_set 'dev' ya da 'test' olmalı")
    if tune and eval_set != "dev":
        raise ValueError("Eşik seçimi yalnızca dev kümesinde yapılabilir; test kümesinde eşik/sözlük ayarlanmaz.")
    modes = [m for m in MODE_ORDER if m in (modes or MODE_ORDER)]
    lexicon = RiskLexicon()
    explanations = load_explanations()
    need_rag = any(m != "regex" for m in modes) or tune
    kb = KnowledgeBase() if need_rag else None
    orch = Orchestrator("regex_rag" if need_rag else "regex", lexicon=lexicon, kb=kb, explanations=explanations)

    wants_c = "regex_rag_llm" in modes or tune
    if wants_c and llm is None:
        llm = get_llm_client(use_cache=False)  # değerlendirmede LLM önbelleği KAPALI
    llm_info = _llm_info(llm if wants_c else None, allow_external_llm)
    if not wants_c:
        llm_info["reason"] = "C bu çalıştırmada istenmedi (--modes)."
    judge = None
    if wants_c and llm_info["measured"] and eval_set == "test":
        llm_info["settings_differences"] = c_freeze.differences(llm if isinstance(llm, OllamaClient) else None)
    if wants_c and llm_info["measured"]:
        judge = LLMJudge(llm, checkpoint=Checkpoint(llm_checkpoint) if llm_checkpoint else None)
        if llm_checkpoint:
            llm_info["cache"] = "kapalı; yanıtlar ölçüm kontrol noktasından okunur/yazılır"

    # ---- belgeleri tara ve birimleri kur ----
    gold = load_gold(labels_path) if eval_set == "dev" else {}
    test_docs: list[TestDoc] = []
    docs: list[DocEval] = []
    if eval_set == "dev":
        for file_name, rows in sorted(gold.items()):
            path = Path(contracts_dir) / file_name
            if not path.exists():
                logger.warning("Etiketli dosya bulunamadı, atlanıyor: %s", path)
                continue
            docs.append(build_dev_doc(file_name, orch.scan(path), rows))
    else:
        test_docs = load_test_set(test_dir)
        for td in test_docs:
            docs.append(build_test_doc(td, orch.scan(text=td.text, file_name=td.doc_id)))
    if not docs and eval_set == "dev":
        raise FileNotFoundError(f"Etiketli sözleşme bulunamadı: {contracts_dir} / {labels_path}")

    # ---- LLM yargıları (tüm maddeler) ----
    judges: dict[str, JudgeRun] | None = None
    if judge is not None and docs:
        judges = {d.name: judge.run(d.result.clauses, d.result.contract_type) for d in docs}
        llm_info.update(calls=sum(j.calls for j in judges.values()),
                        seconds=round(sum(j.seconds for j in judges.values()), 1),
                        failed=sum(len(j.failed) for j in judges.values()),
                        timeouts=sum(list(j.errors.values()).count("timeout") for j in judges.values()),
                        invalid=sum(list(j.errors.values()).count("invalid") for j in judges.values()),
                        aborted=any(j.aborted for j in judges.values()))

    # ---- eşikler: dev'de seç + dondur, test'te yalnızca oku ----
    lex_hash = lexicon_sha256()
    if tune:
        previous = load_thresholds(thresholds_path)
        th = tune_thresholds(docs, judges, llm_info["model"] or "")
        if judges is None and previous and previous.llm_veto_max_score is not None:
            logger.warning("LLM yok: önceki LLM silme eşiği (%s) dondurulmuş dosyada SİLİNDİ.", previous.llm_veto_max_score)
        save_thresholds(th, thresholds_path)
    else:
        th = load_thresholds(thresholds_path)
        if th is None:
            raise FileNotFoundError(
                f"{thresholds_path} yok. Eşikler önce dev kümesinde seçilmeli: python cli.py evaluate --set dev --tune")
    c_ok = bool(llm_info["measured"] and th.llm_veto_max_score is not None and judges
                and not any(j.aborted for j in judges.values()))
    if llm_info["measured"] and not c_ok:
        llm_info["reason"] = ("LLM'in silme eşiği dev'de seçilmemiş (dev'de LLM yoktu); önce Ollama ile "
                              "`--set dev --tune` çalıştırın." if th.llm_veto_max_score is None
                              else "LLM devre kesici açıldı; yanıtlar eksik.")
    llm_info["measured"] = c_ok

    results = evaluate_docs(docs, modes, th, judges, {"measured": c_ok}, n_boot, seed) if docs else {
        "modes": {}, "mcnemar": {}, "n_docs": 0, "n_gold_units": 0, "n_orphan_units": 0, "unmatched_gold": 0, "n_units": 0}
    if docs and eval_set == "test":
        results["support"] = support_by_category(test_docs)

    photos = (evaluate_photos(test_docs, orch, modes, th, judge, c_ok) if eval_set == "test"
              else {"measured": False, "reason": "fotoğraflar yalnızca test kümesinde (test_set/photos/) değerlendirilir",
                    "stray_photos": [], "n_docs": 0, "n_photos": 0})
    if eval_set == "test" and not test_docs:
        photos["reason"] = "test kümesinde etiketli sözleşme yok"
    synthetic = (evaluate_synthetic_ocr(modes, gold, Path(contracts_dir), orch, th, judge, c_ok)
                 if include_ocr and eval_set == "dev" else [])

    report: dict[str, Any] = {
        "set": eval_set,
        "requested_modes": modes,
        "meta": {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "thresholds": th.to_json(),
            "lexicon_version": lexicon.version,
            "lexicon_sha256": lex_hash,
            "freeze": freeze.status(),
            "lexicon_changed_since_tuning": bool(th.meta.get("lexicon_sha256") and th.meta["lexicon_sha256"] != lex_hash),
            "bootstrap": {"n": n_boot, "seed": seed, "level": config.EVAL_CI_LEVEL},
            "perspective": config.DEFAULT_PERSPECTIVE,
        },
        "llm": llm_info,
        "results": results,
        "ocr_photos": photos,
        "synthetic_ocr": synthetic,
    }
    paths = save_report(report, Path(out_dir)) if out_dir else {}
    if update_readme_flag:
        if update_readme(report):
            paths["readme"] = config.BASE_DIR / "README.md"
        else:
            logger.warning("README'de %s işareti bulunamadı; güncellenmedi.", readme_markers(eval_set)[0])
    return report, paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Üç yapıyı dev ya da bağımsız test kümesinde karşılaştırır.")
    parser.add_argument("--set", dest="eval_set", choices=["dev", "test"], default="dev",
                        help="dev: 6 sentetik sözleşme (eşikler burada seçilir); test: data/labels/test_set/")
    parser.add_argument("--modes", nargs="+", default=config.MODES, choices=config.MODES)
    parser.add_argument("--tune", action="store_true", help="Eşikleri dev'de seç ve dondur (test'te yasak)")
    parser.add_argument("--contracts", type=Path, default=config.CONTRACTS_DIR)
    parser.add_argument("--labels", type=Path, default=config.LABELS_PATH)
    parser.add_argument("--test-dir", type=Path, default=config.TEST_SET_DIR)
    parser.add_argument("--include-ocr", action="store_true", help="Dev: sentetik taranmış PDF ile dijital sürümü karşılaştır")
    parser.add_argument("--bootstrap", type=int, default=config.EVAL_BOOTSTRAP_SAMPLES, help="Bootstrap örneklem sayısı")
    parser.add_argument("--seed", type=int, default=config.EVAL_BOOTSTRAP_SEED)
    parser.add_argument("--allow-external-llm", action="store_true",
                        help="Harici (OpenAI-uyumlu) API için maddelerin dışarı gönderilmesini onayla")
    parser.add_argument("--update-readme", action="store_true", help="README'deki sonuç bloğunu bu çalıştırmadan üret")
    parser.add_argument("--llm-checkpoint", type=Path, default=None,
                        help="C: LLM yanıtlarını bu JSONL dosyasına yaz / dosyadan sürdür")
    args = parser.parse_args(argv)
    utf8_stdout()
    config.setup_logging()
    try:
        report, paths = run_evaluation(
            args.modes, args.contracts, args.labels, include_ocr=args.include_ocr, eval_set=args.eval_set,
            tune=args.tune, test_dir=args.test_dir, n_boot=args.bootstrap, seed=args.seed,
            allow_external_llm=args.allow_external_llm, update_readme_flag=args.update_readme,
            llm_checkpoint=args.llm_checkpoint)
    except (ValueError, FileNotFoundError, TestSetError) as exc:
        print(f"HATA: {exc}")
        return 2
    print(render_markdown(report))
    for key, p in paths.items():
        print(f"{key}: {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
