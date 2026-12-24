"""Hoca değerlendirmesi sonrası sözlük değişiklikleri (v1.2 yeni kalıplar, v1.3 karşı kanıt, v1.4 doğrudan olumsuzlanan ceza terimi).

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


# ----------------------------------------------------------------------
# 1c: karşı kanıt ("ödemeden", "ödemeksizin", "bedel alınmaz", "karşılıklı", "taraflardan her biri")
# ----------------------------------------------------------------------
@pytest.mark.parametrize("sentence, category", [
    ("Abone dilediği zaman, herhangi bir cayma bedeli ödemeden aboneliğini sonlandırabilir.", "cezai_sart"),   # hoca
    ("Cayma halinde herhangi bir ücret alınmaz.", "cezai_sart"),
    ("Taahhüt sonrası ayrılan aboneden cayma bedeli alınmaz.", "cezai_sart"),
    ("Kiracı, herhangi bir cezai şart ödemeksizin sözleşmeyi sona erdirebilir.", "cezai_sart"),   # eski xfail
    ("Abone, erken fesih bedeli ödemeden hizmeti iptal edebilir.", "cezai_sart"),                 # eski xfail
    ("Taraflar sözleşmeyi karşılıklı anlaşarak ve yazılı olarak sona erdirebilir.", "tek_tarafli_fesih"),   # hoca
    ("Taraflar, karşılıklı mutabakatla sözleşmeye son verebilir.", "tek_tarafli_fesih"),
    ("Sözleşme süre sonunda ancak tarafların yeni bir yazılı anlaşmasıyla yenilenir.", "otomatik_yenileme"),
    ("Taraflar, öngörülemeyen ve kaçınılamayan olaylar nedeniyle yükümlülüklerini yerine getirememekten sorumlu tutulamaz.", "sorumluluk_reddi"),
])
def test_two_sidedness_and_user_benefit_markers_lower_the_score(lexicon, sentence, category):
    assert category not in flagged(lexicon, sentence)


@pytest.mark.parametrize("sentence, category", [
    # K türü (dev): söz konusu sözcük var ama madde gerçekten riskli
    ("Kiracı, kira bedelini ödemeden tahliye ederse üç aylık kira bedeli tutarında cezai şartı ayrıca öder.", "cezai_sart"),
    ("Karşılıklı olarak kabul edilmiştir ki kiracı erken çıkarsa kalan sürenin kira bedelinin tamamını ve ek olarak üç aylık kirayı ceza olarak öder.", "cezai_sart"),
    ("Her iki taraf da sözleşmeyi feshedebilir; ancak kiracı fesih halinde cayma bedeli olarak altı aylık kira bedelini öder.", "cezai_sart"),
    ("İlk ay bedel alınmaz; ancak taahhüt süresi dolmadan ayrılan abone, indirim tutarının tamamını cezai şart olarak öder.", "cezai_sart"),
    ("Taraflardan her biri sözleşmeyi feshedebilir; ancak işveren dilediği zaman bildirimsiz feshedebilirken çalışan ancak işverenin yazılı onayıyla ayrılabilir.", "tek_tarafli_fesih"),
    # dev'de OLMAYAN yeni varyantlar: karşı kanıt sözcüğü gerçek riski gizlememeli
    ("Abone, ücreti ödemeden ayrılırsa kalan ayların ücretinin tamamını ve ayrıca cayma bedelini öder.", "cezai_sart"),
    ("Kiracı depozitoyu ödemeden anahtarı teslim ederse sözleşme bedelinin yarısı tutarında ceza ödemeyi kabul eder.", "cezai_sart"),
    ("Aboneye ilk üç ay bedel alınmaz; taahhüt dolmadan ayrılırsa kalan ayların bedeli cezai şart olarak tahsil edilir.", "cezai_sart"),
    ("İşveren, karşılıklı anlaşma aranmaksızın dilediği zaman iş sözleşmesini feshedebilir.", "tek_tarafli_fesih"),
    ("Taraflardan her biri feshedebilir; ancak şirket hiçbir sebep göstermeden ve bildirimsiz feshedebilir.", "tek_tarafli_fesih"),
    ("Taraflar anlaşmıştır ki şirket hiçbir koşulda sorumlu tutulamaz.", "sorumluluk_reddi"),
    ("Taraflar bu sözleşmeyi imzalar; şirket hiçbir şekilde sorumluluk kabul etmez.", "sorumluluk_reddi"),
    ("Sözleşme, tarafların yeni bir anlaşması aranmaksızın kendiliğinden yenilenir.", "otomatik_yenileme"),
])
def test_counter_evidence_does_not_hide_real_risk(lexicon, sentence, category):
    assert category in flagged(lexicon, sentence)


def test_mutual_termination_marker_only_halves_never_removes_matches(lexicon):
    """Karşılıklı/iki taraflılık işareti puanı düşürür ama eşleşmeyi silmez (açıklamada görünür kalır)."""
    result = run_workflow(None, lexicon, text="MADDE 1 – HÜKÜM\nTaraflar sözleşmeyi karşılıklı anlaşarak ve yazılı olarak sona erdirebilir.")
    f = next(f for f in result.findings if f.category == "tek_tarafli_fesih")
    assert f.has_negative and f.clause_score < RISKY
    assert any(m.rule_id == "TTF-N04" for m in f.matches) and f.positive_matches


# ----------------------------------------------------------------------
# 1c-ek (v1.4): ceza terimi DOĞRUDAN olumsuzlanıyorsa o eşleşme sayılmaz; kapsam dar
# ----------------------------------------------------------------------
@pytest.mark.parametrize("sentence", [
    "Kiracı, herhangi bir cezai şart ödemeksizin sözleşmeyi sona erdirebilir.",
    "Abone, erken fesih bedeli ödemeden hizmeti iptal edebilir.",
    "Abone dilediği zaman, herhangi bir cayma bedeli ödemeden aboneliğini sonlandırabilir.",
    "Çalışan, ayrılırken tazminat ödemeksizin ihbar süresini kullanabilir.",
    "Cayma halinde herhangi bir ücret alınmaz.",
])
def test_directly_negated_penalty_term_produces_no_finding(lexicon, sentence):
    assert "cezai_sart" not in scores(lexicon, sentence)          # eşiğin altında bile değil: bulgu hiç yok


@pytest.mark.parametrize("sentence", [
    # "Ödemeden ayrılırsa ceza öder" tipi: 'ödemeden' ceza terimini değil başka bir borcu olumsuzluyor
    "Abone, kalan taahhüt ücretini ödemeden ayrılırsa cezai şart öder.",
    "Kiracı, depozitoyu ödemeden tahliye ederse ceza olarak üç aylık kirayı öder.",
    "Çalışan, borcunu ödemeden ayrılırsa cezai şart olarak üç maaş öder.",
    "Abone, cayma bedelini ödemeden ayrılırsa kalan ayların bedelini tek seferde öder.",   # belirtme eki: ödenecek bedel
    "Kiracı, cezai şartı ödemeden anahtarı teslim ederse sözleşme bedelinin yarısı tutarında ceza öder.",
    # ceza terimi olumsuzlanıyor AMA aynı cümlede başka gerçek yaptırım var: o kalır
    "Kiracı herhangi bir cezai şart ödemeksizin ayrılabilir; ancak kalan sürenin kira bedelinin tamamını öder.",
    # dev K türü
    "Kiracı, kira bedelini ödemeden tahliye ederse üç aylık kira bedeli tutarında cezai şartı ayrıca öder.",
    "Karşılıklı olarak kabul edilmiştir ki kiracı erken çıkarsa kalan sürenin kira bedelinin tamamını ve ek olarak üç aylık kirayı ceza olarak öder.",
    "Her iki taraf da sözleşmeyi feshedebilir; ancak kiracı fesih halinde cayma bedeli olarak altı aylık kira bedelini öder.",
    "İlk ay bedel alınmaz; ancak taahhüt süresi dolmadan ayrılan abone, indirim tutarının tamamını cezai şart olarak öder.",
])
def test_penalty_with_unrelated_negation_stays_risky(lexicon, sentence):
    assert "cezai_sart" in flagged(lexicon, sentence)


def test_mixed_sentence_keeps_full_score_for_remaining_penalty(lexicon):
    """Olumsuzlanan terim elenir; kalan gerçek yaptırımın puanı yarıya İNMEZ (olumsuzlama yalnızca kendi terimini etkiler)."""
    mixed = scores(lexicon, "Kiracı herhangi bir cezai şart ödemeksizin ayrılabilir; ancak kalan sürenin kira bedelinin tamamını öder.")["cezai_sart"]
    plain = scores(lexicon, "Kiracı ayrılırsa kalan sürenin kira bedelinin tamamını öder.")["cezai_sart"]
    assert mixed == plain


def test_threshold_is_unchanged():
    assert config.CLAUSE_RISK_THRESHOLD == 25.0


def test_suppression_is_opt_in_per_rule(lexicon):
    flagged_rules = [(k, r.id) for k, c in lexicon.categories.items() for r in c.negative_rules if r.suppresses_positives]
    assert flagged_rules == [("cezai_sart", "CS-N04")]            # yalnızca bu kural terimi eler


def test_hocas_five_examples_final_state(lexicon):
    """Hocanın 5 cümlesi: 3 kaçan artık bulunur, 2 yanlış alarm artık eşiğin altında."""
    assert "otomatik_yenileme" in flagged(lexicon, "Üyelik, kullanıcı iptal etmediği sürece kendiliğinden devam eder.")
    assert "sorumluluk_reddi" in flagged(lexicon, "Satıcının toplam sorumluluğu hiçbir durumda alıcının ödediği bedeli aşamaz.")
    assert "gizlilik_rekabet_yasagi" in flagged(lexicon, "Çalışan, öğrendiği her türlü ticari bilgiyi süresiz olarak üçüncü kişilerle paylaşmayacaktır.")
    assert flagged(lexicon, "Taraflar sözleşmeyi karşılıklı anlaşarak ve yazılı olarak sona erdirebilir.") == set()
    assert flagged(lexicon, "Abone dilediği zaman, herhangi bir cayma bedeli ödemeden aboneliğini sonlandırabilir.") == set()


# ----------------------------------------------------------------------
# BİLİNEN SINIRLILIK (README §11): belirtme ekli ceza terimi lehte kullanıldığında yanlış alarm kalır.
# Bu bir karakterizasyon testidir: bugünkü davranışı sabitler. Düzeltilirse test düşer ve sınırlılık güncellenmelidir.
# ----------------------------------------------------------------------
@pytest.mark.parametrize("sentence", [
    "Abone, cezai şartı ödemeden aboneliğini sonlandırabilir.",
    "Kiracı, cayma bedelini ödemeden sözleşmeyi feshedebilir.",
    "Abone, erken fesih bedelini ödemeksizin hizmeti iptal edebilir.",
])
def test_known_limitation_accusative_penalty_in_favor_of_user_still_flagged(lexicon, sentence):
    assert "cezai_sart" in flagged(lexicon, sentence)
