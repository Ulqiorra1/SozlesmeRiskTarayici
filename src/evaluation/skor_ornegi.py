# src/evaluation/skor_ornegi.py
"""Skorun davranışı: (a) eşik altı bulguların skordan çıkarılmasının (B) etkisi, (b) hocanın istediği skor örneği.

Her sayı gerçek `run_workflow` çıktısıdır; formül bu araçla DEĞİŞTİRİLMEZ, yalnızca gözlenir.

(a) "B öncesi" hesap: aynı bulgularla kategori puanı ve toplam, eşik altı bulgular DAHİL (eski kural) yeniden hesaplanır.
(b) Örnek sözleşmeler `data/labels/ek_dev_kaynak.csv`'deki gerçek cümlelerden kurulur (sentetik):
    1) riskli maddeler sabit, risksiz madde sayısı artıyor,
    2) aynı kategoriden riskli madde sayısı artıyor,
    3) farklı kategorilerden riskli madde ekleniyor.

Kullanım:  python -m src.evaluation.skor_ornegi --out docs/degerlendirme/05_skor_esik_etkisi [--update-readme]
"""
from __future__ import annotations

import argparse
import csv
import logging
from pathlib import Path
from typing import Any

import config
from src.evaluation import evaluate
from src.workflow import scorer
from src.workflow.pipeline import run_workflow
from src.workflow.scanner import RiskLexicon

KAYNAK = config.DATA_DIR / "labels" / "ek_dev_kaynak.csv"
MARKERS = ("<!-- EVAL-SKOR:BEGIN (otomatik üretilir: python -m src.evaluation.skor_ornegi --out docs/degerlendirme/05_skor_esik_etkisi --update-readme) -->",
           "<!-- EVAL-SKOR:END -->")
# Sabit riskli maddeler (farklı kategoriler) ve risksiz dolgu cümleleri: ek_dev_kaynak.csv kimlikleri
FIXED_RISKY = ["A12", "I11", "A4"]                       # fesih, cezai şart, sorumluluk
SAME_CATEGORY = ["I11", "A9", "K2", "K3", "K4", "A10"]   # hepsi cezai şart (gold)
MIXED_ORDER = ["A12", "I11", "A4", "A1", "I2"]           # her biri başka kategori
FILLER = ["K1", "I10", "A14", "K11", "K9", "I12", "A8", "K10", "A13"]   # gold: yok (risksiz)


def _sentences() -> dict[str, dict[str, str]]:
    return {r["id"]: r for r in csv.DictReader(KAYNAK.open(encoding="utf-8", newline=""))}


def _contract(ids: list[str], n_filler: int, src: dict[str, dict[str, str]]) -> str:
    filler = [FILLER[i % len(FILLER)] for i in range(n_filler)]
    # riskli maddeler en başta, dolgu sonda; böylece "aynı riskli maddeler sabit" koşulu korunur
    parts = [src[i]["sentence"] for i in ids + filler]
    return "KİRA SÖZLEŞMESİ\n" + "\n".join(f"MADDE {n} – HÜKÜM\n{t}" for n, t in enumerate(parts, start=1))


def _measure(text: str, lexicon: RiskLexicon) -> dict[str, Any]:
    r = run_workflow(None, lexicon, text=text)
    top = max((f.clause_score for f in r.risky_findings), default=0.0)
    return {"max_clause": top, "wavg": round(scorer.weighted_average(r.category_scores, lexicon.weights), 1),
            "floor": round(config.TOTAL_MAX_CLAUSE_FACTOR * top, 1), "n_clauses": len([c for c in r.clauses if c.number]), "risky": len({f.clause.id for f in r.risky_findings}),
            "low": len(r.low_score_findings), "total": r.total_score, "level": r.level,
            "cats": dict(r.category_scores)}


def legacy_scores(result, weights) -> tuple[float, str, dict[str, float]]:
    """B ÖNCESİ kural: eşik altı bulgular dahil (kategori puanı + toplam)."""
    cats = scorer.category_scores_all(result.findings)
    top = max((f.clause_score for f in result.findings), default=0.0)
    total = scorer.total_score(cats, weights, top)
    return total, scorer.contract_level(total, result.findings), cats


