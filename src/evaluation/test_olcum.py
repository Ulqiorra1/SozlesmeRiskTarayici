"""Test kümesi ölçüm kaydı: A/B/C tablosu, hata listeleri ve dev–test farkı (docs/degerlendirme/10_test_olcum).

Yeni LLM çağrısı yapmaz: `evaluate --set test --llm-checkpoint ...` ile yazılmış cevapları okur; eksik cevap varsa
durur. Hiçbir eşik, sözlük kuralı, istem ya da etiket değiştirilmez.

    python cli.py evaluate --set test --llm-checkpoint data/results/c_olcum/test_yanitlar.jsonl --update-readme
    python -m src.evaluation.test_olcum
"""
from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

import config
from src.agents.explainer import load_explanations
from src.agents.orchestrator import Orchestrator
from src.evaluation import c_freeze, c_olcum, evaluate, freeze, stats
from src.evaluation.checkpoint import Checkpoint
from src.evaluation.llm_judge import LLMJudge
from src.evaluation.testset import load_test_set
from src.tools.llm_client import LLMConnectionError, OllamaClient
from src.tools.rag import KnowledgeBase
from src.utils import utf8_stdout
from src.workflow.scanner import RiskLexicon

OUT = config.BASE_DIR / "docs" / "degerlendirme"
DEV_JSON = OUT / "07_c_dev_olcum.json"
CHECKPOINT = config.RESULTS_DIR / "c_olcum" / "test_yanitlar.jsonl"
S, CATS, PAIRS = evaluate.SHORT, evaluate.CATS, c_olcum.PAIRS
METRICS = (("micro_p", "Precision"), ("micro_r", "Recall"), ("micro_f1", "F1 (mikro)"), ("macro_f1", "F1 (makro)"))


class _CacheOnly(OllamaClient):
    """Kontrol noktasında olmayan bir cevap istenirse model çağırmak yerine durur."""

    def generate(self, *args: Any, **kwargs: Any) -> str:
        raise LLMConnectionError("Kontrol noktasında cevap yok; önce 'evaluate --set test --llm-checkpoint' çalıştırın.")


def _one_line(text: str, limit: int = 160) -> str:
    text = " ".join(text.split()).replace("|", "\\|")
    return text if len(text) <= limit else text[: limit - 1] + "…"


def errors(docs, test_docs, judges, th, mode: str) -> dict[str, list[dict[str, str]]]:
    """Yanlış alarm (FP) ve kaçan (FN) hücrelerinin tam listesi."""
    out: dict[str, list[dict[str, str]]] = {"fp": [], "fn": []}
    for doc, td in zip(docs, test_docs):
        preds = {c.id: evaluate.clause_prediction(doc, c.id, mode, th, judges[doc.name]) for c in doc.result.clauses}
        G, P = evaluate.doc_matrices(doc, preds)
        for i in range(len(doc.units)):
            linked = [c for c in doc.result.clauses if i in doc.clause_units[c.id]]
            for j, cat in enumerate(CATS):
                if G[i, j] == P[i, j]:
                    continue
                kind = "fp" if P[i, j] else "fn"
                if kind == "fp":
                    linked_pred = [c for c in linked if cat in preds[c.id]]
                    clause, text = linked_pred[0].label, linked_pred[0].text
                else:
                    text = td.text[slice(*td.spans[i].span)]
                    clause = linked[0].label if linked else "(sistem maddesi bağlanamadı)"
                out[kind].append({"dosya": doc.name, "madde": _one_line(clause, 60),
                                  "kategori": config.CATEGORY_LABELS[cat], "metin": _one_line(text)})
    return out


