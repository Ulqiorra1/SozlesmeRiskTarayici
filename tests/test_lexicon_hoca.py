"""Hoca değerlendirmesi sonrası sözlük değişiklikleri (v1.2 yeni kalıplar, v1.3 karşı kanıt).

Her test dev cümlesinin kopyası DEĞİL, aynı kalıbın farklı bir ifadesini de sınar (aşırı uydurmayı yakalamak için).
Not: Bu dosyadaki tüm cümleler sentetiktir.
"""
from __future__ import annotations

import pytest

import config
from src.workflow.pipeline import run_workflow

RISKY = config.CLAUSE_RISK_THRESHOLD


def scores(lexicon, sentence: str, perspective: str = "zayif") -> dict[str, float]:
    """Cümleyi tek maddelik sözleşme olarak tarar; {kategori: madde puanı} döndürür (eşiğin altındakiler dahil)."""
    result = run_workflow(None, lexicon, text="MADDE 1 – HÜKÜM\n" + sentence, perspective=perspective)
    return {f.category: f.clause_score for f in result.findings}


def flagged(lexicon, sentence: str, perspective: str = "zayif") -> set[str]:
    return {c for c, s in scores(lexicon, sentence, perspective).items() if s >= RISKY}


# ----------------------------------------------------------------------
# 1b: yeni pozitif kalıplar
# ----------------------------------------------------------------------
@pytest.mark.parametrize("sentence", [
    "Üyelik, kullanıcı iptal etmediği sürece kendiliğinden devam eder.",                      # hoca
    "Abonelik, abone vazgeçmedikçe her dönem sonunda aynı süreyle kendiliğinden uzar.",
    "Hizmet, abone iptal talebinde bulunmadıkça yenileme tarihinde güncel liste fiyatıyla yeniden başlar.",
    "Müşteri itiraz etmediği takdirde abonelik yeni döneme kendiliğinden geçer ve devam eder.",  # yeni ifade
    "Kiracı itiraz etmedikçe sözleşme birer yıllık dönemlerle kendiliğinden uzar.",
])
def test_auto_continuation_when_user_does_not_cancel(lexicon, sentence):
    assert "otomatik_yenileme" in flagged(lexicon, sentence)


@pytest.mark.parametrize("sentence", [
    "Satıcının toplam sorumluluğu hiçbir durumda alıcının ödediği bedeli aşamaz.",              # hoca
    "Şirketin bu sözleşmeden doğan tüm sorumluluğu, her koşulda abonenin son üç ayda ödediği ücretle sınırlıdır.",
    "Kiraya verenin kiralananın ayıplarından doğan sorumluluğu hiçbir halde bir aylık kira bedelini aşamaz.",
    "Hizmet sağlayıcının her türlü zarardan doğan sorumluluğu ödenen aylık bedeli geçemez.",    # yeni ifade
    "İşverenin iş kazası dahil hiçbir zarardan sorumlu olmadığını çalışan peşinen kabul eder.",
])
def test_liability_cap_patterns(lexicon, sentence):
    assert "sorumluluk_reddi" in flagged(lexicon, sentence)


@pytest.mark.parametrize("sentence", [
    "Çalışan, öğrendiği her türlü ticari bilgiyi süresiz olarak üçüncü kişilerle paylaşmayacaktır.",  # hoca
    "Alıcı, edindiği tüm teknik bilgileri süresiz olarak üçüncü kişilere açıklamayacağını taahhüt eder.",
    "Kiracı, kiraya verene ait her türlü bilgiyi sözleşme sona erdikten sonra da süresiz olarak gizli tutmakla yükümlüdür.",
    "Çalışan, işten ayrıldıktan sonra beş yıl boyunca Türkiye'de aynı sektörde çalışamaz; bunun için bir bedel ödenmez.",
    "Çalışan, ayrılmasından sonra üç yıl süreyle rakip bir firmada faaliyet gösteremez.",
])
def test_indefinite_confidentiality_and_noncompete(lexicon, sentence):
    assert "gizlilik_rekabet_yasagi" in flagged(lexicon, sentence)


@pytest.mark.parametrize("sentence, category", [
    ("Çalışan, sözleşme süresince işverenin ticari sırlarını üçüncü kişilere açıklamaz.", "gizlilik_rekabet_yasagi"),
    ("Taraflar, bu sözleşme süresince öğrendikleri bilgileri üçüncü kişilerle paylaşmaz.", "gizlilik_rekabet_yasagi"),
    ("Yenilenen dönemlerde kira bedeli TÜFE on iki aylık ortalamasını geçmeyecek şekilde belirlenir.", "otomatik_yenileme"),
])
def test_new_patterns_do_not_flag_balanced_clauses(lexicon, sentence, category):
    """Yeni kalıplar sınırlı / dengeli maddeleri riskli saymamalı (v1.2)."""
    assert category not in flagged(lexicon, sentence)


def test_liability_cap_with_intent_and_gross_negligence_carve_out_scores_lower(lexicon):
    plain = scores(lexicon, "Şirketin toplam sorumluluğu ödenen bedeli aşamaz.")["sorumluluk_reddi"]
    carved = scores(lexicon, "Şirketin toplam sorumluluğu, kast ve ağır kusur halleri hariç, ödenen bedeli aşamaz.")["sorumluluk_reddi"]
    assert carved < plain


def test_user_benefit_cancellation_is_not_auto_renewal(lexicon):
    assert "otomatik_yenileme" not in flagged(lexicon, "Abone, dilediği zaman aboneliğini iptal edebilir.")


def test_lexicon_version_bumped_and_weights_intact(lexicon):
    assert lexicon.version != "1.1"
    assert sum(c.weight for c in lexicon.categories.values()) == 100
