# src/workflow/cleaner.py
"""Metin temizleme ve Türkçe güvenli küçük harf dönüşümü.

Not: Tüm konumlar (start/end) temizlenmiş metne göredir. `tr_lower` metnin
uzunluğunu değiştirmez; bu sayede regex eşleşme konumları temizlenmiş metin
üzerinde birebir kullanılabilir.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter

# --------------------------------------------------------------------------
# Türkçe güvenli küçük harf
# --------------------------------------------------------------------------
_TR_LOWER_MAP = {ord("I"): "ı", ord("İ"): "i"}


def tr_lower(text: str) -> str:
    """Türkçe kurallarına göre küçük harfe çevirir (uzunluğu korur).

    Python'un `str.lower()` metodu "İ" harfini iki karaktere ("i̇") çevirir ve
    "I" harfini "i" yapar; bu fonksiyon "I→ı", "İ→i" dönüşümlerini doğru yapar.
    Tek karakterlik çıktı vermeyen diğer karakterler olduğu gibi bırakılır.
    """
    text = text.translate(_TR_LOWER_MAP)
    out: list[str] = []
    for ch in text:
        low = ch.lower()
        out.append(low if len(low) == 1 else ch)
    return "".join(out)


def tr_upper(text: str) -> str:
    """Türkçe kurallarına göre büyük harfe çevirir."""
    return text.replace("i", "İ").replace("ı", "I").upper()


# --------------------------------------------------------------------------
# Unicode ve noktalama standardizasyonu
# --------------------------------------------------------------------------
_QUOTE_MAP = str.maketrans(
    {
        "“": '"', "”": '"', "„": '"', "«": '"', "»": '"',
        "‘": "'", "’": "'", "‚": "'", "`": "'", "´": "'",
        "–": "–", "—": "–", "‐": "-", "‑": "-",
        " ": " ", " ": " ", " ": " ", "\t": " ",
        "­": "",  # yumuşak tire
    }
)

_PAGE_NUMBER_PATTERNS = [
    re.compile(r"^\s*\d{1,4}\s*$"),
    re.compile(r"^\s*-\s*\d{1,4}\s*-\s*$"),
    re.compile(r"^\s*(sayfa|page)\s*\d{1,4}(\s*(/|of|\'den|\'dan)\s*\d{1,4})?\s*$", re.IGNORECASE),
    re.compile(r"^\s*\d{1,4}\s*/\s*\d{1,4}\s*$"),
]

# Madde başlığı gibi görünen satırlar (önlerindeki satır sonu korunur)
_HEADING_START = re.compile(
    r"^\s*(madde\s*[-–]?\s*\d+|\d+(\.\d+)*[.)]?\s|\d+\.\s*madde|\(?[a-zçğıöşü]\)\s|"
    r"[IVXLC]+[.\-–]\s|[A-ZÇĞİÖŞÜ][A-ZÇĞİÖŞÜ\s/,&-]{3,}$)",
    re.IGNORECASE,
)


def normalize_unicode(text: str) -> str:
    """NFC normalizasyonu yapar, tırnak ve boşlukları standartlaştırır."""
    text = unicodedata.normalize("NFC", text)
    text = text.translate(_QUOTE_MAP)
    return text.replace("\r\n", "\n").replace("\r", "\n")


def is_page_number(line: str) -> bool:
    """Satırın yalnızca bir sayfa numarası olup olmadığını kontrol eder."""
    return any(p.match(line) for p in _PAGE_NUMBER_PATTERNS)


def find_repeated_lines(pages: list[str], min_pages: int = 3, max_len: int = 80) -> set[str]:
    """En az `min_pages` sayfada aynen tekrar eden kısa satırları bulur (üst/alt bilgi)."""
    if len(pages) < min_pages:
        return set()
    counter: Counter[str] = Counter()
    for page in pages:
        lines = {ln.strip() for ln in page.split("\n") if 0 < len(ln.strip()) <= max_len}
        counter.update(lines)
    return {line for line, count in counter.items() if count >= min_pages}


# Uzun ve noktalama ile bitmeyen satır, PDF'te kaydırılmış (devam eden) satır kabul edilir
WRAPPED_LINE_MIN = 60
_TERMINAL = (".", ":", ";", "!", "?")
_MADDE_LINE = re.compile(r"^\s*(madde\s*[-–]?\s*\d+|\d+\s*[.)]?\s*madde)", re.IGNORECASE)


def _is_heading(line: str) -> bool:
    return bool(_HEADING_START.match(line))


def join_broken_lines(text: str) -> str:
    """Satır sonu kopmalarını birleştirir.

    - Tireyle bölünmüş kelimeler birleştirilir (söz-\\nleşme → sözleşme).
    - Sonraki satır küçük harfle başlıyorsa veya önceki satır virgülle
      bitiyorsa satırlar boşlukla birleştirilir.
    - Önceki satır uzun (≥ 60 karakter) ve cümle sonu işaretiyle bitmiyorsa
      (PDF satır kaydırması) sonraki satır, "Madde N" başlığı değilse eklenir.
    - Madde başlıklarından önceki satır sonları korunur.
    """
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    lines = text.split("\n")
    merged: list[str] = []
    for line in lines:
        stripped = line.strip()
        if not merged:
            merged.append(stripped)
            continue
        prev = merged[-1]
        wrapped = len(prev) >= WRAPPED_LINE_MIN and not prev.endswith(_TERMINAL)
        if (
            stripped
            and prev
            and not _MADDE_LINE.match(stripped)
            and (wrapped or (not _is_heading(stripped) and (stripped[0].islower() or prev.endswith(","))))
        ):
            merged[-1] = prev + " " + stripped
        else:
            merged.append(stripped)
    return "\n".join(merged)


def collapse_whitespace(text: str) -> str:
    """Fazla boşlukları ve boş satırları sadeleştirir."""
    text = re.sub(r"[ ]{2,}", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def clean_page_lines(page: str, repeated: set[str]) -> str:
    """Tek bir sayfadaki sayfa numaralarını ve üst/alt bilgileri siler."""
    kept = [
        ln for ln in page.split("\n")
        if not is_page_number(ln) and ln.strip() not in repeated
    ]
    return "\n".join(kept)


# --------------------------------------------------------------------------
# OCR'a özgü düzeltmeler (yalnızca used_ocr=True iken uygulanır)
# --------------------------------------------------------------------------
_WORD_CHARS = "A-Za-zÇĞİÖŞÜçğıöşü0-9"

# "Madde" kelimesinin bozuk okunuşları: Madcle, Maclde, Madcie, Maddc, Mad de, MADCLE …
_OCR_MADDE = re.compile(
    r"(?<![A-Za-zÇĞİÖŞÜçğıöşü])([Mm])a(?:dcl|cld|dcI|cId|dc1|c1d|dci|cid|ddc|cl|ld|d\s?d)(?:e|c)(?![a-zçğıöşü])"
)
_OCR_MADDE_UPPER = re.compile(r"(?<![A-ZÇĞİÖŞÜ])MA(?:DCL|CLD|DCI|CID|DDC|CL|LD|D\s?D)(?:E|C)(?![A-ZÇĞİÖŞÜa-zçğıöşü])")
# "Madde l" / "MADDE |" → "Madde 1" (büyük I, Romen rakamı olabileceği için dokunulmaz)
_OCR_MADDE_ONE = re.compile(r"\b(Madde|MADDE|madde)\s+[l|](?=$|[\s.:\-–)])", re.MULTILINE)
# Rakam içeren sayı belirteçlerinde l / I / | → 1, O / o → 0 (ör. "l0.0O0" → "10.000")
_OCR_NUMBER_TOKEN = re.compile(
    rf"(?<![{_WORD_CHARS}])(?=[0-9lI|Oo.,]*[0-9])[0-9lI|Oo]+(?:[.,][0-9lI|Oo]+)*(?![{_WORD_CHARS}])"
)
_OCR_DIGIT_MAP = str.maketrans({"l": "1", "I": "1", "|": "1", "O": "0", "o": "0"})
# "25. 000 TL" → "25.000 TL" (binlik ayırıcıdan sonra kopan boşluk)
_OCR_THOUSANDS = re.compile(r"(\d)([.,]) (\d{3})(?!\d)")
# "25.000T L", "25.000 T L", "25.000TL", "25.000 TI" → "25.000 TL"
_OCR_TL = re.compile(r"(\d)\s*T\s?[LIl1](?![A-Za-zÇĞİÖŞÜçğıöşü])")
# Tek başına kalan anlamsız simgeler (kenar gölgeleri, tarama lekeleri)
_OCR_LONE_SYMBOLS = re.compile(r"(?:(?<=\s)|^)[|¦~_^`°¬•·«»\\]+(?=\s|$)", re.MULTILINE)
# Satır başındaki tek küçük harf + boşluk + rakam ("i 3.2 Kiracı" → "3.2 Kiracı"); "a) " gibi bentlere dokunmaz
_OCR_LEADING_LETTER = re.compile(r"^[a-zçğıöşü] (?=\d)", re.MULTILINE)
# Satır sonunda kalan tek harf/simge (". ;", " |", " -" gibi) — noktalamadan sonra
_OCR_TRAILING_JUNK = re.compile(r"(?<=[.,;:!?)]) +[|;:,.\-–'\"]{1,2}$", re.MULTILINE)
# Tireli kopma: "söz-\nleşme", "söz¬\nleşme", "söz- \nleşme"
_OCR_HYPHEN_BREAK = re.compile(r"([a-zçğıöşü])[-¬]\s*\n\s*([a-zçğıöşü])")


def _fix_number_token(match: re.Match) -> str:
    token = match.group(0)
    return token.translate(_OCR_DIGIT_MAP)


def fix_ocr_errors(text: str) -> str:
    """OCR çıktısındaki tipik hataları düzeltir.

    - Satır sonu kopmaları (tireli bölünme, boşluklu tire, "¬")
    - "Madde" kelimesinin "Madcle" / "Maclde" / "MADCLE" gibi okunması
    - Sayı bağlamında "1" ile "l" / "I" / "|", "0" ile "O" karışması
    - "TL" öncesi ve binlik ayırıcı sonrası bozuk boşluklar ("25. 000 T L")
    - Tek başına kalan anlamsız karakterler ve yalnızca simgeden oluşan satırlar
    """
    text = _OCR_HYPHEN_BREAK.sub(r"\1\2", text)
    text = _OCR_MADDE.sub(lambda m: m.group(1) + "adde", text)
    text = _OCR_MADDE_UPPER.sub("MADDE", text)
    text = _OCR_MADDE_ONE.sub(r"\1 1", text)
    text = _OCR_NUMBER_TOKEN.sub(_fix_number_token, text)
    text = _OCR_THOUSANDS.sub(r"\1\2\3", text)
    text = _OCR_TL.sub(r"\1 TL", text)
    text = _OCR_LONE_SYMBOLS.sub("", text)
    text = _OCR_LEADING_LETTER.sub("", text)
    text = _OCR_TRAILING_JUNK.sub("", text)
    lines = []
    for line in text.split("\n"):
        stripped = line.strip()
        # yalnızca simge/noktalamadan oluşan veya tek karakterlik anlamsız satırlar atılır
        if stripped and not re.search(r"[A-Za-zÇĞİÖŞÜçğıöşü0-9]{2,}", stripped) and not re.fullmatch(r"\d", stripped):
            continue
        lines.append(re.sub(r"[ ]{2,}", " ", line).rstrip())
    return "\n".join(lines)


def clean_text(
    text: str, page_spans: list[tuple[int, int]] | None = None, ocr: bool = False
) -> tuple[str, list[tuple[int, int]]]:
    """Metni temizler ve temizlenmiş metindeki yeni sayfa aralıklarını döndürür.

    Args:
        text: Ham metin.
        page_spans: Sayfa aralıkları (yoksa tek sayfa).
        ocr: Metin OCR ile okunduysa True; OCR'a özgü düzeltmeler yalnızca bu durumda uygulanır.
    """
    if not page_spans:
        page_spans = [(0, len(text))]
    pages = [normalize_unicode(text[s:e]) for s, e in page_spans]
    if ocr:
        pages = [fix_ocr_errors(p) for p in pages]
    repeated = find_repeated_lines(pages)
    cleaned_pages = [
        collapse_whitespace(join_broken_lines(clean_page_lines(p, repeated))) for p in pages
    ]
    # Sayfa sınırında bölünmüş cümleleri birleştir: sonraki sayfa küçük harfle başlıyorsa
    parts: list[str] = []
    spans: list[tuple[int, int]] = []
    pos = 0
    for i, page in enumerate(cleaned_pages):
        sep = ""
        if i > 0:
            sep = " " if page[:1].islower() else "\n\n"
        parts.append(sep)
        pos += len(sep)
        spans.append((pos, pos + len(page)))
        parts.append(page)
        pos += len(page)
    return "".join(parts), spans


if __name__ == "__main__":
    sample = "İŞVEREN, söz-\nleşmeyi\nfeshedebilir.\n\nSayfa 1 / 3\n- 2 -\nMADDE 5 – FESİH"
    print(tr_lower("İŞVEREN IŞIK"))
    print(clean_text(sample)[0])
    print(fix_ocr_errors("Madcle l – CEZAİ ŞART\nKiracı l0.0O0 T L öder. |\ni 3.2 Ücret 25. 000TL'dir.\n~ |\nsöz-\nleşme"))
