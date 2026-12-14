# tests/test_metrics.py
"""P / R / F1 hesaplarının elle doğrulanması."""
from __future__ import annotations

import pytest

from src.evaluation.metrics import compute_metrics


def test_hand_computed_example():
    gold = [{"a"}, {"a", "b"}, set(), {"b"}]
    pred = [{"a"}, {"a"}, {"b"}, {"b"}]
    m = compute_metrics(gold, pred, ["a", "b"])
    a, b = m["per_category"]["a"], m["per_category"]["b"]
    # a: TP=2 FP=0 FN=0 → P=1 R=1 F1=1
    assert (a["tp"], a["fp"], a["fn"]) == (2, 0, 0) and a["f1"] == 1.0
    # b: TP=1 FP=1 FN=1 → P=0.5 R=0.5 F1=0.5, kaçırma = 0.5
    assert (b["tp"], b["fp"], b["fn"]) == (1, 1, 1)
    assert b["precision"] == 0.5 and b["recall"] == 0.5 and b["f1"] == 0.5 and b["miss_rate"] == 0.5
    # mikro: TP=3 FP=1 FN=1 → P=R=F1=0.75
    assert m["micro"]["precision"] == 0.75 and m["micro"]["recall"] == 0.75 and m["micro"]["f1"] == 0.75
    # makro: (1 + 0.5) / 2
    assert m["macro"]["f1"] == 0.75
    assert m["micro"]["miss_rate"] == pytest.approx(0.25)


def test_zero_division_safe():
    m = compute_metrics([set()], [set()], ["a"])
    assert m["per_category"]["a"]["precision"] == 0.0 and m["per_category"]["a"]["tn"] == 1


def test_length_mismatch_raises():
    with pytest.raises(ValueError):
        compute_metrics([set()], [], ["a"])
