# src/workflow/segmenter.py
"""Sözleşme metnini maddelere (Clause) bölen modül.

Algoritma (öncelik sırasıyla):
1. "MADDE 5 –", "Madde 5:", "Madde-5", "5. MADDE" kalıpları → ana maddeler.
   Ana maddelerin içindeki "5.1", "a)", "(a)" satırları alt madde olarak ayrılır.
2. Bulunamazsa numaralı başlıklar ("5.", "5.1", "5)", "I.", "II-").
3. O da yoksa büyük harfli başlık satırları ("FESİH", "CEZAİ ŞART").
4. Hiçbiri yoksa paragraflar.
Ardından 1200 karakterden uzun parçalar cümle sınırlarından bölünür ve
15 karakterden kısa parçalar komşu parçayla birleştirilir.
"""
from __future__ import annotations

import bisect
import re
from dataclasses import dataclass

from config import MAX_PARAGRAPH_CHARS, MIN_CLAUSE_CHARS
from src.models import Clause

UPPER = "A-ZÇĞİÖŞÜÂÎÛ"
LOWER = "a-zçğıöşüâîû"

MADDE_RE = re.compile(
    rf"^[ \t]*(?:(?:MADDE|Madde|madde)[ \t]*[-–]?[ \t]*(?P<n1>\d+)(?![.\d]*\d)"
    rf"|(?P<n2>\d+)[ \t]*[.)]?[ \t]*(?:MADDE|Madde))[ \t]*[-–:.)]?[ \t]*(?P<rest>[^\n]*)$",
    re.MULTILINE,
)
NUMBERED_RE = re.compile(
    rf"^[ \t]*(?P<num>\d{{1,3}}(?:\.\d{{1,3}}){{0,3}})(?:[.)]|(?=\.\d)|(?=[ \t]))[ \t]+(?P<rest>\S[^\n]*)$",
    re.MULTILINE,
)
ROMAN_RE = re.compile(r"^[ \t]*(?P<num>[IVX]{1,5})[ \t]*[.\-–)][ \t]+(?P<rest>\S[^\n]*)$", re.MULTILINE)
LETTER_RE = re.compile(rf"^[ \t]*(?P<num>\(?[{LOWER}]\))[ \t]+(?P<rest>\S[^\n]*)$", re.MULTILINE)
SUBNUM_RE = re.compile(
    r"^[ \t]*(?P<num>\d{1,3}(?:\.\d{1,3}){1,3})[.)]?[ \t]+(?P<rest>\S[^\n]*)$", re.MULTILINE
)
UPPER_TITLE_RE = re.compile(rf"^[ \t]*(?P<rest>[{UPPER}][{UPPER} /,&'\-–]{{2,60}})[ \t]*$", re.MULTILINE)

ABBREVIATIONS = {
    "vb", "vs", "m", "s", "no", "md", "bkz", "örn", "dr", "av", "prof", "doç",
    "ltd", "şti", "sk", "cad", "mah", "apt", "tel", "yy", "vd", "a.ş", "t.c", "nm",
}
SENTENCE_BOUNDARY = re.compile(rf"[.;](?=\s+[\"'(]?[{UPPER}0-9])")


@dataclass
class _Segment:
    start: int
    end: int
    number: str | None
    title: str | None
    head_only: bool = False


def _title_from_rest(rest: str) -> str | None:
    """Başlık satırının sayıdan sonraki kısmından madde başlığını çıkarır."""
    rest = rest.strip().strip("-–:").strip()
    if not rest:
        return None
    if len(rest) <= 60 and not rest.endswith((".", ";", ",")):
        return rest
    # "FESİH: Kiracı ..." gibi satır içi büyük harfli başlık
    m = re.match(rf"^([{UPPER}][{UPPER} /&'\-]{{2,40}})\s*[:–-]", rest)
    if m:
        return m.group(1).strip()
    return None


def _line_end(text: str, pos: int) -> int:
    idx = text.find("\n", pos)
    return len(text) if idx == -1 else idx


