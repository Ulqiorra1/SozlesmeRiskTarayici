# src/evaluation/rag_eval.py
"""RAG getirme kalitesi: hit@1 ve hit@3.

Soru: Gerçek (gold) riskli bir madde-kategori için getirici, ilk 1 / ilk 3 notun içinde DOĞRU hukuki notu
getiriyor mu? Bu araç etiket doldurmaz: `template` boş bir şablon üretir, `dogru_not_idleri` sütunu dışarıda
doldurulur, `measure` ölçer. Depodaki dev etiketleri (`rag_notlari.csv`) Claude yardımıyla belirlenmiştir;
bağımsız insan etiketi değildir.

Getirme, sistemdeki Araştırmacı ajanla BİREBİR aynı koddur (`ResearcherAgent.research`: sorgu, kategori
bonusu, sözleşme türü düzeltmesi, `applies_when` koşulu). Karşılaştırma için iki ek satır:
  - bonussuz: yalnızca metin benzerliği (kategori / tür bonusu yok),
  - rastgele: aynı kategoriye etiketli notlar arasından rastgele seçimin beklenen hit@k değeri.

Ölçüm yalnızca etiketlenmiş satırlarla yapılır; etiket yoksa sonuç "ölçülmedi"dir. Gold pozitif olup sistemin
hiç bulgu üretmediği maddelerde getirme yapılamaz; bunlar ayrıca sayılır ve hit oranına girmez.

Kullanım:
    python -m src.evaluation.rag_eval template [--set dev|test] [--out YOL]
    python -m src.evaluation.rag_eval measure  [--set dev|test] [--labels YOL] [--out ÖNEK]
"""
from __future__ import annotations

import argparse
import csv
import json
import logging
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

import config
from src.agents.explainer import load_explanations
from src.agents.researcher import ResearcherAgent, build_query
from src.evaluation import evaluate
from src.evaluation.testset import load_test_set
from src.models import Finding
from src.tools.rag import KnowledgeBase
from src.workflow.pipeline import run_workflow
from src.workflow.scanner import RiskLexicon

CATS = config.CATEGORIES
LABEL_DIR = config.DATA_DIR / "labels" / "rag_labels"
TEMPLATE_PATH = LABEL_DIR / "rag_notlari_sablon.csv"
LABELS_PATH = LABEL_DIR / "rag_notlari.csv"
KB_LIST_PATH = LABEL_DIR / "kb_notlari.csv"
COLUMNS = ["set", "file_name", "clause_number", "clause_text_prefix", "span", "category", "contract_type",
           "clause_text", "dogru_not_idleri", "not"]
KS = (1, 3)


@dataclass
class Item:
    """Bir gold pozitif (madde, kategori)."""

    key: tuple[str, str, str, str, str]      # (küme, dosya, madde no, metin öneki, aralık) + kategori ayrıca
    category: str
    contract_type: str
    clause_text: str
    finding: Finding | None


def _items_dev(lexicon: RiskLexicon) -> list[Item]:
    items: list[Item] = []
    for file_name, rows in sorted(evaluate.load_gold(config.LABELS_PATH).items()):
        path = config.CONTRACTS_DIR / file_name
        if not path.exists():
            continue
        result = run_workflow(path, lexicon)
        doc = evaluate.build_dev_doc(file_name, result, rows)
        for i, row in enumerate(rows):
            for cat in sorted(row["labels"]):
                clauses = [k for k, us in doc.clause_units.items() if i in us]
                clause = next((c for c in result.clauses if clauses and c.id == clauses[0]), None)
                finding = next((f for f in result.findings if clauses and f.clause.id in clauses and f.category == cat), None)
                items.append(Item(("dev", file_name, row["clause_number"], row["clause_text_prefix"], ""), cat,
                                  result.contract_type, clause.text if clause else "", finding))
    return items


def _items_test(lexicon: RiskLexicon, test_dir: Path) -> list[Item]:
    items: list[Item] = []
    for td in load_test_set(test_dir):
        result = run_workflow(None, lexicon, text=td.text, file_name=td.doc_id)
        doc = evaluate.build_test_doc(td, result)
        for i, span in enumerate(td.spans):
            for cat in sorted(span.labels):
                clauses = [k for k, us in doc.clause_units.items() if i in us]
                finding = next((f for f in result.findings if f.clause.id in clauses and f.category == cat), None)
                items.append(Item(("test", td.doc_id, "", "", f"{span.start}-{span.end}"), cat, result.contract_type,
                                  td.text[span.start:span.end], finding))
    return items


