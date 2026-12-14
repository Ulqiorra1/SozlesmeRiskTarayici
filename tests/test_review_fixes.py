# tests/test_review_fixes.py
"""İnceleme raporundaki hataların regresyon testleri (her bölüm bir maddeye karşılık gelir).

1) Toplam skor: tek kritik madde toplamı "düşük" gösteremez.
2) Kategori ağırlıkları tek kaynak: risk_lexicon.json.
3) Çıkarım: ondalık süre, kelime sınırı, ardışık süre, dövizli tutar.
4) Rekabet yasağı süre bonusu yalnızca rekabet bağlamında.
5) Olumsuz tetik fiiller ve aynı cümle koşulu (manipülasyon açığı).
6) Taraf perspektifi (zayıf / güçlü taraf).
7) Sözlük genişletmesi (genel kalıplar).
8) Ollama model kontrolü tam etiketle.
9) OCR büyütmesi en fazla 2480 px genişlik.
"""
from __future__ import annotations

import json

import pytest

import config
from src.models import Clause, ExtractedValue, Finding
from src.workflow.extractor import extract_values
from src.workflow.pipeline import run_workflow
from src.workflow.scanner import LexiconError, RiskLexicon, scan_clause
from src.workflow.scorer import extracted_bonus, score_finding


def cat_score(text: str, category: str, lexicon, perspective: str | None = None) -> float:
    """Tek bir metnin verilen kategorideki en yüksek madde puanı (yoksa 0)."""
    clause = Clause(0, None, None, text, 0, len(text))
    kwargs = {} if perspective is None else {"perspective": perspective}
    best = 0.0
    for f in scan_clause(clause, lexicon, **kwargs):
        if f.category == category:
            f.extracted = extract_values(text)
            best = max(best, score_finding(f))
    return best


def durations(text: str) -> list[float]:
    return [v.value for v in extract_values(text) if v.kind == "duration"]


# ==========================================================================
# 1) Toplam skor
# ==========================================================================
def test_single_critical_clause_is_not_low(lexicon):
    text = "Kiracı, kira bedelini geç öderse 5.000.000 TL cezai şart öder."
    res = run_workflow(None, lexicon, text=text)
    top = max(f.clause_score for f in res.findings)
    assert top >= 75  # kritik madde
    assert res.total_score == pytest.approx(round(top * 0.8, 1))
    assert res.level in ("yüksek", "kritik")


def test_total_score_is_max_of_weighted_and_top_clause(lexicon):
    from src.workflow.scorer import total_score

    cats = {k: 0.0 for k in config.CATEGORIES}
    cats["cezai_sart"] = 80.0
    assert total_score(cats, lexicon.weights, max_clause_score=80.0) == pytest.approx(64.0)
    full = {k: 100.0 for k in config.CATEGORIES}
    assert total_score(full, lexicon.weights, max_clause_score=100.0) == pytest.approx(100.0)


def test_any_critical_clause_raises_level_to_at_least_high():
    from src.workflow.scorer import contract_level

    clause = Clause(0, None, None, "x", 0, 1)
    critical = Finding(clause, "cezai_sart", clause_score=90.0, severity="kritik")
    assert contract_level(30.0, [critical]) == "yüksek"
    assert contract_level(80.0, [critical]) == "kritik"
    assert contract_level(10.0, []) == "düşük"


def test_explain_score_mentions_new_formula(lexicon, sample_text):
    res = run_workflow(None, lexicon, text=sample_text)
    assert "0,8 × en yüksek madde puanı" in res.score_explanation
    assert "ağırlıklı ortalama" in res.score_explanation


# ==========================================================================
# 2) Kategori ağırlıkları tek kaynak (risk_lexicon.json)
# ==========================================================================
def _write_lexicon(tmp_path, weights: dict[str, float]):
    raw = json.loads(config.LEXICON_PATH.read_text(encoding="utf-8"))
    for key, w in weights.items():
        raw["categories"][key]["weight"] = w
    path = tmp_path / "lex.json"
    path.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
    return path


def test_config_has_no_category_weights():
    assert not hasattr(config, "CATEGORY_WEIGHTS")


