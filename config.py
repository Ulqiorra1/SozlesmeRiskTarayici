# config.py
"""Proje genelindeki sabitler ve ayarlar (tek noktadan yönetilir)."""
from __future__ import annotations

import logging
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# --------------------------------------------------------------------------
# Yollar
# --------------------------------------------------------------------------
DATA_DIR = BASE_DIR / "data"
CONTRACTS_DIR = DATA_DIR / "contracts"
KNOWLEDGE_BASE_DIR = DATA_DIR / "knowledge_base"
LEXICON_PATH = DATA_DIR / "risk_lexicon.json"
EXPLANATIONS_PATH = DATA_DIR / "explanations.json"
# "dev" kümesi: 6 sentetik sözleşme + gold_labels.csv (madde düzeyi). Eşikler YALNIZCA burada seçilir.
LABELS_PATH = DATA_DIR / "labels" / "gold_labels.csv"
# "test" kümesi: bağımsız etiketlenmiş gerçek/yeni sözleşmeler (düz metin + karakter aralıklı CSV).
TEST_SET_DIR = DATA_DIR / "labels" / "test_set"
TEST_PHOTOS_DIR = TEST_SET_DIR / "photos"
# Dev'de seçilip dondurulan değerlendirme eşikleri (test kümesi bunları DEĞİŞTİREMEZ).
EVAL_THRESHOLDS_PATH = DATA_DIR / "labels" / "eval_thresholds.json"
FEEDBACK_DIR = DATA_DIR / "feedback"
FEEDBACK_PATH = FEEDBACK_DIR / "feedback.jsonl"
RESULTS_DIR = DATA_DIR / "results"
LLM_CACHE_PATH = RESULTS_DIR / "llm_cache.sqlite3"

# --------------------------------------------------------------------------
# Günlükleme
# --------------------------------------------------------------------------
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()


def setup_logging() -> None:
    """Uygulama genelinde günlükleme ayarını yapar (birden çok kez çağrılabilir)."""
    logging.basicConfig(
        level=getattr(logging, LOG_LEVEL, logging.INFO),
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    )


# --------------------------------------------------------------------------
# Risk seviyeleri (0–100) — tek yerden değiştirilebilir
# (alt sınır, üst sınır, etiket, ne yapmalı)
# --------------------------------------------------------------------------
RISK_LEVELS: list[tuple[float, float, str, str]] = [
    (0, 24, "düşük", "Belirgin risk yok"),
    (25, 49, "orta", "Maddeleri gözden geçir"),
    (50, 74, "yüksek", "Müzakere et"),
    (75, 100, "kritik", "Uzmana danış"),
]
LEVEL_ORDER = {"düşük": 0, "orta": 1, "yüksek": 2, "kritik": 3}
LEVEL_NAMES = ["düşük", "orta", "yüksek", "kritik"]
# Seviye rozetleri / çubuklar (koyu zeminde canlı renkler)
LEVEL_COLORS = {
    "düşük": "#43a047",
    "orta": "#fbc02d",
    "yüksek": "#fb8c00",
    "kritik": "#e53935",
}
# Madde vurgu zeminleri (koyu tema; yarı saydam, üzerine açık renk metin)
LEVEL_BG_SOLID = {
    "düşük": "#1b5e20",
    "orta": "#8d6e00",
    "yüksek": "#b34700",
    "kritik": "#8e1b1b",
}
LEVEL_BG = {
    "düşük": "rgba(27, 94, 32, 0.55)",
    "orta": "rgba(141, 110, 0, 0.55)",
    "yüksek": "rgba(179, 71, 0, 0.55)",
    "kritik": "rgba(142, 27, 27, 0.55)",
}
# Koyu tema renkleri (arayüz ve HTML rapor ortak kullanır)
THEME_BG = "#000000"
THEME_CARD_BG = "#141414"
THEME_BORDER = "#2a2a2a"
THEME_TEXT = "#EDEDED"
THEME_MUTED = "#888888"
THEME_PRIMARY = "#4F8BF9"
LEVEL_EMOJI = {"düşük": "🟢", "orta": "🟡", "yüksek": "🟠", "kritik": "🔴"}

