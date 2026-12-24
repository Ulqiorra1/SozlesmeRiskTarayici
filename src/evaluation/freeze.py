# src/evaluation/freeze.py
"""Sözlük ve skorlayıcının DONDURULMASI: test kümesi ölçülene kadar değişmemeli.

Dondurulanlar (`data/labels/dondurulmus_surum.json`):
  - risk sözlüğü: sürüm + sha256 (`data/risk_lexicon.json`),
  - skorlayıcı: sha256 (`src/workflow/scorer.py`),
  - skor sabitleri: sha256 (`config.py`'deki eşik/doygunluk/çarpan/bonus/seviye sabitleri),
  - TESPİT ZİNCİRİ: bir sözleşmeden bulgu çıkmasını etkileyen kod (okuma, OCR, temizleme, maddelere bölme, tarama,
    taraf perspektifi, değer çıkarımı, boru hattı, veri modelleri) dosya dosya sha256 + gerekçesi ve bu kodların
    kullandığı `config.py` sabitleri (`DETECTION_FILES`, `DETECTION_CONSTANTS`).

Hash'ler satır sonlarından bağımsızdır (CRLF → LF), böylece Windows'ta CRLF'e çevrilmiş klonlar sahte uyuşmazlık vermez.

Nasıl çalışır:
  - Her değerlendirme raporunun başında sürüm ve hash'ler yazılır; fark varsa UYARI verilir
    (test kümesi için ölçüm geçersiz sayılmalıdır).
  - `tests/test_freeze.py` dondurulmuş hash'lerin güncel dosyalarla aynı olduğunu sınar: bilerek değişiklik yapıldıysa
    önce test kümesinin "yanmış" olduğunu kabul edip yeniden dondurmanız gerekir (`--write`).

Kullanım:
    python -m src.evaluation.freeze check
    python -m src.evaluation.freeze write --reason "neden dondurulduğu / yeniden dondurulduğu"
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import config
from src.utils import utf8_stdout

FROZEN_PATH = config.DATA_DIR / "labels" / "dondurulmus_surum.json"
SCORER_PATH = config.BASE_DIR / "src" / "workflow" / "scorer.py"
# Skor sonucunu belirleyen config sabitleri (adlar; değerleri hash'e girer)
SCORING_CONSTANTS = (
    "RISK_LEVELS", "CRITICAL_CLAUSE_MIN_LEVEL", "RULE_SATURATION", "AMPLIFIER_CAP", "NEGATIVE_FACTOR",
    "OTHER_CLAUSE_CONTRIB", "EXTRACTED_BONUS_CAP", "PENALTY_HIGH_AMOUNT", "PENALTY_MID_AMOUNT", "PENALTY_RENT_MULTIPLE",
    "NOTICE_VERY_SHORT_DAYS", "NOTICE_SHORT_DAYS", "NONCOMPETE_MAX_DAYS", "RATE_HIGH_PERCENT", "TOTAL_MAX_CLAUSE_FACTOR",
    "FX_RATES_TRY", "CLAUSE_RISK_THRESHOLD", "LLM_CALL_THRESHOLD",
)


# Tespit zinciri: dosya → dondurulma gerekçesi. Kapsam `import src.workflow.pipeline` zincirinden (testle doğrulanır)
# + reader'ın tembel yüklediği ocr.py. Bu dosyaların DAVRANIŞI bu araçla değiştirilmez; yalnızca hash'lenir.
DETECTION_FILES: dict[str, str] = {
    "src/workflow/reader.py": "PDF/DOCX/TXT/görüntüden metin okur; taranmış sayfa kararı (OCR'a düşme eşiği) metni belirler",
    "src/workflow/ocr.py": "Taranmış PDF ve telefon fotoğraflarının metnini üretir (ön işleme, Tesseract); fotoğraf ölçümünün tespitini belirler",
    "src/workflow/cleaner.py": "Metin temizleme (sayfa no, üst/alt bilgi, satır kopmaları, OCR düzeltmeleri) ve Türkçe küçük/büyük harf (tr_lower): kurallar bu metin üzerinde çalışır",
    "src/workflow/segmenter.py": "Maddelere/cümlelere bölme: tespit birimini (madde) ve aynı-cümle kuralını belirler",
    "src/workflow/scanner.py": "Regex taraması, olumsuz fiil ayıklama, karşı kanıt, `suppresses_positives`, taraf kısıtlaması: bulguyu üreten çekirdek",
    "src/workflow/perspective.py": "Cümle öznesi / kullanıcı tarafı: fesih ve yenileme bulgularının sayılıp sayılmayacağını belirler",
    "src/workflow/extractor.py": "Tutar/süre/tarih/oran çıkarımı: skordaki değer bonusunu (ext) besler",
    "src/workflow/pipeline.py": "Adımların sırası ve birleşimi (oku → temizle → böl → tara → çıkar → skorla), sözleşme türü",
    "src/models.py": "Bulgu/eşleşme modelleri; `positive_matches`, `has_negative`, `counts_toward_score` skor hesabına girer",
}
# Kapsam DIŞI (neden): agents/ (açıklama ve ikinci görüş; skoru değiştiremez, orkestratör denetler), tools/ (RAG, LLM istemcisi),
# report/ (gösterim), human/ (geri bildirim), evaluation/ (ölçüm aracı; tespit değil), utils.py/app.py/cli.py/compare.py (workflow zincirinde yok).
EXCLUDED_NOTE = ("Kapsam dışı: src/agents (açıklama; skoru değiştiremez), src/tools (RAG/LLM), src/report, src/human, src/evaluation "
                 "(ölçüm aracı), src/utils.py, app.py, cli.py, src/compare.py — bunlar bulgu üretmez/skoru etkilemez. "
                 "Harici kütüphane sürümleri (pdfplumber, python-docx, Tesseract vb.) dondurulmaz.")
# Tespit zincirinin kullandığı, config.py'deki ve skor sabitleri listesinde olmayan sabitler (yol/ortam değişkeni içerenler hariç)
DETECTION_CONSTANTS = (
    "CATEGORIES", "LEVEL_ORDER", "DEFAULT_PERSPECTIVE", "PERSPECTIVES", "MAX_PARAGRAPH_CHARS", "MIN_CLAUSE_CHARS",
    "SUPPORTED_EXTENSIONS", "IMAGE_EXTENSIONS", "OCR_LANG", "OCR_REQUIRED_LANG", "OCR_TESSERACT_CONFIG", "OCR_DPI",
    "OCR_MIN_PAGE_CHARS", "OCR_MAX_PAGES", "OCR_MAX_IMAGE_PIXELS",
)


def file_sha256(path: Path) -> str:
    """Dosyanın sha256'sı; CRLF/LF farkından bağımsız."""
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def constants_snapshot() -> dict[str, Any]:
    return {name: getattr(config, name) for name in SCORING_CONSTANTS}


