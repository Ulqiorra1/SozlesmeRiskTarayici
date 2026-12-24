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


# ----------------------------------------------------------------------
# TBK m. 344 notu: yalnızca kira artışı ifadesi geçen bulgularda gelir (applies_when)
# ----------------------------------------------------------------------
import pytest

from src.agents.researcher import ResearcherAgent  # noqa: E402
from src.workflow.pipeline import run_workflow  # noqa: E402

TBK344 = "tbk_344_kira_artisi"
ARTIS = "Kira bedeli her yıl yenileme döneminde %65 oranında artırılır ve bu artış için Kiracıya ayrıca bildirim yapılmaz."
YENILEME = "Sözleşme süre sonunda kendiliğinden yenilenir; itiraz için süre bitiminden 7 gün önce yazılı bildirim gerekir."


def _ids(notes):
    return [n.doc_id for n in notes]


def test_note_344_has_condition_and_others_do_not(kb):
    by_id = {n.doc_id: n for n in kb.notes}
    assert by_id[TBK344].applies_when
    assert [n.doc_id for n in kb.notes if n.applies_when] == [TBK344]   # yalnızca istenen not koşullu


@pytest.mark.parametrize("text", [
    ARTIS,
    "Kira bedeli her yenileme döneminde TÜFE oranında güncellenir.",
    "Yenileme dönemlerinde kira bedeline yüzde yirmi zam yapılır.",
    "Kira bedelinde yıllık artış serbestçe belirlenir.",
])
def test_note_344_retrieved_when_rent_increase_mentioned(kb, text):
    notes = kb.retrieve(f"Otomatik Yenileme. {text} kira", "otomatik_yenileme", 3, "kira", context_text=text)
    assert TBK344 in _ids(notes)


@pytest.mark.parametrize("text", [
    YENILEME,
    "Kiracı ödemeyi zamanında yapar; sözleşme otomatik olarak yenilenir.",   # "zamanında" ≠ "zam"
    "Sözleşme kendiliğinden uzar ve aynı şartlarla devam eder.",
])
def test_note_344_not_retrieved_without_rent_increase(kb, text):
    notes = kb.retrieve(f"Otomatik Yenileme. {text} kira", "otomatik_yenileme", 3, "kira", context_text=text)
    assert notes and TBK344 not in _ids(notes)          # başka notlar yine gelir


def test_condition_uses_query_when_no_context_given(kb):
    assert TBK344 in _ids(kb.retrieve("kira bedeli her yıl yüzde 65 artırılır", "otomatik_yenileme", 3, "kira"))
    assert TBK344 not in _ids(kb.retrieve("sözleşme kendiliğinden yenilenir", "otomatik_yenileme", 10, "kira"))


def test_invalid_applies_when_fails_loudly(tmp_path):
    (tmp_path / "x.md").write_text("---\nid: x\ntitle: T\nsource: S\ncategories: []\napplies_when: (bozuk\n---\nmetin\n",
                                   encoding="utf-8")
    with pytest.raises(ValueError, match="applies_when"):
        KnowledgeBase(tmp_path)


def _notes_for(lexicon, kb, explanations, text):
    result = run_workflow(None, lexicon, text=text)
    ResearcherAgent(kb, explanations).run({"result": result, "trace": [], "llm_calls": 0})
    return {f.category: _ids(f.legal_notes) for f in result.findings}


def test_pipeline_note_344_follows_the_condition(lexicon, kb, explanations):
    """Uçtan uca: Araştırmacı ajan koşulu madde metniyle uygular."""
    pos = _notes_for(lexicon, kb, explanations, "KİRA SÖZLEŞMESİ\nMADDE 1 – YENİLEME\n" + ARTIS)
    assert "otomatik_yenileme" in pos and TBK344 in pos["otomatik_yenileme"]
    neg = _notes_for(lexicon, kb, explanations, "KİRA SÖZLEŞMESİ\nMADDE 1 – YENİLEME\n" + YENILEME)
    assert "otomatik_yenileme" in neg and TBK344 not in neg["otomatik_yenileme"]


def test_note_344_condition_does_not_change_scores(lexicon, kb, explanations):
    """RAG yalnızca not getirir; skor aynı kalır (LLM/RAG skoru değiştirmez ilkesi)."""
    text = "KİRA SÖZLEŞMESİ\nMADDE 1 – YENİLEME\n" + ARTIS
    a = run_workflow(None, lexicon, text=text)
    b = run_workflow(None, lexicon, text=text)
    ResearcherAgent(kb, explanations).run({"result": b, "trace": [], "llm_calls": 0})
    assert [(f.category, f.clause_score) for f in a.findings] == [(f.category, f.clause_score) for f in b.findings]