def test_score_uses_lexicon_weights(tmp_path, sample_text):
    custom = RiskLexicon(_write_lexicon(tmp_path, {
        "tek_tarafli_fesih": 60, "cezai_sart": 10, "sorumluluk_reddi": 10,
        "otomatik_yenileme": 10, "gizlilik_rekabet_yasagi": 10,
    }))
    assert custom.weights["tek_tarafli_fesih"] == 60
    res = run_workflow(None, custom, text=sample_text)
    assert res.category_weights == custom.weights
    expected = sum(custom.weights[k] / 100 * res.category_scores[k] for k in config.CATEGORIES)
    assert "Ağırlıklı ortalama" in res.score_explanation
    assert f"{round(expected, 1):.1f}" in res.score_explanation


def test_lexicon_weights_must_sum_to_100(tmp_path):
    with pytest.raises(LexiconError):
        RiskLexicon(_write_lexicon(tmp_path, {"cezai_sart": 30}))


# ==========================================================================
# 3) Çıkarım
# ==========================================================================
@pytest.mark.parametrize("text,days", [("1,5 yıl süreyle", 547), ("0,5 ay içinde", 15), ("2,5 ay", 75)])
def test_decimal_durations(text, days):
    assert durations(text) == [days]


@pytest.mark.parametrize("text", [
    "Teslim en geç son gün yapılır.",
    "Tarafların yazılı onay ile değişiklik yapılır.",
])
def test_word_numbers_need_word_boundary(text):
    assert durations(text) == []


@pytest.mark.parametrize("text,days", [
    ("2 yıl 6 ay süreyle", 910), ("1 yıl ve 6 ay boyunca", 545), ("1 ay 15 gün içinde", 45),
])
def test_consecutive_durations_are_summed(text, days):
    assert durations(text) == [days]


def test_separate_durations_are_not_summed():
    assert durations("30 gün önceden bildirim; sözleşme 1 yıl sürer.") == [30, 365]


@pytest.mark.parametrize("text,unit", [("1.000 GBP", "GBP"), ("£2.000 ceza", "GBP"), ("500 sterlin", "GBP")])
def test_gbp_amounts(text, unit):
    amounts = [v for v in extract_values(text) if v.kind == "amount"]
    assert amounts and amounts[0].unit == unit


def test_foreign_amounts_converted_with_fixed_rate():
    from src.workflow.extractor import to_try

    assert set(config.FX_RATES_TRY) == {"USD", "EUR", "GBP"}
    assert to_try(1000.0, "USD") == pytest.approx(1000.0 * config.FX_RATES_TRY["USD"])
    assert to_try(1000.0, "TL") == 1000.0
    assert to_try(1000.0, "XYZ") is None


def test_foreign_currency_penalty_gets_bonus():
    usd = [ExtractedValue("amount", "500.000 USD", 500000.0, "USD")]
    assert extracted_bonus("cezai_sart", usd) == 0.3
    small_eur = [ExtractedValue("amount", "100 EUR", 100.0, "EUR")]
    assert extracted_bonus("cezai_sart", small_eur) == 0.0


# ==========================================================================
# 4) Rekabet yasağı süre bonusu bağlama bağlı
# ==========================================================================
THREE_YEARS = [ExtractedValue("duration", "3 yıl", 1095.0, "gün")]


def test_noncompete_bonus_requires_context():
    assert extracted_bonus("gizlilik_rekabet_yasagi", THREE_YEARS, "Gizli bilgiler 3 yıl süreyle saklanır.") == 0.0
    assert extracted_bonus("gizlilik_rekabet_yasagi", THREE_YEARS, "Sözleşme süresi 3 yıldır; gizli bilgi korunur.") == 0.0


@pytest.mark.parametrize("text", [
    "İşçi 3 yıl süreyle rekabet etmeyecektir.",
    "İşçi, ayrıldıktan sonra 3 yıl boyunca benzer işte çalışmayacaktır.",
    "Çalışan 3 yıl boyunca aynı sektörde faaliyette bulunmayacaktır.",
])
def test_noncompete_bonus_with_context(text):
    assert extracted_bonus("gizlilik_rekabet_yasagi", THREE_YEARS, text) == 0.3