def impact_rows(lexicon: RiskLexicon) -> list[dict[str, Any]]:
    gold = evaluate.load_gold(config.LABELS_PATH)
    rows = []
    for name in sorted(gold):
        r = run_workflow(config.CONTRACTS_DIR / name, lexicon)
        old_total, old_level, old_cats = legacy_scores(r, lexicon.weights)
        rows.append({"file": name, "low": len(r.low_score_findings), "risky": len({f.clause.id for f in r.risky_findings}),
                     "old_total": old_total, "new_total": r.total_score, "old_level": old_level, "new_level": r.level,
                     "cat_changes": {k: (old_cats[k], r.category_scores[k]) for k in config.CATEGORIES
                                     if abs(old_cats[k] - r.category_scores[k]) > 0.05}})
    return rows


def example_tables(lexicon: RiskLexicon) -> dict[str, list[dict[str, Any]]]:
    src = _sentences()
    t1 = [{"n_filler": n, **_measure(_contract(FIXED_RISKY, n, src), lexicon)} for n in (0, 3, 6, 12, 24, 48)]
    t2 = [{"k": k, **_measure(_contract(SAME_CATEGORY[:k], 0, src), lexicon)} for k in (1, 2, 3, 4, 5, 6)]
    t3 = [{"k": k, **_measure(_contract(MIXED_ORDER[:k], 0, src), lexicon)} for k in (1, 2, 3, 4, 5)]
    # hocanın gözlemi: 16 maddenin 7'si riskli (farklı kategorilerden tekrar), 9'u risksiz
    seven = (MIXED_ORDER + ["K3", "K2"])[:7]
    t4 = [{"label": "16 madde: 7 riskli + 9 risksiz", **_measure(_contract(seven, 9, src), lexicon)}]
    return {"filler": t1, "same_category": t2, "mixed": t3, "sixteen": t4}


