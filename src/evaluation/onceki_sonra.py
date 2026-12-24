# src/evaluation/onceki_sonra.py
"""İki risk sözlüğünü (önce / sonra) AYNI dev birimlerinde karşılaştırır.

Kümeler (ayrı satırlar): eski 6 sözleşme · ek sentetik 3 dosya · genişlemiş dev (9 dosya).
Yapılar: A (yalnızca regex) ve B (regex + RAG; her sözlük kendi dondurulmuş τ'sıyla).

"İyileşme sözlükten mi eşikten mi?": A için madde puanı eşiği (varsayılan 25) 15–50 arasında
oynatılır; her sözlüğün en iyi eşikteki F1'i ile sabit eşik (25) F1'i yan yana verilir. Bu araç
eşik SEÇMEZ ve config'i değiştirmez; yalnızca duyarlılığı gösterir.

Ek dev örnekleri SENTETİKTİR (cümleleri ve ilk etiketleri yapay zekâ önerdi, öğrenci onayladı;
bağımsız etiketleme değildir) ve sözlük bunlara bakılarak geliştirildiğinden sonuçlar GENELLENEMEZ.

Kullanım:
    python -m src.evaluation.onceki_sonra --old docs/degerlendirme/risk_lexicon_v1.1_baslangic.json \
        --old-tau 0.0 --out docs/degerlendirme/01_onceki_genisletilmis_dev
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import logging
from pathlib import Path
from typing import Any

import numpy as np

import config
from src.agents.explainer import load_explanations
from src.agents.orchestrator import Orchestrator
from src.evaluation import evaluate, freeze, stats
from src.evaluation.metrics import compute_metrics
from src.tools.rag import KnowledgeBase
from src.utils import norm
from src.workflow.scanner import RiskLexicon

CATS = config.CATEGORIES
THRESHOLDS = [15.0, 20.0, 25.0, 30.0, 35.0, 40.0, 45.0, 50.0]
SETS = [("Eski 6 sözleşme", lambda f: not f.startswith("ek_dev_")),
        ("Ek sentetik (3 dosya)", lambda f: f.startswith("ek_dev_")),
        ("Genişlemiş dev (9 dosya)", lambda f: True)]
KAYNAK = config.DATA_DIR / "labels" / "ek_dev_kaynak.csv"


def scan_all(lexicon_path: Path, kb: KnowledgeBase, gold: dict[str, list[dict[str, Any]]]) -> dict[str, evaluate.DocEval]:
    orch = Orchestrator("regex_rag", lexicon=RiskLexicon(lexicon_path), kb=kb, explanations=load_explanations())
    return {f: evaluate.build_dev_doc(f, orch.scan(config.CONTRACTS_DIR / f), rows) for f, rows in sorted(gold.items())}


def at_threshold(doc: evaluate.DocEval, thr: float) -> evaluate.DocEval:
    findings: dict[int, dict[str, Any]] = {}
    for f in doc.result.findings:
        if f.clause_score >= thr:
            findings.setdefault(f.clause.id, {})[f.category] = f
    return dataclasses.replace(doc, findings=findings)


def _matrices(docs: list[evaluate.DocEval], mode: str, tau: float, thr: float) -> tuple[np.ndarray, np.ndarray]:
    th = evaluate.Thresholds(tau)
    return evaluate._stack([at_threshold(d, thr) for d in docs], lambda d, k: evaluate.clause_prediction(d, k, mode, th, None))


def _row(G: np.ndarray, P: np.ndarray, idx: np.ndarray | None) -> dict[str, Any]:
    to_sets = lambda M: [{CATS[j] for j in range(len(CATS)) if r[j]} for r in M]  # noqa: E731
    m = compute_metrics(to_sets(G), to_sets(P), CATS)
    out = {"tp": m["micro"]["tp"], "fp": m["micro"]["fp"], "fn": m["micro"]["fn"], "precision": m["micro"]["precision"],
           "recall": m["micro"]["recall"], "f1": m["micro"]["f1"], "macro_f1": m["macro"]["f1"], "n_units": len(G)}
    if idx is not None:
        ci = stats.bootstrap_metrics(G, P, idx, config.EVAL_CI_LEVEL)
        out["ci"] = {k: evaluate._estimate_dict(ci[k]) for k in ("micro_p", "micro_r", "micro_f1", "macro_f1")}
    return out


def sentence_status(docs_old, docs_new) -> list[dict[str, Any]]:
    """Kaynak CSV'deki her cümle için eski/yeni çıktı (A, eşik 25) ve skorlar."""
    import csv

    rows = list(csv.DictReader(KAYNAK.open(encoding="utf-8", newline="")))
    out = []
    for r in rows:
        key = norm(r["sentence"], lower=True)
        entry = {"id": r["id"], "tur": r["tur"], "sentence": r["sentence"], "gold": r["kategori"] or "yok"}
        for tag, docs in (("old", docs_old), ("new", docs_new)):
            doc = docs[r["file_name"]]
            clause = next(c for c in doc.result.clauses if key in norm(c.text, lower=True))
            scored = {f.category: f.clause_score for f in doc.result.findings if f.clause.id == clause.id}
            entry[tag] = {c: s for c, s in scored.items()}
            entry[f"{tag}_pred"] = sorted(c for c, s in scored.items() if s >= config.CLAUSE_RISK_THRESHOLD)
        out.append(entry)
    return out


