# tests/test_error_handling.py
"""Hata yönetimi testleri: mimari ihlal istisnası, LLM zaman bütçesi ve devre kesici,
şemaya bağlı ve atomik LLM önbelleği, CLI ve arayüz hata mesajları."""
from __future__ import annotations

import sqlite3
import threading
from pathlib import Path

import pytest

import config
from conftest import MockLLM
from src.agents.base import BaseAgent
from src.agents.explainer import ExplainerAgent
from src.agents.orchestrator import ArchitectureViolation, Orchestrator
from src.tools.llm_client import LLMCache, LLMError
from src.tools.prompts import RETRY_SUFFIX
from src.workflow.pipeline import run_workflow

AGREE = {
    "is_risky": True, "level": "kritik",
    "explanation": "Bu madde ciddi risk taşıyor.", "suggestion": "Maddeyi müzakere edin.", "cited_sources": [],
}
BAD_SCHEMA = {"is_risky": "belki", "level": "çok", "explanation": ""}


# ==========================================================================
# 8) ArchitectureViolation
# ==========================================================================
class ScoreTamperingAgent(BaseAgent):
    """Kuralı çiğneyen sahte ajan: madde puanına yazmaya çalışır."""

    name = "Kötü ajan"

    def run(self, context):
        for f in context["result"].findings:
            f.clause_score = 0.0
        return context


def test_agent_writing_clause_score_raises_architecture_violation(lexicon, kb, explanations, sample_text):
    orch = Orchestrator("regex_rag", lexicon=lexicon, kb=kb, explanations=explanations)
    orch.agents.append(ScoreTamperingAgent())
    with pytest.raises(ArchitectureViolation, match="skor"):
        orch.scan(text=sample_text)


def test_architecture_violation_is_not_an_assert():
    assert not issubclass(ArchitectureViolation, AssertionError)
    import ast
    import inspect
    import textwrap

    from src.agents import orchestrator

    tree = ast.parse(textwrap.dedent(inspect.getsource(orchestrator.Orchestrator.run_agents)))
    assert not [n for n in ast.walk(tree) if isinstance(n, ast.Assert)]  # python -O ile de çalışmalı


# ==========================================================================
# 9) Zaman bütçesi ve devre kesici
# ==========================================================================
def _run_explainer(llm, lexicon, explanations, sample_text, **kw):
    result = run_workflow(None, lexicon, text=sample_text)
    ExplainerAgent(llm, explanations, lexicon, **kw).run({"result": result, "trace": []})
    return result


def test_circuit_breaker_opens_after_three_consecutive_failures(lexicon, explanations, sample_text):
    llm = MockLLM(LLMError("bağlantı koptu"))
    result = _run_explainer(llm, lexicon, explanations, sample_text)
    eligible = [f for f in result.findings if f.clause_score >= config.LLM_CALL_THRESHOLD]
    assert len(eligible) > config.LLM_MAX_CONSECUTIVE_FAILURES
    assert len(llm.prompts) == config.LLM_MAX_CONSECUTIVE_FAILURES
    assert any("ardışık" in w and "hazır" in w for w in result.warnings)
    assert all(f.explanation for f in result.findings)


def test_success_resets_failure_counter(lexicon, explanations, sample_text):
    err = LLMError("geçici hata")
    llm = MockLLM([err, err, AGREE, err, err, AGREE, AGREE, AGREE])
    result = _run_explainer(llm, lexicon, explanations, sample_text)
    eligible = [f for f in result.findings if f.clause_score >= config.LLM_CALL_THRESHOLD]
    assert len(llm.prompts) == len(eligible)
    assert not any("ardışık" in w for w in result.warnings)


def test_total_time_budget_stops_llm_calls(lexicon, explanations, sample_text):
    ticks = iter(range(0, 10_000, 100))  # her saat okumasında 100 sn geçmiş gibi
    llm = MockLLM(AGREE)
    result = _run_explainer(llm, lexicon, explanations, sample_text, clock=lambda: next(ticks))
    assert len(llm.prompts) == 1
    assert any(f"{config.LLM_TOTAL_BUDGET_SECONDS} sn" in w for w in result.warnings)
    assert config.LLM_TOTAL_BUDGET_SECONDS == 180


