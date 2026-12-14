# tests/test_scorer.py
"""Kural tabanlı skor testleri: deterministiklik, sınırlar, formül."""
from __future__ import annotations

import pytest

import config
from src.models import Clause, ExtractedValue, Finding, RuleMatch
from src.workflow.pipeline import run_workflow
from src.workflow.scorer import category_scores, extracted_bonus, level_for, score_finding, total_score


def make_finding(weights, amps=(), negative=False, extracted=(), category="cezai_sart", text="x") -> Finding:
    matches = [RuleMatch(category, f"R{i}", "p", "m", (i, i + 1), w) for i, w in enumerate(weights)]
    matches += [RuleMatch(category, f"A{i}", "p", "m", (0, 1), b, "amplifier") for i, b in enumerate(amps)]
    if negative:
        matches.append(RuleMatch(category, "N", "p", "m", (0, 1), 0.0, "negative"))
    return Finding(Clause(0, None, None, text, 0, len(text)), category, matches, list(extracted))


def test_weights_sum_to_100(lexicon):
    # Ağırlıkların tek kaynağı risk_lexicon.json
    assert sum(lexicon.weights.values()) == 100
    assert set(lexicon.weights) == set(config.CATEGORIES)


@pytest.mark.parametrize("score,level", [
    (0, "düşük"), (24, "düşük"), (24.9, "düşük"), (25, "orta"), (49, "orta"),
    (50, "yüksek"), (74, "yüksek"), (75, "kritik"), (100, "kritik"),
])
def test_level_boundaries(score, level):
    assert level_for(score) == level


def test_clause_score_formula():
    f = make_finding([1.0], amps=[0.3])
    assert score_finding(f) == pytest.approx(80.0)  # base 0.5 + amp 0.3
    assert f.severity == "kritik"


def test_saturation_and_caps():
    assert score_finding(make_finding([1.0, 1.0, 1.0], amps=[0.4, 0.4])) == 100.0


def test_negative_rule_halves():
    assert score_finding(make_finding([1.0], negative=True)) == pytest.approx(25.0)


def test_same_rule_counted_once():
    f = make_finding([0.4])
    f.matches.append(RuleMatch("cezai_sart", "R0", "p", "m", (5, 6), 0.4))
    assert score_finding(f) == pytest.approx(20.0)


def test_extracted_bonus_rules():
    high = [ExtractedValue("amount", "150.000 TL", 150000.0, "TL")]
    assert extracted_bonus("cezai_sart", high) == 0.3
    mid = [ExtractedValue("amount", "30.000 TL", 30000.0, "TL")]
    assert extracted_bonus("cezai_sart", mid) == 0.2
    short = [ExtractedValue("duration", "7 gün", 7.0, "gün")]
    assert extracted_bonus("tek_tarafli_fesih", short, "7 gün önceden bildirim") == 0.3
    long_nc = [ExtractedValue("duration", "3 yıl", 1095.0, "gün")]
    assert extracted_bonus("gizlilik_rekabet_yasagi", long_nc, "3 yıl rekabet etmeyecektir") == 0.3
    assert extracted_bonus("gizlilik_rekabet_yasagi", long_nc, "3 yıl gizli tutulur") == 0.0
    monthly = [ExtractedValue("percentage", "%8", 8.0, "%/ay")]
    assert extracted_bonus("cezai_sart", monthly) == 0.2


def test_category_and_total_score(lexicon):
    f1, f2 = make_finding([1.0, 1.0]), make_finding([1.0])
    score_finding(f1), score_finding(f2)
    cats = category_scores([f1, f2])
    assert cats["cezai_sart"] == pytest.approx(min(100, 100 + 0.15 * 50))
    # ağırlıklı ortalama 25.0; madde puanı tavanı 0,8 × 100 = 80 → toplam 80
    assert total_score(cats, lexicon.weights) == pytest.approx(25.0)
    assert total_score(cats, lexicon.weights, max_clause_score=100.0) == pytest.approx(80.0)


def test_determinism(lexicon, sample_text):
    a = run_workflow(None, lexicon, text=sample_text)
    b = run_workflow(None, lexicon, text=sample_text)
    assert a.total_score == b.total_score
    assert a.category_scores == b.category_scores
    assert [(f.clause.id, f.category, f.clause_score) for f in a.findings] == \
           [(f.clause.id, f.category, f.clause_score) for f in b.findings]
    assert a.level in config.LEVEL_NAMES and 0 <= a.total_score <= 100