# ==========================================================================
# 5) Olumsuz tetik fiiller ve aynı cümle koşulu
# ==========================================================================
@pytest.mark.parametrize("text,category", [
    ("Kiraya veren sözleşmeyi tek taraflı olarak feshedemez.", "tek_tarafli_fesih"),
    ("Kiraya veren, gerekçe göstermeksizin sözleşmeyi feshedemez.", "tek_tarafli_fesih"),
    ("Kiraya veren sözleşmeyi tek taraflı olarak sona erdiremez.", "tek_tarafli_fesih"),
    ("Şirket hizmeti dilediği zaman iptal edemez.", "tek_tarafli_fesih"),
    ("Şirketin sorumluluğu ödenen bedel ile sınırlı değildir.", "sorumluluk_reddi"),
    ("Şirketin sorumluluğu hiçbir şekilde sınırlanamaz.", "sorumluluk_reddi"),
])
def test_negated_trigger_verbs_are_not_risky(text, category, lexicon):
    assert cat_score(text, category, lexicon) < 25


@pytest.mark.parametrize("text,category", [
    ("Kiraya veren sözleşmeyi tek taraflı olarak feshedebilir.", "tek_tarafli_fesih"),
    ("Şirketin sorumluluğu ödenen bedel ile sınırlıdır.", "sorumluluk_reddi"),
    ("Şirket hiçbir şekilde sorumlu tutulamaz.", "sorumluluk_reddi"),
])
def test_affirmative_triggers_still_risky(text, category, lexicon):
    assert cat_score(text, category, lexicon) >= 25


def test_negative_rule_in_other_sentence_does_not_reduce(lexicon):
    base = "Kiraya veren, gerekçe göstermeksizin sözleşmeyi tek taraflı olarak feshedebilir"
    plain = cat_score(base + ".", "tek_tarafli_fesih", lexicon)
    manipulated = cat_score(base + "; taraflardan her biri bu maddeyi okuduğunu kabul eder.", "tek_tarafli_fesih",
                            lexicon)
    other_sentence = cat_score(base + ". Taraflardan her biri bu maddeyi okuduğunu kabul eder.",
                               "tek_tarafli_fesih", lexicon)
    assert plain == 100.0
    assert manipulated == plain
    assert other_sentence == plain


def test_negative_rule_in_same_sentence_still_halves(lexicon):
    assert cat_score("Taraflardan her biri sözleşmeyi tek taraflı olarak feshedebilir.", "tek_tarafli_fesih",
                     lexicon) == pytest.approx(25.0)


# ==========================================================================
# 6) Taraf perspektifi
# ==========================================================================
def test_default_perspective_is_weak_party():
    assert config.DEFAULT_PERSPECTIVE == "zayif"
    assert set(config.PERSPECTIVES) == {"zayif", "guclu"}


@pytest.mark.parametrize("text,expected", [
    ("Kiraya Veren, Kiracıya yazılı bildirimde bulunarak sözleşmeyi feshedebilir.", "guclu"),
    ("Kiracı'nın onayı alınmadan kiraya veren sözleşmeyi feshedebilir.", "guclu"),
    ("Üye, üyeliğini dilediği zaman sona erdirebilir.", "zayif"),
    ("İşçi ise sözleşmeyi ancak 3 ay önceden bildirerek feshedebilir.", "zayif"),
    ("Şirket, abonenin hizmetini durdurabilir.", "guclu"),
    ("Taraflardan her biri sözleşmeyi feshedebilir.", None),
])
def test_detect_subject(text, expected):
    from src.workflow.cleaner import tr_lower
    from src.workflow.perspective import detect_subject

    assert detect_subject(tr_lower(text)) == expected


@pytest.mark.parametrize("text", [
    "Üye, üyeliğini dilediği zaman hesap ayarları üzerinden sona erdirebilir.",
    "Üye, sözleşmenin kurulduğu tarihten itibaren 14 gün içinde herhangi bir gerekçe göstermeksizin cayma hakkına "
    "sahiptir.",
    "Kiracı, 30 gün önceden yazılı bildirimde bulunarak sözleşmeyi feshedebilir.",
])
def test_clauses_in_favour_of_weak_party_are_not_risky(text, lexicon):
    assert cat_score(text, "tek_tarafli_fesih", lexicon) < 25


