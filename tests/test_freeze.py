"""Sözlük + skorlayıcı dondurma: koruma testi, hash'ler, rapor uyarısı."""
from __future__ import annotations

import json
import shutil

import pytest

import config
from src.evaluation import evaluate, freeze


def test_frozen_version_matches_current_files():
    """KORUMA: sözlük, skorlayıcı veya skor sabitleri dondurulduktan sonra değişmemeli.

    Bu test düşüyorsa: bağımsız test kümesi ölçülene kadar bu dosyalara dokunulmamalıydı. Bilerek değiştirdiyseniz
    test kümesinin "yanmış" olduğunu kabul edip `python -m src.evaluation.freeze write --reason ...` ile yeniden dondurun
    ve raporlardaki önce/sonra sonuçlarını yenileyin.
    """
    st = freeze.status()
    assert st["ok"], f"Dondurulmuş sürüm bozuldu: {st['differences']}"


def test_frozen_file_contents_and_scope():
    data = freeze.load()
    assert data and data["lexicon_version"] == freeze.lexicon_version() == "1.4"
    assert len(data["lexicon_sha256"]) == len(data["scorer_sha256"]) == len(data["scoring_constants_sha256"]) == 64
    assert data["scoring_constants"]["CLAUSE_RISK_THRESHOLD"] == config.CLAUSE_RISK_THRESHOLD == 25.0
    assert data["reason"] and "scanner.py" in data["scope"]                  # kapsam açıkça yazılı


def test_thresholds_were_frozen_on_the_same_lexicon():
    th = evaluate.load_thresholds()
    assert th.meta["lexicon_sha256"] == freeze.load()["lexicon_sha256"]        # τ, dondurulan sözlükte seçildi


def test_hash_ignores_line_endings(tmp_path):
    lf, crlf = tmp_path / "a.json", tmp_path / "b.json"
    lf.write_bytes(b'{"version": "1"}\n{"x": 1}\n')
    crlf.write_bytes(b'{"version": "1"}\r\n{"x": 1}\r\n')
    assert freeze.file_sha256(lf) == freeze.file_sha256(crlf)
    crlf.write_bytes(b'{"version": "1"}\r\n{"x": 2}\r\n')
    assert freeze.file_sha256(lf) != freeze.file_sha256(crlf)


def test_any_change_to_lexicon_scorer_or_constants_is_detected(tmp_path, monkeypatch):
    lex, scorer = tmp_path / "lex.json", tmp_path / "scorer.py"
    shutil.copy(config.LEXICON_PATH, lex)
    shutil.copy(freeze.SCORER_PATH, scorer)
    frozen = freeze.write("test", tmp_path / "f.json") and json.loads((tmp_path / "f.json").read_text(encoding="utf-8"))
    # dosyalar aynıyken fark yok
    assert freeze.differences(frozen, freeze.current(lex, scorer)) == []
    lex.write_text(lex.read_text(encoding="utf-8").replace('"version": "1.4"', '"version": "9.9"'), encoding="utf-8")
    assert {"sözlük sürümü değişmiş", "sözlük (risk_lexicon.json) değişmiş"} <= set(freeze.differences(frozen, freeze.current(lex, scorer)))
    shutil.copy(config.LEXICON_PATH, lex)
    scorer.write_text(scorer.read_text(encoding="utf-8") + "\n# değişiklik\n", encoding="utf-8")
    assert freeze.differences(frozen, freeze.current(lex, scorer)) == ["skorlayıcı (scorer.py) değişmiş"]
    shutil.copy(freeze.SCORER_PATH, scorer)
    monkeypatch.setattr(config, "NEGATIVE_FACTOR", 0.4)
    assert freeze.differences(frozen, freeze.current(lex, scorer)) == ["skor sabitleri (config.py) değişmiş"]


def test_missing_frozen_file_is_reported(tmp_path):
    st = freeze.status(frozen_path=tmp_path / "yok.json")
    assert not st["ok"] and st["differences"] == ["dondurulmuş sürüm dosyası yok"]


def test_cli_check_exit_code(capsys, monkeypatch, tmp_path):
    assert freeze.main(["check"]) == 0
    monkeypatch.setattr(freeze, "FROZEN_PATH", tmp_path / "yok.json")
    assert freeze.main(["check"]) == 1
    assert "FARKLI" in capsys.readouterr().out


def test_evaluation_report_carries_version_hash_and_warns_on_mismatch(tmp_path, monkeypatch):
    ts = tmp_path / "ts"
    ts.mkdir()
    (ts / "a.txt").write_text("Kiracı erken çıkarsa cezai şart öder.\n", encoding="utf-8")
    (ts / "a.csv").write_text("start,end,category,text,note\n", encoding="utf-8")
    kw = dict(modes=["regex"], eval_set="test", test_dir=ts, out_dir=None, n_boot=10)
    ok, _ = evaluate.run_evaluation(**kw)
    md = evaluate.render_markdown(ok)
    cur = freeze.current()
    assert ok["meta"]["freeze"]["ok"] and "Dondurulan sürüm" in md and cur["lexicon_sha256"][:12] in md
    assert cur["scorer_sha256"][:12] in md and "✔ dondurulmuş sürümle aynı" in md
    monkeypatch.setattr(freeze, "FROZEN_PATH", tmp_path / "baska.json")
    freeze.write("x", tmp_path / "baska.json")
    monkeypatch.setattr(config, "RULE_SATURATION", 3.0)                        # skor sabiti değişti
    bad, _ = evaluate.run_evaluation(**kw)
    md = evaluate.render_markdown(bad)
    assert not bad["meta"]["freeze"]["ok"] and "⚠️" in md and "skor sabitleri (config.py) değişmiş" in md
    assert "bağımsız sayılamaz" in md


def test_readme_documents_the_freeze():
    text = (config.BASE_DIR / "README.md").read_text(encoding="utf-8")
    assert "dondurulmus_surum.json" in text and "python -m src.evaluation.freeze" in text
