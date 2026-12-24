# src/report/json_report.py
"""Tarama sonucunu JSON olarak kaydeder."""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

import config
from src.models import ScanResult


def to_json(result: ScanResult) -> str:
    """`ScanResult`'ı girintili, Türkçe karakterleri koruyan JSON metnine çevirir."""
    data = result.to_dict()
    data["full_text"] = result.full_text
    if any(f.llm_opinion for f in result.findings):
        data["llm_warning"] = config.LLM_OUTPUT_WARNING
    return json.dumps(data, ensure_ascii=False, indent=2)


def save_json(result: ScanResult, path: Path | str | None = None) -> Path:
    """JSON çıktısını `data/results/{dosya}_{zaman}.json` (veya verilen yola) kaydeder."""
    if path is None:
        stem = re.sub(r"[^\w\-]+", "_", Path(result.file_name).stem)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = config.RESULTS_DIR / f"{stem}_{stamp}.json"
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(to_json(result), encoding="utf-8")
    return path