@pytest.mark.parametrize("text", [
    "Abone, aboneliğini ancak 60 gün önceden yazılı bildirimde bulunarak sona erdirebilir.",
    "İşçi ise sözleşmeyi ancak 3 (üç) ay önceden yazılı bildirimde bulunarak feshedebilir.",
    "Kiraya veren, dilediği zaman sözleşmeyi feshedebilir.",
])
def test_clauses_restricting_weak_party_are_risky(text, lexicon):
    assert cat_score(text, "tek_tarafli_fesih", lexicon) >= 25


def test_strong_party_perspective_is_mirrored(lexicon):
    member = "Üye, üyeliğini dilediği zaman sona erdirebilir."
    landlord = "Kiraya veren, dilediği zaman sözleşmeyi feshedebilir."
    assert cat_score(member, "tek_tarafli_fesih", lexicon, perspective="guclu") >= 25
    assert cat_score(landlord, "tek_tarafli_fesih", lexicon, perspective="guclu") < 25
    assert cat_score(landlord, "tek_tarafli_fesih", lexicon, perspective="zayif") >= 25


def test_renewal_rules_are_party_sensitive(lexicon):
    text = "Abone, aboneliğini dilediği zaman yenileme tarihinden önce iptal edebilir; aksi halde abonelik " \
           "kendiliğinden yenilenir."
    # yenileme cümlesinin öznesi taraf değil (abonelik) → risk korunur
    assert cat_score(text, "otomatik_yenileme", lexicon) >= 25
    price = "Şirket, abonelik ücretini değiştirme hakkına sahiptir."
    assert cat_score(price, "otomatik_yenileme", lexicon) >= 25
    assert cat_score(price, "otomatik_yenileme", lexicon, perspective="guclu") < 25


def test_renewal_burden_on_weak_party_is_risky(lexicon):
    # Öznesi kullanıcı olsa da 90 günlük bildirim yükü kullanıcıyı kısıtlar → risk sayılmalı
    text = ("Kiracı, süre bitiminden en az 90 (doksan) gün önce yazılı bildirimde bulunmadıkça sözleşme "
            "aynı şartlarla birer yıllık dönemler halinde kendiliğinden yenilenir.")
    assert cat_score(text, "otomatik_yenileme", lexicon) >= 25


def test_pattern_escapes_survive_lowercasing(lexicon):
    # tr_lower tüm deseni küçültürse "\\S" → "\\s" olur ve kural anlamını sessizce değiştirir
    rule = lexicon._compile({"id": "T-1", "pattern": "EN\\s+AZ\\s+\\S+\\W\\D"}, "test")
    assert rule.regex.pattern == "en\\s+az\\s+\\S+\\W\\D"


def test_perspective_flows_through_orchestrator_and_result(lexicon, kb, explanations):
    from src.agents.orchestrator import Orchestrator

    text = "MADDE 1 – FESİH\nÜye, üyeliğini dilediği zaman sona erdirebilir.\nMADDE 2 – DİĞER\nÜye bilgilerini günceller."
    weak = Orchestrator("regex", lexicon=lexicon, explanations=explanations).scan(text=text)
    strong = Orchestrator("regex", lexicon=lexicon, explanations=explanations, perspective="guclu").scan(text=text)
    assert weak.perspective == "zayif" and strong.perspective == "guclu"
    assert strong.to_dict()["perspective"] == "guclu"
    assert not weak.risky_findings and strong.risky_findings


def test_cli_has_party_option():
    from cli import build_parser

    p = build_parser()
    assert p.parse_args(["scan", "a.pdf"]).taraf == "zayif"
    assert p.parse_args(["scan", "a.pdf", "--taraf", "guclu"]).taraf == "guclu"
    assert p.parse_args(["scan-dir", "d", "--taraf", "guclu"]).taraf == "guclu"
    assert p.parse_args(["compare", "a", "b", "--taraf", "guclu"]).taraf == "guclu"


