"""Önce/sonra sözlük karşılaştırma aracı ve ek sentetik dev kümesi için testler."""
from __future__ import annotations

import pytest

import config
from src.evaluation import evaluate, onceki_sonra

OLD = config.BASE_DIR / "docs" / "degerlendirme" / "risk_lexicon_v1.1_baslangic.json"


@pytest.fixture(scope="module")
def same():
    """Aynı sözlük iki tarafta: tüm farklar sıfır olmalı."""
    return onceki_sonra.compare(OLD, OLD, 0.0, 0.0, n_boot=20, seed=1)


@pytest.fixture(scope="module")
def changed():
    return onceki_sonra.compare(OLD, config.LEXICON_PATH, 0.0, evaluate.load_thresholds().rag_min_raw_similarity, n_boot=20, seed=1)


def _row(rep, set_name, mode, lexicon):
    return next(r for r in rep["rows"] if r["set"] == set_name and r["mode"] == mode and r["lexicon"] == lexicon)


def test_same_lexicon_gives_identical_rows_and_no_discordant_cells(same):
    for set_name, _ in onceki_sonra.SETS:
        for mode in ("regex", "regex_rag"):
            a, b = _row(same, set_name, mode, "önce"), _row(same, set_name, mode, "sonra")
            assert (a["tp"], a["fp"], a["fn"]) == (b["tp"], b["fp"], b["fn"])
        assert same["mcnemar"][set_name]["discordant"] == 0


def test_baseline_reproduces_recorded_numbers(same):
    """'Önce' ölçümü, düzeltmelerden önce kaydedilen dev sonucuyla (eski 6 sözleşme) birebir aynı olmalı."""
    r = _row(same, "Eski 6 sözleşme", "regex", "önce")
    assert (r["tp"], r["fp"], r["fn"], r["n_units"]) == (38, 10, 3, 138)
    assert round(r["f1"], 3) == 0.854


def test_set_sizes_and_synthetic_labels(same):
    sizes = {r["set"]: r["n_units"] for r in same["rows"]}
    assert sizes == {"Eski 6 sözleşme": 138, "Ek sentetik (3 dosya)": 41, "Genişlemiş dev (9 dosya)": 179}
    assert len(same["sentences"]) == 38 and sum(1 for s in same["sentences"] if s["tur"] == "H") == 5


def test_new_lexicon_does_not_hurt_original_six_contracts(changed):
    """Yeni sözlük, ek örneklere uydurulurken gerçekçi (eski) 6 sözleşmede yeni hata üretmemeli."""
    old, new = _row(changed, "Eski 6 sözleşme", "regex", "önce"), _row(changed, "Eski 6 sözleşme", "regex", "sonra")
    assert new["fp"] <= old["fp"] and new["fn"] <= old["fn"]
    assert changed["mcnemar"]["Eski 6 sözleşme"]["only_a_correct"] == 0     # eski sözlüğün doğru, yeninin yanlış olduğu hücre yok


def test_no_real_risk_lost_in_extra_set(changed):
    """K türü (karşı kanıtlı) riskli maddelerden hiçbiri yeni sözlükte kaçmamalı; ve hiçbir cümle BOZULMAMALI."""
    for s in changed["sentences"]:
        gold = {s["gold"]} if s["gold"] != "yok" else set()
        was_ok, now_ok = set(s["old_pred"]) == gold, set(s["new_pred"]) == gold
        assert not (was_ok and not now_ok), f"{s['id']} bozuldu"
        if s["tur"] == "K":
            assert s["gold"] in s["new_pred"], f"{s['id']} (K türü) kaçıyor"


def test_hocas_five_sentences_all_fixed(changed):
    hoca = [s for s in changed["sentences"] if s["tur"] == "H"]
    assert len(hoca) == 5
    for s in hoca:
        gold = {s["gold"]} if s["gold"] != "yok" else set()
        assert set(s["new_pred"]) == gold, s["id"]


def test_threshold_sweep_reports_fixed_threshold_comparison(changed):
    thr = {s["threshold"] for s in changed["sweep"]}
    assert config.CLAUSE_RISK_THRESHOLD in thr and len(thr) == len(onceki_sonra.THRESHOLDS)
    md = onceki_sonra.render(changed, "t")
    assert "iyileşme sözlükten mi, eşikten mi" in md and "SENTETİK" in md and "genellenemez" in md
    assert "Genişlemiş dev (9 dosya)" in md and "Eski 6 sözleşme" in md


def test_readme_blocks_exist_and_report_discloses_synthetic_labels():
    text = (config.BASE_DIR / "README.md").read_text(encoding="utf-8")
    for begin, end in (onceki_sonra.MARKERS, evaluate.readme_markers("dev")):
        assert begin.split(" (")[0] in text and end in text
    assert "bağımsız etiketleme değildir" in text.lower()
