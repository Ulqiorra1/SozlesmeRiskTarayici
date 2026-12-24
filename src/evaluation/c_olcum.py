# src/evaluation/c_olcum.py
"""C yapısının (regex + RAG + LLM) DEV kümesindeki ölçümü. test_set'e hiç dokunmaz.

Adımlar: tüm dev maddelerini LLM'e sınıflandırt → C'nin silme eşiğini dev'de seçip `eval_thresholds.json`'a yaz
(B'nin τ'su değişmez) → A/B/C tablolarını küme küme çıkar → eşik üstü bulgular için LLM açıklaması al → rastgele
25 bulguyu insan değerlendirmesi için CSV'ye yaz. Her LLM cevabı kontrol noktasına yazılır; komut yeniden
çalıştırılırsa kaldığı yerden sürer. Devre kesici ve 180 sn toplam süre sınırı yalnızca burada yoktur;
çağrı başına zaman aşımı (`config.LLM_TIMEOUT_SECONDS`) geçerlidir.

Kullanım:
    python -m src.evaluation.c_olcum
"""
from __future__ import annotations

import argparse
import csv
import json
import logging
import random
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

import requests

import config
from src.agents.critic import review_finding
from src.agents.explainer import ExplainerAgent, load_explanations, parse_opinion
from src.agents.orchestrator import Orchestrator
from src.evaluation import evaluate, freeze, stats
from src.evaluation.checkpoint import Checkpoint
from src.evaluation.llm_judge import LLMJudge
from src.tools.llm_client import LLMConnectionError, LLMError, LLMTimeout, LLMInvalidResponse, OllamaClient
from src.tools.prompts import RETRY_SUFFIX
from src.utils import utf8_stdout

OUT_DIR = config.BASE_DIR / "docs" / "degerlendirme"
CHECKPOINT = config.RESULTS_DIR / "c_olcum" / "yanitlar.jsonl"
SAMPLE_SIZE, SAMPLE_SEED = 25, 42
SETS = [("Eski 6 sözleşme", lambda f: not f.startswith("ek_dev_")),
        ("Ek sentetik (3 dosya)", lambda f: f.startswith("ek_dev_")),
        ("Tüm dev (9 dosya)", lambda f: True)]
PAIRS = (("regex", "regex_rag"), ("regex", "regex_rag_llm"), ("regex_rag", "regex_rag_llm"))
S = evaluate.SHORT


def model_info(client: OllamaClient) -> dict[str, Any]:
    tags = requests.get(f"{client.host}/api/tags", timeout=10).json()["models"]
    tag = next(m for m in tags if m["name"] == client.model)
    return {"model": client.model, "digest": tag["digest"], "quantization": tag["details"].get("quantization_level"),
            "ollama_version": requests.get(f"{client.host}/api/version", timeout=10).json()["version"],
            "temperature": client.temperature, "seed": client.seed, "think": False,
            "timeout_seconds": client.timeout}


def select_veto(docs, judges, model: str) -> evaluate.Thresholds:
    """Yalnızca C'nin silme eşiğini seçer; B'nin τ'su ve seçim kayıtları olduğu gibi kalır."""
    old = evaluate.load_thresholds()
    grid = []
    for veto in evaluate.LLM_VETO_GRID:
        th = evaluate.Thresholds(old.rag_min_raw_similarity, veto)
        G, P = evaluate._stack(docs, lambda d, k, th=th: evaluate.clause_prediction(d, k, "regex_rag_llm", th, judges[d.name]))
        grid.append({"veto_max_score": veto, **evaluate._micro(G, P)})
    best = max(grid, key=lambda r: (round(r["f1"], 6), -r["veto_max_score"]))["veto_max_score"]
    th = evaluate.Thresholds(old.rag_min_raw_similarity, best, {
        **old.meta, "llm_grid": grid, "llm_model": model,
        "llm_selected_at": datetime.now().isoformat(timespec="seconds")})
    evaluate.save_thresholds(th)
    return th