def render(impact: list[dict[str, Any]], ex: dict[str, list[dict[str, Any]]], lexicon: RiskLexicon, level: int = 1) -> str:
    h = lambda n, t: f"{'#' * (level + n)} {t}"  # noqa: E731
    thr = f"{config.CLAUSE_RISK_THRESHOLD:g}"
    L = [h(0, "Skor: eşik altı bulgular ve skorun davranışı"), "",
         f"Sözlük v{lexicon.version}. Eşik (`config.CLAUSE_RISK_THRESHOLD`) = {thr}. **Kategori ve toplam skor yalnızca eşik ve üstü bulgulardan hesaplanır**; "
         "eşik altı bulgular “düşük puanlı eşleşme” olarak listede/raporda görünür, skora girmez. Formül değiştirilmedi. "
         "Sayıların hepsi gerçek tarama çıktısıdır; örnek sözleşmeler sentetik cümlelerden kurulmuştur.", "",
         h(1, "Eşik altı bulguların skordan çıkarılmasının etkisi (dev sözleşmeleri)"), "",
         "| Sözleşme | Riskli madde | Düşük puanlı eşleşme | Toplam (eski) | Toplam (yeni) | Seviye (eski → yeni) |", "|---|---|---|---|---|---|"]
    for r in impact:
        flag = " **← seviye değişti**" if r["old_level"] != r["new_level"] else ""
        L.append(f"| {r['file']} | {r['risky']} | {r['low']} | {r['old_total']:.1f} | {r['new_total']:.1f} | {r['old_level']} → {r['new_level']}{flag} |")
    changed = [r for r in impact if r["old_level"] != r["new_level"]]
    L += ["", "**Seviyesi değişen sözleşme:** " + (", ".join(f"`{r['file']}` ({r['old_total']:.1f} {r['old_level']} → {r['new_total']:.1f} {r['new_level']})" for r in changed) or "yok") + ".", ""]
    cat_changes = [(r["file"], k, o, n) for r in impact for k, (o, n) in r["cat_changes"].items()]
    if cat_changes:
        L += ["Kategori puanı değişenler (eski → yeni):", ""]
        L += [f"- `{f}` · {config.CATEGORY_LABELS[k]}: {o:.1f} → {n:.1f}" for f, k, o, n in cat_changes]
        L.append("")
    fac = f"{config.TOTAL_MAX_CLAUSE_FACTOR:g}".replace(".", ",")
    head = f"| {{first}} | Riskli madde | En yüksek madde puanı | Ağırlıklı ortalama | {fac} × en yüksek | **Toplam** | Seviye | Toplamı belirleyen |\n|---|---|---|---|---|---|---|---|"

    def table(first: str, rows: list[dict[str, Any]], key: str) -> list[str]:
        out = [head.format(first=first)]
        for r in rows:
            who = "ağırlıklı ortalama" if r["wavg"] >= r["floor"] else f"{fac} × en yüksek madde (taban)"
            out.append(f"| {r[key]} | {r['risky']} | {r['max_clause']:.1f} | {r['wavg']:.1f} | {r['floor']:.1f} | **{r['total']:.1f}** | {r['level']} | {who} |")
        return out

    f, s2, s3 = ex["filler"], ex["same_category"], ex["mixed"]
    L += [h(1, "Skor örneği 1: riskli maddeler sabit, risksiz madde ekleniyor"), "",
          f"Sabit riskli maddeler: {', '.join(FIXED_RISKY)} (fesih, cezai şart, sorumluluk reddi).", ""]
    L += table("Risksiz madde", f, "n_filler")
    same = len({r["total"] for r in f}) == 1
    L += ["", f"Gözlem: risksiz madde sayısı {f[0]['n_filler']} → {f[-1]['n_filler']} olurken toplam skor {f[0]['total']:.1f} → {f[-1]['total']:.1f} "
          + ("(**değişmedi**: formül sözleşme uzunluğuna değil, kategori puanlarına ve en yüksek madde puanına bakar; seyrelme yok)." if same
             else "(**değişti**)."), "",
          h(1, "Skor örneği 2: aynı kategoriden riskli madde sayısı artıyor (hepsi cezai şart)"), ""]
    L += table("Riskli madde (cezai şart)", [{**r, "k": r["risky"]} for r in s2], "k")
    jump = next((b for a, b in zip(s2, s2[1:]) if b["total"] != a["total"]), None)
    L += ["", f"Gözlem: {s2[0]['risky']} → {s2[-1]['risky']} riskli maddede toplam {s2[0]['total']:.1f} → {s2[-1]['total']:.1f}. "
          + (f"Toplamın ilk değiştiği nokta {jump['risky']}. madde: en yüksek madde puanı {jump['max_clause']:.1f} olunca {fac} × en yüksek terimi devreye giriyor. " if jump else "")
          + "Aynı kategorideki ek maddeler kategori puanına yalnızca 0,15 katsayısıyla eklenir ve kategori ağırlığı (25) ile çarpılır; toplamı asıl oynatan en yüksek madde puanıdır.", "",
          h(1, "Skor örneği 3: farklı kategorilerden riskli madde ekleniyor"), ""]
    L += table("Riskli madde (her biri farklı kategori)", [{**r, "k": r["risky"]} for r in s3], "k")
    L += ["", "Gözlem: yeni bir kategorinin devreye girmesi ağırlıklı ortalamayı artırır; ortalama, en yüksek maddeden gelen tabanı aşana kadar toplam tabanda kalır.", ""]
    s = ex["sixteen"][0]
    L += [h(1, "Hocanın gözlemi: 16 maddenin 7'si riskli"), "",
          f"Gerçek çıktı: {s['n_clauses']} madde, {s['risky']} riskli → toplam **{s['total']:.1f}** ({s['level']}). "
          "Toplam, madde sayısına değil kategori puanlarına ve en yüksek madde puanına bağlıdır; çok sayıda riskli madde farklı kategorilerdeyse hızla yükselir. "
          "(Hocanın 16 maddesi elimizde olmadığı için sayı birebir aynı değildir; hocanın denemesinde 7 riskli madde 80 / kritik vermişti.)", ""]
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Skor örneği ve eşik altı etkisi")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--update-readme", action="store_true")
    args = ap.parse_args(argv)
    logging.disable(logging.INFO)
    lexicon = RiskLexicon()
    md = render(impact_rows(lexicon), example_tables(lexicon), lexicon)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.with_suffix(".md").write_text(md, encoding="utf-8")
    if args.update_readme:
        readme = config.BASE_DIR / "README.md"
        text = readme.read_text(encoding="utf-8")
        i, j = text.find(MARKERS[0].split(" (")[0]), text.find(MARKERS[1])
        if i < 0 or j < i:
            print("README'de EVAL-SKOR işareti yok")
        else:
            readme.write_text(text[:i] + MARKERS[0] + "\n\n" + render(impact_rows(lexicon), example_tables(lexicon), lexicon, level=3)
                              + "\n" + text[j:], encoding="utf-8")
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