def test_request_timeout_never_exceeds_remaining_budget(lexicon, explanations, sample_text):
    ticks = iter([0, 150, 175, 400, 500, 600, 700, 800])
    llm = MockLLM(AGREE)
    seen: list[float] = []
    original = llm._call

    def spy(system, user, json_mode):
        seen.append(llm.timeout)
        return original(system, user, json_mode)

    llm._call = spy
    _run_explainer(llm, lexicon, explanations, sample_text, clock=lambda: next(ticks))
    assert seen and all(t <= 30 + 1e-9 for t in seen)


# ==========================================================================
# 10) LLM önbelleği
# ==========================================================================
def _finding(lexicon, sample_text):
    result = run_workflow(None, lexicon, text=sample_text)
    return result, next(f for f in result.findings if f.category == "cezai_sart")


def test_schema_error_retried_once_and_only_valid_cached(tmp_path, lexicon, explanations, sample_text):
    cache = LLMCache(tmp_path / "c.sqlite3")
    llm = MockLLM([BAD_SCHEMA, AGREE])
    llm.cache = cache
    agent = ExplainerAgent(llm, explanations, lexicon)
    result, f = _finding(lexicon, sample_text)
    opinion = agent.ask_llm(f, result.contract_type)
    assert opinion.is_risky and opinion.level == "kritik"
    assert len(llm.prompts) == 2 and llm.prompts[1][1].endswith(RETRY_SUFFIX)
    assert len(cache) == 1
    # Aynı istem tekrar sorulduğunda (veri etiketi farklı olsa bile) önbellekten gelir
    again = agent.ask_llm(f, result.contract_type)
    assert len(llm.prompts) == 2 and again.explanation == opinion.explanation


def test_invalid_response_is_never_cached(tmp_path, lexicon, explanations, sample_text):
    cache = LLMCache(tmp_path / "c.sqlite3")
    llm = MockLLM(BAD_SCHEMA)
    llm.cache = cache
    result, f = _finding(lexicon, sample_text)
    with pytest.raises(LLMError):
        ExplainerAgent(llm, explanations, lexicon).ask_llm(f, result.contract_type)
    assert len(llm.prompts) == 2  # 1 deneme + 1 yeniden deneme
    assert len(cache) == 0


def test_cache_key_includes_model_temperature_seed():
    a, b = MockLLM(AGREE), MockLLM(AGREE)
    key = a.cache_key("s", "u", True)
    assert key == b.cache_key("s", "u", True)
    b.model = "baska-model"
    assert b.cache_key("s", "u", True) != key
    c = MockLLM(AGREE)
    c.temperature = 0.7
    assert c.cache_key("s", "u", True) != key
    d = MockLLM(AGREE)
    d.seed = 7
    assert d.cache_key("s", "u", True) != key


def test_cache_key_ignores_random_data_tag():
    a = MockLLM(AGREE)
    assert a.cache_key("<madde_0123456789ab>", "x <madde_0123456789ab>", True) == \
        a.cache_key("<madde_ba9876543210>", "x <madde_ba9876543210>", True)