def measure_set(docs, judges, th) -> dict[str, Any]:
    matrices = {m: evaluate._stack(docs, lambda d, k, m=m: evaluate.clause_prediction(d, k, m, th, judges[d.name]))
                for m in evaluate.MODE_ORDER}
    G = matrices["regex"][0]
    idx = stats.bootstrap_indices(len(G), config.EVAL_BOOTSTRAP_SAMPLES, config.EVAL_BOOTSTRAP_SEED)
    return {"n_docs": len(docs), "n_units": len(G),
            "modes": {m: evaluate._mode_result(m, g, p, idx) for m, (g, p) in matrices.items()},
            "mcnemar": {f"{S[a]}–{S[b]}": stats.mcnemar(G, matrices[a][1], matrices[b][1]) for a, b in PAIRS},
            "llm": evaluate.llm_diagnostics(docs, th, judges)}


def explain(docs, client, checkpoint) -> list[dict[str, Any]]:
    """Eşik üstü her bulgu için uygulamanın açıklama istemiyle LLM görüşü + Denetçi uyarıları."""
    lexicon = Orchestrator("regex").lexicon
    agent = ExplainerAgent(client, load_explanations(), lexicon)
    rows = []
    for doc in docs:
        for f in doc.result.findings:
            if f.clause_score < config.CLAUSE_RISK_THRESHOLD:
                continue
            system, user = agent.build_prompt(f, doc.result.contract_type)
            status = "ok"
            try:
                f.llm_opinion = checkpoint.ask(
                    client, "explain", system, user,
                    lambda data, raw: parse_opinion(data, raw, client.display_name), RETRY_SUFFIX)
            except LLMConnectionError:
                raise
            except LLMError as exc:
                status = ("timeout" if isinstance(exc, LLMTimeout)
                          else "invalid" if isinstance(exc, LLMInvalidResponse) else "error")
            rows.append({"doc": doc.name, "finding": f, "status": status,
                         "critic": review_finding(f) if f.llm_opinion else []})
            print(f"açıklama {len(rows)}: {doc.name} madde {f.clause.id} {f.category} → {status}", flush=True)
    return rows


def write_sample(rows, path: Path) -> list[dict[str, Any]]:
    ok = [r for r in rows if r["status"] == "ok"]
    sample = random.Random(SAMPLE_SEED).sample(ok, min(SAMPLE_SIZE, len(ok)))
    out = []
    for i, r in enumerate(sample, 1):
        f, op = r["finding"], r["finding"].llm_opinion
        out.append({
            "no": i, "dosya": r["doc"], "madde": f.clause.label, "kategori": config.CATEGORY_LABELS[f.category],
            "bulgu_metni": f.clause.text,
            "not": "\n".join(f"[{n.source}] {n.title}: {n.text}" for n in f.legal_notes),
            "aciklama": op.explanation, "oneri": op.suggestion, "atiflar": ", ".join(op.cited_sources),
            "denetci_uyardi_mi": "evet" if r["critic"] else "hayır", "denetci_uyarisi": " ".join(r["critic"]),
            "dogru_mu": "", "nota_dayaniyor_mu": "", "uydurma_madde_no_var_mi": "",
        })
    with path.open("w", encoding="utf-8-sig", newline="") as fh:  # ";" + BOM: Türkçe Excel doğrudan açar
        w = csv.DictWriter(fh, fieldnames=list(out[0]), delimiter=";")
        w.writeheader()
        w.writerows(out)
    return out


