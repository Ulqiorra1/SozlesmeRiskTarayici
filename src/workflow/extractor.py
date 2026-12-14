# src/workflow/extractor.py
"""Maddelerden tutar, süre, tarih ve yüzde bilgisi çıkaran modül."""
from __future__ import annotations

import re
from datetime import date

import config
from src.models import ExtractedValue
from src.workflow.cleaner import tr_lower

# --------------------------------------------------------------------------
# Yazıyla sayılar
# --------------------------------------------------------------------------
ONES = {
    "sıfır": 0, "bir": 1, "iki": 2, "üç": 3, "dört": 4, "beş": 5,
    "altı": 6, "yedi": 7, "sekiz": 8, "dokuz": 9,
}
TENS = {
    "on": 10, "yirmi": 20, "otuz": 30, "kırk": 40, "elli": 50,
    "altmış": 60, "yetmiş": 70, "seksen": 80, "doksan": 90,
}
MULTIPLIERS = {"yüz": 100, "bin": 1000, "milyon": 1_000_000}
NUMBER_WORDS = set(ONES) | set(TENS) | set(MULTIPLIERS)
_NUM_WORD_ALT = "|".join(sorted(NUMBER_WORDS, key=len, reverse=True))

MONTHS = {
    "ocak": 1, "şubat": 2, "mart": 3, "nisan": 4, "mayıs": 5, "haziran": 6,
    "temmuz": 7, "ağustos": 8, "eylül": 9, "ekim": 10, "kasım": 11, "aralık": 12,
}


def words_to_number_tr(text: str) -> int | None:
    """Yazıyla yazılmış Türkçe sayıyı (0–999.999.999) tamsayıya çevirir.

    Örnekler: "beş bin" → 5000, "on beş" → 15, "yüz yirmi üç" → 123,
    "bir milyon iki yüz bin" → 1200000. Tanınmayan kelime varsa None döner.
    """
    tokens = re.findall(rf"{_NUM_WORD_ALT}", tr_lower(text))
    joined = "".join(tokens)
    if not tokens or joined != re.sub(r"\s+", "", tr_lower(text)):
        return None
    total = 0
    current = 0
    for tok in tokens:
        if tok in ONES:
            current += ONES[tok]
        elif tok in TENS:
            current += TENS[tok]
        elif tok == "yüz":
            current = (current or 1) * 100
        elif tok == "bin":
            total += (current or 1) * 1000
            current = 0
        elif tok == "milyon":
            total += (current or 1) * 1_000_000
            current = 0
    return total + current


def parse_tr_number(raw: str) -> float | None:
    """Türk sayı biçimini çözer: binlik nokta, ondalık virgül ("150.000,00" → 150000.0)."""
    s = raw.strip().replace(" ", "")
    if not s:
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    elif s.count(".") >= 1:
        parts = s.split(".")
        if all(len(p) == 3 for p in parts[1:]):
            s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return None


# --------------------------------------------------------------------------
# Desenler (tr_lower edilmiş metne uygulanır)
# --------------------------------------------------------------------------
NUM = r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?"
# Yazıyla sayı: her sayı kelimesi tam kelime olmalı ("son" içindeki "on", "onay" içindeki "on" sayılmaz)
WORDNUM = rf"\b(?:(?:{_NUM_WORD_ALT})\b\s*)+"
CURRENCY = (
    r"(?:tl|türk\s+lirası|₺|try|usd|abd\s+doları|dolar|\$|eur|euro|avro|€"
    r"|gbp|ingiliz\s+sterlini|sterlin|£)"
)
CURRENCY_NORMALIZE = {
    "tl": "TL", "türk lirası": "TL", "₺": "TL", "try": "TL",
    "usd": "USD", "abd doları": "USD", "dolar": "USD", "$": "USD",
    "eur": "EUR", "euro": "EUR", "avro": "EUR", "€": "EUR",
    "gbp": "GBP", "ingiliz sterlini": "GBP", "sterlin": "GBP", "£": "GBP",
}