def remaining_errors(docs: dict[str, evaluate.DocEval]) -> list[dict[str, Any]]:
    """Yeni sözlük, A @ 25: hâlâ yanlış (FP/FN) olan maddeler (tüm genişlemiş dev)."""
    errs = []
    for name, doc in docs.items():
        for clause in doc.result.clauses:
            pred = set(doc.findings.get(clause.id, {}))
            gold = set().union(*[doc.units[u].gold for u in doc.clause_units[clause.id]]) if doc.clause_units[clause.id] else set()
            for c in sorted(pred - gold):
                errs.append({"file": name, "tur": "YANLIŞ ALARM", "cat": c, "score": doc.findings[clause.id][c].clause_score,
                             "text": " ".join(clause.text.split())[:140]})
            for c in sorted(gold - pred):
                errs.append({"file": name, "tur": "KAÇIRILAN", "cat": c, "score": next((f.clause_score for f in doc.result.findings
                             if f.clause.id == clause.id and f.category == c), 0.0), "text": " ".join(clause.text.split())[:140]})
    return errs


def compare(old_lex: Path, new_lex: Path, old_tau: float, new_tau: float, n_boot: int, seed: int) -> dict[str, Any]:
    gold = evaluate.load_gold(config.LABELS_PATH)
    kb = KnowledgeBase()
    old, new = scan_all(old_lex, kb, gold), scan_all(new_lex, kb, gold)
    report: dict[str, Any] = {"old_lexicon": {"path": str(old_lex), "sha256": evaluate.lexicon_sha256(old_lex),
                                              "version": RiskLexicon(old_lex).version, "tau": old_tau},
                              "new_lexicon": {"path": str(new_lex), "sha256": evaluate.lexicon_sha256(new_lex),
                                              "version": RiskLexicon(new_lex).version, "tau": new_tau},
                              "rows": [], "sweep": [], "mcnemar": {}}
    for set_name, keep in SETS:
        names = [f for f in old if keep(f)]
        n_units = sum(len(old[f].units) for f in names)
        idx = stats.bootstrap_indices(n_units, n_boot, seed)
        for mode in ("regex", "regex_rag"):
            for tag, docs, tau in (("önce", old, old_tau), ("sonra", new, new_tau)):
                G, P = _matrices([docs[f] for f in names], mode, tau, config.CLAUSE_RISK_THRESHOLD)
                report["rows"].append({"set": set_name, "mode": mode, "lexicon": tag, **_row(G, P, idx)})
        Go, Po = _matrices([old[f] for f in names], "regex", old_tau, config.CLAUSE_RISK_THRESHOLD)
        Gn, Pn = _matrices([new[f] for f in names], "regex", new_tau, config.CLAUSE_RISK_THRESHOLD)
        report["mcnemar"][set_name] = stats.mcnemar(Go, Po, Pn)
        for tag, docs, tau in (("önce", old, old_tau), ("sonra", new, new_tau)):
            for thr in THRESHOLDS:
                G, P = _matrices([docs[f] for f in names], "regex", tau, thr)
                report["sweep"].append({"set": set_name, "lexicon": tag, "threshold": thr, **_row(G, P, None)})
    report["sentences"] = sentence_status(old, new)
    report["remaining_errors"] = remaining_errors(new)
    report["n_boot"], report["seed"] = n_boot, seed
    return report


