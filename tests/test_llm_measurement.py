# tests/test_llm_measurement.py
"""think=false, ölçüm kontrol noktası, hata sayımı, LLM uyarısı ve cp1254 çıktısı."""
from __future__ import annotations

import os
import subprocess
import sys
from unittest import mock

import pytest
import requests

import config
from src.evaluation.checkpoint import Checkpoint
from src.evaluation.llm_judge import LLMJudge
from src.models import Clause, LLMOpinion
from src.report.html_report import render_html
from src.tools import llm_client
from src.tools.llm_client import LLMConnectionError, LLMTimeout, NullLLMClient, OllamaClient


def _resp(status: int = 200, text: str = "", content: str = '{"risky_categories": []}'):
    r = mock.Mock(status_code=status, text=text)
    r.json.return_value = {"message": {"content": content}}
    r.raise_for_status.side_effect = requests.HTTPError(str(status)) if status >= 400 else None
    return r


def _clauses(n: int) -> list[Clause]:
    return [Clause(id=i, number=str(i), title=None, text=f"Kiracı bir şey yapar {i}.", start=0, end=10) for i in range(n)]


def test_ollama_sends_think_false_and_retries_without_it_when_rejected():
    client = OllamaClient(host="http://ollama.test", model="eski")
    bad = _resp(400, '{"error":"\\"eski\\" does not support thinking"}')
    with mock.patch.object(llm_client.requests, "post", side_effect=[bad, _resp(), _resp()]) as post:
        client.generate("s", "u")
        client.generate("s", "u")
    sent = [c.kwargs["json"] for c in post.call_args_list]
    assert len(sent) == 3 and "think" not in sent[2]  # reddedildikten sonra bir daha gönderilmez
    with mock.patch.object(llm_client.requests, "post", return_value=_resp()) as post:
        OllamaClient(host="http://ollama.test", model="m").generate("s", "u")
    assert post.call_args.kwargs["json"]["think"] is False


def test_checkpoint_resumes_and_keeps_failures(tmp_path):
    path = tmp_path / "y.jsonl"
    client = OllamaClient(host="http://ollama.test", model="m")
    replies = [_resp(), requests.ReadTimeout("yavaş"), _resp(content="bozuk"), _resp(content="bozuk"),
               requests.ConnectionError("kapandı")]
    with mock.patch.object(llm_client.requests, "post", side_effect=replies):
        with pytest.raises(LLMConnectionError):  # kesinti: ölçüm durur, o madde yazılmaz
            LLMJudge(client, checkpoint=Checkpoint(path)).run(_clauses(4), "kira")
    with path.open("a", encoding="utf-8") as fh:
        fh.write('{"yarim')
    with mock.patch.object(llm_client.requests, "post", return_value=_resp()) as post:
        run = LLMJudge(client, checkpoint=Checkpoint(path)).run(_clauses(4), "kira")
    assert post.call_count == 1  # yalnızca kalan madde soruldu
    assert run.errors == {1: "timeout", 2: "invalid"} and set(run.verdicts) == {0, 3} and not run.aborted
    assert len(Checkpoint(path).records) == 4


def test_judge_has_no_circuit_breaker_by_default():
    client = OllamaClient(host="http://ollama.test", model="m")
    with mock.patch.object(llm_client.requests, "post", side_effect=requests.ReadTimeout("yavaş")):
        run = LLMJudge(client).run(_clauses(6), "kira")
        with pytest.raises(LLMTimeout):
            client.generate("s", "u")
    assert run.calls == 6 and not run.aborted and set(run.errors.values()) == {"timeout"}


def test_html_report_warns_next_to_llm_explanation():
    from src.agents.orchestrator import Orchestrator

    res = Orchestrator("regex", llm=NullLLMClient("yok")).scan(config.CONTRACTS_DIR / "kira_sozlesmesi_1.docx")
    assert config.LLM_OUTPUT_WARNING not in render_html(res)
    res.findings[0].llm_opinion = LLMOpinion("orta", True, "Riskli.", "", "{}", "mock")
    assert config.LLM_OUTPUT_WARNING in render_html(res)


def test_freeze_check_survives_cp1254_output():
    env = {**os.environ, "PYTHONIOENCODING": "cp1254"}
    proc = subprocess.run([sys.executable, "-m", "src.evaluation.freeze", "check"], cwd=config.BASE_DIR,
                          env=env, capture_output=True)
    assert proc.returncode == 0, proc.stderr.decode("utf-8", "replace")
    assert "✔" in proc.stdout.decode("utf-8")


def test_c_settings_match_frozen_record(monkeypatch, tmp_path):
    """Test kümesi ölçülene kadar C'nin modeli, istemleri, sıcaklığı ve eşiği değişmemeli."""
    from src.evaluation import c_freeze

    monkeypatch.setattr(config, "OLLAMA_MODEL", "qwen3:4b")   # makinedeki .env'den bağımsız
    monkeypatch.setattr(config, "LLM_PROVIDER", "ollama")
    assert c_freeze.differences() == []
    monkeypatch.setattr(config, "LLM_TEMPERATURE", 0.1)
    assert c_freeze.differences() == ["temperature"]
    assert c_freeze.differences(path=tmp_path / "yok.json") == ["C ayar kaydı yok"]