def load_items(eval_set: str, lexicon: RiskLexicon | None = None, test_dir: Path = config.TEST_SET_DIR) -> list[Item]:
    lexicon = lexicon or RiskLexicon()
    return _items_dev(lexicon) if eval_set == "dev" else _items_test(lexicon, test_dir)


def _row_key(row: dict[str, str]) -> tuple[str, ...]:
    return (row["set"], row["file_name"], row["clause_number"], row["clause_text_prefix"], row["span"], row["category"])


def write_template(items: list[Item], path: Path) -> None:
    """BOŞ şablon: `dogru_not_idleri` ve `not` sütunları doldurulmamış olarak yazılır."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        for it in items:
            s, f, num, pref, span = it.key
            w.writerow({"set": s, "file_name": f, "clause_number": num, "clause_text_prefix": pref, "span": span,
                        "category": it.category, "contract_type": it.contract_type,
                        "clause_text": " ".join(it.clause_text.split()), "dogru_not_idleri": "", "not": ""})


def write_kb_list(kb: KnowledgeBase, path: Path) -> None:
    """Etiketleyicinin kullanacağı geçerli not kimlikleri (başvuru listesi)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["not_id", "baslik", "kaynak", "kategoriler", "sozlesme_turleri", "kosul_applies_when"])
        for n in kb.notes:
            w.writerow([n.doc_id, n.title, n.source, ";".join(n.categories), ";".join(n.contract_types), n.applies_when])


def read_labels(path: Path, kb: KnowledgeBase) -> dict[tuple[str, ...], set[str]]:
    """Doldurulmuş satırları okur; bilinmeyen not kimliği açık hata verir. Boş `dogru_not_idleri` = etiketsiz."""
    valid = {n.doc_id for n in kb.notes}
    out: dict[tuple[str, ...], set[str]] = {}
    with path.open(encoding="utf-8-sig", newline="") as fh:
        for line_no, row in enumerate(csv.DictReader(fh), start=2):
            ids = {t.strip() for t in (row.get("dogru_not_idleri") or "").replace(",", ";").split(";") if t.strip()}
            if not ids:
                continue
            bad = ids - valid
            if bad:
                raise ValueError(f"{path.name} satır {line_no}: bilinmeyen not kimliği {sorted(bad)}. Geçerliler: {kb_list_hint(kb)}")
            out[_row_key(row)] = ids
    return out


def kb_list_hint(kb: KnowledgeBase) -> str:
    return ", ".join(n.doc_id for n in kb.notes)


def random_hit(n_pool: int, n_correct: int, k: int) -> float:
    """Havuzdan (n_pool not, n_correct doğru) rastgele k not seçilirse en az bir doğru notun gelme olasılığı."""
    if n_pool == 0 or n_correct == 0:
        return 0.0
    if n_pool - n_correct < k:
        return 1.0
    return 1 - math.comb(n_pool - n_correct, k) / math.comb(n_pool, k)


def _hit_curves(item: Item, correct: set[str], kb: KnowledgeBase, agent: ResearcherAgent) -> dict[str, dict[int, float]] | None:
    """Üç sıralama için hit@k (0/1; rastgele için beklenen değer). Bulgu yoksa None."""
    if item.finding is None:
        return None
    ctype = item.contract_type
    system = [n.doc_id for n in agent.research(item.finding, ctype)]
    query = build_query(item.finding, ctype)
    sims = kb.similarities(query)
    cond = item.finding.clause.text
    plain = [kb.notes[i].doc_id for i in np.argsort(-sims, kind="stable")
             if sims[i] >= config.RAG_MIN_SIMILARITY and kb.notes[i].applies_to(cond)][:max(KS)]
    pool = [n.doc_id for n in kb.notes if item.category in n.categories and n.applies_to(cond)]
    g = len(correct & set(pool))
    out: dict[str, dict[int, float]] = {"sistem": {}, "bonussuz": {}, "rastgele": {}}
    for k in KS:
        out["sistem"][k] = float(bool(correct & set(system[:k])))
        out["bonussuz"][k] = float(bool(correct & set(plain[:k])))
        out["rastgele"][k] = random_hit(len(pool), g, k)
    return out


def _ci(values: list[float], n_boot: int, seed: int) -> tuple[float, float, float]:
    arr = np.asarray(values, float)
    idx = np.random.default_rng(seed).integers(0, len(arr), size=(n_boot, len(arr)))
    means = arr[idx].mean(axis=1)
    a = (1 - config.EVAL_CI_LEVEL) / 2 * 100
    return float(arr.mean()), float(np.percentile(means, a)), float(np.percentile(means, 100 - a))