def _split_by_headings(
    text: str, start: int, end: int, matches: list[tuple[int, str | None, str | None]]
) -> list[_Segment]:
    """Başlık konumlarına göre [start, end) aralığını parçalara ayırır."""
    segs: list[_Segment] = []
    if not matches:
        return [_Segment(start, end, None, None)]
    if matches[0][0] > start and text[start:matches[0][0]].strip():
        segs.append(_Segment(start, matches[0][0], None, None))
    for i, (pos, number, title) in enumerate(matches):
        seg_end = matches[i + 1][0] if i + 1 < len(matches) else end
        segs.append(_Segment(pos, seg_end, number, title))
    return segs


def _find_madde(text: str) -> list[tuple[int, str | None, str | None]]:
    out = []
    for m in MADDE_RE.finditer(text):
        num = m.group("n1") or m.group("n2")
        out.append((m.start() + len(m.group(0)) - len(m.group(0).lstrip()), f"Madde {num}", _title_from_rest(m.group("rest"))))
    return out


def _find_numbered(text: str, start: int, end: int, regex: re.Pattern) -> list[tuple[int, str | None, str | None]]:
    out = []
    for m in regex.finditer(text, start, end):
        num = m.group("num")
        out.append((m.start("num") if "(" not in num else m.start("num"), num.rstrip("."), _title_from_rest(m.group("rest"))))
    return out


def _numbered_candidates(text: str) -> list[tuple[int, str | None, str | None]]:
    """Numaralı başlık adayları.

    Belgede noktalı/parantezli başlıklar ("3.", "3)") veya alt numaralar ("3.1")
    çoğunluktaysa, noktasız tek sayıyla başlayan satırlar ("3 Daire: 4 …" gibi
    PDF satır kaydırması artıkları) başlık sayılmaz.
    """
    found = []
    for m in NUMBERED_RE.finditer(text):
        num = m.group("num")
        after = text[m.end("num"):m.end("num") + 1]
        explicit = after in (".", ")") or "." in num
        found.append((m.start("num"), num.rstrip("."), _title_from_rest(m.group("rest")), explicit))
    if sum(1 for f in found if f[3]) >= 2:
        found = [f for f in found if f[3]]
    return [(pos, num, title) for pos, num, title, _ in found]


def _num_parts(num: str) -> list[int] | None:
    try:
        return [int(x) for x in num.split(".")]
    except ValueError:
        return None


def _filter_sequential(
    matches: list[tuple[int, str | None, str | None]], parent: int | None = None
) -> list[tuple[int, str | None, str | None]]:
    """Numaralı başlıkları sıra tutarlılığına göre süzer.

    PDF satır kaydırması nedeniyle satır başına düşen "25.000 TL" veya
    "30 (otuz) gün" gibi ifadelerin başlık sanılmasını engeller. Kabul edilen:
    bir sonraki ana numara (k+1), mevcut ana numaranın bir sonraki alt numarası
    (k.x+1) veya bir sonraki ana numaranın ilk alt numarası ((k+1).1).
    """
    kept: list[tuple[int, str | None, str | None]] = []
    top = parent if parent is not None else 0
    sub = 0
    for pos, num, title in matches:
        parts = _num_parts(num or "")
        if not parts:
            continue
        ok = False
        if len(parts) == 1 and parent is None:
            ok = parts[0] == top + 1 or (top == 0 and parts[0] <= 3)
            if ok:
                top, sub = parts[0], 0
        elif len(parts) >= 2:
            if parts[0] == top and parts[1] in (sub, sub + 1) and (len(parts) > 2 or parts[1] == sub + 1):
                ok = True
                sub = parts[1] if len(parts) == 2 else sub
            elif parent is None and parts[0] == top + 1 and parts[1] == 1:
                ok = True
                top, sub = parts[0], 1
        if ok:
            kept.append((pos, num, title))
    return kept


def _inherit_titles(
    matches: list[tuple[int, str | None, str | None]]
) -> list[tuple[int, str | None, str | None]]:
    """Alt numaralı başlıklar (3.1, 3.2) üst başlığın ("3. SÜRE") başlığını devralır."""
    out = []
    parent_title: str | None = None
    for pos, num, title in matches:
        if num and "." not in num:
            parent_title = title
            out.append((pos, num, title))
        else:
            out.append((pos, num, parent_title))
    return out


