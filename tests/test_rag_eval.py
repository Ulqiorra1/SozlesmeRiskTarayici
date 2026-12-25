"""RAG hit@k aracı: boş şablon, ölçüm mantığı, 'ölçülmedi' durumları."""
from __future__ import annotations

import csv
import pytest

import config
from src.agents.explainer import load_explanations
from src.agents.researcher import ResearcherAgent
from src.evaluation import rag_eval
from src.tools.rag import KnowledgeBase


@pytest.fixture(scope="module")
def items():
    return rag_eval.load_items("dev")


def test_repo_template_is_blank_and_covers_all_gold_positives(items):
    rows = list(csv.DictReader(rag_eval.TEMPLATE_PATH.open(encoding="utf-8", newline="")))
    assert list(rows[0].keys()) == rag_eval.COLUMNS
    assert len(rows) == len(items) == 62                        # eski 41 + ek 21 gold pozitif (madde, kategori)
    assert all(r["dogru_not_idleri"] == "" and r["not"] == "" for r in rows)     # asla doldurulmaz
    assert {r["category"] for r in rows} == set(config.CATEGORIES)
    kb_ids = {r["not_id"] for r in csv.DictReader(rag_eval.KB_LIST_PATH.open(encoding="utf-8", newline=""))}
    assert kb_ids == {n.doc_id for n in KnowledgeBase().notes}


def test_unlabeled_template_is_not_measured(items):
    kb = KnowledgeBase()
    labels = rag_eval.read_labels(rag_eval.TEMPLATE_PATH, kb)
    assert labels == {}
    rep = rag_eval.measure(items, labels, kb, load_explanations())
    assert rep["measured"] is False and "etiketli satır yok" in rep["reason"]
    assert "Ölçülmedi" in rag_eval.render(rep, "dev")


def test_cli_measure_without_label_file_says_not_measured(capsys, tmp_path):
    assert rag_eval.main(["measure", "--labels", str(tmp_path / "yok.csv")]) == 0
    assert "Ölçülmedi" in capsys.readouterr().out


def test_unknown_note_id_is_rejected(tmp_path):
    rows = list(csv.DictReader(rag_eval.TEMPLATE_PATH.open(encoding="utf-8", newline="")))[:1]
    rows[0]["dogru_not_idleri"] = "uydurma_not"
    path = tmp_path / "l.csv"
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=rag_eval.COLUMNS)
        w.writeheader()
        w.writerows(rows)
    with pytest.raises(ValueError, match="bilinmeyen not kimliği"):
        rag_eval.read_labels(path, KnowledgeBase())


def test_random_baseline_formula():
    assert rag_eval.random_hit(4, 1, 1) == pytest.approx(0.25)
    assert rag_eval.random_hit(4, 1, 3) == pytest.approx(0.75)
    assert rag_eval.random_hit(3, 1, 3) == 1.0 and rag_eval.random_hit(5, 0, 3) == 0.0 and rag_eval.random_hit(0, 0, 1) == 0.0


def _labels_for(items, kb, pick):
    """TEST VERİSİ (gerçek etiket değil): her bulgulu satır için sistemin getirdiği sıradan `pick(sıra)` notunu 'doğru' sayar."""
    agent = ResearcherAgent(kb, load_explanations())
    out, k = {}, 0
    for it in items:
        if it.finding is None:
            continue
        ranked = [n.doc_id for n in agent.research(it.finding, it.contract_type)]
        chosen = pick(ranked)
        if chosen:
            out[(*it.key, it.category)] = {chosen}
            k += 1
    return out, k


def test_hit_at_k_machinery_with_known_rankings(items):
    kb, expl = KnowledgeBase(), load_explanations()
    for pick, expect1, expect3 in [
        (lambda r: r[0], 1.0, 1.0),                       # doğru not tam 1. sırada
        (lambda r: r[1] if len(r) > 1 else None, 0.0, 1.0),   # 2. sırada: hit@1 = 0, hit@3 = 1
        (lambda r: "genel_uyari" if "genel_uyari" not in r else None, 0.0, 0.0),   # ilk 3'te yok
    ]:
        labels, n = _labels_for(items, kb, pick)
        rep = rag_eval.measure(items, labels, kb, expl, n_boot=50)
        assert rep["measured"] and rep["n_scored"] == n > 0
        sistem = next(r for r in rep["rows"] if r["ranking"] == "sistem")
        assert sistem["hit@1"]["value"] == expect1 and sistem["hit@3"]["value"] == expect3
        assert sistem["hit@3"]["low"] <= sistem["hit@3"]["value"] <= sistem["hit@3"]["high"]


def test_items_without_finding_are_counted_not_scored(items):
    kb = KnowledgeBase()
    missing = [it for it in items if it.finding is None]
    if not missing:
        pytest.skip("her gold pozitif için bulgu var")
    labels = {(*it.key, it.category): {"tbk_179_cezai_sart"} for it in missing}
    rep = rag_eval.measure(items, labels, kb, load_explanations(), n_boot=20)
    assert rep["measured"] is False and rep["n_labeled"] == len(missing)


def test_tbk344_condition_is_part_of_measured_retrieval(items):
    """Ölçüm, applies_when koşulunu da uygular (şablon son hâliyle çalışır)."""
    kb = KnowledgeBase()
    agent = ResearcherAgent(kb, load_explanations())
    no_price = [it for it in items if it.finding and it.category == "otomatik_yenileme"
                and "artır" not in it.clause_text.lower() and "artış" not in it.clause_text.lower()
                and "oran" not in it.clause_text.lower() and "%" not in it.clause_text]
    assert no_price
    for it in no_price:
        assert "tbk_344_kira_artisi" not in [n.doc_id for n in agent.research(it.finding, it.contract_type)]


def test_measure_breaks_down_by_groups_and_lists_misses():
    """Depodaki dev etiketleri (Claude yardımıyla belirlendi): alt grup toplamları ölçülen madde sayısını vermeli."""
    from src.agents.explainer import load_explanations
    from src.tools.rag import KnowledgeBase

    kb = KnowledgeBase()
    rep = rag_eval.measure(rag_eval.load_items("dev"), rag_eval.read_labels(rag_eval.LABELS_PATH, kb), kb,
                           load_explanations(), n_boot=50)
    for key in ("per_category", "per_contract_type", "per_label_count"):
        assert sum(g["n"] for g in rep[key].values()) == rep["n_scored"]
        assert all(g["hit@1"]["low"] <= g["hit@1"]["value"] <= g["hit@1"]["high"] for g in rep[key].values())
    hit3 = rep["rows"][0]["hit@3"]["value"]
    assert len(rep["missed_top3"]) == round((1 - hit3) * rep["n_scored"])
    assert all(not set(m["correct"]) & set(m["retrieved"]) for m in rep["missed_top3"])
    assert len(rep["skipped"]) == rep["n_skipped_no_finding"]