def _group(rows: list[tuple[Item, dict, set[str]]], n_boot: int, seed: int) -> dict[str, Any]:
    """Bir alt küme için sistem sıralamasının hit@k değerleri ve %95 aralıkları."""
    out: dict[str, Any] = {"n": len(rows)}
    for k in KS:
        out[f"hit@{k}"] = dict(zip(("value", "low", "high"), _ci([c["sistem"][k] for _, c, _ in rows], n_boot, seed)))
    return out


def _describe(item: Item) -> dict[str, str]:
    return {"file": item.key[1], "clause_number": item.key[2], "category": item.category,
            "text": " ".join(item.clause_text.split())[:160]}


def measure(items: list[Item], labels: dict[tuple[str, ...], set[str]], kb: KnowledgeBase, explanations: dict[str, Any],
            n_boot: int = config.EVAL_BOOTSTRAP_SAMPLES, seed: int = config.EVAL_BOOTSTRAP_SEED) -> dict[str, Any]:
    """Etiketli satırlar için hit@1/hit@3. Etiket yoksa `measured=False` (ölçülmedi)."""
    agent = ResearcherAgent(kb, explanations)
    labeled = [(it, labels[(*it.key, it.category)]) for it in items if (*it.key, it.category) in labels]
    rep: dict[str, Any] = {"n_items": len(items), "n_labeled": len(labeled), "measured": False,
                           "n_skipped_no_finding": 0, "rows": [], "per_category": {}}
    if not labeled:
        rep["reason"] = "etiketli satır yok (şablondaki dogru_not_idleri sütunu boş)"
        return rep
    scored, detailed = [], []
    rep["skipped"] = []
    for it, ids in labeled:
        curves = _hit_curves(it, ids, kb, agent)
        if curves is None:
            rep["n_skipped_no_finding"] += 1
            rep["skipped"].append(_describe(it))
        else:
            scored.append((it, curves))
            detailed.append((it, curves, ids))
    if not scored:
        rep["reason"] = "etiketli satırların hiçbirinde sistem bulgu üretmedi; getirme yapılamadı"
        return rep
    rep["measured"], rep["n_scored"] = True, len(scored)
    for name in ("sistem", "bonussuz", "rastgele"):
        row: dict[str, Any] = {"ranking": name}
        for k in KS:
            vals = [c[name][k] for _, c in scored]
            row[f"hit@{k}"] = dict(zip(("value", "low", "high"), _ci(vals, n_boot, seed))) if name != "rastgele" else {"value": float(np.mean(vals))}
        rep["rows"].append(row)
    for cat in CATS:
        sub = [r for r in detailed if r[0].category == cat]
        if sub:
            rep["per_category"][cat] = _group(sub, n_boot, seed)
    rep["per_contract_type"] = {t: _group([r for r in detailed if r[0].contract_type == t], n_boot, seed)
                                for t in sorted({r[0].contract_type for r in detailed})}
    rep["per_label_count"] = {
        name: _group(sub, n_boot, seed)
        for name, sub in (("Tek doğru notlu", [r for r in detailed if len(r[2]) == 1]),
                          ("Çok doğru notlu", [r for r in detailed if len(r[2]) > 1])) if sub}
    rep["missed_top3"] = [
        {**_describe(it), "correct": sorted(ids),
         "retrieved": [n.doc_id for n in agent.research(it.finding, it.contract_type)][:max(KS)]}
        for it, curves, ids in detailed if not curves["sistem"][max(KS)]]
    return rep


NAMES = {"sistem": "Sistem (Araştırmacı ajan: kategori + tür bonusu, applies_when)",
         "bonussuz": "Bonussuz (yalnızca metin benzerliği)", "rastgele": "Rastgele (aynı kategorili notlar arasında, beklenen)"}