def constants_sha256() -> str:
    blob = json.dumps(constants_snapshot(), sort_keys=True, ensure_ascii=False, default=list).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def detection_constants_snapshot() -> dict[str, Any]:
    return {name: getattr(config, name) for name in DETECTION_CONSTANTS}


def detection_constants_sha256() -> str:
    blob = json.dumps(detection_constants_snapshot(), sort_keys=True, ensure_ascii=False, default=list).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def detection_files_sha256(base_dir: Path | None = None) -> dict[str, str]:
    base = Path(base_dir or config.BASE_DIR)
    return {rel: file_sha256(base / rel) for rel in DETECTION_FILES}


def detection_chain_sha256(files: dict[str, str], constants_sha: str) -> str:
    """Rapor başlığı için tek özet: dosya hash'leri + sabitler hash'i."""
    lines = [f"{rel}:{files[rel]}" for rel in sorted(files)] + [f"config:{constants_sha}"]
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def lexicon_version(path: Path = config.LEXICON_PATH) -> str:
    return str(json.loads(Path(path).read_text(encoding="utf-8")).get("version", "?"))


def current(lexicon_path: Path | None = None, scorer_path: Path | None = None, base_dir: Path | None = None) -> dict[str, Any]:
    base = Path(base_dir or config.BASE_DIR)
    lexicon_path, scorer_path = lexicon_path or config.LEXICON_PATH, scorer_path or (base / "src" / "workflow" / "scorer.py")
    files, dconst = detection_files_sha256(base), detection_constants_sha256()
    return {"lexicon_version": lexicon_version(lexicon_path), "lexicon_sha256": file_sha256(lexicon_path),
            "scorer_sha256": file_sha256(scorer_path), "scoring_constants_sha256": constants_sha256(),
            "detection_files": files, "detection_constants_sha256": dconst,
            "detection_chain_sha256": detection_chain_sha256(files, dconst)}


