"""Yapay zekâ destekli açıklama değerlendirmesi: CSV'deki kararlardan rapor ve README özeti üretir.

Kararlar bu kodda verilmez; yalnızca dosyadaki kararlar sayılır.

    python -m src.evaluation.yz_degerlendirme
"""
from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Any

from src.utils import utf8_stdout

ROOT = Path(__file__).resolve().parents[2]
CSV_PATH = ROOT / "docs" / "degerlendirme" / "08_yapay_zeka_destekli_degerlendirme_25.csv"
MD_PATH = CSV_PATH.parent / "08_yapay_zeka_destekli_degerlendirme.md"
README_PATH = ROOT / "README.md"
BEGIN = "<!-- EVAL-YZ:BEGIN (otomatik üretilir: python -m src.evaluation.yz_degerlendirme) -->"
END = "<!-- EVAL-YZ:END -->"

CRITERIA = (
    ("yz_dogru_mu", "Doğru", "Açıklama maddeyi doğru anlatıyor ve öneri zayıf tarafın aleyhine değil."),
    ("yz_nota_dayaniyor_mu", "Nota dayanıyor", "Öne sürülen hukuki kural, modele verilen notlarda yer alıyor."),
    ("yz_uydurma_madde_no_var_mi", "Uydurma madde no", "Atıf yapılan kanun maddesi ne notlarda ne de sözleşme maddesinde geçiyor."),
)


def load(path: Path = CSV_PATH) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter=";"))
    for row in rows:
        for column in [c for c, _, _ in CRITERIA] + ["yz_sinirda", "denetci_uyardi_mi"]:
            if row[column] not in ("evet", "hayır"):
                raise ValueError(f"{row['no']}. satır: {column} 'evet'/'hayır' olmalı, {row[column]!r}")
    return rows


def _yes(rows: list[dict[str, str]], column: str) -> int:
    return sum(r[column] == "evet" for r in rows)


def summarize(rows: list[dict[str, str]]) -> dict[str, Any]:
    groups = {
        "doğru": [r for r in rows if r["yz_dogru_mu"] == "evet"],
        "yanlış": [r for r in rows if r["yz_dogru_mu"] == "hayır"],
    }
    return {
        "n": len(rows),
        "counts": {column: _yes(rows, column) for column, _, _ in CRITERIA},
        "borderline": _yes(rows, "yz_sinirda"),
        "approved": sum(r["ogrenci_kontrolu"] == "onayladı" for r in rows),
        "evaluators": sorted({r["degerlendiren"] for r in rows}),
        "critic": {
            name: {
                "n": len(group),
                "warned": _yes(group, "denetci_uyardi_mi"),
                "level": sum("kademe fark" in r["denetci_uyarisi"] for r in group),
                "number": sum("geçmeyen sayı" in r["denetci_uyarisi"] for r in group),
            }
            for name, group in groups.items()
        },
    }


def _summary_table(s: dict[str, Any]) -> list[str]:
    lines = [f"| Ölçüt | Evet ({s['n']} açıklamada) |", "|---|---|"]
    lines += [f"| {label} | {s['counts'][column]} |" for column, label, _ in CRITERIA]
    return lines


def _critic_table(s: dict[str, Any]) -> list[str]:
    lines = ["| Açıklama | Sayı | Denetçi uyardı | Seviye farkı uyarısı | Metinde olmayan sayı uyarısı |",
             "|---|---|---|---|---|"]
    lines += [f"| {name} | {c['n']} | {c['warned']} | {c['level']} | {c['number']} |"
              for name, c in s["critic"].items()]
    return lines


def _cell(text: str) -> str:
    return re.sub(r"\s+", " ", text).replace("|", "\\|").strip()


def render(rows: list[dict[str, str]]) -> str:
    s = summarize(rows)
    lines = [
        "# Yapay zekâ destekli değerlendirme (25 LLM açıklaması)", "",
        f"Kaynak: `{CSV_PATH.name}`. Bu dosyadaki sayılar `python -m src.evaluation.yz_degerlendirme` ile "
        "CSV'den hesaplanır.", "",
        "> **Bağımsız insan değerlendirmesi değildir.** Kararları yapay zekâ verdi "
        f"({', '.join(s['evaluators'])}); öğrenci kararları gerekçeleriyle birlikte görüp onayladı "
        f"({s['approved']}/{s['n']}). Onay, yapay zekânın kararı görüldükten sonra verildiği için kör "
        "değildir; değerlendiriciler arası uyum ölçülmemiştir.", "",
        "`08_insan_degerlendirme_25.csv` **doldurulmadı**; insan değerlendirmesi sütunları boştur.", "",
        "Açıklamalar `qwen3:4b` ile üretilen dev açıklamalarından tohum 42 ile seçilen örneklemdir; "
        "sonuç başka modellere veya sözleşmelere genellenemez.", "",
        "## Ölçütler", "",
    ]
    lines += [f"- **{label}** (`{column}`): {question}" for column, label, question in CRITERIA]
    lines += ["", "## Sonuç", ""] + _summary_table(s)
    lines += ["", f"Sınırda işaretlenen karar (`yz_sinirda`): {s['borderline']}.", "",
              "## Denetçi uyarıları", ""] + _critic_table(s)
    lines += ["", "Bir açıklamada iki uyarı birlikte bulunabilir.", "",
              "## 25 karar", "",
              "| No | Dosya | Madde | Kategori | Doğru | Nota dayanıyor | Uydurma no | Sınırda | Denetçi uyardı | Gerekçe |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    columns = ["no", "dosya", "madde", "kategori"] + [c for c, _, _ in CRITERIA] + [
        "yz_sinirda", "denetci_uyardi_mi", "yz_gerekce"]
    lines += ["| " + " | ".join(_cell(r[c]) for c in columns) + " |" for r in rows]
    return "\n".join(lines) + "\n"


def readme_block(rows: list[dict[str, str]]) -> str:
    s = summarize(rows)
    lines = [
        BEGIN, "",
        f"LLM açıklamalarından {s['n']} tanesini yapay zekâ ({', '.join(s['evaluators'])}) değerlendirdi; "
        "öğrenci kararları gerekçeleriyle görüp onayladı. **Bağımsız insan değerlendirmesi değildir**; "
        "`08_insan_degerlendirme_25.csv` doldurulmadı.", "",
    ]
    lines += _summary_table(s) + [""] + _critic_table(s)
    lines += ["", f"Ayrıntı ve 25 karar: [{MD_PATH.name}](docs/degerlendirme/{MD_PATH.name}).", "", END]
    return "\n".join(lines)


def main() -> int:
    utf8_stdout()
    rows = load()
    MD_PATH.write_text(render(rows), encoding="utf-8")
    text = README_PATH.read_text(encoding="utf-8")
    start, end = text.index(BEGIN), text.index(END) + len(END)
    README_PATH.write_text(text[:start] + readme_block(rows) + text[end:], encoding="utf-8")
    print(summarize(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
