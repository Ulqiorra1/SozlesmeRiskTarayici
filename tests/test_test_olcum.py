import json

from src.evaluation import test_olcum as t


def test_report_matches_recorded_numbers():
    rep = json.loads((t.OUT / "10_test_olcum.json").read_text(encoding="utf-8"))
    dev = json.loads(t.DEV_JSON.read_text(encoding="utf-8"))
    assert (t.OUT / "10_test_olcum.md").read_text(encoding="utf-8") == t.render(rep, dev)
    for mode, listed in rep["errors"].items():
        micro = rep["result"]["modes"][mode]["micro"]
        assert (len(listed["fp"]), len(listed["fn"])) == (micro["fp"], micro["fn"])