def llm_changes(docs, judges, th) -> list[dict[str, str]]:
    """LLM'in B'ye eklediği ve B'den sildiği her tahmin."""
    rows = []
    for doc in docs:
        for clause in doc.result.clauses:
            b = evaluate.clause_prediction(doc, clause.id, "regex_rag", th, None)
            c = evaluate.clause_prediction(doc, clause.id, "regex_rag_llm", th, judges[doc.name])
            for action, cats in (("ekledi", c - b), ("sildi", b - c)):
                for cat in sorted(cats):
                    right = evaluate.pair_outcome(doc, clause.id, cat) == "tp"
                    rows.append({"dosya": doc.name, "madde": _one_line(clause.label, 60),
                                 "kategori": config.CATEGORY_LABELS[cat], "islem": action,
                                 "sonuc": "isabet" if right == (action == "ekledi") else "hata"})
    return rows


def measure(checkpoint_path: Path) -> dict[str, Any]:
    st = freeze.status()
    if not st["ok"]:
        raise SystemExit(f"Dondurulmuş sürümden fark var: {st['differences']}")
    client = _CacheOnly()
    real = OllamaClient()
    diffs = c_freeze.differences(real if real.is_available() else None)
    if diffs or not real.is_available():
        raise SystemExit(f"C ayarları doğrulanamadı (farklar: {diffs}; Ollama açık olmalı)")

    th = evaluate.load_thresholds()
    orch = Orchestrator("regex_rag", lexicon=RiskLexicon(), kb=KnowledgeBase(), explanations=load_explanations())
    test_docs = load_test_set()
    docs = [evaluate.build_test_doc(td, orch.scan(text=td.text, file_name=td.doc_id)) for td in test_docs]
    checkpoint = Checkpoint(checkpoint_path)
    judge = LLMJudge(client, checkpoint=checkpoint)
    judges = {d.name: judge.run(d.result.clauses, d.result.contract_type) for d in docs}

    result = c_olcum.measure_set(docs, judges, th)
    G = evaluate._stack(docs, lambda d, k: evaluate.clause_prediction(d, k, "regex", th, None))[0]
    records = list(checkpoint.records.values())
    failures = [e for j in judges.values() for e in j.errors.values()]
    modes_errors = {m: errors(docs, test_docs, judges, th, m) for m in evaluate.MODE_ORDER}
    for mode, listed in modes_errors.items():  # liste ile tablo aynı sayıyı vermeli
        micro = result["modes"][mode]["micro"]
        assert (len(listed["fp"]), len(listed["fn"])) == (micro["fp"], micro["fn"]), mode
    return {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "model": c_olcum.model_info(real),
        "thresholds": {k: th.to_json()[k] for k in ("rag_min_raw_similarity", "llm_veto_max_score")},
        "freeze": freeze.render_line(st),
        "n_docs": len(docs), "n_units": len(G), "n_gold_units": sum(len(t.spans) for t in test_docs),
        "n_positive": int(G.sum()),
        "unmatched_gold": sum(d.unmatched_gold for d in docs),
        "unplaced_clauses": sum(d.unplaced_clauses for d in docs),
        "classify": {"clauses": sum(j.calls for j in judges.values()),
                     "timeout": failures.count("timeout"), "invalid": failures.count("invalid"),
                     "error": failures.count("error"),
                     "retried_ok": sum(1 for r in records if r["status"] == "ok" and len(r["raws"]) > 1),
                     "seconds": sum(r["seconds"] for r in records)},
        "result": result,
        "errors": modes_errors,
        "llm_changes": llm_changes(docs, judges, th),
    }


def _table(rows: list[dict[str, str]], columns: list[tuple[str, str]]) -> list[str]:
    if not rows:
        return ["Yok."]
    return (["| " + " | ".join(t for _, t in columns) + " |", "|" + "---|" * len(columns)]
            + ["| " + " | ".join(r[k] for k, _ in columns) + " |" for r in rows])


