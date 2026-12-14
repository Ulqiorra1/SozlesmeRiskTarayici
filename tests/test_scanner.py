# tests/test_scanner.py
"""Regex kategori taraması testleri (her kategori: 3+ pozitif, 2 negatif cümle)."""
from __future__ import annotations

import pytest

from src.models import Clause
from src.workflow.cleaner import tr_lower
from src.workflow.extractor import extract_values
from src.workflow.scanner import detect_contract_type, scan_clause
from src.workflow.scorer import score_finding

POSITIVE = {
    "tek_tarafli_fesih": [
        "Kiraya veren, sözleşmeyi dilediği zaman tek taraflı olarak feshedebilir.",
        "Şirket, herhangi bir gerekçe göstermeksizin sözleşmeyi derhal sona erdirebilir.",
        "İşveren fesih hakkını saklı tutar ve sözleşmeyi bildirimsiz feshedebilir.",
        "Şirket, hizmeti dilediği zaman askıya alma ve durdurma hakkına sahiptir.",
    ],
    "cezai_sart": [
        "Kiracı, aykırılık halinde 100.000 TL cezai şart öder.",
        "Abone, taahhüt bitmeden ayrılırsa cayma bedeli öder.",
        "Erken fesih bedeli olarak kalan sürenin tamamı tahsil edilir.",
    ],
    "otomatik_yenileme": [
        "Sözleşme süre sonunda kendiliğinden yenilenir.",
        "Abonelik taahhüt süresinin sonunda otomatik olarak uzatılır.",
        "Fesih bildiriminde bulunulmadıkça sözleşme aynı şartlarla bir yıl daha uzar.",
    ],
    "sorumluluk_reddi": [
        "Şirket hiçbir şekilde sorumluluk kabul etmez.",
        "Kiraya veren dolaylı zararlardan sorumlu tutulamaz.",
        "Kullanıcı tüm haklarından feragat eder ve hiçbir talepte bulunmayacağını kabul eder.",
    ],
    "gizlilik_rekabet_yasagi": [
        "İşçi 3 yıl süreyle rakip bir firmada çalışmayacak ve rekabet yasağına uyacaktır.",
        "Kişisel veriler iş ortaklarıyla paylaşılabilir ve yurt dışına aktarılabilir.",
        "Gizlilik yükümlülüğü süresiz olarak devam eder.",
    ],
}
NEGATIVE = {
    "tek_tarafli_fesih": [
        "Taraflardan her biri 30 gün önceden yazılı bildirimde bulunarak sözleşmeyi feshedebilir.",
        "Kiracı kira bedelini her ayın beşinde öder.",
    ],
    "cezai_sart": [
        "Kira bedeli her ayın ilk haftası içinde ödenir.",
        "Ödemeler banka havalesi ile yapılır.",
    ],
    "otomatik_yenileme": [
        "Sözleşme süre sonunda kendiliğinden sona erer ve yenilenmez.",
        "Yeni dönem için tarafların yazılı onayı ile yeni bir sözleşme yapılır.",
    ],
    "sorumluluk_reddi": [
        "Taraflar birbirlerine verdikleri zararlardan kusurları oranında sorumludur.",
        "Teslim tarihi 1 Ocak 2027 olarak belirlenmiştir.",
    ],
    "gizlilik_rekabet_yasagi": [
        "Kişisel veriler KVKK'ya uygun olarak açık rıza alınarak işlenir.",
        "Çalışan mesai saatlerine uyar.",
    ],
}


def category_score(text: str, category: str, lexicon) -> float:
    clause = Clause(0, None, None, text, 0, len(text))
    best = 0.0
    for f in scan_clause(clause, lexicon):
        if f.category == category:
            f.extracted = extract_values(text)
            best = max(best, score_finding(f))
    return best


@pytest.mark.parametrize("category,text", [(c, t) for c, ts in POSITIVE.items() for t in ts])
def test_positive_sentences_are_risky(category, text, lexicon):
    assert category_score(text, category, lexicon) >= 25


@pytest.mark.parametrize("category,text", [(c, t) for c, ts in NEGATIVE.items() for t in ts])
def test_negative_sentences_are_not_risky(category, text, lexicon):
    assert category_score(text, category, lexicon) < 25


def test_tr_lower():
    assert tr_lower("İŞVEREN") == "işveren"
    assert tr_lower("IŞIK") == "ışık"
    assert len(tr_lower("İSTANBUL")) == len("İSTANBUL")


def test_match_spans_point_to_original_text(lexicon):
    text = "KİRAYA VEREN, sözleşmeyi DİLEDİĞİ ZAMAN feshedebilir."
    clause = Clause(0, None, None, text, 0, len(text))
    findings = scan_clause(clause, lexicon)
    finding = next(f for f in findings if f.category == "tek_tarafli_fesih")
    assert finding.matches
    for m in finding.matches:
        assert text[m.span[0]:m.span[1]] == m.matched_text


def test_negative_rule_halves_score(lexicon):
    plain = category_score("Kiraya veren sözleşmeyi feshedebilir.", "tek_tarafli_fesih", lexicon)
    mutual = category_score("Taraflardan her biri sözleşmeyi feshedebilir.", "tek_tarafli_fesih", lexicon)
    assert mutual == pytest.approx(plain * 0.5)


def test_clause_can_have_multiple_categories(lexicon):
    text = "Şirket sözleşmeyi dilediği zaman feshedebilir ve hiçbir şekilde sorumluluk kabul etmez."
    cats = {f.category for f in scan_clause(Clause(0, None, None, text, 0, len(text)), lexicon)}
    assert {"tek_tarafli_fesih", "sorumluluk_reddi"} <= cats


def test_lexicon_weights_sum_to_100(lexicon):
    assert sum(c.weight for c in lexicon.categories.values()) == pytest.approx(100)


@pytest.mark.parametrize("text,expected", [
    ("KONUT KİRA SÖZLEŞMESİ\nKiraya veren ve kiracı arasında kira bedeli...", "kira"),
    ("İŞ SÖZLEŞMESİ\nİşveren ile işçi arasında ücret ve çalışma...", "iş"),
    ("ABONELİK SÖZLEŞMESİ\nAbone, taahhüt süresi boyunca tarife...", "abonelik"),
    ("Merhaba dünya.", "bilinmiyor"),
])
def test_detect_contract_type(text, expected):
    assert detect_contract_type(text) == expected