AMOUNT_RE = re.compile(
    rf"(?P<pre>₺|\$|€|£)\s?(?P<n1>{NUM})"
    rf"|(?P<n2>{NUM})\s?(?:\([^)]{{0,60}}\)\s?)?(?P<cur>{CURRENCY})(?![a-zçğıöşü])"
    rf"|(?P<w>{WORDNUM})(?P<cur2>türk\s+lirası|tl|dolar|euro|avro|sterlin)(?![a-zçğıöşü])"
)
MULTIPLIER_RE = re.compile(
    rf"(?P<n>\d+|{WORDNUM})\s*(?:\([^)]{{0,20}}\)\s*)?(?:aylık|yıllık|katı|misli)\s+"
    rf"(?P<what>kira|ücret|hizmet|abonelik|brüt|net|aidat)\w*(?:\s+bedel\w*|\s+ücret\w*)?"
)
DURATION_RE = re.compile(
    rf"(?P<n>(?<![\d.,])(?:{NUM})|{WORDNUM})\s*(?:\((?P<paren>[^)]{{1,25}})\)\s*)?"
    rf"(?P<unit>iş\s+günü|gün|hafta|ay|yıl|sene)(?![a-zçğıöşü])(?!\s*(?:lık|lik|luk|lük))"
)
DATE_NUM_RE = re.compile(r"(?<!\d)(?P<d>\d{1,2})[./-](?P<m>\d{1,2})[./-](?P<y>\d{4})(?!\d)")
DATE_TEXT_RE = re.compile(
    r"(?<!\d)(?P<d>\d{1,2})\s+(?P<m>" + "|".join(MONTHS) + r")\s+(?P<y>\d{4})"
)
PERCENT_RE = re.compile(rf"%\s?(?P<n>{NUM})|yüzde\s+(?P<n2>{NUM}|{WORDNUM})")

DAYS_PER_UNIT = {"gün": 1, "iş günü": 1, "hafta": 7, "ay": 30, "yıl": 365, "sene": 365}
# Ardışık süreler ("2 yıl 6 ay") büyükten küçüğe birim sırasıyla yazılmışsa tek süre olarak toplanır
UNIT_RANK = {"yıl": 4, "sene": 4, "ay": 3, "hafta": 2, "gün": 1, "iş günü": 1}
_DURATION_JOIN = re.compile(r"\s*(?:ve\s+)?")


def to_try(value: float, unit: str | None) -> float | None:
    """Tutarı TL'ye çevirir. Döviz için `config.FX_RATES_TRY`'deki YAKLAŞIK, SABİT kur kullanılır
    (güncel kur değildir). Bilinmeyen para biriminde None döner."""
    if unit == "TL":
        return float(value)
    rate = config.FX_RATES_TRY.get(unit or "")
    return float(value) * rate if rate else None


def _number_from(raw: str) -> float | None:
    raw = raw.strip()
    if not raw:
        return None
    if raw[0].isdigit():
        return parse_tr_number(raw)
    val = words_to_number_tr(raw)
    return float(val) if val is not None else None


def extract_amounts(text: str, lowered: str) -> list[ExtractedValue]:
    out = []
    for m in AMOUNT_RE.finditer(lowered):
        raw = text[m.start():m.end()].strip()
        if m.group("n1"):
            value, cur = parse_tr_number(m.group("n1")), m.group("pre")
        elif m.group("n2"):
            value, cur = parse_tr_number(m.group("n2")), m.group("cur")
        else:
            value, cur = _number_from(m.group("w")), m.group("cur2")
        if value is None:
            continue
        unit = CURRENCY_NORMALIZE.get(re.sub(r"\s+", " ", cur), cur.upper())
        out.append(ExtractedValue("amount", raw, float(value), unit))
    return out


def extract_multipliers(text: str, lowered: str) -> list[ExtractedValue]:
    out = []
    for m in MULTIPLIER_RE.finditer(lowered):
        value = _number_from(m.group("n"))
        if value is None or value <= 0:
            continue
        out.append(ExtractedValue("multiplier", text[m.start():m.end()], float(value), f"aylık {m.group('what')} bedeli"))
    return out


