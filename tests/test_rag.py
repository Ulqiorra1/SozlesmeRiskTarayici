# tests/test_rag.py
"""TF-IDF RAG testleri."""
from __future__ import annotations

import shutil

from src.tools.rag import KnowledgeBase, parse_note

import config


def test_cezai_sart_query_returns_tbk_179_first(kb):
    notes = kb.retrieve("cezai şart")
    assert notes and notes[0].doc_id == "tbk_179_cezai_sart"


def test_category_bonus_prefers_tagged_notes(kb):
    notes = kb.retrieve("işçi rekabet etmeyecek", category="gizlilik_rekabet_yasagi")
    assert notes[0].doc_id == "tbk_444_447_rekabet_yasagi"
    assert "gizlilik_rekabet_yasagi" in notes[0].categories


def test_contract_type_adjustment(kb):
    notes = kb.retrieve("kiraya veren sözleşmeyi derhal fesheder", "tek_tarafli_fesih", contract_type="kira")
    assert notes[0].doc_id == "tbk_347_kira_fesih"


def test_low_similarity_filtered(kb):
    assert kb.retrieve("xqzw") == []
    assert kb.retrieve("   ") == []


def test_at_least_15_notes_with_sources(kb):
    assert len(kb.notes) >= 15
    assert all(n.source and n.text for n in kb.notes)


def test_index_is_rebuilt_in_memory_on_every_start(tmp_path):
    """İndeks diske yazılmaz; bilgi tabanı değişince bir sonraki açılış yeni notu otomatik görür."""
    kb_dir = tmp_path / "kb"
    shutil.copytree(config.KNOWLEDGE_BASE_DIR, kb_dir)
    first = KnowledgeBase(kb_dir)
    (kb_dir / "99_yeni.md").write_text("---\nid: yeni\ntitle: Yeni Not\nsource: Test\ncategories: []\n---\nDeneme notu.\n",
                                       encoding="utf-8")
    second = KnowledgeBase(kb_dir)
    assert len(second.notes) == len(first.notes) + 1
    assert second.retrieve("deneme notu yeni")[0].doc_id == "yeni"
    assert not list(tmp_path.glob("*.pkl")) and not list(kb_dir.glob("*.pkl"))


def test_parse_note_front_matter():
    note = parse_note(config.KNOWLEDGE_BASE_DIR / "01_tbk_179_cezai_sart.md")
    assert note.doc_id == "tbk_179_cezai_sart"
    assert note.categories == ["cezai_sart"]
    assert "179" in note.source