# --------------------------------------------------------------------------
# Kategoriler
# Kategori AĞIRLIKLARI yalnızca data/risk_lexicon.json içindedir (tek kaynak);
# toplamları 100 değilse RiskLexicon yüklenirken LexiconError fırlatılır.
# --------------------------------------------------------------------------
CATEGORIES: list[str] = [
    "tek_tarafli_fesih", "cezai_sart", "sorumluluk_reddi", "otomatik_yenileme", "gizlilik_rekabet_yasagi",
]
CATEGORY_LABELS: dict[str, str] = {
    "tek_tarafli_fesih": "Tek Taraflı Fesih",
    "cezai_sart": "Cezai Şart",
    "otomatik_yenileme": "Otomatik Yenileme",
    "sorumluluk_reddi": "Sorumluluk Reddi / Sınırlama",
    "gizlilik_rekabet_yasagi": "Gizlilik / Rekabet Yasağı",
}

# --------------------------------------------------------------------------
# Taraf perspektifi ("Ben hangi tarafım?")
# Fesih ve yenileme kuralları, hakkın kime tanındığına göre yorumlanır:
# kullanıcı lehine maddeler risk sayılmaz, kullanıcıyı kısıtlayan maddeler sayılır.
# --------------------------------------------------------------------------
PERSPECTIVES: dict[str, str] = {
    "zayif": "Kiracı / çalışan / abone (zayıf taraf)",
    "guclu": "Kiraya veren / işveren / şirket (güçlü taraf)",
}
DEFAULT_PERSPECTIVE = "zayif"

# --------------------------------------------------------------------------
# Skor parametreleri
# --------------------------------------------------------------------------
RULE_SATURATION = 2.0          # Σ ağırlık / 2 → tam doygunluk
AMPLIFIER_CAP = 0.5            # artırıcı toplam üst sınırı
NEGATIVE_FACTOR = 0.5          # negatif kural eşleşirse çarpan
OTHER_CLAUSE_CONTRIB = 0.15    # kategori puanında diğer maddelerin katkısı
EXTRACTED_BONUS_CAP = 0.3

# extracted_bonus eşikleri
PENALTY_HIGH_AMOUNT = 100_000.0    # TL → +0.3
PENALTY_MID_AMOUNT = 25_000.0      # TL → +0.2
PENALTY_RENT_MULTIPLE = 3.0        # aylık bedelin katı → +0.2
NOTICE_VERY_SHORT_DAYS = 7         # ≤ 7 gün → +0.3
NOTICE_SHORT_DAYS = 15             # ≤ 15 gün → +0.15
NONCOMPETE_MAX_DAYS = 730          # > 2 yıl → +0.3
RATE_HIGH_PERCENT = 50.0           # ≥ %50 → +0.2

# Toplam skor = max(ağırlıklı ortalama, TOTAL_MAX_CLAUSE_FACTOR × en yüksek madde puanı)
TOTAL_MAX_CLAUSE_FACTOR = 0.8
# Herhangi bir madde "kritik" ise sözleşme seviyesi en az bu olur
CRITICAL_CLAUSE_MIN_LEVEL = "yüksek"

# Dövizli tutarların TL karşılığı: YAKLAŞIK, SABİT kur (1 birim = X TL).
# Bu değerler güncel piyasa kuru DEĞİLDİR ve otomatik güncellenmez; yalnızca cezai şart
# değer bonusunun TL eşiklerini (PENALTY_*_AMOUNT) dövizli tutarlara da uygulayabilmek için
# kaba bir ölçek olarak kullanılır. Gerekirse buradan elle güncelleyin.
FX_RATES_TRY: dict[str, float] = {"USD": 40.0, "EUR": 45.0, "GBP": 52.0}

# Bir madde bu puanın altındaysa "riskli" sayılmaz
CLAUSE_RISK_THRESHOLD = 25.0
# LLM yalnızca bu puan ve üzeri bulgular için çağrılır
LLM_CALL_THRESHOLD = 25.0

