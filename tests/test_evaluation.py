"""Metodolojik değerlendirme düzeltmelerinin testleri (dev/test ayrımı, hizalama, B/C kuralları, istatistik)."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
import pytest

import config
from conftest import SAMPLE_CONTRACT, MockLLM
from src.evaluation import evaluate, stats, testset
from src.evaluation.alignment import locate_clauses, overlap_ratio
from src.evaluation.evaluate import DocEval, Thresholds, Unit
from src.evaluation.llm_judge import LLMJudge, parse_categories
from src.evaluation.metrics import compute_metrics
from src.models import Clause, Finding, LegalNote
from src.tools.llm_client import LLMCache, NullLLMClient


# ----------------------------------------------------------------------
# 7) Makro: desteği 0 olan kategori katılmaz
# ----------------------------------------------------------------------
def test_macro_excludes_zero_support_categories():
    gold = [{"a"}, {"a"}, set()]
    pred = [{"a"}, set(), {"b"}]          # b: destek 0, 1 yanlış alarm
    m = compute_metrics(gold, pred, ["a", "b"])
    assert m["per_category"]["b"]["support"] == 0
    assert m["macro"]["categories"] == ["a"] and m["macro"]["excluded_zero_support"] == ["b"]
    assert m["macro"]["f1"] == m["per_category"]["a"]["f1"]  # b'nin 0'ı ortalamayı düşürmedi


# ----------------------------------------------------------------------
# 7) Bootstrap ve McNemar
# ----------------------------------------------------------------------
def test_bootstrap_ci_brackets_point_and_is_deterministic():
    rng = np.random.default_rng(0)
    G = rng.random((80, 3)) < 0.3
    P = G ^ (rng.random((80, 3)) < 0.1)
    idx = stats.bootstrap_indices(80, 1000, 7)
    assert idx.shape == (1000, 80)
    a, b = stats.bootstrap_metrics(G, P, idx), stats.bootstrap_metrics(G, P, idx)
    f1 = a["micro_f1"]
    assert f1.low <= f1.value <= f1.high and f1.value == b["micro_f1"].value and f1.low == b["micro_f1"].low
    assert all(e is not None for e in a["cat_r"])


def test_bootstrap_zero_support_category_has_no_interval():
    G = np.array([[1, 0], [1, 0], [0, 0]], bool)
    P = np.array([[1, 1], [0, 0], [0, 1]], bool)
    out = stats.bootstrap_metrics(G, P, stats.bootstrap_indices(3, 200, 1))
    assert out["cat_r"][1] is None and out["cat_f1"][1] is None and out["cat_r"][0] is not None
    # makro yalnızca 1. kategoriyle: F1(0) = 2·1·0,5/(1,5) = 0,667
    assert out["macro_f1"].value == pytest.approx(2 / 3)


def test_mcnemar_exact_values():
    G = np.zeros((12, 1), bool)
    wrong = np.zeros((12, 1), bool)
    wrong[:5] = True                       # B 5 hücrede yanlış, A hiçbirinde
    r = stats.mcnemar(G, G, wrong)
    assert (r["only_a_correct"], r["only_b_correct"], r["discordant"]) == (5, 0, 5)
    assert r["p_value"] == pytest.approx(2 * 1 / 32)       # tam iki yanlı binom: 0,0625
    assert stats.mcnemar(G, G, G)["p_value"] == 1.0
    sym = np.zeros((12, 1), bool); sym[:3] = True
    flip = np.zeros((12, 1), bool); flip[3:6] = True
    assert stats.mcnemar(G, sym, flip)["p_value"] == 1.0   # b = c


# ----------------------------------------------------------------------
# 2) Hizalama: aralık, örtüşme, ham metne yerleştirme
# ----------------------------------------------------------------------
def test_overlap_ratio_uses_shorter_span():
    assert overlap_ratio((0, 100), (0, 100)) == 1.0
    assert overlap_ratio((0, 100), (40, 60)) == 1.0          # cümle paragrafın içinde
    assert overlap_ratio((0, 100), (50, 150)) == 0.5          # tam sınır: eşleşir
    assert overlap_ratio((0, 100), (51, 151)) < 0.5
    assert overlap_ratio((0, 10), (20, 30)) == 0.0


def _clause(i: int, text: str) -> Clause:
    return Clause(id=i, number=None, title=None, text=text, start=0, end=len(text))


def test_locate_clauses_maps_cleaned_clauses_back_to_raw_offsets():
    raw = "SÖZLEŞME\n\nMadde 1  Kiracı   cezai şart\nöder ve kirayı tamamen\nödemeyi kabul eder.\n\nSayfa 2\n\nMadde 2 Taraflar yetkili mahkemeyi kabul eder."
    clauses = [_clause(0, "Kiracı cezai şart öder ve kirayı tamamen ödemeyi kabul eder."),
               _clause(1, "Taraflar yetkili mahkemeyi kabul eder."),
               _clause(2, "Bu madde referansta hiç yok zebra kuantum")]
    spans = locate_clauses(raw, clauses)
    assert raw[spans[0][0]:spans[0][1]].startswith("Kiracı") and raw[spans[0][0]:spans[0][1]].endswith("kabul eder")
    assert raw[spans[1][0]:spans[1][1]] == "Taraflar yetkili mahkemeyi kabul eder"
    assert spans[2] is None


def test_locate_clauses_tolerates_ocr_errors():
    ref = "Kiracı sözleşmeyi erken bitirirse kalan kira bedelinin tamamını ceza olarak öder. Kiraya veren hiçbir sorumluluk kabul etmez."
    ocr = _clause(0, "Kiracl sözleşmeyi erken bltirirse kalan kira bedelinin tamamını ceza olarak öder.")
    span = locate_clauses(ref, [ocr])[0]
    assert span is not None and ref[span[0]:span[1]].endswith("ceza olarak öder")


# ----------------------------------------------------------------------
# 3) Test kümesi yükleyicisi
# ----------------------------------------------------------------------
TEXT = "MADDE 1 Taraflar.\nKiracı erken çıkarsa kalan kirayı ceza olarak öder.\nMADDE 3 Mahkeme İstanbul'dadır.\n"


def _mk(tmp_path: Path, rows: list[dict] | None = None, text: str = TEXT, doc: str = "kira_x") -> Path:
    (tmp_path / f"{doc}.txt").write_text(text, encoding="utf-8")
    with (tmp_path / f"{doc}.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=testset.FIELDS)
        w.writeheader()
        for r in rows or []:
            w.writerow({"text": "", "note": "", **r})
    return tmp_path


def test_empty_or_missing_test_dir_is_empty(tmp_path):
    assert testset.load_test_set(tmp_path / "yok") == []
    assert testset.load_test_set(tmp_path) == []


def test_repo_test_set_is_valid_and_documented():
    """Depodaki test kümesi: 10 sentetik sözleşme; etiketlerin nasıl üretildiği yazılı."""
    d = config.TEST_SET_DIR
    assert (d / "README.md").exists() and (d / "photos").is_dir()
    docs = testset.load_test_set(d)
    assert len(docs) == 10 and sum(testset.support_by_category(docs).values()) == 44
    assert "yapay zekâ" in (d / "annotators" / "uyum.md").read_text(encoding="utf-8")
    readme = (d / "README.md").read_text(encoding="utf-8")
    for cat in config.CATEGORIES:
        assert cat in readme
    assert "aleyhine" in readme and "%50" in readme


def test_load_labels_groups_categories_per_span(tmp_path):
    s = TEXT.index("Kiracı"); e = TEXT.index("\nMADDE 3")
    _mk(tmp_path, [{"start": s, "end": e, "category": "cezai_sart", "text": TEXT[s:e]},
                   {"start": s, "end": e, "category": "tek_tarafli_fesih"}])
    (doc,) = testset.load_test_set(tmp_path)
    assert len(doc.spans) == 1 and doc.spans[0].labels == {"cezai_sart", "tek_tarafli_fesih"}
    assert testset.support_by_category([doc])["cezai_sart"] == 1


@pytest.mark.parametrize("row, msg", [
    ({"start": 5, "end": 99999, "category": "cezai_sart"}, "metnin dışında"),
    ({"start": 10, "end": 10, "category": "cezai_sart"}, "metnin dışında"),
    ({"start": 0, "end": 5, "category": "uydurma"}, "bilinmeyen kategori"),
    ({"start": "a", "end": 5, "category": "cezai_sart"}, "tam sayı"),
    ({"start": 0, "end": 5, "category": "cezai_sart", "text": "başka metin"}, "uyuşmuyor"),
])
def test_invalid_label_rows_raise(tmp_path, row, msg):
    _mk(tmp_path, [row])
    with pytest.raises(testset.TestSetError, match=msg):
        testset.load_test_set(tmp_path)


def test_text_change_after_labeling_is_caught(tmp_path):
    s = TEXT.index("Kiracı"); e = TEXT.index("\nMADDE 3")
    _mk(tmp_path, [{"start": s, "end": e, "category": "cezai_sart", "text": TEXT[s:e]}])
    (tmp_path / "kira_x.txt").write_text("EK SATIR\n" + TEXT, encoding="utf-8")  # ofsetler kaydı
    with pytest.raises(testset.TestSetError, match="uyuşmuyor"):
        testset.load_test_set(tmp_path)


def test_missing_csv_and_orphan_csv_raise(tmp_path):
    (tmp_path / "a.txt").write_text("metin", encoding="utf-8")
    with pytest.raises(testset.TestSetError, match="etiket dosyası yok"):
        testset.load_test_set(tmp_path)
    (tmp_path / "a.csv").write_text("start,end,category\n", encoding="utf-8")
    (tmp_path / "b.csv").write_text("start,end,category\n", encoding="utf-8")
    with pytest.raises(testset.TestSetError, match="Metin dosyası olmayan"):
        testset.load_test_set(tmp_path)


def test_template_files_and_readme_are_ignored(tmp_path):
    _mk(tmp_path)
    (tmp_path / "_sablon.csv").write_text("start,end,category,text,note\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("x", encoding="utf-8")
    assert [d.doc_id for d in testset.load_test_set(tmp_path)] == ["kira_x"]


def test_add_label_computes_span_and_requires_unique_quote(tmp_path):
    _mk(tmp_path)
    quote = "Kiracı erken çıkarsa kalan kirayı ceza olarak öder."
    start, end = testset.add_label("kira_x", "cezai_sart", quote, tmp_path)
    assert TEXT[start:end] == quote
    (doc,) = testset.load_test_set(tmp_path)          # eklenen satır doğrulamadan geçer
    assert doc.spans[0].span == (start, end)
    with pytest.raises(testset.TestSetError, match="0 kez"):
        testset.add_label("kira_x", "cezai_sart", "metinde yok", tmp_path)
    with pytest.raises(testset.TestSetError, match="2 kez"):
        testset.add_label("kira_x", "cezai_sart", "MADDE", tmp_path)


def test_find_photos_naming_and_natural_order(tmp_path):
    for n in ("kira_x.jpg", "kira_x__2.jpg", "kira_x__10.jpg", "kira_x__1.png", "baska.jpg", "kira_xy.jpg", "kira_x.txt"):
        (tmp_path / n).write_bytes(b"x")
    names = [p.name for p in testset.find_photos("kira_x", tmp_path)]
    assert names == ["kira_x.jpg", "kira_x__1.png", "kira_x__2.jpg", "kira_x__10.jpg"]


# ----------------------------------------------------------------------
# 1) Üretici betik etiketlere dokunmaz
# ----------------------------------------------------------------------
def _run_generator(monkeypatch, out: Path, labels: Path, *flags: str) -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location("gen", config.BASE_DIR / "scripts" / "generate_sample_contracts.py")
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    assert gen.main(["--out", str(out), "--labels-path", str(labels), "--no-ocr", *flags]) == 0


def test_generator_leaves_labels_alone_by_default(tmp_path, monkeypatch):
    labels = tmp_path / "gold.csv"
    _run_generator(monkeypatch, tmp_path / "c", labels)
    assert not labels.exists()                                    # varsayılan: etiket yazılmaz
    labels.write_text("ELLE,DUZELTILMIS\n", encoding="utf-8")
    _run_generator(monkeypatch, tmp_path / "c", labels)
    assert labels.read_text(encoding="utf-8") == "ELLE,DUZELTILMIS\n"
    _run_generator(monkeypatch, tmp_path / "c", labels, "--write-labels")   # dosya VARKEN bayrak da ezmez
    assert labels.read_text(encoding="utf-8") == "ELLE,DUZELTILMIS\n"


def test_generator_write_labels_only_when_file_missing(tmp_path, monkeypatch):
    labels = tmp_path / "yeni" / "gold.csv"
    _run_generator(monkeypatch, tmp_path / "c", labels, "--write-labels")
    assert labels.exists() and labels.read_text(encoding="utf-8").startswith("file_name,clause_number")


# gold_labels.csv'nin ek (sentetik) satırlar eklenmeden önceki 138 satırının sha256'sı: bu bayt dizisi DEĞİŞMEMELİ
ORIGINAL_GOLD_SHA256 = "18b1f5c79029ef7742bc15053d71b60cba3196583cd7f68d5ad6431402885c1c"


def test_original_gold_rows_are_untouched_and_extra_rows_only_appended():
    raw = config.LABELS_PATH.read_bytes()
    original = b"".join(raw.splitlines(keepends=True)[:139])             # başlık + 138 satır
    import hashlib

    assert hashlib.sha256(original).hexdigest() == ORIGINAL_GOLD_SHA256   # eski etiketler bayt bayt aynı
    gold = evaluate.load_gold(config.LABELS_PATH)
    assert sum(len(v) for k, v in gold.items() if not k.startswith("ek_dev_")) == 138


def test_extra_dev_rows_match_source_csv_by_column_name():
    """Ek sentetik dev satırlarının etiketleri kaynak CSV'deki (cümle → kategori) ile birebir aynı olmalı.

    (Sütun sırası config.CATEGORIES'ten farklı olduğu için eskiden kayan etiketleri yakalar.)
    """
    src = list(csv.DictReader((config.DATA_DIR / "labels" / "ek_dev_kaynak.csv").open(encoding="utf-8", newline="")))
    assert len(src) == 38 and sum(1 for r in src if r["kategori"]) == 21           # CSV'den hesaplanır
    rows = [r for r in csv.DictReader(config.LABELS_PATH.open(encoding="utf-8", newline="")) if r["file_name"].startswith("ek_dev_")]
    assert len(rows) == 38 + 3                                                      # 38 madde + 3 başlık satırı
    by_prefix = {" ".join(r["sentence"].split())[:40]: r for r in src}
    matched = 0
    for row in rows:
        hit = [r for k, r in by_prefix.items() if k in row["clause_text_prefix"] and r["file_name"] == row["file_name"]]
        labels = [c for c in config.CATEGORIES if row[c] == "1"]
        if hit:
            matched += 1
            assert labels == ([hit[0]["kategori"]] if hit[0]["kategori"] else []), hit[0]["id"]
        else:
            assert labels == []                                                     # başlık satırı
    assert matched == 38


def test_extra_dev_files_are_marked_synthetic():
    for name in ("kira", "is", "abonelik"):
        path = config.CONTRACTS_DIR / f"ek_dev_{name}_sentetik.txt"
        assert "SENTETİK" in path.read_text(encoding="utf-8")


# ----------------------------------------------------------------------
# 5) B: bonussuz ham benzerlik
# ----------------------------------------------------------------------
def _finding(cat: str, score: float, raw: float | None, note_score: float = 9.9) -> Finding:
    f = Finding(clause=_clause(0, "x"), category=cat, clause_score=score)
    if raw is not None:
        f.legal_notes = [LegalNote("n", "t", "s", "m", score=note_score, categories=[cat], raw_similarity=raw)]
    return f


def test_predict_b_uses_raw_similarity_not_bonused_score():
    fs = {"cezai_sart": _finding("cezai_sart", 90, raw=0.05, note_score=0.85)}   # bonuslu skor yüksek, ham düşük
    assert evaluate.predict_b(fs, 0.10) == set()                                  # ham eşiğin altında → düşer
    assert evaluate.predict_b(fs, 0.05) == {"cezai_sart"}
    assert evaluate.predict_b(fs, 0.0) == {"cezai_sart"}                          # τ=0: B ≡ A
    assert evaluate.predict_b({"cezai_sart": _finding("cezai_sart", 90, raw=None)}, 0.01) == set()  # nota hiç gelmedi


def test_retrieve_exposes_raw_similarity_without_bonus(kb):
    query = "cezai şart ceza erken çıkış"
    sims = kb.similarities(query)
    notes = kb.retrieve(query, "cezai_sart", 3, "kira")
    assert notes
    by_id = {n.doc_id: float(sims[i]) for i, n in enumerate(kb.notes)}
    for n in notes:
        assert n.raw_similarity == pytest.approx(by_id[n.doc_id], abs=1e-4)   # bonussuz TF-IDF kosinüsü
        assert n.score - n.raw_similarity <= config.RAG_CATEGORY_BONUS + config.RAG_TYPE_BONUS + 1e-3
    assert any(n.score - n.raw_similarity >= config.RAG_CATEGORY_BONUS - 1e-3 for n in notes)  # bonus ayrı tutuldu


# ----------------------------------------------------------------------
# 6) C: LLM silebilir ve ekleyebilir
# ----------------------------------------------------------------------
def test_predict_c_can_remove_add_and_respects_shield():
    fs = {"cezai_sart": _finding("cezai_sart", 40, 0.3), "tek_tarafli_fesih": _finding("tek_tarafli_fesih", 80, 0.3)}
    base = set(fs)
    # LLM hiçbirini riskli bulmuyor: puanı 50'nin altındaki silinir, 80'lik korunur
    assert evaluate.predict_c(base, fs, set(), 50) == {"tek_tarafli_fesih"}
    # eşik 101: her şey silinebilir; 0: hiçbir şey silinemez
    assert evaluate.predict_c(base, fs, set(), 101) == set()
    assert evaluate.predict_c(base, fs, set(), 0) == base
    # EKLEME: kuralın bulmadığı kategori
    assert evaluate.predict_c(base, fs, {"cezai_sart", "sorumluluk_reddi"}, 101) == {"cezai_sart", "sorumluluk_reddi"}
    assert evaluate.predict_c(set(), {}, {"gizlilik_rekabet_yasagi"}, 50) == {"gizlilik_rekabet_yasagi"}  # kural eşleşmeyen madde
    # LLM yanıt vermediyse B aynen korunur
    assert evaluate.predict_c(base, fs, None, 101) == base


def test_parse_categories_validates_schema():
    assert parse_categories({"risky_categories": ["cezai_sart", "Otomatik Yenileme"]}) == {"cezai_sart", "otomatik_yenileme"}
    assert parse_categories({"risky_categories": []}) == set()
    assert parse_categories({"risky_categories": ["uydurma"]}) is None
    assert parse_categories({"risky_categories": "cezai_sart"}) is None and parse_categories(None) is None


def test_judge_asks_every_clause_with_cache_off_and_does_not_touch_callers_client(tmp_path):
    llm = MockLLM({"risky_categories": ["cezai_sart"], "reason": "x"})
    llm.cache = LLMCache(tmp_path / "c.sqlite3")
    judge = LLMJudge(llm)
    assert judge.llm.cache is None                      # değerlendirmede önbellek kapalı
    assert llm.cache is not None                        # çağıranın istemcisi bozulmadı
    clauses = [_clause(i, f"Kiracı bir şey yapar {i}.") for i in range(4)]   # kural eşleşmeyen maddeler de
    run = judge.run(clauses, "kira")
    assert run.calls == 4 and len(llm.prompts) == 4
    assert all(v == {"cezai_sart"} for v in run.verdicts.values())
    judge.run(clauses, "kira")
    assert len(llm.prompts) == 8                        # aynı maddeler tekrar soruldu: önbellek yok


def test_judge_prompt_is_independent_of_rule_score():
    llm = MockLLM({"risky_categories": [], "reason": ""})
    LLMJudge(llm).run([_clause(0, "Kiracı kirayı öder.")], "kira")
    system, user = llm.prompts[0]
    assert all(c in system for c in config.CATEGORIES)
    assert "puan" not in user.lower() and "skor" not in user.lower()


def test_judge_circuit_breaker_stops_calls():
    llm = MockLLM("bu JSON değil")
    run = LLMJudge(llm, max_consecutive_failures=2).run([_clause(i, "metin metin") for i in range(6)], "kira")
    assert run.aborted and len(run.failed) == 6 and not run.verdicts
    assert run.calls == 2


# ----------------------------------------------------------------------
# 2) Birimler ve yanlış alarm sayımı
# ----------------------------------------------------------------------
def _doc(units: list[Unit], clause_units: dict[int, list[int]]) -> DocEval:
    return DocEval("d", None, units, clause_units, {})  # type: ignore[arg-type]


def test_unmatched_prediction_counts_as_false_alarm_and_credit_goes_to_gold_holder():
    units = [Unit({"cezai_sart"}, "gold"), Unit({"tek_tarafli_fesih"}, "gold"), Unit(set(), "orphan")]
    doc = _doc(units, {0: [0, 1], 1: [2], 2: [1]})
    G, P = evaluate.doc_matrices(doc, {
        0: {"cezai_sart", "tek_tarafli_fesih"},   # iki gold birimine bağlı madde: kategoriyi taşıyan birimlere kredi
        1: {"otomatik_yenileme"},                 # hiçbir gold ile eşleşmeyen madde: yanlış alarm
        2: {"cezai_sart"},                        # eşleştiği birimde bu kategori gold değil: yanlış alarm
    })
    ci = {c: j for j, c in enumerate(config.CATEGORIES)}
    expected_p = {(0, "cezai_sart"), (1, "tek_tarafli_fesih"), (2, "otomatik_yenileme"), (1, "cezai_sart")}
    assert {(i, c) for i in range(3) for c in config.CATEGORIES if P[i, ci[c]]} == expected_p
    assert {(i, c) for i in range(3) for c in config.CATEGORIES if G[i, ci[c]]} == {(0, "cezai_sart"), (1, "tek_tarafli_fesih")}
    to_sets = lambda M: [{c for c in config.CATEGORIES if M[i, ci[c]]} for i in range(3)]  # noqa: E731
    m = compute_metrics(to_sets(G), to_sets(P), config.CATEGORIES)
    assert (m["per_category"]["cezai_sart"]["tp"], m["per_category"]["cezai_sart"]["fp"]) == (1, 1)
    assert (m["per_category"]["otomatik_yenileme"]["tp"], m["per_category"]["otomatik_yenileme"]["fp"]) == (0, 1)


def test_gold_unit_without_clause_is_a_miss():
    G, P = evaluate.doc_matrices(_doc([Unit({"cezai_sart"}, "gold")], {}), {})
    assert G.sum() == 1 and P.sum() == 0


# ----------------------------------------------------------------------
# Uçtan uca: test kümesi, dondurulmuş eşikler, "ölçülmedi" durumları
# ----------------------------------------------------------------------
def _contract_set(tmp_path: Path) -> Path:
    d = tmp_path / "ts"
    d.mkdir()
    (d / "kira_t.txt").write_text(SAMPLE_CONTRACT, encoding="utf-8")
    (d / "kira_t.csv").write_text("start,end,category,text,note\n", encoding="utf-8")
    for cat, quote in [("cezai_sart", "Kiracı, erken çıkış halinde 150.000 TL cezai şart ve kalan sürenin tamamını öder."),
                       ("tek_tarafli_fesih", "Kiraya veren, herhangi bir gerekçe göstermeksizin sözleşmeyi derhal ve tek taraflı olarak feshedebilir.")]:
        testset.add_label("kira_t", cat, quote, d)
    return d


@pytest.fixture()
def thr(tmp_path) -> Path:
    path = tmp_path / "thr.json"
    evaluate.save_thresholds(Thresholds(0.0, 101.0, {"selected_on": "dev", "lexicon_sha256": evaluate.lexicon_sha256()}), path)
    return path


def _run(tmp_path, thr, **kw):
    kw.setdefault("modes", ["regex", "regex_rag"])
    return evaluate.run_evaluation(eval_set="test", test_dir=tmp_path / "ts", thresholds_path=thr, out_dir=None, n_boot=50, **kw)


def test_test_set_end_to_end_counts_orphans_as_false_alarms(tmp_path, thr):
    _contract_set(tmp_path)
    report, _ = _run(tmp_path, thr)
    res = report["results"]
    assert res["n_gold_units"] == 2 and res["n_orphan_units"] >= 1
    a = res["modes"]["regex"]["per_category"]
    assert a["cezai_sart"]["tp"] == 1 and a["tek_tarafli_fesih"]["tp"] == 1
    assert a["otomatik_yenileme"]["support"] == 0 and a["otomatik_yenileme"]["fp"] >= 1   # gold'suz tahmin = FP
    assert "otomatik_yenileme" in res["modes"]["regex"]["macro"]["excluded_zero_support"]
    assert len(res["modes"]["regex"]["macro"]["categories"]) == 2
    assert res["modes"]["regex"]["ci"]["cat_r"][config.CATEGORIES.index("otomatik_yenileme")] is None
    assert set(res["mcnemar"]) == {"A–B"}


def test_c_not_measured_without_llm_and_never_copies_b(tmp_path, thr):
    _contract_set(tmp_path)
    report, _ = _run(tmp_path, thr, modes=list(config.MODES), llm=NullLLMClient("yok"))
    assert "regex_rag_llm" not in report["results"]["modes"]
    assert report["llm"]["measured"] is False and "Ollama gerekir" in report["llm"]["reason"]
    assert report["llm"]["configured_model"] and report["llm"]["cache"] == "kapalı"
    md = evaluate.render_markdown(report)
    assert "**ölçülmedi**" in md and "Ollama" in md and report["llm"]["configured_model"] in md


def test_c_runs_on_all_clauses_and_records_model(tmp_path, thr):
    _contract_set(tmp_path)
    llm = MockLLM({"risky_categories": ["sorumluluk_reddi"], "reason": "x"})
    report, _ = _run(tmp_path, thr, modes=list(config.MODES), llm=llm)
    n_clauses = report["results"]["n_gold_units"] + report["results"]["n_orphan_units"]
    assert report["llm"]["measured"] and report["llm"]["model"] == "mock:test"
    assert report["llm"]["calls"] >= 6 and len(llm.prompts) == report["llm"]["calls"]   # tüm maddeler soruldu
    c = report["results"]["modes"]["regex_rag_llm"]
    assert c["per_category"]["cezai_sart"]["tp"] == 0           # eşik 101: LLM tüm kural tahminlerini sildi
    assert c["per_category"]["sorumluluk_reddi"]["fp"] >= 1     # ve kuralın bulmadığını ekledi
    assert report["results"]["llm"]["removed"] >= 2 and report["results"]["llm"]["added"] >= 1
    assert "A–C" in report["results"]["mcnemar"] and n_clauses >= 1


def test_c_not_measured_when_dev_never_chose_llm_threshold(tmp_path):
    _contract_set(tmp_path)
    path = tmp_path / "thr.json"
    evaluate.save_thresholds(Thresholds(0.0, None, {"lexicon_sha256": evaluate.lexicon_sha256()}), path)
    report, _ = _run(tmp_path, path, modes=list(config.MODES), llm=MockLLM({"risky_categories": [], "reason": ""}))
    assert not report["llm"]["measured"] and "dev'de seçilmemiş" in report["llm"]["reason"]


def test_external_llm_needs_consent(tmp_path, thr):
    _contract_set(tmp_path)
    llm = MockLLM({"risky_categories": [], "reason": ""})
    llm.external = True
    report, _ = _run(tmp_path, thr, modes=list(config.MODES), llm=llm)
    assert not report["llm"]["measured"] and "onay" in report["llm"]["reason"] and not llm.prompts


def test_tune_refused_on_test_and_thresholds_required(tmp_path, thr):
    _contract_set(tmp_path)
    with pytest.raises(ValueError, match="yalnızca dev"):
        evaluate.run_evaluation(eval_set="test", tune=True, test_dir=tmp_path / "ts", thresholds_path=thr, out_dir=None)
    with pytest.raises(FileNotFoundError, match="--tune"):
        evaluate.run_evaluation(["regex"], eval_set="test", test_dir=tmp_path / "ts",
                                thresholds_path=tmp_path / "yok.json", out_dir=None)
    assert evaluate.main(["--set", "test", "--tune"]) == 2


def test_lexicon_change_after_freezing_is_flagged(tmp_path):
    _contract_set(tmp_path)
    path = tmp_path / "thr.json"
    evaluate.save_thresholds(Thresholds(0.0, None, {"lexicon_sha256": "0" * 64}), path)
    report, _ = _run(tmp_path, path, modes=["regex"])
    assert report["meta"]["lexicon_changed_since_tuning"]
    assert "Sözlük, eşiklerin dev'de seçildiği andan sonra değişmiş" in evaluate.render_markdown(report)


# ----------------------------------------------------------------------
# 9) OCR: fotoğraf yoksa "ölçülmedi"
# ----------------------------------------------------------------------
def test_photo_row_is_not_measured_without_photos(tmp_path, thr):
    _contract_set(tmp_path)
    report, _ = _run(tmp_path, thr, modes=["regex"])
    ph = report["ocr_photos"]
    assert ph["measured"] is False and "fotoğraf yok" in ph["reason"]
    assert "OCR (gerçek telefon fotoğrafı) | **ölçülmedi**" in evaluate.render_markdown(report)


def test_photo_row_for_empty_test_set(tmp_path, thr):
    (tmp_path / "ts").mkdir()
    report, _ = _run(tmp_path, thr, modes=["regex"])
    assert report["ocr_photos"]["measured"] is False and report["results"]["modes"] == {}
    assert "ölçülmedi" in evaluate.render_markdown(report)


def test_stray_photos_are_reported(tmp_path, thr, monkeypatch):
    _contract_set(tmp_path)
    photos = tmp_path / "ts" / "photos"
    photos.mkdir()
    (photos / "baska.jpg").write_bytes(b"x")
    monkeypatch.setattr(config, "TEST_PHOTOS_DIR", photos)
    report, _ = _run(tmp_path, thr, modes=["regex"])
    assert report["ocr_photos"]["measured"] is False


@pytest.mark.skipif(not __import__("src.workflow.ocr", fromlist=["x"]).is_ocr_available(), reason="Tesseract yok")
def test_photo_row_measured_with_real_ocr(tmp_path, thr, monkeypatch):
    import shutil

    _contract_set(tmp_path)
    photos = tmp_path / "ts" / "photos"
    photos.mkdir()
    shutil.copy(config.CONTRACTS_DIR / "kira_sozlesmesi_foto.jpg", photos / "kira_t.jpg")
    report, _ = _run(tmp_path, thr, modes=["regex"])
    ph = report["ocr_photos"]
    assert ph["measured"] and ph["n_docs"] == 1 and ph["rows"][0]["photo"]["unmatched_gold"] >= 0
    assert "genelleme için yetersizdir" in evaluate.render_markdown(report)


# ----------------------------------------------------------------------
# 4) Dev eşik seçimi ve 8) README bloğu
# ----------------------------------------------------------------------
def test_tune_picks_tau_on_dev_and_freezes(tmp_path):
    path = tmp_path / "thr.json"
    report, _ = evaluate.run_evaluation(["regex", "regex_rag"], eval_set="dev", tune=True, thresholds_path=path,
                                        out_dir=None, n_boot=20, llm=NullLLMClient("yok"))
    frozen = json.loads(path.read_text(encoding="utf-8"))
    assert frozen["selected_on"] == "dev" and frozen["dev_units"] == sum(len(v) for v in evaluate.load_gold().values())
    assert frozen["rag_min_raw_similarity"] in [r["tau"] for r in frozen["rag_grid"]]
    best = max(r["f1"] for r in frozen["rag_grid"])
    chosen = next(r for r in frozen["rag_grid"] if r["tau"] == frozen["rag_min_raw_similarity"])
    assert chosen["f1"] == pytest.approx(best)
    assert frozen["llm_veto_max_score"] is None                    # LLM yokken uydurma eşik yazılmaz
    assert report["results"]["rag"]["tau"] == frozen["rag_min_raw_similarity"]


def test_b_report_explains_difference_with_data(tmp_path):
    _contract_set(tmp_path)
    path = tmp_path / "thr.json"
    n_pred = lambda r, m: sum(c["tp"] + c["fp"] for c in r["results"]["modes"][m]["per_category"].values())  # noqa: E731
    evaluate.save_thresholds(Thresholds(0.0, None, {}), path)
    same, _ = _run(tmp_path, path)
    assert same["results"]["rag"]["dropped"] == 0 and n_pred(same, "regex_rag") == n_pred(same, "regex") > 0
    assert "B, A ile aynı çıktı" in evaluate.render_markdown(same)
    evaluate.save_thresholds(Thresholds(5.0, None, {}), path)       # hiçbir not 5,0 ham benzerliğe ulaşamaz
    diff, _ = _run(tmp_path, path)
    rag = diff["results"]["rag"]
    assert rag["dropped"] == rag["n_a_predictions"] > 0 and rag["dropped_tp"] + rag["dropped_fp"] == rag["dropped"]
    assert n_pred(diff, "regex_rag") == 0 and n_pred(diff, "regex") > 0
    assert "B, A'dan farklı" in evaluate.render_markdown(diff)


def test_update_readme_replaces_marked_blocks_only(tmp_path, thr):
    _contract_set(tmp_path)
    report, _ = _run(tmp_path, thr, modes=["regex"])
    readme = tmp_path / "README.md"
    b, e = evaluate.readme_markers("test")
    readme.write_text(f"önce\n{b}\nESKİ\n{e}\nsonra\n", encoding="utf-8")
    assert evaluate.update_readme(report, readme) == ["test"]
    text = readme.read_text(encoding="utf-8")
    assert text.startswith("önce\n") and text.rstrip().endswith("sonra") and "ESKİ" not in text
    assert "TEST (ayrı tutulan, sentetik) kümesi" in text and "Destek" in text


def test_repo_readme_results_come_from_markers():
    text = (config.BASE_DIR / "README.md").read_text(encoding="utf-8")
    for name in ("dev", "test", "thresholds"):
        b, e = evaluate.readme_markers(name)
        assert b in text and e in text
    assert "küçük örneklem, sentetik dev kümesi" in text.lower()
    assert "yapay zekâ önerdi" in text and "bağımsız etiketleme değildir" in text
    assert "Ollama" in text and "ölçülmedi" in text