def test_cache_is_sqlite_and_safe_under_concurrency(tmp_path):
    path = tmp_path / "c.sqlite3"
    cache = LLMCache(path)

    def writer(i):
        cache.set(f"k{i}", f"v{i}")

    threads = [threading.Thread(target=writer, args=(i,)) for i in range(40)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    fresh = LLMCache(path)
    assert len(fresh) == 40 and fresh.get("k7") == "v7"
    with sqlite3.connect(path) as con:
        assert con.execute("select count(*) from cache").fetchone()[0] == 40


def test_corrupt_cache_file_does_not_break(tmp_path):
    path = tmp_path / "c.sqlite3"
    path.write_bytes(b"bozuk dosya" * 100)
    cache = LLMCache(path)
    cache.set("a", "b")  # hata fırlatmaz
    assert cache.get("missing") is None


# ==========================================================================
# 11) CLI ve arayüz hata mesajları
# ==========================================================================
def test_cli_missing_file_gives_turkish_message(capsys):
    from cli import main

    assert main(["scan", "olmayan_dosya.pdf", "--mode", "regex"]) == 2
    assert "Dosya bulunamadı" in capsys.readouterr().err


def test_cli_lexicon_error(monkeypatch, capsys):
    import cli
    from src.workflow.scanner import LexiconError

    def broken(*a, **k):
        raise LexiconError("Kategori ağırlıklarının toplamı 100 olmalı (şu an 90).")

    monkeypatch.setattr(cli, "Orchestrator", broken)
    assert cli.main(["scan", "x.txt", "--mode", "regex"]) == 2
    err = capsys.readouterr().err
    assert "Risk sözlüğü" in err and "100" in err


def test_cli_ocr_error(monkeypatch, capsys, tmp_path):
    import cli
    from src.workflow.ocr import OcrUnavailableError

    def raise_ocr(self, *a, **k):
        raise OcrUnavailableError("Tesseract bulunamadı.")

    monkeypatch.setattr(cli.Orchestrator, "scan", raise_ocr)
    f = tmp_path / "a.txt"
    f.write_text("MADDE 1 – A\nmetin", encoding="utf-8")
    assert cli.main(["scan", str(f), "--mode", "regex"]) == 2
    assert "OCR" in capsys.readouterr().err


def test_cli_scan_dir_continues_after_errors(tmp_path, capsys, monkeypatch):
    import cli

    (tmp_path / "1_iyi.txt").write_text(
        "MADDE 1 – FESİH\nKiraya veren dilediği zaman feshedebilir.\nMADDE 2 – DİĞER\nKiracı öder.", encoding="utf-8")
    (tmp_path / "2_bos.txt").write_text("", encoding="utf-8")
    (tmp_path / "3_bozuk.pdf").write_bytes(b"%PDF-1.4 bozuk")
    (tmp_path / "4_patlayan.txt").write_text("MADDE 1 – X\npatlat", encoding="utf-8")
    original = cli.Orchestrator.scan

    def scan(self, path, *a, **k):
        if Path(path).name.startswith("4_"):
            raise RuntimeError("beklenmeyen hata")
        return original(self, path, *a, **k)

    monkeypatch.setattr(cli.Orchestrator, "scan", scan)
    code = cli.main(["scan-dir", str(tmp_path), "--mode", "regex"])
    out = capsys.readouterr()
    text = out.out + out.err
    assert code == 1
    assert "1_iyi.txt" in out.out
    for name in ("2_bos.txt", "3_bozuk.pdf", "4_patlayan.txt"):
        assert name in text
    assert "3 dosya okunamadı" in text and "1 dosya tarandı" in text


def test_cli_evaluate_delegates_to_evaluate_main(monkeypatch):
    import cli
    from src.evaluation import evaluate

    calls = []
    monkeypatch.setattr(evaluate, "main", lambda argv=None: calls.append(argv) or 0)
    assert cli.main(["evaluate", "--modes", "regex", "--include-ocr"]) == 0
    assert calls == [["--modes", "regex", "--include-ocr"]]


def test_app_eval_page_catches_all_errors(monkeypatch):
    testing = pytest.importorskip("streamlit.testing.v1")
    from src.evaluation import evaluate

    def boom(*a, **k):
        raise RuntimeError("beklenmeyen değerlendirme hatası")

    monkeypatch.setattr(evaluate, "run_evaluation", boom)
    at = testing.AppTest.from_file(str(config.BASE_DIR / "app.py"), default_timeout=60)
    at.session_state["page"] = "eval"
    at.run()
    at.button(key="run_eval").click().run()
    assert not at.exception
    assert any("beklenmeyen değerlendirme hatası" in e.value for e in at.error)