# --------------------------------------------------------------------------
# Segmentasyon / RAG / LLM
# --------------------------------------------------------------------------
MAX_PARAGRAPH_CHARS = 1200
MIN_CLAUSE_CHARS = 15
RAG_TOP_K = 3
RAG_MIN_SIMILARITY = 0.05
RAG_CATEGORY_BONUS = 0.2
RAG_TYPE_BONUS = 0.1           # sözleşme türü uyumu düzeltmesi
RAG_CHAR_WEIGHT = 0.5
RAG_WORD_WEIGHT = 0.5

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama").lower()
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b-instruct")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
LLM_TIMEOUT_SECONDS = 60
LLM_AVAILABILITY_TIMEOUT = 3
# Harici (OpenAI-uyumlu) API kullanılırken gösterilen TEK uyarı metni (arayüz onay kutusu ve CLI)
EXTERNAL_API_WARNING = (
    "Seçili yapay zekâ sağlayıcısı harici bir API: sözleşme maddeleri bu bilgisayardan çıkıp "
    "üçüncü taraf bir sunucuya gönderilecek."
)
LLM_TEMPERATURE = 0.0
# Bir taramadaki tüm LLM çağrılarının toplam süre sınırı (sn); aşılırsa kalan maddeler hazır metinle açıklanır
LLM_TOTAL_BUDGET_SECONDS = 180
# Bu kadar ardışık LLM hatasından sonra devre kesici açılır (kalan maddeler hazır metinle açıklanır)
LLM_MAX_CONSECUTIVE_FAILURES = 3
LLM_SEED = 42

# --------------------------------------------------------------------------
# Değerlendirme
# --------------------------------------------------------------------------
EVAL_OVERLAP_MIN = 0.5          # sistem maddesi ile gold aralığı en az bu oranda örtüşürse eşleşir
EVAL_BOOTSTRAP_SAMPLES = 1000
EVAL_BOOTSTRAP_SEED = 42
EVAL_CI_LEVEL = 0.95

# Çalışma modları
MODES = ["regex", "regex_rag", "regex_rag_llm"]
MODE_LABELS = {
    "regex": "Yalnızca regex",
    "regex_rag": "Regex + RAG",
    "regex_rag_llm": "Regex + RAG + LLM (önerilen)",
}

IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png")
SUPPORTED_EXTENSIONS = (".pdf", ".docx", ".txt", *IMAGE_EXTENSIONS)

# --------------------------------------------------------------------------
# OCR (Tesseract) — taranmış PDF ve fotoğraflar için
# --------------------------------------------------------------------------
# Boşsa önce PATH'te aranır, sonra Windows varsayılan yolu denenir.
TESSERACT_CMD = os.getenv("TESSERACT_CMD", "").strip().strip('"')
TESSERACT_WINDOWS_DEFAULT = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
OCR_LANG = "tur+eng"
OCR_REQUIRED_LANG = "tur"
OCR_TESSERACT_CONFIG = "--oem 3 --psm 6"
OCR_DPI = 300
OCR_MIN_PAGE_CHARS = 30          # bir PDF sayfasında bundan az metin varsa sayfa "taranmış" sayılır
OCR_LOW_CONFIDENCE = 60.0        # ortalama güven bunun altındaysa arayüzde uyarı gösterilir
OCR_MAX_PAGES = 30               # bir belgede OCR uygulanacak en fazla sayfa/fotoğraf sayısı
# Bir görüntünün en fazla piksel sayısı (A4 @ 600 DPI ≈ 35 milyon). Bunu aşan görüntüler (sıkıştırma
# bombası olabilir) açılmadan reddedilir; PIL'in uyarı verdiği aralık da hata sayılır.
OCR_MAX_IMAGE_PIXELS = 50_000_000

# Tek ve kısa hukuki uyarı (arayüzde, raporda ve CLI'da yalnızca bu sabit kullanılır)
DISCLAIMER = "Hukuki tavsiye içermez."
# LLM çıktısının gösterildiği her yerde açıklamanın yanında yazılır
LLM_OUTPUT_WARNING = "Yapay zekâ açıklaması yanlış olabilir, hukuki tavsiye değildir."

if __name__ == "__main__":
    assert DEFAULT_PERSPECTIVE in PERSPECTIVES
    print("config.py geçerli; kök dizin:", BASE_DIR)