def _ci(r: dict[str, Any], key: str, ck: str) -> str:
    e = r["ci"][ck]
    return f"{r[key]:.3f} [{e['low']:.3f}–{e['high']:.3f}]"


def render(rep: dict[str, Any], title: str) -> str:
    o, n = rep["old_lexicon"], rep["new_lexicon"]
    L = [f"# {title}", "",
         f"- **Önce:** sözlük v{o['version']} (sha256 {o['sha256'][:12]}…), B için τ = {o['tau']}",
         f"- **Sonra:** sözlük v{n['version']} (sha256 {n['sha256'][:12]}…), B için τ = {n['tau']}",
         "- **Dondurulan sürüm (şu an):** " + freeze.render_line(freeze.status()),
         f"- Bootstrap: {rep['n_boot']} örneklem, %95, tohum {rep['seed']}. Madde puanı eşiği: {config.CLAUSE_RISK_THRESHOLD:g} (değiştirilmedi).",
         "- ⚠️ **Ek 3 dosya SENTETİKTİR.** Cümleleri ve ilk etiketleri yapay zekâ önerdi, öğrenci gözden geçirip onayladı; "
         "**bağımsız etiketleme değildir.** Sözlük bu örneklere (hocanın hatalarına) bakılarak geliştirildiği için “sonra” sonuçları "
         "iyimsektir ve **genellenemez**. Küçük örneklem: kategori başına 3–11 pozitif; aralıklar geniştir.", "",
         "## Önce / sonra (madde düzeyi, mikro)", "",
         "| Küme | Yapı | Sözlük | TP | FP | FN | Precision | Recall | F1 (mikro) | F1 (makro) |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rep["rows"]:
        L.append(f"| {r['set']} ({r['n_units']} birim) | {'A' if r['mode'] == 'regex' else 'B'} | {r['lexicon']} | {r['tp']} | {r['fp']} | {r['fn']} | "
                 f"{_ci(r, 'precision', 'micro_p')} | {_ci(r, 'recall', 'micro_r')} | {_ci(r, 'f1', 'micro_f1')} | {_ci(r, 'macro_f1', 'macro_f1')} |")
    L += ["", "Makro: desteği > 0 kategoriler. B: ilk notun ham benzerliği ≥ τ (bkz. README 9.2).", "",
          "## A için eşiği sabit tutarak: iyileşme sözlükten mi, eşikten mi?", "",
          "Madde puanı eşiği oynatıldığında A'nın mikro F1'i (aynı birimler). Sabit eşik = 25.", "",
          "| Küme | Sözlük | " + " | ".join(f"{t:g}" for t in THRESHOLDS) + " |", "|---|---|" + "---|" * len(THRESHOLDS)]
    for set_name, _ in SETS:
        for tag in ("önce", "sonra"):
            cells = [next(s for s in rep["sweep"] if s["set"] == set_name and s["lexicon"] == tag and s["threshold"] == t) for t in THRESHOLDS]
            L.append(f"| {set_name} | {tag} | " + " | ".join(f"{c['f1']:.3f}" for c in cells) + " |")
    L.append("")
    for set_name, _ in SETS:
        get = lambda tag: [s for s in rep["sweep"] if s["set"] == set_name and s["lexicon"] == tag]  # noqa: E731
        old_best = max(get("önce"), key=lambda s: s["f1"])
        new_fixed = next(s for s in get("sonra") if s["threshold"] == config.CLAUSE_RISK_THRESHOLD)
        old_fixed = next(s for s in get("önce") if s["threshold"] == config.CLAUSE_RISK_THRESHOLD)
        gain_lex, gain_thr = new_fixed["f1"] - old_fixed["f1"], old_best["f1"] - old_fixed["f1"]
        L.append(f"- **{set_name}:** sabit eşikte sözlük değişimi F1'i {gain_lex:+.3f} oynattı ({old_fixed['f1']:.3f} → {new_fixed['f1']:.3f}); "
                 f"eski sözlükte yalnızca eşik oynatılsa elde edilebilecek en iyi F1 {old_best['f1']:.3f} (eşik {old_best['threshold']:g}, {gain_thr:+.3f}). "
                 + ("Sözlük değişimi bu kümede sonucu değiştirmedi." if abs(gain_lex) < 1e-9 else
                    "Fark sözlükten geliyor, eşikten değil." if gain_lex > gain_thr + 1e-9 else
                    "Eşik oynatmak sözlük değişimi kadar (ya da daha çok) kazandırıyor; sözlüğün katkısı eşikten ayırt edilemiyor." if gain_lex > 0
                    else "Sözlük değişimi sabit eşikte F1'i düşürdü."))
    L += ["", "## A, sabit eşik: eski → yeni sözlük McNemar (eşleştirilmiş, tam iki yanlı)", "",
          "| Küme | Yalnızca eski doğru | Yalnızca yeni doğru | p |", "|---|---|---|---|"]
    for set_name, m in rep["mcnemar"].items():
        p = "<0,001" if m["p_value"] < 0.001 else f"{m['p_value']:.3f}".replace(".", ",")
        L.append(f"| {set_name} | {m['only_a_correct']} | {m['only_b_correct']} | {p} |")
    L += ["", "## Hocanın 5 örneği ve ek örneklerin cümle bazlı durumu (A, eşik 25; “kategori:puan”)", "",
          "Tür: H = hocanın cümlesi · Y = benzer yeni · Z = zor negatif · K = karşı kanıt sınaması · C = kontrol", "",
          "| Id | Tür | Gold | Önce | Sonra | Durum | Cümle |", "|---|---|---|---|---|---|---|"]
    fmt = lambda d, pred: ", ".join(f"{c}:{d[c]:.0f}" + ("" if c in pred else "*") for c in sorted(d)) or "—"  # noqa: E731
    for s in rep["sentences"]:
        gold = {s["gold"]} if s["gold"] != "yok" else set()
        ok = lambda pred: set(pred) == gold  # noqa: E731
        state = {(False, True): "DÜZELDİ", (True, False): "BOZULDU", (True, True): "doğru", (False, False): "yanlış"}[(ok(s["old_pred"]), ok(s["new_pred"]))]
        L.append(f"| {s['id']} | {s['tur']} | {s['gold']} | {fmt(s['old'], s['old_pred'])} | {fmt(s['new'], s['new_pred'])} | {state} | {s['sentence'][:80]} |")
    L += ["", "`*` = puan eşiğin altında kaldığı için tahmin sayılmadı.", ""]
    ks = [s for s in rep["sentences"] if s["tur"] == "K" and s["gold"] != "yok"]
    lost = [s["id"] for s in ks if s["gold"] in s["old_pred"] and s["gold"] not in s["new_pred"]]
    L.append(f"**K türü (karşı kanıtlı) riskli maddelerden eskiden bulunup yeni sözlükte kaçanlar:** {', '.join(lost) if lost else 'yok'}.")
    errs = rep["remaining_errors"]
    L += ["", f"## Yeni sözlükle hâlâ yanlış çıkanlar (A, eşik 25, tüm genişlemiş dev; {len(errs)} madde-kategori)", "",
          "| Dosya | Tür | Kategori | Puan | Madde |", "|---|---|---|---|---|"]
    L += [f"| {e['file']} | {e['tur']} | {e['cat']} | {e['score']:.0f} | {e['text']} |" for e in errs]
    L += ["", "## Bilinen sınırlılıklar", "",
          "- **Belirtme ekli ceza terimi, lehte kullanımda yanlış alarm verebilir:** “cezai şartı / cayma bedelini / erken fesih bedelini **ödemeden**” "
          "(kullanıcı lehine) hâlâ cezai şart olarak işaretlenir (25–50 puan), çünkü aynı biçim “cezai şartı ödemeden ayrılırsa …” gibi gerçek bir ödeme "
          "yükümlülüğünü de anlatır. Çıplak biçimler (“cezai şart ödemeksizin”, “herhangi bir cayma bedeli ödemeden”) doğru ele alınır.",
          "- Ek 3 dosya sentetiktir; cümleleri ve ilk etiketleri yapay zekâ önerdi, öğrenci onayladı; bağımsız etiketleme değildir. "
          "Sözlük bu örneklere bakılarak geliştirildiği için “sonra” satırları iyimserdir ve genellenemez.",
          "- Yukarıdaki yanlışlar eski 6 sözleşmedeki gerçekçi örneklerdir; bunlar bu çalışmada giderilmedi.",
          "- C (LLM) ve RAG hit@k ölçülmedi."]
    return "\n".join(L) + "\n"


MARKERS = ("<!-- EVAL-ONCESONRA:BEGIN (otomatik üretilir: python -m src.evaluation.onceki_sonra --old docs/degerlendirme/risk_lexicon_v1.1_baslangic.json --old-tau 0.0 --out docs/degerlendirme/03_onceki_sonra_son --update-readme) -->",
           "<!-- EVAL-ONCESONRA:END -->")


def readme_block(rep: dict[str, Any], title: str, link: str) -> str:
    """README için kısaltılmış blok: önce/sonra tablosu + eşik analizi (başlıklar bir kademe aşağı çekilir)."""
    text = render(rep, title)
    body = text[text.index("## Önce / sonra"): text.index("## A, sabit eşik: eski → yeni sözlük McNemar")]
    head = text[: text.index("## Önce / sonra")].split("\n", 2)[2]          # başlık satırından sonraki uyarılar
    body = body.replace("\n## ", "\n#### ").replace("## Önce", "#### Önce", 1)
    return f"{head.strip()}\n\n{body.strip()}\n\nCümle bazlı durum (hocanın 5 örneği dahil) ve hâlâ yanlış çıkanların tam listesi: [`{link}`]({link})."


def update_readme(rep: dict[str, Any], title: str, link: str, readme: Path = config.BASE_DIR / "README.md") -> bool:
    text = readme.read_text(encoding="utf-8")
    i, j = text.find(MARKERS[0].split(" (")[0]), text.find(MARKERS[1])
    if i < 0 or j < i:
        return False
    readme.write_text(text[:i] + MARKERS[0] + "\n\n" + readme_block(rep, title, link) + "\n" + text[j:], encoding="utf-8")
    return True


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="İki risk sözlüğünü aynı dev birimlerinde karşılaştırır.")
    ap.add_argument("--old", type=Path, required=True)
    ap.add_argument("--new", type=Path, default=config.LEXICON_PATH)
    ap.add_argument("--old-tau", type=float, required=True, help="Önceki sözlüğün dondurulmuş τ değeri")
    ap.add_argument("--new-tau", type=float, default=None, help="Varsayılan: eval_thresholds.json")
    ap.add_argument("--out", type=Path, required=True, help="Çıktı yolu öneki (.md ve .json yazılır)")
    ap.add_argument("--title", default="Sözlük karşılaştırması: önce / sonra")
    ap.add_argument("--bootstrap", type=int, default=config.EVAL_BOOTSTRAP_SAMPLES)
    ap.add_argument("--update-readme", action="store_true", help="README'deki EVAL-ONCESONRA bloğunu üret")
    args = ap.parse_args(argv)
    logging.disable(logging.INFO)
    new_tau = args.new_tau if args.new_tau is not None else evaluate.load_thresholds().rag_min_raw_similarity
    rep = compare(args.old, args.new, args.old_tau, new_tau, args.bootstrap, config.EVAL_BOOTSTRAP_SEED)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.with_suffix(".md").write_text(render(rep, args.title), encoding="utf-8")
    args.out.with_suffix(".json").write_text(json.dumps(rep, ensure_ascii=False, indent=2, default=evaluate._json_default), encoding="utf-8")
    if args.update_readme:
        link = (args.out.with_suffix(".md")).as_posix()
        print("README güncellendi" if update_readme(rep, args.title, link) else "README'de EVAL-ONCESONRA işareti yok")
    print(render(rep, args.title))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
