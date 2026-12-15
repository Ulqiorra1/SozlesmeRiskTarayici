# src/evaluation/testset.py
"""Bağımsız test kümesi: yükleyici, doğrulayıcı ve etiketleme yardımcısı.

Klasör düzeni (`data/labels/test_set/`):

    <id>.txt      sözleşmenin düz metni (UTF-8)
    <id>.csv      o sözleşmenin etiketleri: start,end,category[,text][,note]
    photos/       (isteğe bağlı) aynı sözleşmenin telefon fotoğrafları: <id>.jpg  ya da  <id>__1.jpg, <id>__2.jpg
    README.md     etiketleme yönergesi

Etiket birimi PARAGRAF ya da CÜMLEdir; karakter aralığı (start, end) `.txt` dosyasının Python
dizgisi olarak okunmuş hâlindeki indekslerdir (0 tabanlı, `end` DAHİL DEĞİL: metin[start:end]).
CSV'de yalnızca RİSKLİ birimler listelenir; bir birim birden çok kategoriye girerse her kategori
için ayrı satır yazılır. Etiketlenmeyen metin "risk yok" demektir.

Bu modül ETİKET ÜRETMEZ. `add` komutu, etiketleyicinin verdiği alıntıyı metinde bulup aralığını
CSV'ye ekler (insan karar verir, araç yalnızca ofset sayar).

Kullanım:
    python -m src.evaluation.testset check                       # tüm dosyaları doğrula + özet
    python -m src.evaluation.testset add <id> <kategori> "tam alıntı"   # satır ekle
"""
from __future__ import annotations

import argparse
import csv
import logging
from dataclasses import dataclass, field
from pathlib import Path

import config
from src.utils import norm

logger = logging.getLogger(__name__)

CATS = config.CATEGORIES
FIELDS = ["start", "end", "category", "text", "note"]
PHOTO_EXTENSIONS = config.IMAGE_EXTENSIONS


class TestSetError(ValueError):
    """Test kümesi dosyası geçersiz (aralık metin dışında, bilinmeyen kategori, metin uyuşmazlığı…)."""

    __test__ = False  # pytest bu sınıfı test sınıfı sanmasın


@dataclass
class GoldSpan:
    """Tek bir etiketli birim: metin[start:end] ve ait olduğu kategoriler."""

    start: int
    end: int
    labels: set[str] = field(default_factory=set)

    @property
    def span(self) -> tuple[int, int]:
        return self.start, self.end


@dataclass
class TestDoc:
    """Bir test sözleşmesi: düz metin + etiketli birimler (+ varsa fotoğraflar)."""

    __test__ = False

    doc_id: str
    text: str
    spans: list[GoldSpan]
    photos: list[Path] = field(default_factory=list)

    def excerpt(self, span: GoldSpan, limit: int = 80) -> str:
        t = " ".join(self.text[span.start:span.end].split())
        return t if len(t) <= limit else t[: limit - 1] + "…"


def read_text(path: Path) -> str:
    """Düz metni okur (UTF-8; satır sonları \\n'e çevrilir). Ofsetler bu hâle göredir."""
    return Path(path).read_text(encoding="utf-8")


def _same_text(a: str, b: str) -> bool:
    return norm(a) == norm(b)


