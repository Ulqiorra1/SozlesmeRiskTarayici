# tests/test_cleanup.py
"""Ölü / tekrar eden kodun geri gelmemesi ve geri bildirim kaydı testleri (inceleme maddeleri 12–15)."""
from __future__ import annotations

import inspect
import json
from pathlib import Path

import pytest

import config


# ==========================================================================
# 12) Denetçi: LLM_MORE_RISKY dalı korunur, README iddiası düzeltilir
# ==========================================================================
def test_llm_more_risky_branch_kept_and_readme_honest():
    from src.agents import critic

    assert hasattr(critic, "LLM_MORE_RISKY")
    readme = (config.BASE_DIR / "README.md").read_text(encoding="utf-8")
    assert "C modunda tüm maddeler LLM'e gönderildiğinde" in readme


def test_llm_more_risky_fires_when_low_score_clause_is_reviewed(lexicon, sample_text):
    from src.agents.critic import LLM_MORE_RISKY, review_finding
    from src.models import LLMOpinion
    from src.workflow.pipeline import run_workflow

    result = run_workflow(None, lexicon, text=sample_text + "MADDE 7 – EK\nMücbir sebep halinde taraflar bilgilendirilir.")
    low = next(f for f in result.findings if f.clause_score < config.CLAUSE_RISK_THRESHOLD)
    low.llm_opinion = LLMOpinion("yüksek", True, "Riskli.", "", "{}", "mock")
    assert LLM_MORE_RISKY in review_finding(low)


# ==========================================================================
# 13) Ölü kod
# ==========================================================================
def test_segmenter_has_no_identical_branches():
    from src.workflow import segmenter

    assert 'if "(" not in num else m.start("num")' not in inspect.getsource(segmenter)


def test_llm_client_has_no_unused_call_count():
    from src.tools import llm_client

    assert "call_count" not in inspect.getsource(llm_client)


def test_reader_has_no_unreachable_branch():
    from src.workflow import reader

    assert "pragma: no cover - latin-1" not in inspect.getsource(reader)
    assert reader._read_txt(bytes([0xFF, 0xFE, 0x41]))[0]  # her bayt dizisi çözülür


def test_html_report_uses_theme_colors_from_config(lexicon, sample_text):
    from src.report import html_report
    from src.workflow.pipeline import run_workflow

    css = html_report.build_css()
    for color in (config.THEME_BG, config.THEME_CARD_BG, config.THEME_BORDER, config.THEME_TEXT,
                  config.THEME_MUTED, config.THEME_PRIMARY):
        assert color in css
    src = inspect.getsource(html_report)
    for literal in ("#141414", "#2a2a2a", "#ededed", "#4f8bf9"):
        assert literal not in src.lower()
    out = html_report.render_html(run_workflow(None, lexicon, text=sample_text))
    assert config.THEME_CARD_BG in out


# ==========================================================================
# 14) Tekrarların birleştirilmesi
# ==========================================================================
def test_single_norm_helper():
    from src.agents import critic
    from src.evaluation import evaluate
    from src.utils import norm

    assert not hasattr(critic, "_norm") and not hasattr(evaluate, "_norm")
    assert norm("  Kira\n  Bedeli  ") == "Kira Bedeli"
    assert norm("  KİRA\n  Bedeli ", lower=True) == "kira bedeli"
    assert norm("TBK m. 179", alnum=True) == "tbkm179"


def test_single_badge_function():
    from src.report import html_report
    from src.utils import badge_html

    assert not hasattr(html_report, "_badge")
    app_src = (config.BASE_DIR / "app.py").read_text(encoding="utf-8")
    assert "def badge(" not in app_src
    out = badge_html("kritik")
    assert config.LEVEL_COLORS["kritik"] in out and "KRİTİK" in out
    assert "&lt;" in badge_html("<x>")


def test_single_external_api_warning():
    assert config.EXTERNAL_API_WARNING
    for path in ("app.py", "cli.py", "src/tools/llm_client.py"):
        src = (config.BASE_DIR / path).read_text(encoding="utf-8")
        assert "harici bir API'ye" not in src, path


def test_single_categories_list():
    from src.evaluation import evaluate

    assert not hasattr(config, "CATEGORIES_ORDER_FOR_LABELS")
    assert evaluate.CATS is config.CATEGORIES
    script = (config.BASE_DIR / "scripts" / "generate_sample_contracts.py").read_text(encoding="utf-8")
    assert "CATEGORIES_ORDER_FOR_LABELS" not in script


def test_cli_has_no_duplicate_evaluate_printing():
    import cli

    src = inspect.getsource(cli.cmd_evaluate)
    assert "evaluate.main" in src or "evaluate_main" in src
    assert "to_markdown" not in src


# ==========================================================================
# 15) Geri bildirim kaydı
# ==========================================================================
@pytest.fixture()
def fb_path(tmp_path) -> Path:
    return tmp_path / "feedback.jsonl"


def _lines(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def test_feedback_record_has_excerpt_and_lexicon_version(fb_path):
    from src.human.feedback import CLAUSE_EXCERPT_CHARS, save_feedback

    long_text = "Kiraya veren dilediği zaman feshedebilir. " * 20
    rec = save_feedback("a.pdf", 3, "tek_tarafli_fesih", "kabul", rule_ids=["TTF-02"],
                        clause_text=long_text, lexicon_version="1.1", path=fb_path)
    assert rec["lexicon_version"] == "1.1"
    assert rec["clause_excerpt"].startswith("Kiraya veren dilediği zaman")
    assert len(rec["clause_excerpt"]) <= CLAUSE_EXCERPT_CHARS + 1
    assert _lines(fb_path)[0]["clause_excerpt"] == rec["clause_excerpt"]


def test_feedback_supports_missed_risk(fb_path):
    from src.human.feedback import false_alarm_stats, save_feedback

    save_feedback("a.pdf", 5, "cezai_sart", "kacirilan_risk", note="ceza var ama bulunmadı",
                  clause_text="Kiracı ayrıca 3 aylık kira öder.", lexicon_version="1.1", path=fb_path)
    stats = false_alarm_stats(fb_path)
    assert stats["cezai_sart:*"]["kacirilan_risk"] == 1


def test_feedback_rejects_unknown_decision(fb_path):
    from src.human.feedback import save_feedback

    with pytest.raises(ValueError):
        save_feedback("a.pdf", 1, "cezai_sart", "belki", path=fb_path)


def test_duplicate_feedback_is_not_saved(fb_path):
    from src.human.feedback import save_feedback

    args = dict(file_name="a.pdf", clause_id=3, category="tek_tarafli_fesih", decision="yanlis_alarm",
                clause_text="Kiraya veren dilediği zaman feshedebilir.", lexicon_version="1.1", path=fb_path)
    first = save_feedback(**args)
    second = save_feedback(**args)
    assert not first.get("duplicate") and second["duplicate"] is True
    assert len(_lines(fb_path)) == 1
    # Aynı madde için farklı karar (fikir değişikliği) ayrı kayıt olarak saklanır
    save_feedback(**{**args, "decision": "kabul"})
    assert len(_lines(fb_path)) == 2


def test_scan_result_carries_lexicon_version(lexicon, sample_text):
    from src.workflow.pipeline import run_workflow

    result = run_workflow(None, lexicon, text=sample_text)
    assert result.lexicon_version == lexicon.version
    assert result.to_dict()["lexicon_version"] == lexicon.version