def extract_durations(text: str, lowered: str) -> list[ExtractedValue]:
    """Süreleri gün cinsinden çıkarır.

    - Ondalık süreler desteklenir: "1,5 yıl" → 547 gün, "0,5 ay" → 15 gün (tam güne aşağı yuvarlanır).
    - Ardışık süreler toplanır: "2 yıl 6 ay" → 910 gün, "1 yıl ve 6 ay" → 545 gün.
    """
    parts: list[tuple[int, int, float, int]] = []  # (başlangıç, bitiş, gün, birim sırası)
    for m in DURATION_RE.finditer(lowered):
        n_raw = m.group("n")
        value = _number_from(n_raw)
        if value is None and m.group("paren"):
            value = _number_from(m.group("paren"))
        if value is None:
            continue
        # "on beş (15) gün" → parantez içindeki rakam daha güvenilir
        if m.group("paren") and m.group("paren").strip().isdigit():
            value = float(m.group("paren").strip())
        unit = re.sub(r"\s+", " ", m.group("unit"))
        parts.append((m.start(), m.end(), value * DAYS_PER_UNIT[unit], UNIT_RANK[unit]))

    merged: list[tuple[int, int, float, int]] = []
    for start, end, days, rank in parts:
        if merged:
            p_start, p_end, p_days, p_rank = merged[-1]
            if rank < p_rank and _DURATION_JOIN.fullmatch(lowered[p_end:start]):
                merged[-1] = (p_start, end, p_days + days, rank)
                continue
        merged.append((start, end, days, rank))
    return [
        ExtractedValue("duration", text[start:end], float(int(days)), "gün") for start, end, days, _ in merged
    ]


def extract_dates(text: str, lowered: str) -> list[ExtractedValue]:
    out = []
    for m in DATE_NUM_RE.finditer(lowered):
        try:
            d = date(int(m.group("y")), int(m.group("m")), int(m.group("d")))
        except ValueError:
            continue
        out.append(ExtractedValue("date", text[m.start():m.end()], d.isoformat(), None))
    for m in DATE_TEXT_RE.finditer(lowered):
        try:
            d = date(int(m.group("y")), MONTHS[m.group("m")], int(m.group("d")))
        except ValueError:
            continue
        out.append(ExtractedValue("date", text[m.start():m.end()], d.isoformat(), None))
    return out


def extract_percentages(text: str, lowered: str) -> list[ExtractedValue]:
    out = []
    for m in PERCENT_RE.finditer(lowered):
        value = _number_from(m.group("n") or m.group("n2"))
        if value is None:
            continue
        before = lowered[max(0, m.start() - 25):m.start()]
        unit = "%/ay" if "aylık" in before else "%/gün" if "günlük" in before else "%"
        out.append(ExtractedValue("percentage", text[m.start():m.end()].strip(), float(value), unit))
    return out


def extract_values(text: str) -> list[ExtractedValue]:
    """Metindeki tüm tutar/bedel katı/süre/tarih/yüzde değerlerini çıkarır."""
    lowered = tr_lower(text)
    values: list[ExtractedValue] = []
    values += extract_amounts(text, lowered)
    values += extract_multipliers(text, lowered)
    values += extract_durations(text, lowered)
    values += extract_dates(text, lowered)
    values += extract_percentages(text, lowered)
    return values


if __name__ == "__main__":
    for s in [
        "150.000,00 TL cezai şart", "on beş (15) gün içinde", "1 Ocak 2027 tarihinde",
        "yüzde yirmi oranında", "3 aylık kira bedeli tutarında", "beş bin Türk Lirası", "₺1.250",
        "1,5 yıl süreyle", "2 yıl 6 ay boyunca", "son gün", "£2.000",
    ]:
        print(s, "→", [(v.kind, v.value, v.unit) for v in extract_values(s)])
