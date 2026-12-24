from src.evaluation import yz_degerlendirme as yz


def test_report_and_readme_match_csv():
    rows = yz.load()
    assert yz.MD_PATH.read_text(encoding="utf-8") == yz.render(rows)
    assert yz.readme_block(rows) in yz.README_PATH.read_text(encoding="utf-8")


def test_human_evaluation_file_is_still_empty():
    path = yz.CSV_PATH.parent / "08_insan_degerlendirme_25.csv"
    import csv

    with path.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter=";"))
    assert all(not r[c] for r in rows for c in ("dogru_mu", "nota_dayaniyor_mu", "uydurma_madde_no_var_mi"))