def render(rep: dict[str, Any], dev: dict[str, Any]) -> str:
    m, c, th, res = rep["model"], rep["classify"], rep["thresholds"], rep["result"]
    modes = res["modes"]
    lines = [
        "# Test kümesi ölçümü: A / B / C", "",
        evaluate.TEST_SCOPE_NOTE, "",
        f"- **Tarih:** {rep['timestamp']}",
        f"- **Küme:** {rep['n_docs']} sözleşme, {rep['n_gold_units']} riskli birim, {rep['n_positive']} pozitif "
        f"(birim × kategori); toplam {rep['n_units']} değerlendirme birimi. Sistem maddesi bağlanamayan gold birimi: "
        f"{rep['unmatched_gold']}; metinde yeri bulunamayan sistem maddesi: {rep['unplaced_clauses']}. "
        "Ayrıntı: `data/labels/test_set/annotators/uyum.md`.",
        f"- **Model:** `{m['model']}` ({m['quantization']}), digest `{m['digest']}`, Ollama {m['ollama_version']}",
        f"- **Ayarlar (dev'dekiyle aynı; `c_freeze check` temiz):** sıcaklık {m['temperature']:g}, tohum {m['seed']}, "
        f"düşünme kapalı, çağrı başına zaman aşımı {m['timeout_seconds']:g} sn; devre kesici ve toplam süre sınırı "
        f"ölçümde kapalı; B için τ = {th['rag_min_raw_similarity']}, C silme eşiği = {th['llm_veto_max_score']:g}",
        f"- **Dondurulan sürüm:** {rep['freeze']}",
        f"- **LLM çağrıları:** {c['clauses']} madde; zaman aşımı **{c['timeout']}**, bozuk cevap **{c['invalid']}**, "
        f"sunucu hatası {c['error']}; yeniden istenip düzelen {c['retried_ok']}; toplam {c['seconds'] / 60:.1f} dk. "
        "Cevapsız maddede C = B.", "",
        "## Genel sonuç", "",
        "| Yapı | Precision | Recall | F1 (mikro) | F1 (makro) | TP | FP | FN |", "|---|---|---|---|---|---|---|---|",
    ]
    for mode, r in modes.items():
        ci, mi = r["ci"], r["micro"]
        lines.append(f"| {S[mode]}: {evaluate.mode_label(mode)} | " + " | ".join(evaluate._ci(ci[k]) for k, _ in METRICS)
                     + f" | {mi['tp']} | {mi['fp']} | {mi['fn']} |")
    lines += ["", f"Hücre biçimi: nokta tahmini [%95 bootstrap aralığı, {config.EVAL_BOOTSTRAP_SAMPLES} örneklem].", "",
              "| McNemar | Yalnızca ilki doğru | Yalnızca ikincisi doğru | p |", "|---|---|---|---|"]
    lines += [f"| {p} | {r['only_a_correct']} | {r['only_b_correct']} | {evaluate._p(r['p_value'])} |"
              for p, r in res["mcnemar"].items()]
    lines += ["", "Birim: (etiket birimi × kategori) hücresi; aynı belgedeki hücreler bağımsız değildir.", "",
              "## Kategori bazında", "",
              "| Kategori | Destek | Yapı | TP | FP | FN | Precision | Recall | F1 |", "|---|---|---|---|---|---|---|---|---|"]
    for j, cat in enumerate(CATS):
        for mode, r in modes.items():
            pc, ci = r["per_category"][cat], r["ci"]
            lines.append(f"| {config.CATEGORY_LABELS[cat]} | {pc['support']} | {S[mode]} | {pc['tp']} | {pc['fp']} | "
                         f"{pc['fn']} | {evaluate._ci(ci['cat_p'][j])} | {evaluate._ci(ci['cat_r'][j])} | "
                         f"{evaluate._ci(ci['cat_f1'][j])} |")

    dev_sets = dev["sets"]
    lines += ["", "## Dev ile test farkı", "",
              "Dev sayıları `07_c_dev_olcum.json` dosyasından. Fark = test − dev (tüm dev). Sözlük ve C eşiği dev'e "
              "bakılarak seçildiği için dev sayıları iyimserdir; iki küme farklı olduğundan fark istatistiksel olarak "
              "sınanmadı.", "",
              "| Yapı | Ölçü | " + " | ".join(dev_sets) + " | Test | Fark |",
              "|---|---|" + "---|" * (len(dev_sets) + 2)]
    all_dev = list(dev_sets)[-1]
    for mode, r in modes.items():
        for key, label in METRICS:
            value = lambda x, key=key: x["ci"][key]["value"]  # noqa: E731
            lines.append(f"| {S[mode]} | {label} | "
                         + " | ".join(f"{value(dev_sets[n]['modes'][mode]):.3f}" for n in dev_sets)
                         + f" | {value(r):.3f} | {value(r) - value(dev_sets[all_dev]['modes'][mode]):+.3f} |")
    lines += ["", "| Kategori | Yapı | F1 dev | F1 test | Fark |", "|---|---|---|---|---|"]
    for cat in CATS:
        for mode, r in modes.items():
            d, t = dev_sets[all_dev]["modes"][mode]["per_category"][cat]["f1"], r["per_category"][cat]["f1"]
            lines.append(f"| {config.CATEGORY_LABELS[cat]} | {S[mode]} | {d:.3f} | {t:.3f} | {t - d:+.3f} |")

    d = res["llm"]
    lines += ["", "## LLM'in eklediği ve sildiği tahminler", "",
              "| LLM'in B üzerindeki etkisi | Toplam | Doğru tahmin | Yanlış alarm |", "|---|---|---|---|",
              f"| Sildiği | {d['removed']} | {d['removed_tp']} (silinmesi hata) | {d['removed_fp']} (silinmesi isabet) |",
              f"| Eklediği | {d['added']} | {d['added_tp']} (isabet) | {d['added_fp']} (hata) |", "",
              f"Kuralın hiç eşleşmediği maddelerde eklenen: {d['added_on_clauses_without_rule_match']}. Sayılar madde × "
              "kategori tahminidir; aynı birime bağlanan iki madde tabloda tek hücre sayılır.", ""]
    lines += _table(rep["llm_changes"], [("dosya", "Dosya"), ("madde", "Madde"), ("kategori", "Kategori"),
                                         ("islem", "İşlem"), ("sonuc", "Sonuç")])

    columns = [("dosya", "Dosya"), ("madde", "Madde"), ("kategori", "Kategori"), ("metin", "Metin (kısaltılmış)")]
    a, b = rep["errors"]["regex"], rep["errors"]["regex_rag"]
    groups = [("A ve B (listeler aynı)", a)] if a == b else [("A", a), ("B", b)]
    groups.append(("C", rep["errors"]["regex_rag_llm"]))
    for name, listed in groups:
        for key, title in (("fp", "Yanlış alarmlar"), ("fn", "Kaçanlar")):
            lines += ["", f"## {name}: {title} ({len(listed[key])})", ""] + _table(listed[key], columns)
    lines += ["", "Ham LLM cevapları: `10_test_yanitlar.jsonl`."]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Test kümesi ölçüm kaydı")
    ap.add_argument("--checkpoint", type=Path, default=CHECKPOINT)
    args = ap.parse_args(argv)
    utf8_stdout()
    rep = measure(args.checkpoint)
    dev = json.loads(DEV_JSON.read_text(encoding="utf-8"))
    (OUT / "10_test_olcum.json").write_text(
        json.dumps(rep, ensure_ascii=False, indent=2, default=evaluate._json_default) + "\n", encoding="utf-8")
    (OUT / "10_test_olcum.md").write_text(render(rep, dev), encoding="utf-8")
    shutil.copyfile(args.checkpoint, OUT / "10_test_yanitlar.jsonl")
    print(f"yazıldı: {OUT / '10_test_olcum.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