def render(rep: dict[str, Any], eval_set: str) -> str:
    L = [f"# RAG getirme kalitesi (hit@k) — {eval_set.upper()} kümesi", ""]
    if not rep["measured"]:
        return "\n".join(L + [f"**Ölçülmedi:** {rep['reason']}.", "",
                              f"Gold pozitif (madde, kategori) sayısı: {rep['n_items']}; etiketlenen: {rep['n_labeled']}.",
                              "Etiketleri `data/labels/rag_labels/rag_notlari_sablon.csv` kopyasını `rag_notlari.csv` olarak doldurup ekleyin."]) + "\n"
    L += [f"Gold pozitif: {rep['n_items']} · etiketlenen: {rep['n_labeled']} · ölçülen: {rep['n_scored']} · "
          f"sistemin bulgu üretmediği (ölçüme girmeyen): {rep['n_skipped_no_finding']}", "",
          "| Sıralama | hit@1 | hit@3 |", "|---|---|---|"]
    for r in rep["rows"]:
        cell = lambda e: f"{e['value']:.3f}" + (f" [{e['low']:.3f}–{e['high']:.3f}]" if "low" in e else "")  # noqa: E731
        L.append(f"| {NAMES[r['ranking']]} | {cell(r['hit@1'])} | {cell(r['hit@3'])} |")
    fmt = lambda e: f"{e['value']:.3f} [{e['low']:.3f}–{e['high']:.3f}]"  # noqa: E731
    for title, groups in (("Risk türü", {config.CATEGORY_LABELS[c]: v for c, v in rep["per_category"].items()}),
                          ("Sözleşme türü", rep["per_contract_type"]), ("Etiketlenen not sayısı", rep["per_label_count"])):
        L += ["", f"| {title} | n | sistem hit@1 | sistem hit@3 |", "|---|---|---|---|"]
        L += [f"| {name} | {v['n']} | {fmt(v['hit@1'])} | {fmt(v['hit@3'])} |" for name, v in groups.items()]
    L += ["", f"## Doğru notun ilk 3'te gelmediği maddeler ({len(rep['missed_top3'])})", ""]
    if rep["missed_top3"]:
        L += ["| Dosya | Madde | Kategori | Doğru not(lar) | Gelen ilk 3 | Metin |", "|---|---|---|---|---|---|"]
        L += [f"| {m['file']} | {m['clause_number']} | {config.CATEGORY_LABELS[m['category']]} | {', '.join(m['correct'])} | "
              f"{', '.join(m['retrieved'])} | {m['text'].replace('|', '/')} |" for m in rep["missed_top3"]]
    else:
        L.append("Yok.")
    if rep["skipped"]:
        L += ["", "## Ölçüme girmeyen etiketli maddeler (sistem bulgu üretmedi)", ""]
        L += [f"- {m['file']}, madde {m['clause_number']}, {config.CATEGORY_LABELS[m['category']]}: {m['text']}" for m in rep["skipped"]]
    L += ["", "> hit@k = doğru notlardan en az biri ilk k sırada. Aralıklar %95 bootstrap (maddeler üzerinden). "
          + ("Doğru not etiketleri Claude yardımıyla belirlenmiştir; bağımsız insan etiketi değildir. " if eval_set == "dev"
             else "") + "Küçük n'de oranlar oynaktır. Alt grup aralıkları geniştir; "
          "hit@k = 1,000 olan grupta bootstrap aralığı tek noktaya iner, bu belirsizlik olmadığı anlamına gelmez."]
    return "\n".join(L) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="RAG hit@1 / hit@3 ölçümü ve boş etiket şablonu")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("template", "measure"):
        p = sub.add_parser(name)
        p.add_argument("--set", dest="eval_set", choices=["dev", "test"], default="dev")
        p.add_argument("--test-dir", type=Path, default=config.TEST_SET_DIR)
    sub.choices["template"].add_argument("--out", type=Path, default=None)
    sub.choices["measure"].add_argument("--labels", type=Path, default=LABELS_PATH)
    sub.choices["measure"].add_argument("--out", type=Path, default=None, help="Çıktı öneki (.md/.json)")
    args = ap.parse_args(argv)
    logging.disable(logging.INFO)
    kb = KnowledgeBase()
    items = load_items(args.eval_set, test_dir=args.test_dir)
    if args.cmd == "template":
        out = args.out or (TEMPLATE_PATH if args.eval_set == "dev" else LABEL_DIR / "rag_notlari_sablon_test.csv")
        write_template(items, out)
        write_kb_list(kb, KB_LIST_PATH)
        print(f"{len(items)} satırlık BOŞ şablon yazıldı: {out}\nGeçerli not kimlikleri: {KB_LIST_PATH}")
        return 0
    if not args.labels.exists():
        rep = {"n_items": len(items), "n_labeled": 0, "measured": False, "reason": f"etiket dosyası yok ({args.labels.name})"}
    else:
        try:
            rep = measure(items, read_labels(args.labels, kb), kb, load_explanations())
        except ValueError as exc:
            print(f"HATA: {exc}")
            return 2
    md = render(rep, args.eval_set)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.with_suffix(".md").write_text(md, encoding="utf-8")
        args.out.with_suffix(".json").write_text(json.dumps(rep, ensure_ascii=False, indent=2, default=evaluate._json_default), encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
