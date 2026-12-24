# src/evaluation/freeze.py
"""Sözlük ve skorlayıcının DONDURULMASI: test kümesi ölçülene kadar değişmemeli.

Dondurulan üç şey (`data/labels/dondurulmus_surum.json`):
  - risk sözlüğü: sürüm + sha256 (`data/risk_lexicon.json`),
  - skorlayıcı: sha256 (`src/workflow/scorer.py`),
  - skor sabitleri: sha256 (`config.py`'deki eşik/doygunluk/çarpan/bonus/seviye sabitleri).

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

FROZEN_PATH = config.DATA_DIR / "labels" / "dondurulmus_surum.json"
SCORER_PATH = config.BASE_DIR / "src" / "workflow" / "scorer.py"
# Skor sonucunu belirleyen config sabitleri (adlar; değerleri hash'e girer)
SCORING_CONSTANTS = (
    "RISK_LEVELS", "CRITICAL_CLAUSE_MIN_LEVEL", "RULE_SATURATION", "AMPLIFIER_CAP", "NEGATIVE_FACTOR",
    "OTHER_CLAUSE_CONTRIB", "EXTRACTED_BONUS_CAP", "PENALTY_HIGH_AMOUNT", "PENALTY_MID_AMOUNT", "PENALTY_RENT_MULTIPLE",
    "NOTICE_VERY_SHORT_DAYS", "NOTICE_SHORT_DAYS", "NONCOMPETE_MAX_DAYS", "RATE_HIGH_PERCENT", "TOTAL_MAX_CLAUSE_FACTOR",
    "FX_RATES_TRY", "CLAUSE_RISK_THRESHOLD", "LLM_CALL_THRESHOLD",
)


def file_sha256(path: Path) -> str:
    """Dosyanın sha256'sı; CRLF/LF farkından bağımsız."""
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def constants_snapshot() -> dict[str, Any]:
    return {name: getattr(config, name) for name in SCORING_CONSTANTS}


def constants_sha256() -> str:
    blob = json.dumps(constants_snapshot(), sort_keys=True, ensure_ascii=False, default=list).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def lexicon_version(path: Path = config.LEXICON_PATH) -> str:
    return str(json.loads(Path(path).read_text(encoding="utf-8")).get("version", "?"))


def current(lexicon_path: Path | None = None, scorer_path: Path | None = None) -> dict[str, Any]:
    lexicon_path, scorer_path = lexicon_path or config.LEXICON_PATH, scorer_path or SCORER_PATH
    return {"lexicon_version": lexicon_version(lexicon_path), "lexicon_sha256": file_sha256(lexicon_path),
            "scorer_sha256": file_sha256(scorer_path), "scoring_constants_sha256": constants_sha256()}


def load(path: Path | None = None) -> dict[str, Any] | None:
    path = Path(path or FROZEN_PATH)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


LABELS = {"lexicon_version": "sözlük sürümü", "lexicon_sha256": "sözlük (risk_lexicon.json)",
          "scorer_sha256": "skorlayıcı (scorer.py)", "scoring_constants_sha256": "skor sabitleri (config.py)"}


def differences(frozen: dict[str, Any] | None, now: dict[str, Any]) -> list[str]:
    if frozen is None:
        return ["dondurulmuş sürüm dosyası yok"]
    return [f"{LABELS[k]} değişmiş" for k in LABELS if frozen.get(k) != now.get(k)]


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
            "scope": "risk_lexicon.json + src/workflow/scorer.py + config.py skor sabitleri. Tarayıcı kodu (scanner.py) kapsam dışıdır."}
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=list) + "\n", encoding="utf-8")
    return path


def render_line(st: dict[str, Any]) -> str:
    """Rapor başlığı için tek bloklu Markdown."""
    f = st["frozen"] or {}
    cur = st["current"]
    base = (f"sözlük **v{cur['lexicon_version']}** (sha256 `{cur['lexicon_sha256'][:12]}…`), skorlayıcı (sha256 `{cur['scorer_sha256'][:12]}…`), "
            f"skor sabitleri (sha256 `{cur['scoring_constants_sha256'][:12]}…`)")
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
    if args.cmd == "write":
        print(f"Dondurulan sürüm yazıldı: {write(args.reason)}")
        return 0
    st = status()
    print(render_line(st))
    return 0 if st["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