def _split_sub_clauses(text: str, seg: _Segment) -> list[_Segment]:
    """Bir ana maddeyi alt maddelerine (5.1, a), (a)) böler."""
    body_start = _line_end(text, seg.start) + 1
    if body_start >= seg.end:
        return [seg]
    parent_num = re.sub(r"\D", "", seg.number or "")
    subs = _find_numbered(text, body_start, seg.end, SUBNUM_RE)
    if parent_num:
        subs = _filter_sequential(subs, parent=int(parent_num))
    if len(subs) < 2:
        subs = _find_numbered(text, body_start, seg.end, LETTER_RE)
        subs = [(p, f"{seg.number} {n}" if seg.number else n, seg.title) for p, n, _ in subs]
    else:
        subs = [(p, n, seg.title) for p, n, _ in subs]
    if len(subs) < 2:
        return [seg]
    parts = _split_by_headings(text, seg.start, seg.end, subs)
    head = parts[0]
    if head.number is None:  # başlık + giriş metni
        head.number, head.title = seg.number, seg.title
    return parts


def _paragraph_segments(text: str) -> list[_Segment]:
    """Metni boş satırlara (yoksa satırlara) göre paragraflara böler."""
    separator = re.compile(r"\n\s*\n") if re.search(r"\n\s*\n", text) else re.compile(r"\n")
    segs: list[_Segment] = []
    pos = 0
    for m in separator.finditer(text):
        if text[pos:m.start()].strip():
            segs.append(_Segment(pos, m.start(), None, None))
        pos = m.end()
    if text[pos:].strip():
        segs.append(_Segment(pos, len(text), None, None))
    return segs


def _is_abbreviation(text: str, dot_pos: int) -> bool:
    """Noktadan önceki kelime bir kısaltma mı?"""
    m = re.search(rf"([{UPPER}{LOWER}.]+)$", text[max(0, dot_pos - 12):dot_pos])
    if not m:
        return False
    token = m.group(1).lower().strip(".")
    if token in ABBREVIATIONS:
        return True
    return len(token) == 1  # baş harf (A. Yılmaz)


def split_sentences(text: str, start: int, end: int) -> list[tuple[int, int]]:
    """[start, end) aralığını cümle sınırlarından böler (kısaltmalarda bölmez)."""
    bounds: list[tuple[int, int]] = []
    pos = start
    for m in SENTENCE_BOUNDARY.finditer(text, start, end):
        if text[m.start()] == "." and _is_abbreviation(text, m.start()):
            continue
        bounds.append((pos, m.end()))
        pos = m.end()
    if pos < end:
        bounds.append((pos, end))
    return bounds


_CLAUSE_SENTENCE_END = re.compile(r"[.;!?](?=\s|$)|\n")


def sentence_spans(text: str) -> list[tuple[int, int]]:
    """Madde metnini cümle aralıklarına böler (risk taramasında "aynı cümle" koşulu için).

    `split_sentences`'ten farkı: noktalı virgül ve satır sonu da sınırdır ve sonraki
    harfin büyük olması gerekmez ("…feshedebilir; taraflardan her biri…" iki cümledir).
    Kısaltmalardaki noktalar ("m. 179", "A. Yılmaz") sınır sayılmaz. Her aralık,
    sonundaki noktalama işaretini de kapsar.
    """
    spans: list[tuple[int, int]] = []
    pos = 0
    for m in _CLAUSE_SENTENCE_END.finditer(text):
        if text[m.start()] == "." and _is_abbreviation(text, m.start()):
            continue
        if text[pos:m.end()].strip():
            spans.append((pos, m.end()))
        pos = m.end()
    if text[pos:].strip() or not spans:
        spans.append((pos, len(text)))
    return spans


def _split_long(text: str, seg: _Segment, limit: int) -> list[_Segment]:
    """Uzun parçaları cümle gruplarına ayırır (her grup ≤ limit)."""
    if seg.end - seg.start <= limit:
        return [seg]
    sentences = split_sentences(text, seg.start, seg.end)
    groups: list[tuple[int, int]] = []
    cur_s, cur_e = sentences[0]
    for s, e in sentences[1:]:
        if e - cur_s > limit:
            groups.append((cur_s, cur_e))
            cur_s = s
        cur_e = e
    groups.append((cur_s, cur_e))
    if len(groups) == 1:
        return [seg]
    out = []
    for i, (s, e) in enumerate(groups, start=1):
        number = f"{seg.number} ({i})" if seg.number else None
        out.append(_Segment(s, e, number, seg.title))
    return out


