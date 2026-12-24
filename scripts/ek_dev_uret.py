# scripts/ek_dev_uret.py
"""Ek SENTETİK dev sözleşmelerini ve gold satırlarını `data/labels/ek_dev_kaynak.csv` dosyasından üretir.

Kaynak CSV (id, dosya, cümle, kategori, tür, gerekçe) etiketlerin TEK kaynağıdır. Bu betik:
  1. her dosya için `data/contracts/ek_dev_*_sentetik.txt` yazar (her cümle ayrı bir "MADDE n – HÜKÜM"),
  2. bölücüyle maddelere ayırıp (yalnızca madde numarası ve metin önekini almak için) gold satırlarını
     `data/labels/gold_labels.csv` dosyasına EKLER.

Güvenlik: `gold_labels.csv`'deki mevcut satırlar asla değiştirilmez; bu dosyalar için satır zaten varsa
hiçbir şey yazılmaz. Etiketler cümleden değil kaynak CSV'den gelir (sistemin tahmini etiketlere karışmaz).

Bu örnekler SENTETİKTİR: cümleleri ve ilk etiketleri yapay zekâ önerdi, öğrenci gözden geçirip onayladı.
Bağımsız etiketleme DEĞİLDİR. Hocanın değerlendirmesindeki 5 cümle (tür "H") aynen alınmıştır.

Kullanım:  python scripts/ek_dev_uret.py
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import config  # noqa: E402
from src.utils import norm  # noqa: E402
from src.workflow.cleaner import clean_text  # noqa: E402
from src.workflow.reader import read_document  # noqa: E402
from src.workflow.segmenter import segment  # noqa: E402

KAYNAK = config.DATA_DIR / "labels" / "ek_dev_kaynak.csv"
BASLIK = {
    "ek_dev_kira_sentetik.txt": "KONUT KİRA SÖZLEŞMESİ",
    "ek_dev_is_sentetik.txt": "İŞ SÖZLEŞMESİ",
    "ek_dev_abonelik_sentetik.txt": "ABONELİK SÖZLEŞMESİ",
}
NOT = "(SENTETİK DEĞERLENDİRME ÖRNEĞİ: gerçek bir sözleşme değildir.)"


def read_source(path: Path = KAYNAK) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def write_contract(file_name: str, sentences: list[str], out_dir: Path) -> Path:
    lines = [BASLIK[file_name], NOT, ""]
    for i, s in enumerate(sentences, start=1):
        lines += [f"MADDE {i} – HÜKÜM", s, ""]
    path = out_dir / file_name
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def gold_rows(file_name: str, path: Path, source: list[dict[str, str]]) -> list[dict[str, object]]:
    raw, spans = read_document(path)
    clauses = segment(*clean_text(raw, spans))
    labelled = {norm(r["sentence"], lower=True): r["kategori"] for r in source}
    rows, used = [], set()
    for clause in clauses:
        text = norm(clause.text, lower=True)
        hits = [s for s in labelled if s in text]
        if len(hits) > 1:
            raise SystemExit(f"{file_name}: bir madde birden çok kaynak cümlesi içeriyor: {clause.number}")
        used.update(hits)
        cat = labelled[hits[0]] if hits else ""
        row: dict[str, object] = {"file_name": file_name, "clause_number": clause.number or "",
                                  "clause_text_prefix": norm(clause.text)[:60]}
        for c in config.CATEGORIES:
            row[c] = int(c == cat)
        rows.append(row)
    missing = set(labelled) - used
    if missing:
        raise SystemExit(f"{file_name}: kaynak cümleleri maddelerde bulunamadı: {sorted(missing)[:2]}")
    return rows


def main() -> int:
    source = read_source()
    existing = config.LABELS_PATH.read_text(encoding="utf-8")
    # Sütun sırası MEVCUT dosyanın başlığından alınır (config.CATEGORIES sırasından farklı olabilir)
    fields = next(csv.reader(existing.splitlines()))
    if set(fields) != {"file_name", "clause_number", "clause_text_prefix", *config.CATEGORIES}:
        raise SystemExit(f"gold_labels.csv başlığı beklenen sütunlara uymuyor: {fields}")
    new_rows: list[dict[str, object]] = []
    for file_name in BASLIK:
        sentences = [r["sentence"] for r in source if r["file_name"] == file_name]
        path = write_contract(file_name, sentences, config.CONTRACTS_DIR)
        if f"\n{file_name}," in "\n" + existing:
            print(f"{file_name}: gold satırları zaten var, dokunulmadı")
            continue
        new_rows += gold_rows(file_name, path, [r for r in source if r["file_name"] == file_name])
        print(f"{file_name}: {len(sentences)} cümle yazıldı")
    if new_rows:
        with config.LABELS_PATH.open("a", encoding="utf-8", newline="") as fh:
            csv.DictWriter(fh, fieldnames=fields).writerows(new_rows)
        print(f"gold_labels.csv'ye {len(new_rows)} satır eklendi (mevcut satırlara dokunulmadı)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
