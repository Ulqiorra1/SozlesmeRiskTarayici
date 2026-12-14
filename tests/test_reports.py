# tests/test_reports.py
"""HTML / JSON rapor, karşılaştırma ve çıkarım → bonus zinciri testleri."""
from __future__ import annotations

import json

import pytest

import config
from src.compare import compare_results, format_comparison
from src.models import Clause
from src.report.html_report import render_html, save_html
from src.report.json_report import save_json, to_json
from src.workflow.extractor import extract_values
from src.workflow.pipeline import run_workflow
from src.workflow.scanner import scan_clause
from src.workflow.scorer import score_finding

SAFE_CONTRACT = """HİZMET SÖZLEŞMESİ
MADDE 1 – TARAFLAR
Bu sözleşme taraflar arasında imzalanmıştır.
MADDE 2 – FESİH
Taraflardan her biri, 30 gün önceden yazılı bildirimde bulunarak sözleşmeyi feshedebilir.
"""


@pytest.fixture()
def result(lexicon, sample_text):
    return run_workflow(None, lexicon, text=sample_text, file_name="ornek <kira>.txt")


# --------------------------------------------------------------------------
# HTML rapor
# --------------------------------------------------------------------------
def test_html_report_structure(result):
    out = render_html(result)
    assert out.startswith("<!DOCTYPE html>") and out.rstrip().endswith("</html>")
    assert "ornek &lt;kira&gt;.txt" in out and "ornek <kira>" not in out
    for k in config.CATEGORIES:
        assert config.CATEGORY_LABELS[k] in out
    assert f"{result.total_score:.0f}" in out
    assert config.DISCLAIMER in out
    for f in result.risky_findings:
        assert f'id="c{f.clause.id}"' in out


def test_html_report_without_risky_findings(lexicon):
    res = run_workflow(None, lexicon, text=SAFE_CONTRACT)
    assert "Eşiği (25 puan) aşan riskli madde bulunamadı." in render_html(res)


def test_save_html(tmp_path, result):
    path = save_html(result, tmp_path / "alt" / "rapor.html")
    assert path.exists() and "Sözleşme Risk Raporu" in path.read_text(encoding="utf-8")


# --------------------------------------------------------------------------
# JSON rapor
# --------------------------------------------------------------------------
def test_json_round_trip(result):
    data = json.loads(to_json(result))
    assert data["total_score"] == result.total_score and data["level"] == result.level
    assert data["full_text"] == result.full_text
    assert len(data["findings"]) == len(result.findings)
    assert set(data["category_scores"]) == set(config.CATEGORIES)
    assert "Ş" in to_json(result) or "ş" in to_json(result)  # ensure_ascii=False


def test_save_json_default_path_is_sanitised(tmp_path, monkeypatch, result):
    monkeypatch.setattr(config, "RESULTS_DIR", tmp_path)
    path = save_json(result)
    assert path.parent == tmp_path
    assert path.name.startswith("ornek_kira_") and path.suffix == ".json"
    assert json.loads(path.read_text(encoding="utf-8"))["file_name"] == "ornek <kira>.txt"


# --------------------------------------------------------------------------
# Karşılaştırma
# --------------------------------------------------------------------------
def test_compare_results(lexicon, sample_text):
    risky = run_workflow(None, lexicon, text=sample_text, file_name="riskli.txt")
    safe = run_workflow(None, lexicon, text=SAFE_CONTRACT, file_name="dengeli.txt")
    cmp = compare_results(risky, safe)
    assert cmp.score_diff == round(safe.total_score - risky.total_score, 1) < 0
    assert "dengeli.txt" in cmp.summary and "daha az riskli" in cmp.summary
    assert config.CATEGORY_LABELS["cezai_sart"] in cmp.only_in_a and cmp.only_in_b == []
    assert [r["key"] for r in cmp.category_rows] == config.CATEGORIES
    text = format_comparison(cmp)
    assert "riskli.txt" in text and "Yalnızca B'de riskli: —" in text


def test_compare_close_scores(lexicon, sample_text):
    a = run_workflow(None, lexicon, text=sample_text, file_name="a.txt")
    b = run_workflow(None, lexicon, text=sample_text, file_name="b.txt")
    cmp = compare_results(a, b)
    assert cmp.score_diff == 0 and "birbirine yakın" in cmp.summary


# --------------------------------------------------------------------------
# Çıkarım → bonus zinciri (gerçek metinden)
# --------------------------------------------------------------------------
def _chain(text, category, lexicon):
    clause = Clause(0, None, None, text, 0, len(text))
    finding = next(f for f in scan_clause(clause, lexicon) if f.category == category)
    finding.extracted = extract_values(text)
    score_finding(finding)
    return finding


@pytest.mark.parametrize("text,days,ext", [
    ("Çalışan, ayrıldıktan sonra 1,5 yıl süreyle rakip bir firmada çalışmayacaktır.", 547.0, 0.0),
    ("Çalışan, ayrıldıktan sonra 2 yıl 6 ay süreyle rakip bir firmada çalışmayacaktır.", 910.0, 0.3),
])
def test_duration_to_noncompete_bonus_chain(text, days, ext, lexicon):
    f = _chain(text, "gizlilik_rekabet_yasagi", lexicon)
    assert [v.value for v in f.extracted if v.kind == "duration"] == [days]
    assert f.score_breakdown["ext"] == pytest.approx(ext)


def test_son_gun_does_not_create_short_notice_bonus(lexicon):
    text = "Kiraya veren, son gün bildirimde bulunarak sözleşmeyi tek taraflı olarak feshedebilir."
    f = _chain(text, "tek_tarafli_fesih", lexicon)
    assert not [v for v in f.extracted if v.kind == "duration"]
    assert f.score_breakdown["ext"] == 0.0
    short = _chain(text.replace("son gün", "7 gün önceden"), "tek_tarafli_fesih", lexicon)
    assert short.score_breakdown["ext"] == pytest.approx(0.3)
