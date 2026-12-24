"""Skor örneği ve eşik altı etkisi aracı (gerçek çıktıdan üretilir; formülü değiştirmez)."""
from __future__ import annotations

import pytest

import config
from src.evaluation import skor_ornegi
from src.workflow.scanner import RiskLexicon


@pytest.fixture(scope="module")
def lex():
    return RiskLexicon()


@pytest.fixture(scope="module")
def ex(lex):
    return skor_ornegi.example_tables(lex)


def test_adding_risk_free_clauses_does_not_change_total(ex):
    rows = ex["filler"]
    assert [r["n_filler"] for r in rows] == [0, 3, 6, 12, 24, 48]
    assert len({r["total"] for r in rows}) == 1 and {r["risky"] for r in rows} == {3}     # toplam sabit, hep 3 riskli
    assert rows[-1]["n_clauses"] == rows[0]["n_clauses"] + 48


def test_more_risky_clauses_raise_total_via_documented_terms(ex):
    same, mixed = ex["same_category"], ex["mixed"]
    assert [r["risky"] for r in same] == [1, 2, 3, 4, 5, 6] and [r["risky"] for r in mixed] == [1, 2, 3, 4, 5]
    assert same[-1]["total"] >= same[0]["total"] and mixed[-1]["total"] >= mixed[0]["total"]
    for r in same + mixed + ex["filler"]:                       # toplam = max(ağırlıklı ortalama, 0,8 × en yüksek)
        assert r["total"] == pytest.approx(max(r["wavg"], r["floor"]), abs=0.11)
        assert r["floor"] == pytest.approx(config.TOTAL_MAX_CLAUSE_FACTOR * r["max_clause"], abs=0.06)


def test_sixteen_clause_example_is_real_output(ex):
    r = ex["sixteen"][0]
    assert r["n_clauses"] == 16 and r["risky"] == 7 and 0 < r["total"] <= 100


def test_impact_table_flags_level_change_and_matches_pipeline(lex):
    rows = skor_ornegi.impact_rows(lex)
    assert len(rows) == 9
    for r in rows:
        assert r["new_total"] <= r["old_total"] + 1e-9           # eşik altı bulgular yalnızca puan ekleyebilirdi
        assert r["low"] >= 0
    changed = [r["file"] for r in rows if r["old_level"] != r["new_level"]]
    md = skor_ornegi.render(rows, skor_ornegi.example_tables(lex), lex)
    for name in changed:
        assert name in md.split("Seviyesi değişen sözleşme:**")[1].split("\n")[0]
    assert ("yok." if not changed else "") in md


def test_legacy_computation_reproduces_pre_b_numbers(lex):
    """B öncesi hesap (eşik altı dahil) bilinen eski çıktıyı üretmeli: ek_dev_abonelik 75,2 / kritik."""
    row = next(r for r in skor_ornegi.impact_rows(lex) if r["file"] == "ek_dev_abonelik_sentetik.txt")
    assert (row["old_total"], row["old_level"]) == (75.2, "kritik") and row["new_level"] == "yüksek"


def test_readme_block_present_and_generated():
    text = (config.BASE_DIR / "README.md").read_text(encoding="utf-8")
    begin, end = skor_ornegi.MARKERS
    assert begin.split(" (")[0] in text and end in text
    block = text[text.index(begin): text.index(end)]
    assert "Seviyesi değişen sözleşme" in block and "Skor örneği 1" in block
    assert (config.BASE_DIR / "docs" / "degerlendirme" / "05_skor_esik_etkisi.md").exists()