def _merge_short(text: str, segs: list[_Segment], min_chars: int) -> list[_Segment]:
    """Kısa parçaları komşularıyla birleştirir.

    Yalnızca başlıktan oluşan parçalar sonraki parçaya, diğer kısa parçalar
    bir öncekine eklenir.
    """
    out: list[_Segment] = []
    pending_head: _Segment | None = None
    for seg in segs:
        content = text[seg.start:seg.end].strip()
        if pending_head is not None:
            seg = _Segment(pending_head.start, seg.end, seg.number or pending_head.number,
                           seg.title or pending_head.title)
            pending_head = None
            content = text[seg.start:seg.end].strip()
        if len(content) < min_chars:
            if seg.number is not None or not out:
                pending_head = seg
            else:
                out[-1].end = seg.end
            continue
        # Başlık satırından ibaret parça (ör. "MADDE 5 – FESİH")
        body = text[_line_end(text, seg.start):seg.end].strip()
        if (
            seg.number is not None
            and not body
            and len(content) < 80
            and not content.endswith((".", ";", ":", ",", ")"))
        ):
            pending_head = seg
            continue
        out.append(seg)
    if pending_head is not None:
        if out:
            out[-1].end = pending_head.end
        else:
            out.append(pending_head)
    return out


def _trim(text: str, seg: _Segment) -> _Segment:
    """Parçanın başındaki/sonundaki boşlukları konumlardan çıkarır."""
    s, e = seg.start, seg.end
    while s < e and text[s].isspace():
        s += 1
    while e > s and text[e - 1].isspace():
        e -= 1
    return _Segment(s, e, seg.number, seg.title)


def _page_of(pos: int, page_starts: list[int]) -> int | None:
    if not page_starts:
        return None
    return bisect.bisect_right(page_starts, pos)


def segment(
    text: str,
    page_spans: list[tuple[int, int]] | None = None,
    max_chars: int = MAX_PARAGRAPH_CHARS,
    min_chars: int = MIN_CLAUSE_CHARS,
) -> list[Clause]:
    """Metni maddelere böler ve `Clause` listesi döndürür."""
    if not text.strip():
        return []
    madde = _find_madde(text)
    if len(madde) >= 2:
        segs = []
        for seg in _split_by_headings(text, 0, len(text), madde):
            segs.extend(_split_sub_clauses(text, seg) if seg.number else [seg])
    else:
        numbered = _filter_sequential(_numbered_candidates(text))
        if len(numbered) < 2:
            numbered = _find_numbered(text, 0, len(text), ROMAN_RE)
        if len(numbered) >= 2:
            segs = _split_by_headings(text, 0, len(text), _inherit_titles(numbered))
        else:
            uppers = [(m.start("rest"), None, m.group("rest").strip())
                      for m in UPPER_TITLE_RE.finditer(text)]
            if len(uppers) >= 2:
                segs = _split_by_headings(text, 0, len(text), uppers)
            else:
                segs = _paragraph_segments(text)

    long_split: list[_Segment] = []
    for seg in segs:
        long_split.extend(_split_long(text, _trim(text, seg), max_chars))
    merged = _merge_short(text, [_trim(text, s) for s in long_split], min_chars)

    page_starts = [s for s, _ in page_spans] if page_spans and len(page_spans) > 1 else []
    clauses: list[Clause] = []
    for i, seg in enumerate(merged):
        seg = _trim(text, seg)
        clauses.append(
            Clause(
                id=i,
                number=seg.number,
                title=seg.title,
                text=text[seg.start:seg.end],
                start=seg.start,
                end=seg.end,
                page=_page_of(seg.start, page_starts),
            )
        )
    return clauses


if __name__ == "__main__":
    demo = (
        "KİRA SÖZLEŞMESİ\n\nMADDE 1 – TARAFLAR\nKiraya veren Ali, kiracı Veli.\n\n"
        "MADDE 2 – FESİH\n2.1 Kiraya veren dilediği zaman feshedebilir.\n"
        "2.2 Kiracı 30 gün önceden bildirimle feshedebilir.\n"
    )
    for c in segment(demo):
        print(c.number, "|", c.title, "|", c.text.replace("\n", " ")[:70])
