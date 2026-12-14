# tests/test_extractor.py
"""Tutar / süre / tarih / yüzde çıkarımı testleri."""
from __future__ import annotations

import pytest

from src.workflow.extractor import extract_values, parse_tr_number, words_to_number_tr


def first(text: str, kind: str):
    return next(v for v in extract_values(text) if v.kind == kind)


def test_amount_with_decimals():
    v = first("Ceza tutarı 150.000,00 TL olarak belirlenmiştir.", "amount")
    assert v.value == 150000.0 and v.unit == "TL"


@pytest.mark.parametrize("text,value,unit", [
    ("₺1.250 ödenir", 1250.0, "TL"),
    ("50.000,00 ₺ ceza", 50000.0, "TL"),
    ("1.000 USD bedel", 1000.0, "USD"),
    ("beş bin Türk Lirası ödenir", 5000.0, "TL"),
])
def test_amount_formats(text, value, unit):
    v = first(text, "amount")
    assert v.value == value and v.unit == unit


def test_duration_words_and_digits():
    assert first("on beş (15) gün içinde", "duration").value == 15


@pytest.mark.parametrize("text,days", [
    ("30 gün önceden", 30), ("3 ay süreyle", 90), ("2 yıl boyunca", 730), ("bir yıl süreyle", 365),
])
def test_duration_normalized_to_days(text, days):
    assert first(text, "duration").value == days


def test_date_text_and_numeric():
    assert first("1 Ocak 2027 tarihinde", "date").value == "2027-01-01"
    assert first("01.01.2027 tarihinde", "date").value == "2027-01-01"
    assert first("1/1/2027 tarihinde", "date").value == "2027-01-01"


def test_percentage_words_and_monthly_unit():
    assert first("yüzde yirmi oranında", "percentage").value == 20
    v = first("aylık %8 gecikme faizi", "percentage")
    assert v.value == 8 and v.unit == "%/ay"


def test_rent_multiplier():
    v = first("3 aylık kira bedeli tutarında ceza", "multiplier")
    assert v.value == 3
    assert not any(x.kind == "duration" for x in extract_values("3 aylık kira bedeli"))


@pytest.mark.parametrize("words,number", [
    ("beş bin", 5000), ("on beş", 15), ("yüz yirmi üç", 123), ("bir milyon iki yüz bin", 1_200_000), ("sıfır", 0),
])
def test_words_to_number(words, number):
    assert words_to_number_tr(words) == number


def test_parse_tr_number():
    assert parse_tr_number("1.234.567,89") == pytest.approx(1234567.89)
    assert parse_tr_number("25.000") == 25000.0
    assert parse_tr_number("2,5") == 2.5