def load_labels(csv_path: Path, text: str) -> list[GoldSpan]:
    """Bir sözleşmenin CSV etiketlerini okur ve doğrular; (start, end) bazında birleştirir."""
    spans: dict[tuple[int, int], GoldSpan] = {}
    with Path(csv_path).open(encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        missing = {"start", "end", "category"} - set(reader.fieldnames or [])
        if missing:
            raise TestSetError(f"{csv_path.name}: eksik sütun(lar): {sorted(missing)}")
        for line_no, row in enumerate(reader, start=2):
            where = f"{csv_path.name} satır {line_no}"
            try:
                start, end = int(row["start"]), int(row["end"])
            except (TypeError, ValueError):
                raise TestSetError(f"{where}: start/end tam sayı olmalı") from None
            if not 0 <= start < end <= len(text):
                raise TestSetError(f"{where}: aralık ({start}, {end}) metnin dışında (uzunluk {len(text)})")
            cat = (row["category"] or "").strip()
            if cat not in CATS:
                raise TestSetError(f"{where}: bilinmeyen kategori '{cat}'. Geçerli: {', '.join(CATS)}")
            quoted = (row.get("text") or "").strip()
            if quoted and not _same_text(quoted, text[start:end]):
                raise TestSetError(
                    f"{where}: 'text' sütunu metin[{start}:{end}] ile uyuşmuyor. "
                    "Metin dosyası etiketlemeden sonra mı değişti? (ofsetler kaymış olabilir)"
                )
            spans.setdefault((start, end), GoldSpan(start, end)).labels.add(cat)
    return sorted(spans.values(), key=lambda s: (s.start, s.end))


def find_photos(doc_id: str, photos_dir: Path) -> list[Path]:
    """`<id>.jpg` ya da `<id>__1.jpg`, `<id>__2.jpg`… biçimindeki fotoğrafları doğal sırayla döndürür."""
    if not Path(photos_dir).is_dir():
        return []
    found = [
        p for p in Path(photos_dir).iterdir()
        if p.suffix.lower() in PHOTO_EXTENSIONS and (p.stem == doc_id or p.stem.startswith(f"{doc_id}__"))
    ]
    return sorted(found, key=lambda p: (len(p.stem), p.stem))


def load_test_set(directory: Path | str = config.TEST_SET_DIR) -> list[TestDoc]:
    """Klasördeki tüm `<id>.txt` + `<id>.csv` çiftlerini yükler. Etiketsiz sözleşme hata verir.

    `_` ile başlayan dosyalar (şablon) ve README yok sayılır. Klasör yoksa/boşsa boş liste döner.
    """
    directory = Path(directory)
    if not directory.is_dir():
        return []
    docs: list[TestDoc] = []
    for txt in sorted(directory.glob("*.txt")):
        if txt.name.startswith("_"):
            continue
        csv_path = txt.with_suffix(".csv")
        if not csv_path.exists():
            raise TestSetError(f"{txt.name} için etiket dosyası yok: {csv_path.name} "
                               "(risk içermeyen sözleşme ise yalnızca başlık satırlı boş bir CSV koyun)")
        text = read_text(txt)
        docs.append(TestDoc(txt.stem, text, load_labels(csv_path, text),
                            find_photos(txt.stem, directory / "photos")))
    orphans = [c.name for c in directory.glob("*.csv") if not c.name.startswith("_") and not c.with_suffix(".txt").exists()]
    if orphans:
        raise TestSetError(f"Metin dosyası olmayan etiket dosyaları: {orphans}")
    return docs


def support_by_category(docs: list[TestDoc]) -> dict[str, int]:
    """Kategori başına etiketli (pozitif) birim sayısı."""
    return {c: sum(1 for d in docs for s in d.spans if c in s.labels) for c in CATS}


def add_label(doc_id: str, category: str, quote: str, directory: Path = config.TEST_SET_DIR, note: str = "") -> tuple[int, int]:
    """`quote` metinde TAM BİR KEZ geçmelidir; aralığını hesaplayıp CSV'ye ekler."""
    if category not in CATS:
        raise TestSetError(f"Bilinmeyen kategori '{category}'. Geçerli: {', '.join(CATS)}")
    txt, csv_path = directory / f"{doc_id}.txt", directory / f"{doc_id}.csv"
    if not txt.exists():
        raise TestSetError(f"{txt} yok")
    text = read_text(txt)
    n = text.count(quote)
    if n != 1:
        raise TestSetError(f"Alıntı metinde {n} kez geçiyor; tam olarak 1 kez geçmeli (daha uzun/ayırt edici alıntı verin)")
    start = text.index(quote)
    new_file = not csv_path.exists()
    with csv_path.open("a", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        if new_file:
            writer.writeheader()
        writer.writerow({"start": start, "end": start + len(quote), "category": category,
                         "text": " ".join(quote.split()), "note": note})
    return start, start + len(quote)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Test kümesi doğrulama / etiket ekleme yardımcısı")
    parser.add_argument("--dir", type=Path, default=config.TEST_SET_DIR)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", help="Tüm dosyaları doğrula ve kategori başına destek sayısını yazdır")
    add = sub.add_parser("add", help="Metinden alıntı vererek etiket satırı ekle")
    add.add_argument("doc_id")
    add.add_argument("category", choices=CATS)
    add.add_argument("quote", help="Etiketlenecek paragraf/cümle (metinde tam bir kez geçmeli)")
    add.add_argument("--note", default="")
    args = parser.parse_args(argv)
    try:
        if args.cmd == "add":
            start, end = add_label(args.doc_id, args.category, args.quote, args.dir, args.note)
            print(f"Eklendi: {args.doc_id} [{start}:{end}] {args.category}")
            return 0
        docs = load_test_set(args.dir)
    except TestSetError as exc:
        print(f"HATA: {exc}")
        return 1
    if not docs:
        print(f"Test kümesinde sözleşme yok ({args.dir}). Yönerge: {args.dir / 'README.md'}")
        return 0
    for d in docs:
        print(f"{d.doc_id}: {len(d.text)} karakter, {len(d.spans)} etiketli birim, {len(d.photos)} fotoğraf")
    print("Destek (pozitif birim):", ", ".join(f"{c}={n}" for c, n in support_by_category(docs).items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
