# src/evaluation/c_freeze.py
"""C yapısının ayarlarının DONDURULMASI: bağımsız test ölçülene kadar model, istem, sıcaklık ve eşik değişmemeli.

Sözlük/skorlayıcı dondurmasından (`freeze.py`) ayrıdır ve ona dokunmaz. Kayıt: `data/labels/c_ayarlari.json`.
Model digest'i yalnızca çalışan bir Ollama istemcisi verildiğinde denetlenir.

Kullanım:
    python -m src.evaluation.c_freeze check     # Ollama açıksa digest de denetlenir
    python -m src.evaluation.c_freeze write --reason "neden"
"""
from __future__ import annotations

import argparse
import inspect
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import requests

import config
from src.evaluation import freeze
from src.tools import prompts
from src.tools.llm_client import OllamaClient
from src.utils import utf8_stdout

PATH = config.DATA_DIR / "labels" / "c_ayarlari.json"
PROMPT_NAMES = ("CLASSIFIER_SYSTEM_PROMPT", "CLASSIFIER_USER_TEMPLATE", "EXPLAINER_SYSTEM_PROMPT",
                "EXPLAINER_USER_TEMPLATE", "RETRY_SUFFIX")


def current(client: OllamaClient | None = None) -> dict[str, Any]:
    from src.evaluation import evaluate  # döngüsel içe aktarmayı önlemek için burada

    th = evaluate.load_thresholds()
    out: dict[str, Any] = {
        "provider": config.LLM_PROVIDER,
        "model": config.OLLAMA_MODEL,
        "temperature": config.LLM_TEMPERATURE,
        "seed": config.LLM_SEED,
        "think": False,
        "timeout_seconds": config.LLM_TIMEOUT_SECONDS,
        "rag_min_raw_similarity": th.rag_min_raw_similarity,
        "llm_veto_max_score": th.llm_veto_max_score,
        "prompts": {name: getattr(prompts, name) for name in PROMPT_NAMES},
        # istemi kuran, yanıtı ayrıştıran ve C kararını veren kod
        "prompts_py_sha256": freeze.file_sha256(config.BASE_DIR / "src" / "tools" / "prompts.py"),
        "llm_judge_py_sha256": freeze.file_sha256(config.BASE_DIR / "src" / "evaluation" / "llm_judge.py"),
        "predict_c_source": inspect.getsource(evaluate.predict_c),
    }
    if client is not None:
        tags = requests.get(f"{client.host}/api/tags", timeout=10).json()["models"]
        out["digest"] = next((m["digest"] for m in tags if m["name"] == client.model), None)
    return out


def differences(client: OllamaClient | None = None, path: Path = PATH) -> list[str]:
    """Kayıtla uyuşmayan ayar adları. Digest, istemci verilmediyse karşılaştırılmaz."""
    if not path.exists():
        return ["C ayar kaydı yok"]
    frozen, now = json.loads(path.read_text(encoding="utf-8")), current(client)
    return [key for key, value in now.items() if frozen.get(key) != value]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="C yapısı ayarlarını dondurma")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    w = sub.add_parser("write")
    w.add_argument("--reason", required=True)
    args = ap.parse_args(argv)
    utf8_stdout()
    client = OllamaClient()
    client = client if client.is_available() else None
    if args.cmd == "write":
        if client is None:
            print("Ollama'ya ulaşılamadı; digest kaydedilemez, dosya yazılmadı.")
            return 2
        data = {**current(client), "frozen_at": datetime.now().isoformat(timespec="seconds"), "reason": args.reason,
                "ollama_version": requests.get(f"{client.host}/api/version", timeout=10).json()["version"],
                "num_ctx": "kodda ayarlanmıyor; ölçüm makinesinde Ollama varsayılanı 4096 idi"}
        PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"C ayarları yazıldı: {PATH}")
        return 0
    diffs = differences(client)
    note = "" if client else " (Ollama kapalı: model digest'i denetlenmedi)"
    print(("C ayarları kayıtla aynı" if not diffs else f"C ayarları FARKLI: {', '.join(diffs)}") + note)
    return 1 if diffs else 0


if __name__ == "__main__":
    raise SystemExit(main())
