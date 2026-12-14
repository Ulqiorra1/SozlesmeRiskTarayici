# src/human/feedback.py
"""İnsan katmanı: kullanıcı geri bildirimleri ve nihai kararların kaydı.

Geri bildirimler `data/feedback/feedback.jsonl` dosyasına satır satır eklenir. Her kayıt
maddenin kısa bir özetini ve sözlük sürümünü taşır; böylece sözlük değiştiğinde eski geri
bildirimlerin hangi kurallara ait olduğu anlaşılabilir. Aynı dosya + madde + kategori + karar
için ikinci kayıt yazılmaz.

Kararlar: "kabul" (doğru tespit), "yanlis_alarm" (FP) ve "kacirilan_risk" (FN: sistemin riskli
bulmadığı ya da eşik altında bıraktığı ama kullanıcının riskli gördüğü madde).

`false_alarm_stats()` hangi kuralın kaç kez "yanlış alarm" aldığını gösterir;
bu bilgi gelecekte kural ağırlıklarını ELLE ayarlamak için kullanılabilir.
Sistem ağırlıkları otomatik olarak DEĞİŞTİRMEZ.
"""
from __future__ import annotations

import json
import logging
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

import config
from src.utils import norm

logger = logging.getLogger(__name__)

Decision = Literal["kabul", "yanlis_alarm", "kacirilan_risk"]
DECISIONS: tuple[str, ...] = ("kabul", "yanlis_alarm", "kacirilan_risk")
CLAUSE_EXCERPT_CHARS = 160
FINAL_DECISIONS = ["İmzalayacağım", "Müzakere edeceğim", "Avukata danışacağım", "Karar vermedim"]


def _append(record: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def clause_excerpt(text: str, limit: int = CLAUSE_EXCERPT_CHARS) -> str:
    """Madde metninin tek satırlık kısa özeti (en fazla `limit` karakter + "…")."""
    flat = norm(text)
    return flat if len(flat) <= limit else flat[:limit].rstrip() + "…"


def _is_duplicate(record: dict[str, Any], path: Path) -> bool:
    keys = ("file_name", "clause_id", "category", "decision", "clause_excerpt")
    return any(
        rec.get("type") == "finding_feedback" and all(rec.get(k) == record[k] for k in keys)
        for rec in load_feedback(path)
    )


def save_feedback(
    file_name: str,
    clause_id: int,
    category: str,
    decision: Decision,
    note: str = "",
    rule_ids: list[str] | None = None,
    clause_text: str = "",
    lexicon_version: str = "",
    path: Path | str = config.FEEDBACK_PATH,
) -> dict[str, Any]:
    """Bir maddeye verilen geri bildirimi kaydeder ("kabul", "yanlis_alarm" veya "kacirilan_risk").

    Aynı dosya + madde + kategori + karar için kayıt zaten varsa yeniden yazılmaz;
    dönen kayıtta `"duplicate": True` olur.
    """
    if decision not in DECISIONS:
        raise ValueError(f"Karar şunlardan biri olmalıdır: {', '.join(DECISIONS)}.")
    path = Path(path)
    record = {
        "type": "finding_feedback",
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "file_name": file_name,
        "clause_id": clause_id,
        "category": category,
        "decision": decision,
        "note": note,
        "rule_ids": rule_ids or [],
        "clause_excerpt": clause_excerpt(clause_text),
        "lexicon_version": lexicon_version,
    }
    if _is_duplicate(record, path):
        logger.info("Mükerrer geri bildirim atlandı: %s / %s / %s", file_name, category, decision)
        return {**record, "duplicate": True}
    _append(record, path)
    logger.info("Geri bildirim kaydedildi: %s / %s → %s", file_name, category, decision)
    return record


def save_final_decision(
    file_name: str,
    decision: str,
    total_score: float,
    level: str,
    note: str = "",
    path: Path | str = config.FEEDBACK_PATH,
) -> dict[str, Any]:
    """Kullanıcının sözleşme hakkındaki nihai kararını kaydeder."""
    if decision not in FINAL_DECISIONS:
        raise ValueError(f"Geçersiz karar. Seçenekler: {FINAL_DECISIONS}")
    record = {
        "type": "final_decision",
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "file_name": file_name,
        "decision": decision,
        "total_score": total_score,
        "level": level,
        "note": note,
    }
    _append(record, Path(path))
    return record


def load_feedback(path: Path | str = config.FEEDBACK_PATH) -> list[dict[str, Any]]:
    """Tüm geri bildirim kayıtlarını okur (bozuk satırları atlar)."""
    path = Path(path)
    if not path.exists():
        return []
    records: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            logger.warning("Bozuk geri bildirim satırı atlandı.")
    return records


def false_alarm_stats(path: Path | str = config.FEEDBACK_PATH) -> dict[str, dict[str, Any]]:
    """Kural bazında kabul / yanlış alarm / kaçırılan risk sayıları ve yanlış alarm oranı.

    Kaçırılan risk kayıtlarında eşleşen kural olmadığından sayım "kategori:*" anahtarına yazılır.
    """
    counts: dict[str, Counter] = defaultdict(Counter)
    for rec in load_feedback(path):
        if rec.get("type") != "finding_feedback":
            continue
        for rule_id in rec.get("rule_ids") or [f"{rec.get('category')}:*"]:
            counts[rule_id][rec.get("decision", "?")] += 1
    stats: dict[str, dict[str, Any]] = {}
    for rule_id, c in sorted(counts.items()):
        total = c["kabul"] + c["yanlis_alarm"]
        stats[rule_id] = {
            "kabul": c["kabul"],
            "yanlis_alarm": c["yanlis_alarm"],
            "kacirilan_risk": c["kacirilan_risk"],
            "yanlis_alarm_orani": round(c["yanlis_alarm"] / total, 3) if total else 0.0,
        }
    return stats


if __name__ == "__main__":
    print(json.dumps(false_alarm_stats(), ensure_ascii=False, indent=2))