def render(rep: dict[str, Any]) -> str:
    m, th, c, e = rep["model"], rep["thresholds"], rep["classify"], rep["explain"]
    lines = [
        "# C yapısı (regex + RAG + LLM): dev ölçümü", "",
        f"- **Tarih:** {rep['timestamp']}",
        f"- **Model:** `{m['model']}` ({m['quantization']}), digest `{m['digest']}`, Ollama {m['ollama_version']}",
        f"- **Ayarlar:** sıcaklık {m['temperature']:g}, tohum {m['seed']}, düşünme kapalı, çağrı başına zaman aşımı "
        f"{m['timeout_seconds']:g} sn; devre kesici ve toplam süre sınırı ölçümde kapalı",
        f"- **Eşikler (yalnızca dev'de):** B için τ = {th['rag_min_raw_similarity']} (değişmedi); C silme eşiği = "
        f"{th['llm_veto_max_score']:g}",
        f"- **Dondurulan sürüm:** {rep['freeze']}",
        f"- **Sınıflandırma:** {c['clauses']} madde; zaman aşımı {c['timeout']}, bozuk cevap {c['invalid']}, "
        f"sunucu hatası {c['error']}; yeniden istenip düzelen {c['retried_ok']}; toplam {c['seconds'] / 60:.1f} dk, "
        f"medyan {c['median_seconds']:.1f} sn. Cevapsız maddede C = B.",
        f"- **Açıklama:** {e['findings']} bulgu; zaman aşımı {e['timeout']}, bozuk cevap {e['invalid']}, sunucu hatası "
        f"{e['error']}; yeniden istenip düzelen {e['retried_ok']}; toplam {e['seconds'] / 60:.1f} dk, medyan "
        f"{e['median_seconds']:.1f} sn. Denetçi {e['critic_flagged']} açıklamada uyarı verdi.", "",
        f"**Kapsam:** C'ye ait bütün sayılar tek ve küçük bir modele (`{m['model']}`, {m['quantization']}) ve bu "
        "istemlere aittir. Başka LLM'ler ölçülmedi; sonuç bütün LLM'lere genellenemez.", "",
        "> C'nin silme eşiği bu dev kümesinde seçildi ve aynı kümede ölçüldü; küme sentetiktir. Sayılar "
        "**iyimserdir**, genellenemez. Ek sentetik satırlar bağımsız etiketlenmemiştir.", ""]
    for name, s in rep["sets"].items():
        lines += [f"## {name}: {s['n_docs']} belge, {s['n_units']} birim", "",
                  "| Yapı | Precision | Recall | F1 (mikro) | F1 (makro) | TP | FP | FN |", "|---|---|---|---|---|---|---|---|"]
        for mode, r in s["modes"].items():
            ci, mi = r["ci"], r["micro"]
            lines.append(f"| {S[mode]}: {evaluate.mode_label(mode)} | {evaluate._ci(ci['micro_p'])} | "
                         f"{evaluate._ci(ci['micro_r'])} | {evaluate._ci(ci['micro_f1'])} | {evaluate._ci(ci['macro_f1'])} | "
                         f"{mi['tp']} | {mi['fp']} | {mi['fn']} |")
        lines += ["", "| McNemar | Yalnızca ilki doğru | Yalnızca ikincisi doğru | p |", "|---|---|---|---|"]
        for pair, r in s["mcnemar"].items():
            lines.append(f"| {pair} | {r['only_a_correct']} | {r['only_b_correct']} | {evaluate._p(r['p_value'])} |")
        d = s["llm"]
        lines += ["", "| LLM'in B üzerindeki etkisi | Toplam | Doğru tahmin | Yanlış alarm |", "|---|---|---|---|",
                  f"| Sildiği | {d['removed']} | {d['removed_tp']} (silinmesi hata) | {d['removed_fp']} (silinmesi isabet) |",
                  f"| Eklediği | {d['added']} | {d['added_tp']} (isabet) | {d['added_fp']} (hata) |",
                  "", f"Kuralın hiç eşleşmediği maddelerde eklenen: {d['added_on_clauses_without_rule_match']}.", ""]
    lines += ["## Silme eşiği ızgarası (tüm dev)", "", "| Eşik | Precision | Recall | F1 (mikro) | Tahmin |", "|---|---|---|---|---|"]
    for r in th["llm_grid"]:
        mark = " ← seçilen" if r["veto_max_score"] == th["llm_veto_max_score"] else ""
        lines.append(f"| {r['veto_max_score']:g}{mark} | {r['precision']:.3f} | {r['recall']:.3f} | {r['f1']:.3f} | {r['n_pred']} |")
    lines += ["", "Eşik 0: LLM hiç silemez; 101: her zaman silebilir. Ekleme her eşikte açıktır.", "",
              "## Kategori bazında (tüm dev)", "", "| Kategori | Destek | Yapı | TP | FP | FN | F1 |", "|---|---|---|---|---|---|---|"]
    allset = rep["sets"][SETS[-1][0]]["modes"]
    for cat in evaluate.CATS:
        for mode, r in allset.items():
            pc = r["per_category"][cat]
            lines.append(f"| {config.CATEGORY_LABELS[cat]} | {pc['support']} | {S[mode]} | {pc['tp']} | {pc['fp']} | "
                         f"{pc['fn']} | {pc['f1']:.3f} |")
    lines += ["", f"Ham cevaplar: `07_c_dev_yanitlar.jsonl`. İnsan değerlendirmesi örneklemi ({rep['sample']['n']} bulgu, "
              f"tohum {rep['sample']['seed']}): `08_insan_degerlendirme_25.csv`."]
    return "\n".join(lines) + "\n"


