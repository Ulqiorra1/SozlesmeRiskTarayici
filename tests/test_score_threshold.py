"""B seçeneği: kategori ve toplam skor YALNIZCA eşik ve üstü (>= CLAUSE_RISK_THRESHOLD) bulgulardan hesaplanır."""
from __future__ import annotations

import pytest
from conftest import MockLLM
from test_scorer import make_finding

import config
from src.agents.orchestrator import Orchestrator
from src.report.html_report import render_html
from src.workflow import scorer
from src.workflow.pipeline import run_workflow
from src.workflow.scorer import counts_toward_score, explain_score, score_all, score_finding

MUTUAL = "Taraflar sözleşmeyi karşılıklı anlaşarak ve yazılı olarak sona erdirebilir."   # 12,5 puan: eşik altı
RISKY = "Satıcının toplam sorumluluğu hiçbir durumda alıcının ödediği bedeli aşamaz."     # eşik üstü


def text_of(*sentences: str) -> str:
    return "KİRA SÖZLEŞMESİ\n" + "\n".join(f"MADDE {i} – HÜKÜM\n{t}" for i, t in enumerate(sentences, start=1))


def test_threshold_is_read_from_a_single_place():
    import inspect

    src = inspect.getsource(scorer)
    assert "CLAUSE_RISK_THRESHOLD" in src
    assert "25" not in inspect.getsource(scorer.counts_toward_score) and "25" not in inspect.getsource(scorer.scoring_findings)


def test_no_risky_clause_means_zero_total_and_zero_categories(lexicon):
    r = run_workflow(None, lexicon, text=text_of(*[MUTUAL] * 8))
    assert r.findings and not r.risky_findings                      # eşik altı bulgular var, riskli yok
    assert len(r.low_score_findings) == len(r.findings)
    assert r.total_score == 0.0 and r.level == "düşük"
    assert all(v == 0.0 for v in r.category_scores.values()) and set(r.category_scores) == set(config.CATEGORIES)


def test_empty_findings_are_zero(lexicon):
    r = run_workflow(None, lexicon, text=text_of("Kiracı kiralananı özenle kullanır."))
    assert r.total_score == 0.0 and all(v == 0.0 for v in r.category_scores.values())


def test_24_does_not_count_and_25_counts(lexicon):
    f24, f25 = make_finding([0.48]), make_finding([0.5])           # taban 0,24 / 0,25 → 24,0 / 25,0 puan
    assert score_finding(f24) == pytest.approx(24.0) and score_finding(f25) == pytest.approx(25.0)
    assert not counts_toward_score(f24) and counts_toward_score(f25)
    total, level, cats = score_all([f24], lexicon.weights)
    assert total == 0.0 and level == "düşük" and all(v == 0.0 for v in cats.values())
    total, level, cats = score_all([make_finding([0.5])], lexicon.weights)
    assert cats["cezai_sart"] == pytest.approx(25.0)                # 25 puan skora giriyor
    assert total == pytest.approx(20.0)                              # taban: 0,8 × 25
    assert level == "düşük"


def test_sub_threshold_finding_adds_nothing_even_next_to_a_risky_one(lexicon):
    risky, low = make_finding([1.0], category="cezai_sart"), make_finding([0.48], category="cezai_sart")
    alone = score_all([make_finding([1.0], category="cezai_sart")], lexicon.weights)
    both = score_all([risky, low], lexicon.weights)
    assert both == alone                                             # 24 puanlık bulgu 0,15 katkısı bile vermez


def test_threshold_follows_config_single_source(lexicon, monkeypatch):
    f = make_finding([0.5])
    score_finding(f)
    assert score_all([f], lexicon.weights)[0] > 0
    monkeypatch.setattr(config, "CLAUSE_RISK_THRESHOLD", 30.0)       # tek yerden değişince skorlayıcı da izler
    assert not counts_toward_score(f)
    assert score_all([f], lexicon.weights)[0] == 0.0
    assert f.counts_toward_score is False


def test_llm_cannot_change_scores_including_sub_threshold(lexicon, kb, explanations):
    text = text_of(RISKY, MUTUAL, MUTUAL)
    base = Orchestrator("regex", lexicon=lexicon, explanations=explanations).scan(text=text)
    llm = MockLLM({"is_risky": True, "level": "kritik", "explanation": "çok riskli", "suggestion": "x", "cited_sources": []})
    full = Orchestrator("regex_rag_llm", lexicon=lexicon, kb=kb, llm=llm, explanations=explanations).scan(text=text)
    assert (full.total_score, full.level, full.category_scores) == (base.total_score, base.level, base.category_scores)
    assert [(f.clause_score, f.counts_toward_score) for f in full.findings] == [(f.clause_score, f.counts_toward_score) for f in base.findings]
    assert len(llm.prompts) == len(full.risky_findings) == full.llm_calls     # eşik altı bulgular için LLM'e bile sorulmaz
    assert base.low_score_findings                                           # örnek gerçekten eşik altı içeriyor


def test_sub_threshold_findings_stay_visible_in_report_json_and_cli(lexicon, capsys, monkeypatch):
    r = run_workflow(None, lexicon, text=text_of(RISKY, MUTUAL))
    assert len(r.low_score_findings) == 1
    html = render_html(r)
    assert "Düşük puanlı eşleşmeler (eşik altı; skora dahil edilmedi)" in html
    data = r.to_dict()
    assert data["low_score_match_count"] == 1
    assert sorted(f["counts_toward_score"] for f in data["findings"]) == [False, True]
    import cli

    monkeypatch.setattr(cli, "console", None)
    cli.print_result(r)
    out = capsys.readouterr().out
    assert "Düşük puanlı eşleşme" in out and "skora dahil edilmedi" in out


def test_report_without_low_findings_has_no_low_section(lexicon):
    assert "Düşük puanlı eşleşmeler" not in render_html(run_workflow(None, lexicon, text=text_of(RISKY)))


def test_explanation_mentions_excluded_matches(lexicon):
    r = run_workflow(None, lexicon, text=text_of(RISKY, MUTUAL))
    assert "Düşük puanlı eşleşme" in r.score_explanation and "skora dahil edilmedi" in r.score_explanation
    zero = run_workflow(None, lexicon, text=text_of(MUTUAL))
    assert "toplam skor 0" in zero.score_explanation


def test_readme_and_about_describe_the_rule():
    readme = (config.BASE_DIR / "README.md").read_text(encoding="utf-8")
    sec7 = readme[readme.index("## 7. Risk skoru formülü"): readme.index("### Taraf perspektifi")]
    assert "eşik altı bulgular kategori puanına ve toplam skora girmez" in sec7
    assert f"{config.CLAUSE_RISK_THRESHOLD:g}" in sec7 and "CLAUSE_RISK_THRESHOLD" in sec7
    assert "Düşük puanlı eşleşmeler" in sec7 and "EVAL-SKOR:BEGIN" in sec7
    app_src = (config.BASE_DIR / "app.py").read_text(encoding="utf-8")
    assert "@@ESIK@@" in app_src and "Düşük puanlı eşleşmeleri de göster (skora girmez)" in app_src


def test_about_page_renders_threshold_from_config():
    testing = pytest.importorskip("streamlit.testing.v1")
    at = testing.AppTest.from_file(str(config.BASE_DIR / "app.py"), default_timeout=60)
    at.session_state["page"] = "about"
    at.run()
    assert not at.exception
    text = " ".join(m.value for m in at.markdown)
    assert "yalnızca 25 ve üzeri puanlı maddelerle" in text and "@@ESIK@@" not in text