def test_app_has_party_selector():
    testing = pytest.importorskip("streamlit.testing.v1")
    at = testing.AppTest.from_file(str(config.BASE_DIR / "app.py"), default_timeout=60).run()
    assert not at.exception
    labels = [r.label for r in at.sidebar.radio]
    assert "Ben hangi tarafım?" in labels


# ==========================================================================
# 7) Sözlük genişletmesi (genel kalıplar)
# ==========================================================================
@pytest.mark.parametrize("text,category", [
    ("Kiracı erken çıkarsa 200.000 TL ödemekle yükümlüdür.", "cezai_sart"),
    ("İşçi, sözleşmeye aykırı davranması halinde 50.000 TL ödemekle yükümlüdür.", "cezai_sart"),
    ("Çalışan, ayrılışından sonra 5 yıl boyunca rakip bir firmada çalışamaz.", "gizlilik_rekabet_yasagi"),
    ("Hizmet sağlayıcı, oluşabilecek hiçbir kayıptan dolayı mesul tutulamaz.", "sorumluluk_reddi"),
    ("Satıcı, ürünün kullanımından doğan zararlardan mesul değildir.", "sorumluluk_reddi"),
    ("Şirket, bu anlaşmayı istediği zaman ve sebep bildirmeden bitirebilir.", "tek_tarafli_fesih"),
    ("Şirket, aboneliği sebep belirtmeden iptal edebilir.", "tek_tarafli_fesih"),
    ("Üyelik, iptal edilmediği takdirde her yıl aynı ücretle uzar.", "otomatik_yenileme"),
    ("Kontrat sona erdikten sonra da gizlilik yükümlülüğü devam eder.", "gizlilik_rekabet_yasagi"),
])
def test_lexicon_paraphrases_detected(text, category, lexicon):
    assert cat_score(text, category, lexicon) >= 25


def test_obligation_to_pay_rent_is_not_penalty(lexicon):
    assert cat_score("Kiracı aylık 15.000 TL kira bedeli ödemekle yükümlüdür.", "cezai_sart", lexicon) < 25


def test_paraphrased_noncompete_gets_duration_bonus(lexicon):
    assert cat_score("Çalışan, ayrılışından sonra 5 yıl boyunca rakip bir firmada çalışamaz.",
                     "gizlilik_rekabet_yasagi", lexicon) >= 75


# ==========================================================================
# 8) Ollama model kontrolü tam etiketle
# ==========================================================================
class _Resp:
    def __init__(self, names):
        self._names = names

    def raise_for_status(self):
        return None

    def json(self):
        return {"models": [{"name": n} for n in self._names]}


@pytest.mark.parametrize("wanted,installed,ok", [
    ("qwen2.5:7b-instruct", ["qwen2.5:0.5b"], False),
    ("qwen2.5:7b-instruct", ["qwen2.5:7b-instruct"], True),
    ("llama3", ["llama3:latest"], True),
    ("llama3:latest", ["llama3"], True),
    ("llama3", ["llama3:8b"], False),
])
def test_ollama_requires_exact_tag(wanted, installed, ok, monkeypatch):
    from src.tools import llm_client

    monkeypatch.setattr(llm_client.requests, "get", lambda *a, **k: _Resp(installed))
    client = llm_client.OllamaClient(host="http://test", model=wanted)
    assert client.is_available() is ok


# ==========================================================================
# 9) OCR büyütmesi en fazla 2480 px genişlik
# ==========================================================================
@pytest.mark.parametrize("width,expected_max", [(1000, 2480), (2000, 2480), (3000, 3000)])
def test_preprocess_upscale_capped(width, expected_max):
    pytest.importorskip("cv2")
    from PIL import Image

    from src.workflow.ocr import preprocess_image

    img = Image.new("L", (width, int(width * 1.4)), 255)
    out = preprocess_image(img, dpi=72)
    assert out.shape[1] <= expected_max
    assert out.shape[1] >= width  # küçültme yapılmaz


def test_photo_without_dpi_still_upscaled_to_a4_width():
    pytest.importorskip("cv2")
    from PIL import Image

    from src.workflow.ocr import preprocess_image

    out = preprocess_image(Image.new("L", (1200, 1700), 255))
    assert out.shape[1] == 2480