def load(path: Path | None = None) -> dict[str, Any] | None:
    path = Path(path or FROZEN_PATH)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


LABELS = {"lexicon_version": "sözlük sürümü", "lexicon_sha256": "sözlük (risk_lexicon.json)",
          "scorer_sha256": "skorlayıcı (scorer.py)", "scoring_constants_sha256": "skor sabitleri (config.py)"}


def differences(frozen: dict[str, Any] | None, now: dict[str, Any]) -> list[str]:
    if frozen is None:
        return ["dondurulmuş sürüm dosyası yok"]
    out = [f"{LABELS[k]} değişmiş" for k in LABELS if frozen.get(k) != now.get(k)]
    old_files = frozen.get("detection_files")
    if old_files is None:
        return out + ["tespit zinciri (okuma/temizleme/bölme/tarama…) dondurulmamış"]
    for rel in sorted(set(old_files) | set(now["detection_files"])):
        if old_files.get(rel) != now["detection_files"].get(rel):
            out.append(f"tespit dosyası {rel} değişmiş")
    if frozen.get("detection_constants_sha256") != now["detection_constants_sha256"]:
        out.append("tespit sabitleri (config.py: bölme, OCR, perspektif, kategoriler…) değişmiş")
    return out


def status(frozen_path: Path | None = None, lexicon_path: Path | None = None, scorer_path: Path | None = None) -> dict[str, Any]:
    """Rapora yazılacak durum: dondurulmuş değerler, güncel değerler ve farklar."""
    frozen, now = load(frozen_path), current(lexicon_path, scorer_path)
    diffs = differences(frozen, now)
    return {"frozen": frozen, "current": now, "ok": not diffs, "differences": diffs}


def write(reason: str, frozen_path: Path | None = None) -> Path:
    """Güncel sözlük/skorlayıcı/sabitleri dondurur (bilinçli işlem: neden yazılmalı)."""
    path = Path(frozen_path or FROZEN_PATH)
    data = {**current(), "frozen_at": datetime.now().isoformat(timespec="seconds"), "reason": reason,
            "scoring_constants": constants_snapshot(),
            "detection_files_rationale": DETECTION_FILES, "detection_constants": detection_constants_snapshot(),
            "scope": "risk_lexicon.json + scorer.py + skor sabitleri + TESPİT ZİNCİRİ (reader, ocr, cleaner, segmenter, scanner, perspective, "
                     "extractor, pipeline, models) + onların config sabitleri. " + EXCLUDED_NOTE}
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=list) + "\n", encoding="utf-8")
    return path


def render_line(st: dict[str, Any]) -> str:
    """Rapor başlığı için tek bloklu Markdown."""
    f = st["frozen"] or {}
    cur = st["current"]
    base = (f"sözlük **v{cur['lexicon_version']}** (sha256 `{cur['lexicon_sha256'][:12]}…`), skorlayıcı (sha256 `{cur['scorer_sha256'][:12]}…`), "
            f"skor sabitleri (sha256 `{cur['scoring_constants_sha256'][:12]}…`), "
            f"tespit zinciri: {len(cur['detection_files'])} dosya + {len(DETECTION_CONSTANTS)} sabit (özet sha256 `{cur['detection_chain_sha256'][:12]}…`)")
    if st["ok"]:
        return f"{base} — ✔ dondurulmuş sürümle aynı ({f.get('frozen_at', '?')})"
    return f"{base} — ⚠️ **dondurulmuş sürümden FARKLI:** {', '.join(st['differences'])}. Test kümesi ölçümü bu hâliyle bağımsız sayılamaz."


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Sözlük + skorlayıcı dondurma")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    w = sub.add_parser("write")
    w.add_argument("--reason", required=True)
    args = ap.parse_args(argv)
    utf8_stdout()
    if args.cmd == "write":
        print(f"Dondurulan sürüm yazıldı: {write(args.reason)}")
        return 0
    st = status()
    print(render_line(st))
    return 0 if st["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