def _summary(records: list[dict[str, Any]], statuses: list[str]) -> dict[str, Any]:
    secs = sorted(r["seconds"] for r in records)
    return {**{k: statuses.count(k) for k in ("timeout", "invalid", "error")},
            "retried_ok": sum(1 for r in records if r["status"] == "ok" and len(r["raws"]) > 1),
            "seconds": sum(secs), "median_seconds": secs[len(secs) // 2] if secs else 0.0}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="C yapısının dev ölçümü")
    ap.add_argument("--checkpoint", type=Path, default=CHECKPOINT)
    args = ap.parse_args(argv)
    utf8_stdout()
    logging.basicConfig(level=logging.WARNING)
    st = freeze.status()
    if not st["ok"]:
        print("Dondurulmuş sürümden fark var, ölçüm yapılmadı:", st["differences"])
        return 2
    client = OllamaClient()
    if not client.is_available():
        print(client.status_message)
        return 2
    info = model_info(client)
    print(info, flush=True)
    gold = evaluate.load_gold()
    orch = Orchestrator("regex_rag")
    docs = [evaluate.build_dev_doc(f, orch.scan(config.CONTRACTS_DIR / f), rows) for f, rows in sorted(gold.items())]
    checkpoint = Checkpoint(args.checkpoint)
    judge = LLMJudge(client, checkpoint=checkpoint)
    judges = {}
    for d in docs:
        judges[d.name] = judge.run(d.result.clauses, d.result.contract_type)
        print(f"sınıflandırma: {d.name} {len(d.result.clauses)} madde, cevapsız {len(judges[d.name].failed)}", flush=True)
    th = select_veto(docs, judges, f"ollama:{client.model}")
    sets = {name: measure_set([d for d in docs if keep(d.name)], judges, th) for name, keep in SETS}
    explanations = explain(docs, client, checkpoint)

    records = list(checkpoint.records.values())
    errors = [e for j in judges.values() for e in j.errors.values()]
    statuses = [r["status"] for r in explanations]
    sample = write_sample(explanations, OUT_DIR / "08_insan_degerlendirme_25.csv")
    rep = {
        "timestamp": datetime.now().isoformat(timespec="seconds"), "model": info, "thresholds": th.to_json(),
        "freeze": freeze.render_line(freeze.status()), "sets": sets,
        "classify": {"clauses": sum(len(d.result.clauses) for d in docs),
                     **_summary([r for r in records if r["kind"] == "classify"], errors)},
        "explain": {"findings": len(explanations), "critic_flagged": sum(1 for r in explanations if r["critic"]),
                    **_summary([r for r in records if r["kind"] == "explain"], statuses)},
        "sample": {"n": len(sample), "seed": SAMPLE_SEED},
    }
    (OUT_DIR / "07_c_dev_olcum.json").write_text(
        json.dumps(rep, ensure_ascii=False, indent=2, default=evaluate._json_default) + "\n", encoding="utf-8")
    (OUT_DIR / "07_c_dev_olcum.md").write_text(render(rep), encoding="utf-8")
    shutil.copyfile(args.checkpoint, OUT_DIR / "07_c_dev_yanitlar.jsonl")
    print(render(rep))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
