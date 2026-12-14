# tests/test_segmenter.py
"""Maddelere bölme testleri."""
from __future__ import annotations

from src.workflow.cleaner import clean_text
from src.workflow.segmenter import segment, split_sentences


def numbers(text: str) -> list[str | None]:
    return [c.number for c in segment(text)]


def test_madde_dash_headings():
    text = "MADDE 1 – TARAFLAR\nAli ve Veli arasında.\nMADDE 2 – FESİH\nKiracı fesheder.\n"
    clauses = segment(text)
    assert [c.number for c in clauses] == ["Madde 1", "Madde 2"]
    assert clauses[1].title == "FESİH"


def test_madde_colon_with_letter_subclauses():
    text = ("Madde 1: Konu\nBu bir abonelik sözleşmesidir.\nMadde 2: Fesih\n"
            "a) Şirket dilediği zaman fesheder.\nb) Abone 30 gün önceden bildirir.\n")
    assert numbers(text) == ["Madde 1", "Madde 2 a)", "Madde 2 b)"]


def test_number_then_madde_style():
    text = "1. MADDE – KONU\nHizmetin konusu budur.\n2. MADDE – FESİH\nÜye dilediği zaman fesheder.\n"
    assert numbers(text) == ["Madde 1", "Madde 2"]


def test_numbered_with_subclauses():
    text = ("1. TARAFLAR\nTaraflar arasında yapılmıştır.\n2. SÜRE\n2.1 Süre bir yıldır.\n"
            "2.2 Süre sonunda sona erer.\n3. FESİH\nKiracı fesheder.\n")
    clauses = segment(text)
    assert [c.number for c in clauses] == ["1", "2.1", "2.2", "3"]
    assert clauses[1].title == "SÜRE"


def test_line_starting_with_amount_is_not_heading():
    text = ("1. TARAFLAR\nTaraflar arasında yapılmıştır.\n2. BEDEL\nAylık kira bedeli\n"
            "25.000 TL olarak ödenir.\n30 (otuz) gün içinde ödenir.\n3. FESİH\nKiracı fesheder.\n")
    assert numbers(text) == ["1", "2", "3"]


def test_wrapped_line_starting_with_bare_number_is_not_heading():
    text = ("1. TARAFLAR\nKiraya veren, Çınar Sokak No:\n3 Daire: 4 adresinde oturur.\n2. KİRALANAN\nKonut kiralanmıştır.\n"
            "3. SÜRE\nSüre bir yıldır ve uzayabilir.\n")
    clauses = segment(text)
    assert [c.number for c in clauses] == ["1", "2", "3"]
    assert clauses[2].title == "SÜRE"


def test_uppercase_title_headings():
    text = "FESİH\nKiraya veren fesheder ve bunu bildirir.\nCEZAİ ŞART\nKiracı ceza öder ve bunu kabul eder.\n"
    clauses = segment(text)
    assert [c.title for c in clauses] == ["FESİH", "CEZAİ ŞART"]


def test_paragraph_fallback():
    text = "Birinci paragraf yeterince uzundur.\n\nİkinci paragraf da yeterince uzundur."
    assert len(segment(text)) == 2


def test_abbreviations_do_not_split():
    text = "Bu hüküm TBK m. 179 vb. maddelere tabidir. İkinci cümle buradadır."
    bounds = split_sentences(text, 0, len(text))
    assert len(bounds) == 2
    assert text[bounds[0][0]:bounds[0][1]].endswith("tabidir.")


def test_long_paragraph_is_split():
    sentence = "Kiracı kiralananı özenle kullanır ve komşulara saygı gösterir. "
    text = sentence * 40
    clauses = segment(text)
    assert len(clauses) > 1
    assert all(len(c.text) <= 1200 for c in clauses)


def test_short_fragments_are_merged_and_offsets_valid():
    text = "MADDE 1 – A\nKısa.\nMADDE 2 – B\nYeterince uzun bir madde metni burada.\n"
    for c in segment(text):
        assert text[c.start:c.end] == c.text
        assert len(c.text.strip()) >= 15


def test_page_numbers_assigned_after_cleaning():
    pages = ["ÜST BİLGİ\nMADDE 1 – A\nBirinci madde metni uzun.\nSayfa 1",
             "ÜST BİLGİ\nMADDE 2 – B\nİkinci madde metni uzun.\nSayfa 2",
             "ÜST BİLGİ\nMADDE 3 – C\nÜçüncü madde metni uzun.\nSayfa 3"]
    raw = "\n\n".join(pages)
    spans, pos = [], 0
    for p in pages:
        spans.append((pos, pos + len(p)))
        pos += len(p) + 2
    cleaned, new_spans = clean_text(raw, spans)
    assert "ÜST BİLGİ" not in cleaned and "Sayfa" not in cleaned
    clauses = segment(cleaned, new_spans)
    assert [c.page for c in clauses] == [1, 2, 3]
