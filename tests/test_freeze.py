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
    assert data["reason"] and "TESPİT ZİNCİRİ" in data["scope"] and "Kapsam dışı" in data["scope"]   # kapsam açıkça yazılı
    assert set(data["detection_files"]) == set(freeze.DETECTION_FILES) == set(data["detection_files_rationale"])
    assert all(len(h) == 64 for h in data["detection_files"].values()) and all(data["detection_files_rationale"].values())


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


# ----------------------------------------------------------------------
# Tespit zinciri (okuma, OCR, temizleme, bölme, tarama, perspektif, çıkarım, boru hattı, modeller)
# ----------------------------------------------------------------------
import subprocess  # noqa: E402
import sys  # noqa: E402

import pytest  # noqa: E402,F811


def _tree_copy(tmp_path):
    base = tmp_path / "proje"
    shutil.copytree(config.BASE_DIR / "src", base / "src", ignore=shutil.ignore_patterns("__pycache__"))
    return base


def test_detection_chain_covers_every_module_the_pipeline_imports():
    """TAMLIK: workflow boru hattının içe aktardığı her src modülü dondurulmuş olmalı (yeni bir dosya eklenirse bu test düşer)."""
    code = ("import sys, json, src.workflow.pipeline, src.workflow.scorer;"
            "print(json.dumps(sorted(getattr(m, '__file__', '') or '' for n, m in sys.modules.items() if n.startswith('src.') or n == 'src')))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=config.BASE_DIR, check=True)
    loaded = {str(__import__("pathlib").Path(f).resolve().relative_to(config.BASE_DIR)).replace("\\", "/") for f in json.loads(out.stdout) if f}
    frozen_set = set(freeze.DETECTION_FILES) | {"src/workflow/scorer.py", "src/__init__.py", "src/workflow/__init__.py"}
    assert loaded <= frozen_set, f"Dondurulmamış tespit modülü: {sorted(loaded - frozen_set)}"


def test_lazily_imported_ocr_is_in_scope():
    reader = (config.BASE_DIR / "src" / "workflow" / "reader.py").read_text(encoding="utf-8")
    assert "from src.workflow import ocr" in reader and "src/workflow/ocr.py" in freeze.DETECTION_FILES


def test_scope_has_reasons_and_excludes_non_detection_code():
    assert all(freeze.DETECTION_FILES.values()) and "src/workflow/scorer.py" not in freeze.DETECTION_FILES   # scorer ayrı kayıtta
    assert all((config.BASE_DIR / rel).exists() for rel in freeze.DETECTION_FILES)
    for rel in freeze.DETECTION_FILES:
        assert not rel.startswith(("src/agents", "src/tools", "src/report", "src/human", "src/evaluation"))
    assert "src/agents" in freeze.EXCLUDED_NOTE and "Harici kütüphane" in freeze.EXCLUDED_NOTE


@pytest.mark.parametrize("rel", sorted(freeze.DETECTION_FILES))
def test_change_in_any_detection_file_is_named(tmp_path, rel):
    base = _tree_copy(tmp_path)
    frozen = freeze.current(base_dir=base)
    assert freeze.differences(frozen, freeze.current(base_dir=base)) == []
    target = base / rel
    target.write_text(target.read_text(encoding="utf-8") + "\n# değişiklik\n", encoding="utf-8")
    assert freeze.differences(frozen, freeze.current(base_dir=base)) == [f"tespit dosyası {rel} değişmiş"]


def test_detection_constants_are_frozen(monkeypatch):
    frozen = freeze.current()
    for name, value in (("MAX_PARAGRAPH_CHARS", 999), ("OCR_DPI", 150), ("DEFAULT_PERSPECTIVE", "guclu")):
        monkeypatch.setattr(config, name, value)
        assert freeze.differences(frozen, freeze.current()) == ["tespit sabitleri (config.py: bölme, OCR, perspektif, kategoriler…) değişmiş"]
        monkeypatch.undo()
    assert freeze.differences(frozen, freeze.current()) == []


def test_old_format_frozen_file_is_reported_as_incomplete():
    old = {k: v for k, v in freeze.load().items() if k in freeze.LABELS}
    assert "tespit zinciri (okuma/temizleme/bölme/tarama…) dondurulmamış" in freeze.differences(old, freeze.current())


def test_detection_chain_summary_is_in_the_report_line():
    line = freeze.render_line(freeze.status())
    assert f"tespit zinciri: {len(freeze.DETECTION_FILES)} dosya" in line and freeze.current()["detection_chain_sha256"][:12] in line


def test_freezing_does_not_alter_detection_files():
    """Dondurma yalnızca okur: hash'ler iki ardışık hesapta aynı, dosyalar yazılmadı."""
    a = freeze.detection_files_sha256()
    freeze.current()
    assert a == freeze.detection_files_sha256()
