- Seymen Turan
- Bilişim Sistemleri ve Teknolojileri 2. Sınıf
- seymenturan06@gmail.com



## Final raporu

[PDF](docs/rapor/Seymen_Turan_Final_Raporu.pdf) · [Word](docs/rapor/Seymen_Turan_Final_Raporu.docx)

Sözleşme Risk Tarayıcı, Türkçe kira, iş ve abonelik sözleşmelerinde riskli maddeleri bulan bir prototiptir; puanı yalnızca kurallar üretir.
Geliştirme (dev) kümesinde kural tabanlı yapının mikro F1 değeri **0,908**, geliştirmede kullanılmayan test kümesinde **0,541** oldu.
LLM'li yapı (qwen3:4b) testte **0,416**'da kaldı.
Test sözleşmeleri **yapay zekâ üretimidir**; sonuç gerçek sözleşmelere **genellenemez**.

## Yapay zekâ kullanım beyanı

- **Kod, testler ve teknik belgeler:** İlk sürüm dahil Claude Code (Anthropic) ile yazıldı ve düzenlendi. Depoda bu commit’lerin yazarı “Claude” ya da öğrencinin hesabı (Ulqiorra1) olarak görünür. Öğrencinin hesabından atılan düzeltme commit’lerinde Claude ortak yazar olarak yazılıdır.
- **Final raporu ve çalışma planı:** Taslak metin, tablolar ve Şekil 1, Claude ile depodaki ölçüm dosyalarından hazırlandı.
- **Ek dev cümleleri ve ilk etiketleri:** Yapay zekâ önerdi, öğrenci onayladı.
- **Test sözleşmeleri:** 10 sözleşmenin metnini Claude, projeden ayrı bir sohbette üretti (25 Aralık 2026).
- **Test etiketleri:** ChatGPT ve Gemini ayrı ayrı etiketledi, ayrışan 12 yerde kararı öğrenci verdi.
- **Açıklama değerlendirmesi:** 25 LLM açıklaması yapay zekâ destekli yöntemle değerlendirildi, kararları Claude Opus 5.6 verdi. Ölçütler raporun 7.4 bölümündedir. Öğrenci kararları gerekçeleriyle görüp 25’ini de onayladı.
- **Hukuki not etiketleri:** 62 bulgudan 61’inin doğru notu Claude yardımıyla belirlendi, biri için uygun not bulunamadı. Öğrenci, gizlilikle ilgili üç bulgudaki düzeltmeyi onayladı.
- **Öğrencinin kararları:** 25 puan altındaki bulguların puandan çıkarılması, kira artışı notunun yalnızca artış geçen maddelerde gösterilmesi, ek dev etiketlerinin onaylanması ve test etiketlerinde ayrışan 12 yerin karara bağlanması.
- **Öğrencinin kontrolü:** Örnek sözleşmenin 8.2 maddesini uygulamada kendisi taradı, puanı ve açıklamayı ekranda kontrol etti (raporun 5. bölümü).

# Sözleşme Risk Tarayıcı (Contract Risk Scanner)

## Hızlı başlangıç

1. GitHub'da **Code → Download ZIP** (veya `git clone`).
2. ZIP'e sağ tık → **Tümünü ayıkla**. **ZIP'in içinden çalıştırmayın.**
3. **`baslat.bat`**'a çift tıklayın (macOS: `baslat.command`, Linux: `./baslat.sh`).
4. İlk açılış birkaç dakika sürer (sanal ortam ve paketler kurulur); sonraki açılışlar hızlıdır. Tarayıcı kendiliğinden açılır.
5. İsteğe bağlı: [Ollama](#3-ollama-kurulumu-isteğe-bağlı) (yapay zekâ görüşü için) ve [Tesseract](#4-ocr-kurulumu-taranmış-pdf-ve-fotoğraflar) (fotoğraf / taranmış PDF için). Kurulu değilse betik uyarı verir ama durmaz; uygulama hazır açıklama metinleriyle çalışır.

Betik ne yapar: Python 3.10–3.13'ü bulur (3.12 önerilir), `venv` oluşturur, `requirements.txt` değiştiyse paketleri kurar (değişmediyse atlar), `.env` yoksa `.env.example`'dan kopyalar, örnek sözleşme yoksa üretir (etiketlere dokunmaz) ve uygulamayı başlatır. Kurulum çıktısı `logs/kurulum.log` dosyasındadır. Testler için `testleri_calistir.bat` (veya `venv` içinde `python -m pytest -v`).

| Sorun | Çözüm |
|---|---|
| “Proje ZIP içinden çalıştırılıyor” / `requirements.txt` bulunamadı | ZIP'i çift tıklayıp içinden çalıştırdınız. ZIP'e sağ tık → **Tümünü ayıkla**, çıkan klasördeki `baslat.bat`'ı çalıştırın. |
| “python tanınmıyor” / “Python bulunamadı” | [python.org](https://www.python.org/downloads/)'dan Python 3.12 kurun ve kurulumda **“Add python.exe to PATH”** kutusunu işaretleyin; sonra `baslat.bat`'ı yeniden çalıştırın. |
| Python 3.14 ile paket kurulum hatası | Bazı paketlerin 3.14 sürümü henüz yok. Python 3.12 kurun (birlikte kurulabilir; betik önce 3.12'yi arar). Bozuk `venv` klasörünü silip yeniden çalıştırın. |
| Windows SmartScreen uyarısı (“Windows bilgisayarınızı korudu”) | **Ek bilgi → Yine de çalıştır**. Dosya internetten indirildiği için çıkar; içeriği düz metindir, Not Defteri ile açıp okuyabilirsiniz. |
| OneDrive klasöründe (ör. `OneDrive\Masaüstü`) yavaşlık / kilitli dosya hatası | OneDrive `venv` içindeki binlerce dosyayı eşitlemeye çalışır. Projeyi OneDrive dışına (ör. `C:\Projeler\SozlesmeRiskTarayici`) taşıyın. |
| macOS: “geliştiricisi doğrulanamadı” / izin yok | `baslat.command`'a sağ tık → **Aç**; ya da terminalde `chmod +x baslat.command baslat.sh`. |

Ayrıntılı hata listesi için [Bölüm 14](#14-sık-karşılaşılan-hatalar-ve-çözümleri).

---

PDF, Word (DOCX), düz metin ve **taranmış PDF / sözleşme fotoğrafı (JPG, PNG; OCR ile)** sözleşmeleri (kira, iş, abonelik vb.) tarayarak **tek taraflı fesih**, **cezai şart**, **otomatik yenileme**, **sorumluluk reddi / sınırlama** ve **gizlilik / rekabet yasağı** gibi riskli olabilecek maddeleri tespit eden; bunları kısa hukuki notlarla (RAG) ilişkilendiren, sade Türkçe ile açıklayan ve sözleşmeyi **0–100 risk skoru** ile raporlayan, Python tabanlı bir dönem projesi prototipidir.

> ⚖️ **Hukuki uyarı:** Bu yazılım bir dönem projesi prototipidir ve **hukuki tavsiye yerine geçmez**. Ürettiği raporlar otomatik analiz sonucudur; önemli kararlar öncesinde mutlaka bir avukata danışınız. **Nihai karar her zaman kullanıcıya aittir.**

**Temel ilke:** Madde adaylarını bulmak ve skoru hesaplamak **kural tabanlı katmanın** (regex + anahtar kelime) işidir. RAG ve LLM yalnızca **açıklama ve ikinci görüş** üretir; LLM skoru **belirlemez, değiştirmez**. Aynı girdi her zaman aynı skoru verir (deterministik). Sistem LLM olmadan da (Ollama kapalıyken) tam çalışır.

---

## İçindekiler

1. [Mimari](#1-mimari)
2. [Kurulum](#2-kurulum)
3. [Ollama kurulumu (isteğe bağlı)](#3-ollama-kurulumu-isteğe-bağlı)
4. [OCR kurulumu (taranmış PDF ve fotoğraflar)](#4-ocr-kurulumu-taranmış-pdf-ve-fotoğraflar)
5. [Örnek veri üretimi](#5-örnek-veri-üretimi)
6. [Çalıştırma](#6-çalıştırma)
7. [Risk skoru formülü](#7-risk-skoru-formülü)
8. [Risk sözlüğüne kural, bilgi tabanına not ekleme](#8-risk-sözlüğüne-kural-bilgi-tabanına-not-ekleme)
9. [Değerlendirme](#9-değerlendirme)
10. [Testler](#10-testler)
11. [Sınırlılıklar](#11-sınırlılıklar)
12. [Gelecek çalışmalar](#12-gelecek-çalışmalar)
13. [Sıfırdan çalıştırma: adım adım](#13-sıfırdan-çalıştırma-adım-adım)
14. [Sık karşılaşılan hatalar ve çözümleri](#14-sık-karşılaşılan-hatalar-ve-çözümleri)
15. [Kaynakça](#15-kaynakça)

---

## 1. Mimari

```mermaid
flowchart TD
    IN["Giriş: PDF • DOCX • TXT • JPG/PNG (OCR) • Streamlit • örnek klasör"] --> W
    subgraph W["[1] WORKFLOW KATMANI — kural tabanlı, skoru ÜRETİR"]
        R[Dosya okuma<br/>taranmış sayfada OCR] --> CL[Temizleme ve bölme] --> SC[Kategori taraması<br/>5 kategori, regex] --> EX[Tutar / süre / tarih çıkarımı] --> SK[Risk skoru 0–100]
    end
    W -- "bulgular + kural skoru" --> A
    subgraph A["[2] AGENT KATMANI — Orkestratör; skoru DEĞİŞTİRMEZ"]
        RS[Araştırmacı ajan<br/>RAG] --> EP[Açıklayıcı ajan<br/>LLM / hazır metin] --> CR[Denetçi ajan<br/>Critic]
    end
    A -- "açıklamalı sonuç" --> H
    subgraph H["[3] İNSAN KATMANI — nihai karar kullanıcıda"]
        H1[İmzala / müzakere et / avukata danış] --- H2[Doğru tespit / yanlış alarm geri bildirimi] --- H3[Renkli vurgulu rapor]
    end
    T["[4] ARAÇ / MODEL: pdfplumber • PyPDF2 • python-docx • Tesseract OCR (pytesseract, PyMuPDF, OpenCV) • re • TF-IDF (scikit-learn) • Ollama / OpenAI-uyumlu • Streamlit"] -.-> W & A
    D["[5] VERİ: sözleşmeler • risk sözlüğü • hukuk bilgi tabanı • açıklama metinleri • sonuçlar"] -.-> W & A
```

ASCII özeti:

```
Giriş kanalları: PDF • Word (DOCX) • taranmış PDF / fotoğraf (OCR) • Streamlit web arayüzü • örnek sözleşme klasörü
        ↓
[1] WORKFLOW (sabit, kural tabanlı, önce çalışır; skoru bu katman üretir)
    Dosya okuma (gerekirse OCR) → Temizleme ve bölme → Kategori taraması (5 kategori, regex)
    → Tutar / süre / tarih çıkarımı → Risk skoru (0–100, yalnızca kurallarla)
        ↓ bulunan maddeler ve kural skoru ajanlara aktarılır
[2] AGENT (Orkestratör ajanları sırayla çalıştırır; skoru DEĞİŞTİRMEZ, öneri üretir)
    Araştırmacı ajan (RAG) → Açıklayıcı ajan (LLM) → Denetçi ajan (Critic)
        ↓ açıklamalı sonuç İnsan katmanına sunulur
[3] İNSAN (nihai karar kullanıcıda)
[4] ARAÇ / MODEL      [5] VERİ
```

| Katman | Modüller | Görev |
|---|---|---|
| **1. Workflow** | `src/workflow/reader.py`, `ocr.py`, `cleaner.py`, `segmenter.py`, `scanner.py`, `extractor.py`, `scorer.py`, `pipeline.py` | Belgeyi okur (metni olmayan PDF sayfalarına ve fotoğraflara OCR uygular), temizler (sayfa no, OCR hataları, tekrarlayan üst/alt bilgi, satır kopmaları, Türkçe güvenli küçük harf), maddelere böler, 5 kategoride regex taraması yapar, tutar/süre/tarih/oran çıkarır ve **tek başına** 0–100 skoru hesaplar. |
| **2. Agent** | `src/agents/base.py`, `researcher.py`, `explainer.py`, `critic.py`, `orchestrator.py` | **Araştırmacı** her bulgu için bilgi tabanından hukuki not getirir; **Açıklayıcı** LLM (yoksa hazır metin) ile sade açıklama ve öneri yazar; **Denetçi** kural seviyesi ile LLM görüşünü karşılaştırır, ayrışma ve doğrulanmamış atıf uyarıları üretir. **Orkestratör**, ajanlardan önce ve sonra skorun aynı olduğunu doğrular; değiştiyse `ArchitectureViolation` istisnası fırlatır (`assert` değildir, `python -O` ile kapanmaz). **Açıklayıcı**, kural tabanlı açıklamayı her zaman yazar ve LLM çıktısıyla **ezmez**; yapay zekâ görüşü ayrı alanda tutulur, arayüz ve rapor ikisini yan yana gösterir. |
| **3. İnsan** | `src/human/feedback.py`, `app.py` | Kullanıcı her bulguyu “doğru tespit / yanlış alarm” olarak işaretler, sistemin kaçırdığı riskleri “kaçırılan risk (FN)” olarak bildirir; nihai kararını (“İmzalayacağım / Müzakere edeceğim / Avukata danışacağım / Karar vermedim”) kaydeder. Kayıtlar `data/feedback/feedback.jsonl` dosyasına yazılır; her kayıt madde metni özeti ve risk sözlüğü sürümünü taşır, aynı dosya + madde + kategori + karar ikinci kez kaydedilmez. |
| **4. Araç / Model** | `src/tools/rag.py`, `llm_client.py`, `prompts.py` | TF-IDF hibrit getirici (karakter 3–5 n-gram + kelime), Ollama / OpenAI-uyumlu / Null LLM istemcisi, LLM yanıt önbelleği (SQLite), istem şablonları. RAG indeksi diske yazılmaz (pickle yok); her açılışta bellekte kurulur. |
| **5. Veri** | `data/` | Örnek sözleşmeler, `risk_lexicon.json`, `knowledge_base/*.md`, `explanations.json`, `labels/gold_labels.csv` (dev), `labels/test_set/` (ayrı tutulan sentetik test), `results/`. |

**Çalışma modları** (skor her modda aynıdır):

| Mod | İçerik |
|---|---|
| `regex` | Yalnızca workflow + hazır açıklama metinleri |
| `regex_rag` | + Araştırmacı ajan (hukuki dayanak) |
| `regex_rag_llm` | + Araştırmacı + Açıklayıcı (LLM) + Denetçi |

**Risk seviyeleri** (`config.RISK_LEVELS`, tek yerden değiştirilebilir):

| Seviye | Aralık | Öneri |
|---|---|---|
| 🟢 Düşük | 0–24 | Belirgin risk yok |
| 🟡 Orta | 25–49 | Maddeleri gözden geçir |
| 🟠 Yüksek | 50–74 | Müzakere et |
| 🔴 Kritik | 75–100 | Uzmana danış |

### Klasör yapısı

```
├── README.md, requirements.txt, .env.example, config.py
├── app.py                  # Streamlit arayüzü (giriş noktası)
├── cli.py                  # Komut satırı arayüzü
├── src/
│   ├── models.py           # Clause, RuleMatch, ExtractedValue, Finding, LegalNote, LLMOpinion, ScanResult
│   ├── workflow/           # reader, ocr, cleaner, segmenter, scanner, extractor, scorer, pipeline
│   ├── agents/             # base, researcher, explainer, critic, orchestrator
│   ├── tools/              # rag, llm_client, prompts
│   ├── human/feedback.py
│   ├── report/             # html_report, json_report
│   ├── compare.py          # iki sözleşmeyi karşılaştırma
│   └── evaluation/         # metrics, evaluate
├── data/
│   ├── risk_lexicon.json, explanations.json
│   ├── knowledge_base/     # 18 kısa hukuki not (.md)
│   ├── contracts/          # 6 örnek sözleşme + taranmış PDF ve fotoğraf (OCR örnekleri)
│   ├── labels/gold_labels.csv        # dev etiketleri (üretici betik ezmez)
│   ├── labels/eval_thresholds.json   # dev'de seçilip dondurulan eşikler
│   ├── labels/test_set/              # sentetik test kümesi (10 sözleşme) + etiketleme yönergesi
│   ├── feedback/  results/
├── scripts/generate_sample_contracts.py
└── tests/                  # pytest (100+ test)
```

---

## 2. Kurulum

Python **3.10 veya üzeri** gerekir. GPU gerekmez, model eğitimi (fine-tuning) yoktur.

**Windows (PowerShell):**

```bash
python -m venv venv
```

```bash
venv\Scripts\activate
```

```bash
pip install -r requirements.txt
```

**Linux / macOS:**

```bash
python3 -m venv venv
```

```bash
source venv/bin/activate
```

```bash
pip install -r requirements.txt
```

Ardından ayar dosyasını kopyalayın (Windows'ta `copy .env.example .env`):

```bash
cp .env.example .env
```

`.env` içindeki önemli ayarlar:

| Değişken | Açıklama |
|---|---|
| `LLM_PROVIDER` | `ollama` (yerel, önerilen), `openai` (OpenAI-uyumlu API) veya `none` |
| `OLLAMA_HOST`, `OLLAMA_MODEL` | Varsayılan `http://localhost:11434`, `qwen3:4b` |
| `OPENAI_BASE_URL`, `OPENAI_API_KEY`, `OPENAI_MODEL` | OpenAI, Groq, LM Studio vb. uyumlu uç noktalar |
| `LOG_LEVEL` | `DEBUG`, `INFO`, `WARNING`, `ERROR` |
| `TESSERACT_CMD` | Tesseract OCR programının tam yolu. Boşsa önce PATH'te, sonra `C:\Program Files\Tesseract-OCR\tesseract.exe` yolunda aranır (bkz. [OCR kurulumu](#4-ocr-kurulumu-taranmış-pdf-ve-fotoğraflar)). |

> 🔒 **Gizlilik:** Yüklenen sözleşme metni, `LLM_PROVIDER=openai` seçilmedikçe **hiçbir harici servise gönderilmez**. OpenAI-uyumlu sağlayıcı seçildiğinde arayüz uyarıyı (`config.EXTERNAL_API_WARNING`) bir **onay kutusuyla** gösterir; onay verilmeden tarama başlatılamaz (CLI'da `--harici-api-onayi` gerekir; verilmezse yalnızca kural tabanlı açıklamalar kullanılır). `openai` Python paketi isteğe bağlıdır; kurulu değilse istekler `requests` ile doğrudan yapılır.

---

## 3. Ollama kurulumu (isteğe bağlı)

1. [ollama.com](https://ollama.com) adresinden Ollama'yı kurun.
2. Modeli indirin:

```bash
ollama pull qwen3:4b
```

3. Sunucuyu başlatın (masaüstü uygulaması zaten başlatıyorsa gerekmez):

```bash
ollama serve
```

Alternatif modeller: `qwen2.5:7b-instruct`, `llama3.1:8b`, `gemma2:9b` (`.env` içinde `OLLAMA_MODEL` ile değiştirin). LLM çağrıları `temperature=0`, `seed=42`, düşünme modu kapalı (`think=false`; desteklemeyen modelde sorun çıkarmaz) ve JSON biçimiyle yapılır; yanıtlar `data/results/llm_cache.sqlite3` içinde (SQLite, atomik yazım) önbelleğe alınır; anahtar sağlayıcı + model + temperature + seed + istemlerdir. **Yalnızca şemayı geçen yanıtlar** yazılır; şema hatasında 1 kez yeniden istenir. LLM yalnızca madde puanı **≥ 25** olan bulgular için çağrılır. Toplam LLM süresi bir taramada en fazla **180 sn**'dir; **3 ardışık hatadan sonra devre kesici** açılır ve kalan maddeler hazır metinle açıklanır (arayüzde uyarı gösterilir). Her yapay zekâ açıklamasının yanında “Yapay zekâ açıklaması yanlış olabilir, hukuki tavsiye değildir.” uyarısı yazar.

**Prompt injection koruması:** Madde başlığı ve metni, her çağrıda rastgele üretilen bir etiketin (`<madde_a83f19c0d2e4>`) içine ve temizlenmiş olarak konur; büyük/küçük harf fark etmeksizin tüm “madde” etiketleri ve `<`/`>` işaretleri etkisizleştirilir. LLM çıktısı ise Markdown/HTML olarak yorumlanmaz (arayüzde `st.text`, raporda `html.escape`).

**Ollama olmadan çalıştırma:** Hiçbir şey yapmanıza gerek yok. Ollama'ya ulaşılamazsa sistem otomatik olarak `NullLLMClient`'a düşer ve `data/explanations.json` içindeki kategori + sözleşme türüne özel hazır açıklamaları kullanır. LLM'i tamamen kapatmak için `.env` içinde `LLM_PROVIDER=none` yazın.

---

## 4. OCR kurulumu (taranmış PDF ve fotoğraflar)

Taranmış PDF'ler ve sözleşme fotoğrafları (JPG, JPEG, PNG) **Tesseract OCR** ile okunur. Python paketleri (`pytesseract`, `PyMuPDF`, `Pillow`, `opencv-python-headless`) `requirements.txt` ile kurulur; ancak **Tesseract ayrı kurulan bir programdır**. PDF sayfaları PyMuPDF ile görüntüye çevrildiği için poppler / pdf2image **gerekmez**.

Tesseract kurulu değilse sistem çalışmaya devam eder: dijital PDF, DOCX ve TXT dosyaları her zamanki gibi taranır. Yalnızca OCR gereken bir belgede şu mesaj gösterilir: *“Bu belge taranmış görünüyor. Okumak için Tesseract OCR kurulmalı (README'deki OCR kurulumu bölümüne bakın).”* Ana sayfadaki durum satırı ve kenar çubuğu **OCR: hazır / kurulu değil** bilgisini gösterir.

**Windows:**

1. UB Mannheim derlemesini indirin: [github.com/UB-Mannheim/tesseract/wiki](https://github.com/UB-Mannheim/tesseract/wiki) (64 bit `tesseract-ocr-w64-setup-*.exe`).
2. Kurulumda **“Additional language data (download)”** altından **Turkish** dil paketini işaretleyin. (Kurulumdan sonra eklemek için `tur.traineddata` dosyasını [tessdata](https://github.com/tesseract-ocr/tessdata) deposundan indirip `C:\Program Files\Tesseract-OCR\tessdata\` klasörüne kopyalayabilirsiniz.)
3. Varsayılan klasöre (`C:\Program Files\Tesseract-OCR\`) kurduysanız başka bir şey yapmanız gerekmez; uygulama bu yolu otomatik dener. Farklı bir klasöre kurduysanız `.env` dosyasına tam yolu yazın:

```
TESSERACT_CMD=D:\Araclar\Tesseract-OCR\tesseract.exe
```

**Linux (Debian / Ubuntu):**

```bash
sudo apt install tesseract-ocr tesseract-ocr-tur
```

**macOS (Homebrew):**

```bash
brew install tesseract tesseract-lang
```

**Kurulumu doğrulama** (dil listesinde `tur` görünmelidir):

```bash
python -m src.workflow.ocr
```

**Nasıl çalışır?**

- **PDF:** Her sayfanın metin katmanı pdfplumber / PyPDF2 ile okunur. Bir sayfadan **30 karakterden az** metin çıkarsa o sayfa “taranmış” sayılır ve **yalnızca o sayfaya** OCR uygulanır; böylece hem dijital hem taranmış sayfa içeren karışık PDF'ler doğru okunur.
- **Fotoğraf (JPG, JPEG, PNG):** Doğrudan OCR uygulanır. Çok sayfalı bir sözleşmenin fotoğrafları birlikte yüklenebilir; sayfalar **dosya adı sırasıyla** (`sayfa2.jpg` < `sayfa10.jpg`) birleştirilir.
- **Ön işleme (OpenCV):** gri tonlama → gürültü azaltma → gerekirse 300 DPI'a ölçekleme → adaptif eşikleme → eğiklik düzeltme (±5°).
- **OCR:** `lang="tur+eng"`, `--oem 3 --psm 6`. Kelime güven skorlarının ortalaması (0–100) raporlanır.
- **OCR temizliği:** Yalnızca OCR ile okunan metinlerde satır sonu kopmaları, “Madcle / Maclde → Madde”, sayılarda `l` / `I` → `1` ve `O` → `0`, “25. 000 T L → 25.000 TL” gibi bozuk boşluklar ve tek başına kalan anlamsız karakterler düzeltilir.
- **Arayüz:** OCR kullanıldıysa sonuç sayfasında “Bu belge OCR ile okundu (ortalama güven %X)…” kutusu görünür; güven %60'ın altındaysa uyarı rengiyle gösterilir ve daha net bir fotoğraf/tarama yüklemeniz önerilir. OCR'ın ürettiği ham metin **“Okunan metni göster”** bölümünde incelenebilir. OCR bilgisi (`used_ocr`, `ocr_confidence`, `ocr_pages`) JSON çıktısında ve HTML raporda da yer alır.

---

## 5. Örnek veri üretimi

```bash
python scripts/generate_sample_contracts.py
```

Bu komut `data/contracts/` altına 6 kurgusal sözleşme (her biri 16–19 ana madde, alt maddelerle 19–28 parça) üretir. **`data/labels/gold_labels.csv`'ye varsayılan olarak dokunmaz**: dosyayı yalnızca `--write-labels` verilirse **ve dosya yoksa** yazar (var olan etiketler asla ezilmez).

| Dosya | Biçim | Başlık stili | Risk profili |
|---|---|---|---|
| `kira_sozlesmesi_1.docx` | DOCX (+ imza tablosu) | `MADDE 1 – …` | Yüksek riskli |
| `kira_sozlesmesi_2.pdf` | PDF (sayfa no + üst bilgi) | `1. …` | Dengeli |
| `is_sozlesmesi_1.docx` | DOCX | `Madde 1: …` + `a)` `b)` | Yüksek riskli |
| `is_sozlesmesi_2.pdf` | PDF (sayfa no + üst bilgi) | `MADDE 1 – …` | Dengeli |
| `abonelik_sozlesmesi_1.docx` | DOCX | `1. …` | Yüksek riskli |
| `abonelik_sozlesmesi_2.pdf` | PDF (sayfa no + üst bilgi) | `1. MADDE – …` | Dengeli |

Ayrıca OCR denemeleri için yüksek riskli kira sözleşmesinin (`kira_sozlesmesi_1`) iki “taranmış” sürümü üretilir. Görüntüye hafif bulanıklık, 1–2 derece döndürme ve gürültü eklenir (sabit tohumla, tekrarlanabilir):

| Dosya | Biçim | Açıklama |
|---|---|---|
| `kira_sozlesmesi_taranmis.pdf` | Görüntü tabanlı PDF (metin katmanı yok, 4 sayfa) | OCR ile okunur; değerlendirmede dijital sürümle karşılaştırılır |
| `kira_sozlesmesi_foto.jpg` | JPG fotoğraf (1. sayfa, DPI bilgisi yok) | Fotoğraf okuma denemesi için |

Yalnızca bu iki dosyayı üretmek için `--only-ocr`, hiç üretmemek için `--no-ocr` seçeneğini kullanın:

```bash
python scripts/generate_sample_contracts.py --only-ocr
```

PDF'ler Türkçe karakterler için **DejaVuSans** fontuyla üretilir (sistemde yoksa matplotlib içindeki kopya kullanılır). Tüm taraf adları ve adresler kurgusaldır.

**Etiketler hakkında:** `gold_labels.csv` (138 madde) **geliştirme ("dev") kümesidir**. İlk sürümü, betikteki elle işaretli paragrafların bölücünün ürettiği maddelerle hizalanmasıyla oluşmuştur; yani etiket birimi sistemin kendi bölücüsüdür ve dosya artık betikle yeniden üretilmez. Bu küme yalnızca sözlüğü ve eşikleri geliştirmek içindir; **genellenebilir bir başarı ölçüsü değildir**. Bağımsız ölçüm için ayrı bir test kümesi vardır: [`data/labels/test_set/`](data/labels/test_set/README.md) (bkz. [Bölüm 9](#9-değerlendirme)).

---

## 6. Çalıştırma

### Web arayüzü

```bash
streamlit run app.py
```

Kenar çubuğundaki **“Ben hangi tarafım?”** seçimi (varsayılan: *kiracı / çalışan / abone — zayıf taraf*) fesih ve yenileme maddelerinin kimin lehine olduğunu belirler (bkz. §7 “Taraf perspektifi”). Uygulama **🏠 Ana Sayfa** ile açılır; sayfalar: **📄 Sözleşme Tara** (dosya yükle — PDF, DOCX, TXT, JPG, JPEG, PNG; birden fazla fotoğraf seçilebilir — / örnek seç / metin yapıştır) · **📊 Son Sonuç** (OCR bilgisi ve okunan ham metin, (gösterge, kategori grafiği, filtrelenebilir bulgular, vurgulu tam metin, geri bildirim, nihai karar, HTML/JSON indirme, ajan izi) · **⚖️ Karşılaştır** · **🧪 Değerlendirme** · **ℹ️ Hakkında**.

### Komut satırı

```bash
python cli.py scan data/contracts/kira_sozlesmesi_1.docx --mode regex_rag_llm --html out.html --json out.json
```

```bash
python cli.py scan data/contracts/kira_sozlesmesi_1.docx --taraf guclu
```

```bash
python cli.py scan-dir data/contracts --mode regex
```

```bash
python cli.py scan data/contracts/kira_sozlesmesi_taranmis.pdf --mode regex
```

```bash
python cli.py compare data/contracts/kira_sozlesmesi_1.docx data/contracts/kira_sozlesmesi_2.pdf
```

```bash
python cli.py evaluate --modes regex regex_rag regex_rag_llm
```

`scan`, `scan-dir` ve `compare` komutları `--taraf zayif|guclu` alır (varsayılan `zayif`: kiracı / çalışan / abone; `guclu`: kiraya veren / işveren / şirket). Konsol çıktısı `rich` kuruluysa renkli tablolarla, değilse düz metinle gösterilir. `scan --save` JSON'u `data/results/{dosya}_{zaman}.json` olarak kaydeder.

---

## 7. Risk skoru formülü

Skor **yalnızca** `src/workflow/scorer.py` içinde, kurallarla hesaplanır.

**Madde puanı (0–100)** — bir maddenin bir kategorideki puanı:

$$
\text{base} = \min\Big(1,\ \tfrac{1}{2}\sum_{r \in \text{pozitif kurallar}} w_r\Big), \quad
\text{amp} = \min\Big(0{,}5,\ \sum_{a} b_a\Big), \quad
\text{ext} \in [0,\ 0{,}3]
$$

$$
\text{madde\_puanı} = 100 \cdot \min(1,\ \text{base} + \text{amp} + \text{ext}) \cdot \text{neg}, \qquad \text{neg} = \begin{cases} 0{,}5 & \text{negatif kural eşleştiyse} \\ 1 & \text{aksi halde} \end{cases}
$$

- İki güçlü eşleşme (ağırlık 1,0 + 1,0) tam doygunluk sağlar. Aynı kuralın bir maddede birden çok eşleşmesi **tek** sayılır; çakışan eşleşmelerden en ağırı tutulur.
- **Artırıcılar (amplifier):** “derhal”, “gerekçe göstermeksizin”, “tazminatsız”, “süresiz”, “hiçbir şekilde” vb.
- **Negatif kurallar:** “taraflardan her biri”, “haklı/geçerli neden”, “KVKK'ya uygun”, “kusurları oranında”, “TÜFE” vb. Riski siler değil, **yarıya** indirir. Negatif kural **yalnızca pozitif eşleşmeyle aynı cümlede** geçerse sayılır; maddenin sonuna eklenen ilgisiz bir “taraflardan her biri …” cümlesi puanı düşürmez.
- **Olumsuz fiiller:** Tetik fiili olumsuz olan eşleşmeler (“feshedemez”, “sona erdiremez”, “iptal edemez”, “sınırlanamaz”, “sınırlı değildir”; *-mez/-maz/-emez/-amaz/-meyecek* ekleri) pozitif sayılmaz. Bir cümledeki fesih/sınırlama/yenileme fiillerinin hepsi olumsuzsa o cümledeki diğer ipuçları (“gerekçe göstermeksizin”) da sayılmaz.
- **ext — çıkarılan değer bonusu** (eşikler `config.py` içinde; toplam en fazla 0,3):

| Koşul | Kategori | Bonus |
|---|---|---|
| Cezai şart tutarı ≥ 100.000 TL / ≥ 25.000 TL | Cezai şart | +0,3 / +0,2 |
| Aylık bedelin ≥ 3 katı (“3 aylık kira bedeli”) | Cezai şart | +0,2 |
| Bildirim süresi ≤ 7 gün / ≤ 15 gün | Tek taraflı fesih, otomatik yenileme | +0,3 / +0,15 |
| Rekabet yasağı süresi > 2 yıl (TBK m. 444–447 ile ilişkili) — yalnızca maddede “rekabet / rakip / çalışmayacak / faaliyette bulunmayacak / ayrıldıktan sonra” gibi bağlam varsa | Gizlilik / rekabet | +0,3 |
| Yıllıklandırılmış faiz/artış oranı ≥ %50 (“aylık %8” → %96) | Cezai şart, otomatik yenileme | +0,2 |

**Değer çıkarımı:** Süreler gün cinsine çevrilir: ondalıklar (“1,5 yıl” → 547 gün, “0,5 ay” → 15 gün), yazıyla sayılar (yalnızca tam kelime: “son gün” 10 gün sayılmaz) ve ardışık birimler tek süre olarak toplanır (“2 yıl 6 ay” → 910 gün, “1 ay 15 gün” → 45 gün). USD / EUR / GBP tutarları `config.FX_RATES_TRY` içindeki **yaklaşık, sabit kurla** (güncel kur değildir; yalnızca bonus eşiklerini karşılaştırmak için) TL'ye çevrilir: “500.000 USD” TL eşiklerine göre değerlendirilir.

**Kategori puanı:** $\text{kat}_k = \min\big(100,\ \max_i s_i + 0{,}15 \sum_{j \ne \max} s_j\big)$

Formüldeki $s_i$ ve $\max_i s_i$ **yalnızca eşik ve üstü** (`config.CLAUSE_RISK_THRESHOLD`, şu an 25) madde puanlarıdır: **eşik altı bulgular kategori puanına ve toplam skora girmez.** Riskli (eşik üstü) madde yoksa **toplam skor ve tüm kategori puanları 0**'dır. Eşik tek yerden (`config.py`) okunur; skorlayıcı, "riskli madde" sayacı, arayüz ve raporlar aynı değeri kullanır.

**Toplam skor:**

$$
\text{ağırlıklı\_ortalama} = \sum_k \frac{w_k}{100}\,\text{kat}_k, \qquad
\text{toplam} = \min\Big(100,\ \max\big(\text{ağırlıklı\_ortalama},\ 0{,}8 \times \max_i s_i\big)\Big)
$$

- $w_k$ kategori ağırlıklarıdır ve **tek kaynağı `data/risk_lexicon.json`** dosyasındaki `weight` alanıdır (şu an: tek taraflı fesih **25**, cezai şart **25**, sorumluluk reddi **20**, otomatik yenileme **15**, gizlilik/rekabet **15**). Toplam 100 değilse sözlük yüklenirken `LexiconError` verilir.
- $\max_i s_i$ sözleşmedeki en yüksek madde puanıdır: tek bir kritik madde ağırlıklı ortalamada “seyrelip” toplamı düşük gösteremez (100 puanlık tek madde → toplam en az 80).
- **Seviye tabanı:** Herhangi bir madde *kritik* (≥ 75) ise sözleşme seviyesi en az **yüksek** olur (`config.CRITICAL_CLAUSE_MIN_LEVEL`).
- Sonuç tek ondalığa yuvarlanır.

**Düşük puanlı eşleşmeler (eşik altı bulgular).** Bir kural eşleşip madde puanı eşiğin altında kalırsa (ör. “taraflar … karşılıklı anlaşarak sona erdirebilir” → 12,5 puan) bulgu silinmez: arayüzde “Düşük puanlı eşleşmeleri de göster” ile, HTML raporda “Düşük puanlı eşleşmeler (eşik altı; skora dahil edilmedi)” bölümünde, CLI'da sayı olarak ve JSON'da (`counts_toward_score`, `low_score_match_count`) görünür; ama **skora girmez**. Böylece “riskli madde yok ama kategori puanı var” tutarsızlığı olmaz.

Skorun sözleşme uzunluğuna ve riskli madde sayısına tepkisi (risksiz madde eklemek toplamı değiştirmez; aynı kategoriden madde eklemek yavaş, farklı kategoriden eklemek hızlı artırır) ve eşik altı bulguların çıkarılmasının dev sözleşmelerindeki etkisi aşağıdaki bloktadır (formül bu araçla değiştirilmez; yalnızca gözlenir).

<!-- EVAL-SKOR:BEGIN (otomatik üretilir: python -m src.evaluation.skor_ornegi --out docs/degerlendirme/05_skor_esik_etkisi --update-readme) -->

### Skor: eşik altı bulgular ve skorun davranışı

Sözlük v1.4. Eşik (`config.CLAUSE_RISK_THRESHOLD`) = 25. **Kategori ve toplam skor yalnızca eşik ve üstü bulgulardan hesaplanır**; eşik altı bulgular “düşük puanlı eşleşme” olarak listede/raporda görünür, skora girmez. Formül değiştirilmedi. Sayıların hepsi gerçek tarama çıktısıdır; örnek sözleşmeler sentetik cümlelerden kurulmuştur.

#### Eşik altı bulguların skordan çıkarılmasının etkisi (dev sözleşmeleri)

| Sözleşme | Riskli madde | Düşük puanlı eşleşme | Toplam (eski) | Toplam (yeni) | Seviye (eski → yeni) |
|---|---|---|---|---|---|
| abonelik_sozlesmesi_1.docx | 14 | 0 | 95.9 | 95.9 | kritik → kritik |
| abonelik_sozlesmesi_2.pdf | 1 | 3 | 32.0 | 32.0 | orta → orta |
| ek_dev_abonelik_sentetik.txt | 9 | 1 | 75.2 | 74.6 | kritik → yüksek **← seviye değişti** |
| ek_dev_is_sentetik.txt | 6 | 2 | 64.0 | 64.0 | yüksek → yüksek |
| ek_dev_kira_sentetik.txt | 6 | 2 | 80.0 | 80.0 | kritik → kritik |
| is_sozlesmesi_1.docx | 14 | 0 | 83.0 | 83.0 | kritik → kritik |
| is_sozlesmesi_2.pdf | 2 | 3 | 80.0 | 80.0 | kritik → kritik |
| kira_sozlesmesi_1.docx | 11 | 0 | 90.4 | 90.4 | kritik → kritik |
| kira_sozlesmesi_2.pdf | 3 | 3 | 72.0 | 72.0 | yüksek → yüksek |

**Seviyesi değişen sözleşme:** `ek_dev_abonelik_sentetik.txt` (75.2 kritik → 74.6 yüksek).

Kategori puanı değişenler (eski → yeni):

- `abonelik_sozlesmesi_2.pdf` · Sorumluluk Reddi / Sınırlama: 20.0 → 0.0
- `abonelik_sozlesmesi_2.pdf` · Gizlilik / Rekabet Yasağı: 21.9 → 0.0
- `ek_dev_abonelik_sentetik.txt` · Sorumluluk Reddi / Sınırlama: 84.8 → 81.8
- `ek_dev_is_sentetik.txt` · Tek Taraflı Fesih: 55.0 → 51.2
- `ek_dev_kira_sentetik.txt` · Tek Taraflı Fesih: 12.5 → 0.0
- `ek_dev_kira_sentetik.txt` · Otomatik Yenileme: 82.2 → 80.0
- `is_sozlesmesi_2.pdf` · Tek Taraflı Fesih: 41.2 → 37.5
- `kira_sozlesmesi_2.pdf` · Tek Taraflı Fesih: 28.4 → 25.0
- `kira_sozlesmesi_2.pdf` · Sorumluluk Reddi / Sınırlama: 43.0 → 40.0

#### Skor örneği 1: riskli maddeler sabit, risksiz madde ekleniyor

Sabit riskli maddeler: A12, I11, A4 (fesih, cezai şart, sorumluluk reddi).

| Risksiz madde | Riskli madde | En yüksek madde puanı | Ağırlıklı ortalama | 0,8 × en yüksek | **Toplam** | Seviye | Toplamı belirleyen |
|---|---|---|---|---|---|---|---|
| 0 | 3 | 90.0 | 55.0 | 72.0 | **72.0** | yüksek | 0,8 × en yüksek madde (taban) |
| 3 | 3 | 90.0 | 55.0 | 72.0 | **72.0** | yüksek | 0,8 × en yüksek madde (taban) |
| 6 | 3 | 90.0 | 55.0 | 72.0 | **72.0** | yüksek | 0,8 × en yüksek madde (taban) |
| 12 | 3 | 90.0 | 55.0 | 72.0 | **72.0** | yüksek | 0,8 × en yüksek madde (taban) |
| 24 | 3 | 90.0 | 55.0 | 72.0 | **72.0** | yüksek | 0,8 × en yüksek madde (taban) |
| 48 | 3 | 90.0 | 55.0 | 72.0 | **72.0** | yüksek | 0,8 × en yüksek madde (taban) |

Gözlem: risksiz madde sayısı 0 → 48 olurken toplam skor 72.0 → 72.0 (**değişmedi**: formül sözleşme uzunluğuna değil, kategori puanlarına ve en yüksek madde puanına bakar; seyrelme yok).

#### Skor örneği 2: aynı kategoriden riskli madde sayısı artıyor (hepsi cezai şart)

| Riskli madde (cezai şart) | Riskli madde | En yüksek madde puanı | Ağırlıklı ortalama | 0,8 × en yüksek | **Toplam** | Seviye | Toplamı belirleyen |
|---|---|---|---|---|---|---|---|
| 1 | 1 | 70.0 | 17.5 | 56.0 | **56.0** | yüksek | 0,8 × en yüksek madde (taban) |
| 2 | 2 | 70.0 | 19.2 | 56.0 | **56.0** | yüksek | 0,8 × en yüksek madde (taban) |
| 3 | 3 | 70.0 | 21.8 | 56.0 | **56.0** | yüksek | 0,8 × en yüksek madde (taban) |
| 4 | 4 | 100.0 | 25.0 | 80.0 | **80.0** | kritik | 0,8 × en yüksek madde (taban) |
| 5 | 5 | 100.0 | 25.0 | 80.0 | **80.0** | kritik | 0,8 × en yüksek madde (taban) |
| 6 | 6 | 100.0 | 25.0 | 80.0 | **80.0** | kritik | 0,8 × en yüksek madde (taban) |

Gözlem: 1 → 6 riskli maddede toplam 56.0 → 80.0. Toplamın ilk değiştiği nokta 4. madde: en yüksek madde puanı 100.0 olunca 0,8 × en yüksek terimi devreye giriyor. Aynı kategorideki ek maddeler kategori puanına yalnızca 0,15 katsayısıyla eklenir ve kategori ağırlığı (25) ile çarpılır; toplamı asıl oynatan en yüksek madde puanıdır.

#### Skor örneği 3: farklı kategorilerden riskli madde ekleniyor

| Riskli madde (her biri farklı kategori) | Riskli madde | En yüksek madde puanı | Ağırlıklı ortalama | 0,8 × en yüksek | **Toplam** | Seviye | Toplamı belirleyen |
|---|---|---|---|---|---|---|---|
| 1 | 1 | 90.0 | 22.5 | 72.0 | **72.0** | yüksek | 0,8 × en yüksek madde (taban) |
| 2 | 2 | 90.0 | 40.0 | 72.0 | **72.0** | yüksek | 0,8 × en yüksek madde (taban) |
| 3 | 3 | 90.0 | 55.0 | 72.0 | **72.0** | yüksek | 0,8 × en yüksek madde (taban) |
| 4 | 4 | 90.0 | 67.0 | 72.0 | **72.0** | yüksek | 0,8 × en yüksek madde (taban) |
| 5 | 5 | 90.0 | 79.0 | 72.0 | **79.0** | kritik | ağırlıklı ortalama |

Gözlem: yeni bir kategorinin devreye girmesi ağırlıklı ortalamayı artırır; ortalama, en yüksek maddeden gelen tabanı aşana kadar toplam tabanda kalır.

#### Hocanın gözlemi: 16 maddenin 7'si riskli

Gerçek çıktı: 16 madde, 7 riskli → toplam **86.5** (kritik). Toplam, madde sayısına değil kategori puanlarına ve en yüksek madde puanına bağlıdır; çok sayıda riskli madde farklı kategorilerdeyse hızla yükselir. (Hocanın 16 maddesi elimizde olmadığı için sayı birebir aynı değildir; hocanın denemesinde 7 riskli madde 80 / kritik vermişti.)

<!-- EVAL-SKOR:END -->

### Taraf perspektifi

Kullanıcı arayüzde (“Ben hangi tarafım?”) veya CLI'da (`--taraf`) tarafını seçer: `zayif` = kiracı / çalışan / abone (varsayılan), `guclu` = kiraya veren / işveren / şirket. Sözlükte `"party_sensitive": true` olan kategorilerde (tek taraflı fesih, otomatik yenileme) her cümlenin öznesi taraf kelimelerinden çıkarılır (`src/workflow/perspective.py`; ek almamış ilk taraf kelimesi: kiraya veren/kiracı, işveren/işçi, şirket/abone/üye …):

| Cümlenin öznesi | Sonuç |
|---|---|
| Karşı taraf (“Kiraya veren dilediği zaman feshedebilir”) veya taraf yok (“Sözleşme kendiliğinden yenilenir”) | Kural olduğu gibi uygulanır |
| Kullanıcı, kısıtlama yok (“Üye dilediği zaman sona erdirebilir”, cayma hakkı) | Kullanıcı lehine — risk sayılmaz |
| Kullanıcı, kısıtlama var (“Abone **ancak** 60 gün önceden sona erdirebilir”, “Kiracı **en az 90 gün önce** bildirimde bulunmadıkça … yenilenir”) | Risk sayılır (`user_restriction_rules`) |

Özne tespiti sezgiseldir; yan cümleli veya edilgen yapılarda yanılabilir.

### Örnek hesap (`kira_sozlesmesi_1.docx`)

Madde 8.1: *“Kiraya Veren, herhangi bir gerekçe göstermeksizin ve tazminat ödemeksizin, 7 (yedi) gün önceden bildirimde bulunarak sözleşmeyi tek taraflı olarak feshedebilir.”*

| Bileşen | Değer |
|---|---|
| Pozitif kurallar | TTF-01 (1,0) + TTF-04 (0,6) → base = min(1; 1,6/2) = **0,80** |
| Artırıcılar | TTF-A01 “gerekçe göstermeksizin” (0,3) + TTF-A02 “tazminat ödemeksizin” (0,2) → amp = **0,50** |
| Değer bonusu | Bildirim süresi 7 gün ≤ 7 → ext = **0,30** |
| Negatif | yok → neg = 1 |
| **Madde puanı** | 100 × min(1; 0,80 + 0,50 + 0,30) × 1 = **100,0 (kritik)** |

Kategori puanları: fesih 100,0 · cezai şart 86,5 · sorumluluk 100,0 · yenileme 88,2 · gizlilik 70,0

Ağırlıklı ortalama = 0,25·100 + 0,25·86,5 + 0,20·100 + 0,15·88,2 + 0,15·70 = **90,4**; 0,8 × en yüksek madde puanı = 0,8 × 100 = 80,0
Toplam = max(90,4; 80,0) = **90,4 → Kritik (uzmana danış)** (kiracı perspektifi; `--taraf guclu` ile kiraya verenin fesih hakkı risk sayılmaz ve toplam 72,0 → Yüksek olur)

Arayüz ve HTML rapordaki **“Skor nasıl hesaplandı?”** bölümü bu dökümü her sözleşme için otomatik üretir (`explain_score()`).

---

## 8. Risk sözlüğüne kural, bilgi tabanına not ekleme

### Yeni regex kuralı

`data/risk_lexicon.json` içinde ilgili kategoriye ekleyin:

```json
{"id": "CS-13", "pattern": "vazgeçme\\s+bedel\\w*", "weight": 0.8, "description": "Vazgeçme bedeli"}
```

- Desenler, metin **`tr_lower()`** ile küçültüldükten sonra `re.IGNORECASE | re.UNICODE` ile uygulanır; desenleri küçük harfle yazın. (`tr_lower`, “İ→i”, “I→ı” dönüşümünü doğru yapar ve metnin uzunluğunu korur; bu sayede eşleşme konumları orijinal metne birebir karşılık gelir.)
- Türkçe çekim eklerini kapsamak için `\w*` veya alternatifler kullanın: `fesh(ed|et)(ebilir|me\s+hakkı)`.
- JSON içinde ters bölü işaretleri çift yazılır (`\\s`).
- `weight`: 0,4 (zayıf ipucu) – 1,0 (açık ifade). `negative_rules` girdileri ağırlık almaz (puanı yarıya indirir); bir negatif kuralda `"suppresses_positives": true` varsa kural puanı yarıya indirmez, kendisiyle ÖRTÜŞEN pozitif eşleşmeleri eler (ceza terimi doğrudan olumsuzlanıyorsa: “cezai şart ödemeksizin”); şu an yalnızca `CS-N04`; `amplifiers` girdileri `bonus` alır.
- Kategori ağırlıklarının (`weight`) **tek kaynağı bu dosyadır** (`config.py`'de ağırlık yoktur); toplamları 100 olmalıdır, aksi halde `LexiconError` fırlatılır. Kategori anahtarları `config.CATEGORIES` ile aynı olmalıdır.
- Desendeki kaçış dizileri (`\S`, `\W`, `\D` …) küçültülmez; yalnızca harfler `tr_lower` ile küçültülür.
- `"party_sensitive": true` kategorilerde `user_restriction_rules` (kullanıcıyı kısıtlayan ifadeler) ve `user_restriction_mode` tanımlanır: `"replace"` (fesih — kısıtlama varsa yalnızca kısıtlama kuralları sayılır) veya `"keep"` (yenileme — asıl kurallar da korunur, çünkü yenileme yine kendiliğinden işler). Bkz. §7 “Taraf perspektifi”.
- Ekledikten sonra testleri ve değerlendirmeyi çalıştırın: `pytest -v` ve `python cli.py evaluate`.

### Yeni hukuki not

`data/knowledge_base/` altına yeni bir `.md` dosyası ekleyin:

```markdown
---
id: tbk_xxx_ornek
title: Not başlığı
source: 6098 sayılı Türk Borçlar Kanunu m. XXX
categories: [cezai_sart]
contract_types: [kira]
---
3–8 cümlelik sade hukuki not. Emin olunmayan madde numarası veya oran yazılmamalı;
uydurma içtihat/karar numarası kullanılmamalıdır.
```

`contract_types` isteğe bağlıdır (kira / iş / abonelik); belirtilirse aynı türdeki sözleşmelerde nota küçük bir bonus (+0,1), farklı türlerde ceza (−0,1) uygulanır. `applies_when` (isteğe bağlı) bir düzenli ifadedir: doluysa not yalnızca bulgunun madde metni (küçük harfe çevrilmiş) bu ifadeyle eşleşirse getirilir (ör. TBK m. 344 notu yalnızca “artır / artış / TÜFE / yüzde / oran” geçen maddelerde gelir; yalnızca “kendiliğinden yenilenir” diyen maddede gelmez). Bozuk ifade açılışta hata verir. RAG indeksi her açılışta bellekte yeniden kurulur (diske pickle/joblib yazılmaz), bu yüzden bilgi tabanındaki değişiklikler hemen görülür.

### Geri bildirimlerin kullanımı

`python -m src.human.feedback` komutu, kural bazında “kabul / yanlış alarm / kaçırılan risk” sayılarını ve yanlış alarm oranını gösterir. Bu bilgi **gelecekte kural ağırlıklarını elle ayarlamak için** kullanılabilir; sistem ağırlıkları otomatik olarak değiştirmez.

---

## 9. Değerlendirme

### 9.1 İki küme: dev ve test

| Küme | İçerik | Etiket birimi | Ne için kullanılır |
|---|---|---|---|
| **dev** | `data/contracts/` altındaki 6 sentetik sözleşme + 3 ek sentetik dosya (`ek_dev_*_sentetik.txt`, hoca değerlendirmesi sonrası eklendi) + `data/labels/gold_labels.csv` | Madde (sistemin bölücüsüyle hizalı) | Sözlük geliştirme ve **eşik seçimi** (yalnızca burada) |
| **test** | `data/labels/test_set/` — 10 **sentetik** sözleşmenin düz metni + ayrı CSV; sözlüğü ve sistem çıktısını görmeyen iki yapay zekâ etiketledi, ayrışan birimlere öğrenci karar verdi | Paragraf / cümle, **karakter aralığı** `(start, end)` | Ayrı tutulan ölçüm; **eşik ve sözlük ayarlanmaz** |

Test kümesinin biçimi, etiketleme yönergesi (kategori tanımları, örnekler, “kimin aleyhine” kuralı) ve fotoğraf (OCR) düzeni [`data/labels/test_set/README.md`](data/labels/test_set/README.md) içindedir (`python -m src.evaluation.testset check`). Mevcut küme yönergede önerilen iki insan etiketleyicili süreçle **hazırlanmamıştır** ([`annotators/uyum.md`](data/labels/test_set/annotators/uyum.md)); sonuçları gerçek sözleşmelere genellenemez.

Ayrımı koruyan mekanizmalar: (1) `evaluate --set test --tune` reddedilir; (2) test eşikleri dev'de dondurulmuş `data/labels/eval_thresholds.json` dosyasından okunur ve dosya yoksa test çalışmaz; (3) eşikler dondurulduktan sonra `risk_lexicon.json` değişirse rapor “sözlük değişmiş, test bağımsız sayılamaz” uyarısı verir (dosyanın sha256'sı karşılaştırılır).

### 9.2 Yapılar

Üç yapı da aynı kural bulgularından başlar; **kullanıcıya gösterilen risk skoru hiçbir yapıda değişmez**, ayarlamalar yalnızca değerlendirme tahminidir.

| Yapı | Tahmin kuralı |
|---|---|
| **A** Yalnızca regex | Kategori eşleşmesi **ve** madde puanı ≥ 25 |
| **B** Regex + RAG | A'nın tahmini, RAG'in getirdiği **ilk notun bonussuz ham benzerliği** (kategori / sözleşme türü bonusu eklenmeden önceki TF-IDF kosinüsü) τ'nun altındaysa **düşürülür** |
| **C** Regex + RAG + LLM | B'nin üstüne, LLM'in **tüm maddeler** (kural eşleşmeyenler dahil) için verdiği kategori kararı: LLM, puanı eşiğin altındaki bir tahmini **silebilir** ve kuralın bulmadığı bir kategoriyi **ekleyebilir** |

C'nin ayrıntıları: LLM'e kural puanı, regex eşleşmesi ya da RAG notu verilmez (bağımsız karar); istem `prompts.build_classifier_prompt` içindedir. **LLM önbelleği değerlendirmede kapalıdır.** **C için Ollama (ya da başka bir LLM) gerekir**; erişilemezse C, B'nin kopyası gibi gösterilmez, raporda **“ölçülmedi”** yazar. Çalışan model adı, önbellek durumu, sıcaklık/tohum, çağrı sayısı ve LLM'in sildiği/eklediği tahminlerin doğruluğu sonuç dosyasına (`evaluation_*.md/.json`) yazılır. Harici (OpenAI-uyumlu) API seçiliyse maddeler dışarı gideceği için `--allow-external-llm` onayı gerekir.

### 9.3 Hizalama ve sayım

- Sistem maddesi, bir gold aralığıyla **en az %50 örtüşürse** (kesişim ÷ kısa olan aralığın uzunluğu) eşleşir. Sistem maddelerinin ham metindeki konumu, kelime düzeyinde hizalamayla (`src/evaluation/alignment.py`) bulunur; aynı yöntem fotoğrafın OCR metni için de çalışır.
- Eşleşen gold biriminin kategorisini tahmin eden sistem → **TP**; tahmin etmeyen → **FN**. **Gold ile eşleşmeyen** (ya da eşleştiği gold birimlerinde o kategori bulunmayan) her sistem tahmini → **yanlış alarm (FP)**.
- Dev kümesinde madde numarası + metin öneki + bulanık eşleştirme (`SequenceMatcher ≥ 0,85`) kullanılır.

### 9.4 İstatistik

Her metrik için **1000 örneklemli bootstrap %95 güven aralığı** (yüzdelik; birimler yerine koyarak çekilir, tohum 42; yapılar aynı örneklemleri paylaşır). **A–B ve A–C için McNemar testi** (tam iki yanlı; birim: etiket birimi × kategori hücresi). **Desteği (gold pozitif sayısı) 0 olan kategoriler makro ortalamaya katılmaz**; bir bootstrap örnekleminde desteği 0 kalan kategori de o örneklemin makrosundan çıkarılır.

### 9.5 Komutlar

```bash
python cli.py evaluate --set dev --tune --update-readme   # eşikleri dev'de seç + dondur + README'yi güncelle
python cli.py evaluate --set dev --include-ocr            # + sentetik taranmış PDF karşılaştırması
python cli.py evaluate --set test --update-readme         # bağımsız test (eşik ayarı yok)
python -m src.evaluation.c_olcum                          # C'yi dev'de ölç (Ollama gerekir; kesilirse kaldığı yerden sürer)
```

Çıktılar `data/results/` altına yazılır: `evaluation_{küme}_{zaman}.csv/.md/.json`, `evaluation_detail_{küme}_{zaman}.csv` (kategori bazlı TP/FP/FN/destek/P/R/F1 + güven aralıkları). Arayüzdeki **🧪 Değerlendirme** sayfası son sonucu gösterir.

`c_olcum` yalnızca C'nin silme eşiğini seçer (B'nin τ'su değişmez), küme küme A/B/C tablosunu `docs/degerlendirme/07_c_dev_olcum.md` dosyasına, insan değerlendirmesi örneklemini `08_insan_degerlendirme_25.csv` dosyasına yazar. Ölçümde devre kesici ve 180 sn toplam süre sınırı yoktur; çağrı başına zaman aşımı geçerlidir; zaman aşımı ve bozuk cevaplar sayılır. Ön deneme ve açıklama hataları: `docs/degerlendirme/06_c_deneme.md`.

### 9.6 Eşikler: yalnızca dev'de, gerekçesiyle

Önceki sürümde sabit `40` (RAG) ve `50` (LLM) eşikleri vardı; bunların arkasında bir seçim prosedürü yoktu ve **kaldırıldı**. Yerine:

- **B için τ (ham benzerlik):** 0,00–0,50 arasında 0,02 adımlı ızgaradan, **dev kümesinde en yüksek mikro-F1'i veren** değer seçilir; eşitlikte **en küçük** τ (daha az müdahale). τ = 0 ise B ≡ A'dır. Ham benzerlik kullanılır çünkü kategori bonusu ilk notun kategorisini neredeyse her zaman bulgu kategorisiyle uyumlu yapar; bu uyum ayırt edici değildir.
- **C için silme eşiği:** LLM'in bir tahmini silebilmesi için kuralın madde puanının bu değerin altında olması gerekir (güçlü kural kanıtı tek başına LLM'e yenilmesin). Izgara `0, 30, 40, 50, 60, 70, 80, 101` (0: hiç silme, 101: her zaman); ölçüt B ile aynıdır. LLM erişilemeyen bir makinede seçilemez; bu durumda dosyada boş kalır ve C ölçülmez.
- Seçilen değerler ve tüm ızgara `data/labels/eval_thresholds.json` içinde dondurulur; test kümesi bunları **değiştiremez**. Aşağıdaki blok bu dosyadan üretilir.

<!-- EVAL-THRESHOLDS:BEGIN (otomatik üretilir: python cli.py evaluate --set dev --tune --update-readme) -->

#### Dev'de seçilen eşikler

Seçim tarihi: 2026-12-24T20:13:23 · dev birim sayısı: 179 · ölçüt: dev kümesinde en yüksek mikro-F1; eşitlikte daha küçük eşik (daha az müdahale).

| Eşik | Değer |
|---|---|
| B: ilk notun ham benzerliği ≥ τ | **0.0** |
| C: LLM, puanı bu değerin altındaki tahmini silebilir | **30.0** |

**B için τ ızgarası** (dev; her satır o τ ile B'nin mikro ölçüleri):

| τ | Precision | Recall | F1 (mikro) | Tahmin sayısı |
|---|---|---|---|---|
| 0.00 ← seçilen | 0.868 | 0.952 | 0.908 | 68 |
| 0.04 | 0.868 | 0.952 | 0.908 | 68 |
| 0.08 | 0.868 | 0.952 | 0.908 | 68 |
| 0.12 | 0.868 | 0.952 | 0.908 | 68 |
| 0.16 | 0.859 | 0.887 | 0.873 | 64 |
| 0.20 | 0.836 | 0.742 | 0.786 | 55 |
| 0.24 | 0.881 | 0.597 | 0.712 | 42 |
| 0.28 | 0.903 | 0.452 | 0.602 | 31 |
| 0.32 | 0.875 | 0.339 | 0.488 | 24 |
| 0.36 | 0.769 | 0.161 | 0.267 | 13 |
| 0.40 | 0.667 | 0.097 | 0.169 | 9 |
| 0.44 | 0.333 | 0.016 | 0.031 | 3 |
| 0.48 | 0.333 | 0.016 | 0.031 | 3 |

**C için silme eşiği ızgarası** (LLM: `ollama:qwen3:4b`):

| Silme eşiği | Precision | Recall | F1 (mikro) | Tahmin sayısı |
|---|---|---|---|---|
| 0 | 0.517 | 0.968 | 0.674 | 116 |
| 30 ← seçilen | 0.522 | 0.968 | 0.678 | 115 |
| 40 | 0.522 | 0.968 | 0.678 | 115 |
| 50 | 0.522 | 0.968 | 0.678 | 115 |
| 60 | 0.522 | 0.968 | 0.678 | 115 |
| 70 | 0.518 | 0.952 | 0.670 | 114 |
| 80 | 0.513 | 0.935 | 0.663 | 113 |
| 101 | 0.505 | 0.903 | 0.647 | 111 |

<!-- EVAL-THRESHOLDS:END -->

### 9.6b Sözlük, skorlayıcı ve tespit zincirinin dondurulması

Test kümesi ölçülene kadar **bir sözleşmeden bulgu çıkmasını ve skorunu belirleyen her şey değişmez.** `data/labels/dondurulmus_surum.json` şunları kaydeder: sözlük sürümü ve sha256, `scorer.py` sha256, skor sabitleri sha256'sı, **tespit zinciri** (aşağıdaki dosyalar, tek tek sha256 ve gerekçesiyle) ve onların kullandığı `config.py` sabitlerinin sha256'sı, dondurma zamanı ve gerekçesi. Hash'ler satır sonundan bağımsızdır (Windows'ta CRLF'e dönen klonlar sahte fark üretmez).

| Dondurulan dosya | Neden |
|---|---|
| `data/risk_lexicon.json`, `src/workflow/scorer.py`, skor sabitleri | Kurallar, ağırlıklar, eşik ve skor formülü |
| `src/workflow/scanner.py` | Regex taraması, olumsuz fiil ayıklama, karşı kanıt, `suppresses_positives`, taraf kısıtlaması: bulguyu üreten çekirdek |
| `src/workflow/segmenter.py` | Maddelere/cümlelere bölme: tespit birimi ve “aynı cümle” kuralı |
| `src/workflow/cleaner.py` | Metin temizleme ve Türkçe harf dönüşümü (`tr_lower`): kurallar temizlenmiş metinde çalışır |
| `src/workflow/reader.py`, `src/workflow/ocr.py` | PDF/DOCX/TXT okuma ve OCR (taranmış sayfa kararı, fotoğraf ön işleme): kurallara giren metni üretir; fotoğraf ölçümü ocr.py'ye bağlıdır |
| `src/workflow/perspective.py` | Cümle öznesi / kullanıcı tarafı: fesih ve yenileme bulgularının sayılıp sayılmayacağı |
| `src/workflow/extractor.py` | Tutar/süre/oran çıkarımı: skordaki değer bonusunu besler |
| `src/workflow/pipeline.py` | Adımların sırası, sözleşme türü |
| `src/models.py` | `positive_matches`, `has_negative`, `counts_toward_score` skor hesabına girer |
| `config.py` sabitleri | `CATEGORIES`, `LEVEL_ORDER`, `DEFAULT_PERSPECTIVE`, `PERSPECTIVES`, `MAX_PARAGRAPH_CHARS`, `MIN_CLAUSE_CHARS`, `SUPPORTED_EXTENSIONS`, `IMAGE_EXTENSIONS`, `OCR_*` (dil, DPI, sayfa/piksel sınırı, Tesseract ayarı) |

Kapsam **dışı** (neden): `src/agents` (açıklama ve ikinci görüş; skoru değiştiremez, orkestratör denetler), `src/tools` (RAG/LLM), `src/report`, `src/human`, `src/evaluation` (ölçüm aracı; tespit değil), `src/utils.py`, `app.py`, `cli.py`, `src/compare.py` (workflow zincirinde yok). Harici kütüphane sürümleri (pdfplumber, python-docx, Tesseract vb.) dondurulmaz; farklı sürüm farklı metin çıkarabilir.

- Zincirin **tam** olduğu bir testle doğrulanır: `import src.workflow.pipeline` ile yüklenen her `src` modülü dondurulmuş olmalıdır; yeni bir tespit dosyası eklenirse test düşer.
- Her değerlendirme raporunun başında “Dondurulan sürüm” satırı sürümü ve hash'leri yazar; fark varsa **⚠️ uyarı** verir (hangi dosya değiştiği adıyla yazılır) ve test ölçümü bağımsız sayılmaz.
- `tests/test_freeze.py` dondurulmuş hash'leri güncel dosyalarla karşılaştırır; bilerek değişiklik yapıldıysa test düşer.
- Denetim / yeniden dondurma: `python -m src.evaluation.freeze check` · `python -m src.evaluation.freeze write --reason "…"` (yeniden dondurmak, o ana kadarki test sonuçlarını “yanmış” sayar).

**C'nin ayarları** (model ve digest, istemler, sıcaklık, tohum, eşikler) ayrıca `data/labels/c_ayarlari.json` içinde dondurulmuştur; test kümesi bu ayarlarla ölçüldü (`docs/degerlendirme/10_test_olcum.md`). `python -m src.evaluation.c_freeze check` farkı gösterir; `tests/test_llm_measurement.py` ve test kümesi raporu da denetler. C'ye ait sayılar tek ve küçük bir modele (`qwen3:4b`) aittir; bütün LLM'lere genellenemez.

### 9.7 Sonuçlar

> Bu bölümdeki sayıların hiçbiri elle yazılmamıştır; `--update-readme` ile `evaluate` çıktısından üretilir. **Dev sonuçları, sözlüğün geliştirildiği küçük ve sentetik bir kümede ölçüldüğü için iyimserdir ve genellenemez.**

<!-- EVAL-DEV:BEGIN (otomatik üretilir: python cli.py evaluate --set dev --update-readme) -->

#### Değerlendirme sonuçları — DEV (geliştirme, sentetik) kümesi

Tarih: 2026-12-25T01:21:26 · Belge: 9 · Etiketli birim: 179 · Hiçbir gold ile eşleşmeyen sistem maddesi (yanlış alarm havuzu): 0 · Sistem maddesi bağlanamayan gold birimi: 0

- **Hizalama:** sistem maddesi ile gold aralığı ≥ %50 örtüşürse eşleşir (kesişim / kısa olan aralığın uzunluğu); gold ile eşleşmeyen tahmin = yanlış alarm (FP).
- **Eşikler (dev'de seçildi, dondurulmuş):** B için ham benzerlik τ = 0.0; C için LLM silme eşiği = 30.0. Seçim ölçütü: dev kümesinde en yüksek mikro-F1; eşitlikte daha küçük eşik (daha az müdahale).
- **Güven aralığı:** 1000 örneklemli yüzdelik bootstrap, %95, birimler üzerinden yerine koyarak (tohum 42); yapılar aynı örneklemleri paylaşır. Makro ortalamaya yalnızca desteği > 0 olan kategoriler girer.
- **Sözlük:** sürüm 1.4 (sha256 b9bf7081d675…)
- **Dondurulan sürüm:** sözlük **v1.4** (sha256 `b9bf7081d675…`), skorlayıcı (sha256 `a97c9fb27a25…`), skor sabitleri (sha256 `4b1990a5fd6c…`), tespit zinciri: 9 dosya + 15 sabit (özet sha256 `5b0b9750f716…`) — ✔ dondurulmuş sürümle aynı (2026-12-24T20:47:15)

##### Genel sonuçlar (mikro; makro = desteği > 0 kategorilerin ortalaması)

| Yapı | Precision | Recall | F1 (mikro) | F1 (makro) |
|---|---|---|---|---|
| A: Yalnızca regex | 0.868 [0.778–0.945] | 0.952 [0.900–1.000] | 0.908 [0.848–0.956] | 0.902 [0.833–0.952] |
| B: Regex + RAG | 0.868 [0.778–0.945] | 0.952 [0.900–1.000] | 0.908 [0.848–0.956] | 0.902 [0.833–0.952] |
| C: Regex + RAG + LLM | 0.522 [0.434–0.611] | 0.968 [0.925–1.000] | 0.678 [0.599–0.753] | 0.684 [0.592–0.755] |

Hücre biçimi: nokta tahmini [%95 aralık].

##### Kategori bazlı sonuçlar (destek = gold pozitif birim sayısı)

| Kategori | Destek | Yapı | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|---|
| Tek Taraflı Fesih | 9 | A | 9 | 4 | 0 | 0.692 [0.429–0.909] | 1.000 [1.000–1.000] | 0.818 [0.600–0.952] |
| Tek Taraflı Fesih | 9 | B | 9 | 4 | 0 | 0.692 [0.429–0.909] | 1.000 [1.000–1.000] | 0.818 [0.600–0.952] |
| Tek Taraflı Fesih | 9 | C | 9 | 20 | 0 | 0.310 [0.151–0.482] | 1.000 [1.000–1.000] | 0.474 [0.263–0.650] |
| Cezai Şart | 17 | A | 16 | 1 | 1 | 0.941 [0.786–1.000] | 0.941 [0.818–1.000] | 0.941 [0.846–1.000] |
| Cezai Şart | 17 | B | 16 | 1 | 1 | 0.941 [0.786–1.000] | 0.941 [0.818–1.000] | 0.941 [0.846–1.000] |
| Cezai Şart | 17 | C | 16 | 4 | 1 | 0.800 [0.600–0.955] | 0.941 [0.818–1.000] | 0.865 [0.727–0.970] |
| Sorumluluk Reddi / Sınırlama | 15 | A | 14 | 2 | 1 | 0.875 [0.692–1.000] | 0.933 [0.769–1.000] | 0.903 [0.762–1.000] |
| Sorumluluk Reddi / Sınırlama | 15 | B | 14 | 2 | 1 | 0.875 [0.692–1.000] | 0.933 [0.769–1.000] | 0.903 [0.762–1.000] |
| Sorumluluk Reddi / Sınırlama | 15 | C | 15 | 17 | 0 | 0.469 [0.294–0.645] | 1.000 [1.000–1.000] | 0.638 [0.454–0.784] |
| Otomatik Yenileme | 9 | A | 8 | 1 | 1 | 0.889 [0.625–1.000] | 0.889 [0.667–1.000] | 0.889 [0.667–1.000] |
| Otomatik Yenileme | 9 | B | 8 | 1 | 1 | 0.889 [0.625–1.000] | 0.889 [0.667–1.000] | 0.889 [0.667–1.000] |
| Otomatik Yenileme | 9 | C | 8 | 9 | 1 | 0.471 [0.222–0.720] | 0.889 [0.667–1.000] | 0.615 [0.347–0.815] |
| Gizlilik / Rekabet Yasağı | 12 | A | 12 | 1 | 0 | 0.923 [0.750–1.000] | 1.000 [1.000–1.000] | 0.960 [0.857–1.000] |
| Gizlilik / Rekabet Yasağı | 12 | B | 12 | 1 | 0 | 0.923 [0.750–1.000] | 1.000 [1.000–1.000] | 0.960 [0.857–1.000] |
| Gizlilik / Rekabet Yasağı | 12 | C | 12 | 5 | 0 | 0.706 [0.462–0.909] | 1.000 [1.000–1.000] | 0.828 [0.632–0.952] |

Desteği 0 olan kategoriler (makroya katılmadı): yok

##### Yapılar arası karşılaştırma (McNemar, tam iki yanlı)

| Karşılaştırma | Yalnızca ilki doğru | Yalnızca ikincisi doğru | p |
|---|---|---|---|
| A–B | 0 | 0 | 1,000 |
| A–C | 47 | 2 | <0,001 |

Birim: (etiket birimi × kategori) hücresi; sonuç = tahminin gold'a eşit olup olmaması. Aynı belgedeki hücreler bağımsız değildir; p değerleri yol göstericidir.

##### B yapısı: A'dan neden farklı / aynı?

B, A'nın 68 tahmininden her birine, getirilen ilk notun **bonussuz ham benzerliğine** bakar; τ = 0.0 altında kalanı düşürür.
- Ham benzerlik, doğru (TP) tahminler: n=59, min 0.128, medyan 0.273, ort. 0.278, maks 0.486
- Ham benzerlik, yanlış alarm (FP) tahminler: n=9, min 0.202, medyan 0.263, ort. 0.311, maks 0.507
- τ altında kalıp düşürülen: **0** (bunların 0'i doğru tahmin, 0'i yanlış alarm).
- **B, A ile aynı çıktı:** hiçbir tahminin ham benzerliği τ'nun altında değil (en düşük = 0.128). RAG bu veride ayırt edici bilgi eklemiyor.
- İlk notun kategorisi bulgu kategorisiyle uyumlu: %97 (kategori bonusu sıralamayı zaten bu yöne çektiği için bu uyum ayırt edici değildir; bu yüzden B'de bonussuz ham benzerlik kullanılır).

##### C yapısı: LLM

- **Ollama (veya başka bir LLM) gereklidir.** Yapılandırılmış model: `ollama:qwen3:4b`; çalışan model: `ollama:qwen3:4b`. Önbellek: kapalı; yanıtlar ölçüm kontrol noktasından okunur/yazılır; sıcaklık 0.0, tohum 42.
- Bu sonuç yalnızca `ollama:qwen3:4b` modeline aittir; başka LLM'lere genellenemez.
- LLM, **tüm** maddelere uygulandı (179 madde; 179 çağrı, 1134 sn); yanıt alınamayan madde: 0 (zaman aşımı 0, bozuk cevap 0).
- LLM'in sildiği tahmin: 1 (doğru olan 0, yanlış alarm 1); eklediği: 48 (doğru 1, yanlış alarm 47); kuralın hiç eşleşmediği maddelerde eklenen: 45.

##### OCR: gerçek telefon fotoğrafları

| Satır | Sonuç |
|---|---|
| OCR (gerçek telefon fotoğrafı) | **ölçülmedi** — fotoğraflar yalnızca test kümesinde (test_set/photos/) değerlendirilir |

##### Sınırlılıklar

- **Küçük örneklem, sentetik dev kümesi:** 9 kurgusal sözleşme, 179 etiketli birim; kategori başına pozitif sayısı Tek Taraflı Fesih 9, Cezai Şart 17, Sorumluluk Reddi / Sınırlama 15, Otomatik Yenileme 9, Gizlilik / Rekabet Yasağı 12 (yukarıdaki *Destek* sütunu). Güven aralıkları geniştir; aralıklar örtüşen yapılar arasındaki farklar anlamlı sayılamaz.
- **Ek sentetik dev örnekleri** (`ek_dev_*_sentetik.txt`, 3 dosya): cümleleri ve ilk etiketleri yapay zekâ önerdi, öğrenci gözden geçirip onayladı; **bağımsız etiketleme değildir.** Etiketler sözlük değişmeden önce donduruldu ve sonuca bakılarak değiştirilmedi. Sözlük bu örneklere (hoca değerlendirmesindeki hatalara) bakılarak geliştirildiği için bu satırlar iyimserdir ve genellenemez.
- Dev etiketleri, sistemin kendi bölücüsünün ürettiği maddelerle hizalanarak üretilmiştir (etiket birimi = sistem birimi). Bu, hizalama hatasını yapay olarak sıfıra yaklaştırır; bağımsız test kümesi bu yüzden ayrıdır.
- Sözlük kuralları ve eşikler bu kümeye bakılarak geliştirilmiştir; bu sayılar genellenebilir performans değil, **geliştirme (iyimser) sonuçlarıdır**.
- Birimler aynı sözleşmelerden geldiği için bootstrap aralıkları (birim düzeyinde yeniden örnekleme) gerçek belirsizlikten dar gösterir.

<!-- EVAL-DEV:END -->

### 9.7b Sözlük önce / sonra (hoca değerlendirmesi sonrası)

Hocanın belgesindeki kaçan ve yanlış alarm veren ifadeler, benzer yeni örneklerle birlikte dev'e eklendi (`data/labels/ek_dev_kaynak.csv`, etiketlerin tek kaynağı; kayıtlar `docs/degerlendirme/`). **Etiketler sözlük değişmeden önce donduruldu**; “önce” eski sözlükle (v1.1), “sonra” yeni sözlükle (v1.4) aynı birimlerde ölçüldü. Ek örnekler sözlük geliştirilirken kullanıldığı için o satırlar **iyimserdir ve genellenemez**. Aşağıdaki blok `python -m src.evaluation.onceki_sonra … --update-readme` çıktısından üretilir.

<!-- EVAL-ONCESONRA:BEGIN (otomatik üretilir: python -m src.evaluation.onceki_sonra --old docs/degerlendirme/risk_lexicon_v1.1_baslangic.json --old-tau 0.0 --out docs/degerlendirme/03_onceki_sonra_son --update-readme) -->

- **Önce:** sözlük v1.1 (sha256 0e70d80b9ce5…), B için τ = 0.0
- **Sonra:** sözlük v1.4 (sha256 b9bf7081d675…), B için τ = 0.0
- **Dondurulan sürüm (şu an):** sözlük **v1.4** (sha256 `b9bf7081d675…`), skorlayıcı (sha256 `a97c9fb27a25…`), skor sabitleri (sha256 `4b1990a5fd6c…`), tespit zinciri: 9 dosya + 15 sabit (özet sha256 `5b0b9750f716…`) — ✔ dondurulmuş sürümle aynı (2026-12-24T20:47:15)
- Bootstrap: 1000 örneklem, %95, tohum 42. Madde puanı eşiği: 25 (değiştirilmedi).
- ⚠️ **Ek 3 dosya SENTETİKTİR.** Cümleleri ve ilk etiketleri yapay zekâ önerdi, öğrenci gözden geçirip onayladı; **bağımsız etiketleme değildir.** Sözlük bu örneklere (hocanın hatalarına) bakılarak geliştirildiği için “sonra” sonuçları iyimsektir ve **genellenemez**. Küçük örneklem: kategori başına 3–11 pozitif; aralıklar geniştir.

#### Önce / sonra (madde düzeyi, mikro)

| Küme | Yapı | Sözlük | TP | FP | FN | Precision | Recall | F1 (mikro) | F1 (makro) |
|---|---|---|---|---|---|---|---|---|---|
| Eski 6 sözleşme (138 birim) | A | önce | 38 | 10 | 3 | 0.792 [0.659–0.914] | 0.927 [0.841–1.000] | 0.854 [0.761–0.927] | 0.846 [0.723–0.921] |
| Eski 6 sözleşme (138 birim) | A | sonra | 38 | 9 | 3 | 0.808 [0.677–0.932] | 0.927 [0.841–1.000] | 0.864 [0.769–0.936] | 0.854 [0.728–0.929] |
| Eski 6 sözleşme (138 birim) | B | önce | 38 | 10 | 3 | 0.792 [0.659–0.914] | 0.927 [0.841–1.000] | 0.854 [0.761–0.927] | 0.846 [0.723–0.921] |
| Eski 6 sözleşme (138 birim) | B | sonra | 38 | 9 | 3 | 0.808 [0.677–0.932] | 0.927 [0.841–1.000] | 0.864 [0.769–0.936] | 0.854 [0.728–0.929] |
| Ek sentetik (3 dosya) (41 birim) | A | önce | 11 | 4 | 10 | 0.733 [0.500–0.941] | 0.524 [0.300–0.750] | 0.611 [0.400–0.783] | 0.489 [0.321–0.597] |
| Ek sentetik (3 dosya) (41 birim) | A | sonra | 21 | 0 | 0 | 1.000 [1.000–1.000] | 1.000 [1.000–1.000] | 1.000 [1.000–1.000] | 1.000 [1.000–1.000] |
| Ek sentetik (3 dosya) (41 birim) | B | önce | 11 | 4 | 10 | 0.733 [0.500–0.941] | 0.524 [0.300–0.750] | 0.611 [0.400–0.783] | 0.489 [0.321–0.597] |
| Ek sentetik (3 dosya) (41 birim) | B | sonra | 21 | 0 | 0 | 1.000 [1.000–1.000] | 1.000 [1.000–1.000] | 1.000 [1.000–1.000] | 1.000 [1.000–1.000] |
| Genişlemiş dev (9 dosya) (179 birim) | A | önce | 49 | 14 | 13 | 0.778 [0.667–0.877] | 0.790 [0.682–0.887] | 0.784 [0.698–0.853] | 0.758 [0.642–0.834] |
| Genişlemiş dev (9 dosya) (179 birim) | A | sonra | 59 | 9 | 3 | 0.868 [0.778–0.945] | 0.952 [0.900–1.000] | 0.908 [0.848–0.956] | 0.902 [0.833–0.952] |
| Genişlemiş dev (9 dosya) (179 birim) | B | önce | 49 | 14 | 13 | 0.778 [0.667–0.877] | 0.790 [0.682–0.887] | 0.784 [0.698–0.853] | 0.758 [0.642–0.834] |
| Genişlemiş dev (9 dosya) (179 birim) | B | sonra | 59 | 9 | 3 | 0.868 [0.778–0.945] | 0.952 [0.900–1.000] | 0.908 [0.848–0.956] | 0.902 [0.833–0.952] |

Makro: desteği > 0 kategoriler. B: ilk notun ham benzerliği ≥ τ (bkz. README 9.2).

#### A için eşiği sabit tutarak: iyileşme sözlükten mi, eşikten mi?

Madde puanı eşiği oynatıldığında A'nın mikro F1'i (aynı birimler). Sabit eşik = 25.

| Küme | Sözlük | 15 | 20 | 25 | 30 | 35 | 40 | 45 | 50 |
|---|---|---|---|---|---|---|---|---|---|
| Eski 6 sözleşme | önce | 0.817 | 0.817 | 0.854 | 0.884 | 0.843 | 0.835 | 0.842 | 0.761 |
| Eski 6 sözleşme | sonra | 0.826 | 0.826 | 0.864 | 0.884 | 0.843 | 0.835 | 0.842 | 0.761 |
| Ek sentetik (3 dosya) | önce | 0.611 | 0.611 | 0.611 | 0.588 | 0.606 | 0.606 | 0.625 | 0.500 |
| Ek sentetik (3 dosya) | sonra | 0.955 | 0.977 | 1.000 | 0.976 | 0.976 | 0.976 | 0.976 | 0.765 |
| Genişlemiş dev (9 dosya) | önce | 0.760 | 0.760 | 0.784 | 0.800 | 0.776 | 0.768 | 0.778 | 0.687 |
| Genişlemiş dev (9 dosya) | sonra | 0.868 | 0.874 | 0.908 | 0.913 | 0.887 | 0.883 | 0.889 | 0.762 |

- **Eski 6 sözleşme:** sabit eşikte sözlük değişimi F1'i +0.010 oynattı (0.854 → 0.864); eski sözlükte yalnızca eşik oynatılsa elde edilebilecek en iyi F1 0.884 (eşik 30, +0.030). Eşik oynatmak sözlük değişimi kadar (ya da daha çok) kazandırıyor; sözlüğün katkısı eşikten ayırt edilemiyor.
- **Ek sentetik (3 dosya):** sabit eşikte sözlük değişimi F1'i +0.389 oynattı (0.611 → 1.000); eski sözlükte yalnızca eşik oynatılsa elde edilebilecek en iyi F1 0.625 (eşik 45, +0.014). Fark sözlükten geliyor, eşikten değil.
- **Genişlemiş dev (9 dosya):** sabit eşikte sözlük değişimi F1'i +0.124 oynattı (0.784 → 0.908); eski sözlükte yalnızca eşik oynatılsa elde edilebilecek en iyi F1 0.800 (eşik 30, +0.016). Fark sözlükten geliyor, eşikten değil.

Cümle bazlı durum (hocanın 5 örneği dahil) ve hâlâ yanlış çıkanların tam listesi: [`docs/degerlendirme/03_onceki_sonra_son.md`](docs/degerlendirme/03_onceki_sonra_son.md).
<!-- EVAL-ONCESONRA:END -->

<!-- EVAL-TEST:BEGIN (otomatik üretilir: python cli.py evaluate --set test --update-readme) -->

#### Değerlendirme sonuçları — TEST (ayrı tutulan, sentetik) kümesi

> **Kapsam:** test sözleşmeleri **sentetiktir** (yapay zekâ üretti), etiketler **yapay zekâ desteklidir** (iki yapay zekâ ayrı ayrı etiketledi, ayrıştıkları birimlerde kararı öğrenci verdi). Küme sözlük ve eşikler için kullanılmadı; yine de sonuçlar **gerçek sözleşmelere genellenemez** ve bağımsız insan etiketlemesi değildir.

Tarih: 2026-12-25T03:25:56 · Belge: 10 · Etiketli birim: 43 · Hiçbir gold ile eşleşmeyen sistem maddesi (yanlış alarm havuzu): 145 · Sistem maddesi bağlanamayan gold birimi: 0

- **Hizalama:** sistem maddesi ile gold aralığı ≥ %50 örtüşürse eşleşir (kesişim / kısa olan aralığın uzunluğu); gold ile eşleşmeyen tahmin = yanlış alarm (FP).
- **Eşikler (dev'de seçildi, dondurulmuş):** B için ham benzerlik τ = 0.0; C için LLM silme eşiği = 30.0. Seçim ölçütü: dev kümesinde en yüksek mikro-F1; eşitlikte daha küçük eşik (daha az müdahale).
- **Güven aralığı:** 1000 örneklemli yüzdelik bootstrap, %95, birimler üzerinden yerine koyarak (tohum 42); yapılar aynı örneklemleri paylaşır. Makro ortalamaya yalnızca desteği > 0 olan kategoriler girer.
- **Sözlük:** sürüm 1.4 (sha256 b9bf7081d675…)
- **Dondurulan sürüm:** sözlük **v1.4** (sha256 `b9bf7081d675…`), skorlayıcı (sha256 `a97c9fb27a25…`), skor sabitleri (sha256 `4b1990a5fd6c…`), tespit zinciri: 9 dosya + 15 sabit (özet sha256 `5b0b9750f716…`) — ✔ dondurulmuş sürümle aynı (2026-12-24T20:47:15)

##### Genel sonuçlar (mikro; makro = desteği > 0 kategorilerin ortalaması)

| Yapı | Precision | Recall | F1 (mikro) | F1 (makro) |
|---|---|---|---|---|
| A: Yalnızca regex | 0.667 [0.486–0.840] | 0.455 [0.312–0.585] | 0.541 [0.406–0.667] | 0.525 [0.345–0.655] |
| B: Regex + RAG | 0.667 [0.486–0.840] | 0.455 [0.312–0.585] | 0.541 [0.406–0.667] | 0.525 [0.345–0.655] |
| C: Regex + RAG + LLM | 0.291 [0.211–0.375] | 0.727 [0.595–0.851] | 0.416 [0.316–0.510] | 0.488 [0.375–0.584] |

Hücre biçimi: nokta tahmini [%95 aralık].

##### Kategori bazlı sonuçlar (destek = gold pozitif birim sayısı)

| Kategori | Destek | Yapı | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|---|
| Tek Taraflı Fesih | 11 | A | 4 | 6 | 7 | 0.400 [0.111–0.714] | 0.364 [0.083–0.667] | 0.381 [0.100–0.632] |
| Tek Taraflı Fesih | 11 | B | 4 | 6 | 7 | 0.400 [0.111–0.714] | 0.364 [0.083–0.667] | 0.381 [0.100–0.632] |
| Tek Taraflı Fesih | 11 | C | 5 | 15 | 6 | 0.250 [0.062–0.450] | 0.455 [0.143–0.750] | 0.323 [0.091–0.533] |
| Cezai Şart | 11 | A | 7 | 3 | 4 | 0.700 [0.400–1.000] | 0.636 [0.352–0.909] | 0.667 [0.400–0.872] |
| Cezai Şart | 11 | B | 7 | 3 | 4 | 0.700 [0.400–1.000] | 0.636 [0.352–0.909] | 0.667 [0.400–0.872] |
| Cezai Şart | 11 | C | 8 | 5 | 3 | 0.615 [0.357–0.889] | 0.727 [0.429–1.000] | 0.667 [0.435–0.870] |
| Sorumluluk Reddi / Sınırlama | 10 | A | 5 | 1 | 5 | 0.833 [0.429–1.000] | 0.500 [0.167–0.833] | 0.625 [0.250–0.875] |
| Sorumluluk Reddi / Sınırlama | 10 | B | 5 | 1 | 5 | 0.833 [0.429–1.000] | 0.500 [0.167–0.833] | 0.625 [0.250–0.875] |
| Sorumluluk Reddi / Sınırlama | 10 | C | 8 | 43 | 2 | 0.157 [0.062–0.255] | 0.800 [0.500–1.000] | 0.262 [0.113–0.394] |
| Otomatik Yenileme | 6 | A | 3 | 0 | 3 | 1.000 [0.000–1.000] | 0.500 [0.000–1.000] | 0.667 [0.000–1.000] |
| Otomatik Yenileme | 6 | B | 3 | 0 | 3 | 1.000 [0.000–1.000] | 0.500 [0.000–1.000] | 0.667 [0.000–1.000] |
| Otomatik Yenileme | 6 | C | 6 | 11 | 0 | 0.353 [0.125–0.600] | 1.000 [1.000–1.000] | 0.522 [0.222–0.750] |
| Gizlilik / Rekabet Yasağı | 6 | A | 1 | 0 | 5 | 1.000 [0.000–1.000] | 0.167 [0.000–0.500] | 0.286 [0.000–0.667] |
| Gizlilik / Rekabet Yasağı | 6 | B | 1 | 0 | 5 | 1.000 [0.000–1.000] | 0.167 [0.000–0.500] | 0.286 [0.000–0.667] |
| Gizlilik / Rekabet Yasağı | 6 | C | 5 | 4 | 1 | 0.556 [0.222–0.875] | 0.833 [0.500–1.000] | 0.667 [0.308–0.909] |

Desteği 0 olan kategoriler (makroya katılmadı): yok

##### Yapılar arası karşılaştırma (McNemar, tam iki yanlı)

| Karşılaştırma | Yalnızca ilki doğru | Yalnızca ikincisi doğru | p |
|---|---|---|---|
| A–B | 0 | 0 | 1,000 |
| A–C | 68 | 12 | <0,001 |

Birim: (etiket birimi × kategori) hücresi; sonuç = tahminin gold'a eşit olup olmaması. Aynı belgedeki hücreler bağımsız değildir; p değerleri yol göstericidir.

##### B yapısı: A'dan neden farklı / aynı?

B, A'nın 30 tahmininden her birine, getirilen ilk notun **bonussuz ham benzerliğine** bakar; τ = 0.0 altında kalanı düşürür.
- Ham benzerlik, doğru (TP) tahminler: n=20, min 0.166, medyan 0.268, ort. 0.272, maks 0.423
- Ham benzerlik, yanlış alarm (FP) tahminler: n=10, min 0.195, medyan 0.243, ort. 0.267, maks 0.404
- τ altında kalıp düşürülen: **0** (bunların 0'i doğru tahmin, 0'i yanlış alarm).
- **B, A ile aynı çıktı:** hiçbir tahminin ham benzerliği τ'nun altında değil (en düşük = 0.166). RAG bu veride ayırt edici bilgi eklemiyor.
- İlk notun kategorisi bulgu kategorisiyle uyumlu: %100 (kategori bonusu sıralamayı zaten bu yöne çektiği için bu uyum ayırt edici değildir; bu yüzden B'de bonussuz ham benzerlik kullanılır).

##### C yapısı: LLM

- **Ollama (veya başka bir LLM) gereklidir.** Yapılandırılmış model: `ollama:qwen3:4b`; çalışan model: `ollama:qwen3:4b`. Önbellek: kapalı; yanıtlar ölçüm kontrol noktasından okunur/yazılır; sıcaklık 0.0, tohum 42.
- Bu sonuç yalnızca `ollama:qwen3:4b` modeline aittir; başka LLM'lere genellenemez.
- LLM, **tüm** maddelere uygulandı (188 madde; 188 çağrı, 1411 sn); yanıt alınamayan madde: 0 (zaman aşımı 0, bozuk cevap 0).
- LLM'in sildiği tahmin: 0 (doğru olan 0, yanlış alarm 0); eklediği: 80 (doğru 12, yanlış alarm 68); kuralın hiç eşleşmediği maddelerde eklenen: 76.

##### OCR: gerçek telefon fotoğrafları

| Satır | Sonuç |
|---|---|
| OCR (gerçek telefon fotoğrafı) | **ölçülmedi** — test_set/photos/ altında etiketli bir sözleşmeye ait fotoğraf yok |

##### Sınırlılıklar

- Örneklem: 10 belge, 43 etiketli birim; kategori destekleri yukarıda. Desteği küçük kategorilerin aralıkları geniştir.
- Eşikler dev'de seçilip dondurulmuştur; bu kümede hiçbir eşik ya da sözlük kuralı ayarlanmamalıdır.
- Bootstrap birim düzeyindedir; aynı belgedeki birimler ilişkili olduğundan aralıklar gerçek belirsizlikten dar çıkabilir.

<!-- EVAL-TEST:END -->

### 9.8 OCR değerlendirmesi

- **Gerçek telefon fotoğrafları:** `data/labels/test_set/photos/` altına konan fotoğraflar (etiketli bir sözleşmeye ait) OCR'dan geçirilir ve **ayrı bir rapor satırı** olarak, aynı belgelerin dijital metniyle yan yana verilir. Fotoğraf yoksa satır **“ölçülmedi”** yazar; sentetik sonuçlardan genelleme yapılmaz. Belge sayısı küçükse güven aralığı verilmez ve rapor bunu açıkça belirtir.
- **Sentetik taranmış PDF** (`--include-ocr`, yalnızca dev): temiz yazıcı çıktısından üretilmiş tek belge; gerçek fotoğraf başarısını temsil etmez.
- OCR ön işleme, görüntüyü DPI bilgisinden bağımsız olarak en fazla **2480 px** genişliğe (A4 @ 300 DPI) büyütür; daha geniş görüntüler büyütülmez.

### 9.9 Tablo nasıl okunur?

- **Destek:** kategorideki gold pozitif birim sayısı. Küçükse oran oynaktır; güven aralığına bakın.
- **Precision:** sistemin “riskli” dediklerinin ne kadarı gerçekten riskli. **Recall:** gerçekten riskli olanların ne kadarı bulundu. **F1 (mikro):** TP/FP/FN toplanarak; **F1 (makro):** desteği > 0 kategorilerin F1 ortalaması.
- **Kaçırma oranı** = FN / (TP + FN) (Liu vd., 2025'te açık kaynaklı LLM'lerin sıkça düştüğü hata türü).
- **Güven aralığı:** [alt–üst] %95 bootstrap. Aralıklar örtüşüyorsa fark kanıtlanmış sayılmaz. **McNemar p:** iki yapının hata oranı farkı; küçük örneklemde güçsüzdür, “fark yok” demek “eşdeğer” demek değildir.

### Yapay zekâ destekli değerlendirme

<!-- EVAL-YZ:BEGIN (otomatik üretilir: python -m src.evaluation.yz_degerlendirme) -->

LLM açıklamalarından 25 tanesini yapay zekâ (Claude Opus 5.6 (yapay zekâ)) değerlendirdi; öğrenci kararları gerekçeleriyle görüp onayladı. **Bağımsız insan değerlendirmesi değildir**; `08_insan_degerlendirme_25.csv` doldurulmadı.

| Ölçüt | Evet (25 açıklamada) |
|---|---|
| Doğru | 11 |
| Nota dayanıyor | 20 |
| Uydurma madde no | 0 |

| Açıklama | Sayı | Denetçi uyardı | Seviye farkı uyarısı | Metinde olmayan sayı uyarısı |
|---|---|---|---|---|
| doğru | 11 | 9 | 9 | 1 |
| yanlış | 14 | 13 | 13 | 3 |

Ayrıntı ve 25 karar: [08_yapay_zeka_destekli_degerlendirme.md](docs/degerlendirme/08_yapay_zeka_destekli_degerlendirme.md).

<!-- EVAL-YZ:END -->

---

## 10. Testler

```bash
pytest -v
```

`tests/` altında 200'den fazla test vardır: bölücü (farklı başlık biçimleri, alt maddeler, kısaltmalarda bölünmeme, PDF satır kaydırması), tarayıcı (her kategori için pozitif/negatif cümleler, `tr_lower`), çıkarıcı (`"150.000,00 TL"→150000.0`, `"on beş (15) gün"→15`, `"1 Ocak 2027"→2027-01-01`, `"yüzde yirmi"→20`), skorlayıcı (deterministiklik, 24/25/49/50/74/75 sınırları, ağırlık toplamı), RAG (“cezai şart” sorgusunda TBK m. 179 notunun ilk sırada gelmesi, önbelleğin yenilenmesi), ajanlar (`NullLLMClient` ile tam akış, sahte LLM ile Denetçi uyarıları, skorun ajanlardan sonra değişmemesi, bozuk JSON'da hazır metne düşme) metrikler (elle hesaplanmış P/R/F1) ve OCR (`tests/test_ocr.py`: taranmış PDF'ten “cezai şart” ve “fesih” okunması, taramanın en az 3 kategori bulması, fotoğrafların dosya adı sırasıyla birleştirilmesi, OCR temizlik kuralları, Tesseract yokken anlaşılır hata). `tests/test_review_fixes.py` inceleme raporundaki hataların regresyon testlerini içerir (tek kritik maddenin toplamı düşük gösterememesi, ağırlıkların tek kaynağı, ondalık/ardışık süreler ve dövizli tutarlar, rekabet yasağı bağlamı, olumsuz fiiller ve aynı cümle kuralı, taraf perspektifi, sözlük genelleme kalıpları, Ollama etiket kontrolü, OCR büyütme sınırı). Tesseract gerektiren OCR testleri, Tesseract veya Türkçe dil paketi yoksa otomatik atlanır. `.gitignore` denetimi testleri `git check-ignore` gerektirdiği için proje git deposunda değilse (ör. ZIP'ten ayıklanmış klasör) gerekçesiyle **atlanır** (skip); `.git`'siz kopyada tam paket hatasız çalışır. Testler ağa çıkmaz.

---

## 11. Sınırlılıklar

- **OCR sınırlı:** Taranmış PDF ve fotoğraflar Tesseract ile okunur; **el yazısında başarı düşüktür**, **düşük çözünürlüklü, bulanık, gölgeli veya eğik (±5°'den fazla) fotoğraflarda** okuma hataları artar. Tablo ve çok sütunlu sayfa düzenleri satır sırasını bozabilir. OCR hataları madde bölmeyi ve tutar/süre çıkarımını etkileyebilir; önemli maddeler asıl belgeden kontrol edilmelidir.
- **Belirtme ekli ceza terimi, lehte kullanımda yanlış alarm verebilir:** “Abone, **cezai şartı ödemeden** aboneliğini sonlandırabilir” gibi (belirtme ekli: *cezai şartı, cayma bedelini, erken fesih bedelini ödemeden*) kullanıcı lehine cümleler hâlâ cezai şart olarak işaretlenir (25–50 puan). Sözlük, bu eki bilerek kapsam dışı bırakır; çünkü aynı biçim “cezai şartı ödemeden ayrılırsa …” gibi gerçek bir ödeme yükümlülüğünü de anlatabilir ve ikisini ayırmak cümlenin devamına bakmayı gerektirir. Çıplak biçimler (“herhangi bir cayma bedeli ödemeden”, “cezai şart ödemeksizin”) doğru şekilde bulgu üretmez. Bu davranış `tests/test_lexicon_hoca.py` içinde bilinen sınırlılık olarak sabitlenmiştir.
- **Türkçe kural seti sınırlı:** Farklı ifade biçimleri kaçırılabilir (ör. “bunun yanında … indirimlerini iade etmekle yükümlüdür”) veya bağlamdan bağımsız eşleşmeler yanlış alarm üretebilir.
- **Dev kümesi küçük ve sentetik:** 6 kurgusal sözleşme (138 madde) + 3 ek sentetik dosya (41 madde; cümleleri ve ilk etiketleri yapay zekâ önerdi, öğrenci onayladı, bağımsız etiketleme değildir); etiket birimi sistemin bölücüsüdür. Sözlük ve eşikler bu kümeye bakılarak geliştirildiği için dev sonuçları iyimserdir. Ayrı tutulan test kümesi de sentetiktir ve etiketleri yapay zekâ desteklidir; **gerçek sözleşmeler için genellenebilir bir başarı ölçüsü yoktur**; gerçek telefon fotoğrafı OCR başarısı da fotoğraf eklenene kadar ölçülmemiştir.
- **Test kümesinde başarı dev'den belirgin düşük:** 10 sentetik sözleşmede mikro-F1 A/B'de 0,541 (dev 0,908), C'de 0,416 (dev 0,678). A/B 44 pozitifin 24'ünü kaçırdı. C 12 pozitifi kaçırdı ama 78 yanlış alarm verdi; LLM'in eklediği 80 tahminden 68'i yanlıştı. Sonuca bakılarak sözlük, eşik, istem ya da etiket değiştirilmedi (`docs/degerlendirme/10_test_olcum.md`).
- **Yapı C değerlendirmesi LLM'e bağlıdır:** Ollama olmayan makinede C ölçülemez; ölçüldüğünde de sonuç modele, sıcaklığa ve istemin biçimine bağlıdır (model adı sonuç dosyasına yazılır).
- **Bootstrap aralıkları iyimser olabilir:** birimler aynı sözleşmelerden geldiği için birbirinden bağımsız değildir.
- **C, dev kümesinde risk tespitini kötüleştirdi:** `qwen3:4b` ile mikro-F1 A/B'de 0,908, C'de 0,678; LLM'in eklediği 48 tahminden 47'si yanlış alarmdı (`docs/degerlendirme/07_c_dev_olcum.md`). Bu, LLM'in bağımsız kategori kararını ölçer; uygulamadaki C modunda LLM yalnızca açıklama ve ikinci görüş verir, risk skorunu ve bulguları değiştirmez. Sonuç tek ve küçük bir modele (`qwen3:4b`) aittir; başka LLM'ler ölçülmedi, bütün LLM'lere genellenemez.
- **LLM açıklaması hukuken yanlış olabilir ve Denetçi bunu yakalamayabilir:** 3 maddelik denemede bir öneri kullanıcı aleyhineydi, bir açıklama da nottaki süreyi yanlış tarafa uyguladı; Denetçi ikisini de işaretlemedi (`docs/degerlendirme/06_c_deneme.md`).
- **LLM halüsinasyon riski:** LLM uydurma kaynak veya sayı üretebilir; Denetçi ajan, bilgi tabanında olmayan atıfları ve madde metninde geçmeyen sayıları işaretleyerek bu riski **kısmen** azaltır.
- **Denetçi'nin “LLM daha riskli buldu” dalı şu an çalışmaz:** LLM yalnızca kural puanı ≥ 25 olan maddelere sorulduğundan, “kural puanı düşük ama LLM riskli buldu” uyarısı (`LLM_MORE_RISKY`) ancak C modunda tüm maddeler LLM'e gönderildiğinde tetiklenir. Kod bu planlanan değişiklik için korunuyor; kural setinin kaçırdığı riskleri bugün yalnızca kullanıcının “kaçırılan risk” bildirimi yakalar.
- **Kaynak sınırları:** Yükleme en fazla 25 MB (`.streamlit/config.toml`), OCR belge başına en fazla 30 sayfa/fotoğraf (aşılırsa açık hata), görüntü başına en fazla 50 milyon piksel (sıkıştırma bombası koruması).
- **Hukuki tavsiye değildir.** Mevzuat değişebilir; bilgi tabanındaki notlar genel niteliktedir.

## 12. Gelecek çalışmalar

- Türkçe hukuk alanına özgü gömme/dil modelleriyle (ör. Uğur vd., 2026 — Mecellem) **yoğun (dense) getirme** ve TF-IDF ile hibrit sıralama.
- CUAD (Hendrycks vd., 2021) ve ACORD (Wang vd., 2025) benzeri, uzmanlarca etiketlenmiş **Türkçe sözleşme veri seti**.
- Kullanıcı geri bildirimleriyle **kural ağırlıklarının** (insan denetiminde) ayarlanması.
- OCR için perspektif düzeltme (telefonla açılı çekilmiş fotoğraflar) ve el yazısı tanıma.

---

## 13. Sıfırdan çalıştırma: adım adım

```bash
git clone <depo-adresi> && cd SozlesmeRiskTarayici
```

```bash
python -m venv venv
```

Windows: `venv\Scripts\activate` · Linux/macOS:

```bash
source venv/bin/activate
```

```bash
pip install -r requirements.txt
```

```bash
cp .env.example .env
```

```bash
python scripts/generate_sample_contracts.py
```

```bash
pytest -v
```

```bash
python cli.py scan data/contracts/kira_sozlesmesi_1.docx --html rapor.html
```

```bash
python cli.py evaluate
```

```bash
streamlit run app.py
```

(İsteğe bağlı, taranmış PDF / fotoğraflar için) Tesseract OCR'ı kurun ([OCR kurulumu](#4-ocr-kurulumu-taranmış-pdf-ve-fotoğraflar)); Linux'ta:

```bash
sudo apt install tesseract-ocr tesseract-ocr-tur
```

(İsteğe bağlı, LLM için) ayrı bir terminalde:

```bash
ollama pull qwen3:4b
```

```bash
ollama serve
```

## 14. Sık karşılaşılan hatalar ve çözümleri

| Sorun | Neden / Çözüm |
|---|---|
| Kenar çubuğunda “🔴 Bağlı değil — Ollama'ya bağlanılamadı” | Ollama çalışmıyor. `ollama serve` ile başlatın, `OLLAMA_HOST` değerini kontrol edin, sonra arayüzde **🔄 Bağlantıyı yeniden dene**'ye basın. Sistem bu arada hazır metinlerle çalışmaya devam eder. |
| “Ollama çalışıyor ama '…' modeli yüklü değil” | `ollama pull qwen3:4b` (veya `.env` içindeki `OLLAMA_MODEL`) çalıştırın. |
| LLM yanıtları çok yavaş / zaman aşımı | Model CPU'da yavaş olabilir; daha küçük bir model seçin veya `config.LLM_TIMEOUT_SECONDS` değerini artırın. Yanıtlar önbelleğe alındığı için ikinci tarama hızlıdır. |
| `ModuleNotFoundError: No module named 'src'` veya `'config'` | Komutları **proje kök klasöründen** çalıştırın (`python cli.py …`, `streamlit run app.py`, `python -m src.evaluation.evaluate`). Sanal ortamın etkin olduğundan emin olun. |
| `ModuleNotFoundError: No module named 'sklearn'` vb. | `pip install -r requirements.txt` komutunu sanal ortam etkinken tekrar çalıştırın. |
| Üretilen PDF'te Türkçe karakterler bozuk (■ veya ?) | DejaVuSans bulunamamış. `pip install matplotlib` ile font kopyasını edinin ya da sisteme DejaVu fontlarını kurun, sonra örnek veriyi yeniden üretin. |
| Kendi PDF'inizden okunan metinde Türkçe karakterler bozuk | PDF'in gömülü font eşlemesi hatalı olabilir; belgeyi Word'den yeniden PDF'e aktarın veya DOCX olarak yükleyin. |
| “Bu belge taranmış görünüyor. Okumak için Tesseract OCR kurulmalı” | Tesseract kurulu değil veya bulunamadı. [OCR kurulumu](#4-ocr-kurulumu-taranmış-pdf-ve-fotoğraflar) bölümünü izleyin; farklı klasöre kurduysanız `.env` içinde `TESSERACT_CMD` yolunu verin, sonra arayüzde **🔄 Bağlantıyı yeniden dene**'ye basın. |
| “Tesseract kurulu ancak Türkçe dil paketi (tur) yok” | Windows'ta kurulumu Turkish dil paketiyle yineleyin veya `tur.traineddata` dosyasını `tessdata` klasörüne kopyalayın; Linux'ta `sudo apt install tesseract-ocr-tur`. |
| OCR ortalama güveni düşük (%60 altı) / metin bozuk | Fotoğrafı düz, iyi ışıkta, sayfayı tam kaplayacak şekilde çekin; mümkünse 300 DPI tarayıcı kullanın. “Okunan metni göster” ile OCR çıktısını kontrol edin. |
| Çok sayfalı fotoğraflar yanlış sırada birleşti | Sayfalar dosya adı sırasıyla birleştirilir; dosyaları `sayfa1.jpg`, `sayfa2.jpg`, … diye adlandırın. |
| “Desteklenmeyen dosya türü” | Yalnızca `.pdf`, `.docx`, `.txt`, `.jpg`, `.jpeg`, `.png` desteklenir (eski `.doc` biçimini Word'de `.docx` olarak kaydedin). |
| `LexiconError: … geçersiz desen` | `risk_lexicon.json` içine eklenen regex hatalı; JSON'da ters bölüleri çift yazdığınızdan emin olun. |
| Değerlendirme sekmesinde “Gerekli dosya bulunamadı” | Önce `python scripts/generate_sample_contracts.py` çalıştırın. |
| Windows'ta konsolda Türkçe karakterler bozuk | PowerShell'de `chcp 65001` çalıştırın veya Windows Terminal kullanın. |

---

## 15. Kaynakça

- Chalkidis, I., vd. (2022). LexGLUE: A benchmark dataset for legal language understanding in English. *ACL 2022*.
- Dikmen, I., Eken, G., Erol, H., & Birgonul, M. T. (2025). Automated construction contract analysis for risk and responsibility assessment using NLP and ML. *Computers in Industry, 166*, 104251.
- Hendrycks, D., Burns, C., Chen, A., & Ball, S. (2021). CUAD: An expert-annotated NLP dataset for legal contract review. *NeurIPS 2021 Datasets & Benchmarks*.
- Juttu, vd. (2025). Text to Trust: Evaluating fine-tuning and LoRA trade-offs in language models for unfair terms of service detection. *arXiv:2510.22531*.
- Kalra, vd. (2025). HyPA-RAG: A hybrid parameter adaptive retrieval-augmented generation system for AI legal and policy applications. *NAACL 2025 Industry Track*.
- Koreeda, Y., & Manning, C. D. (2021). ContractNLI: A dataset for document-level natural language inference for contracts. *Findings of EMNLP 2021*.
- Lagioia, F., Jabłonowska, A., Liepina, R., & Drazewski, K. (2022). AI in search of unfairness in consumer contracts: The terms of service landscape. *Journal of Consumer Policy, 45*, 481–536.
- Lippi, M., vd. (2019). CLAUDETTE: An automated detector of potentially unfair clauses in online terms of service. *Artificial Intelligence and Law*.
- Liu, Li, Ma, Zhao, & Du (2025). ContractEval: Benchmarking LLMs for clause-level legal risk identification in commercial contracts. *NLLP 2025*.
- Pipitone, N., & Houir Alami, G. (2024). LegalBench-RAG: A benchmark for retrieval-augmented generation in the legal domain. *arXiv:2408.10343*.
- Raptopoulos, Filandrianos, Lymperaiou, & Stamou (2025). PAKTON: A multi-agent framework for question answering in long legal agreements. *EMNLP 2025*.
- Topollai, vd. (2025). Streamlining industrial contract management with retrieval-augmented LLMs. *arXiv:2511.14671*.
- Uğur, vd. (2026). Mecellem models: Turkish models trained from scratch and continually pre-trained for the legal domain. *arXiv:2601.16018*.
- Wang, vd. (2025). ACORD: An expert-annotated dataset for legal contract clause retrieval. *arXiv:2501.06582*.
- Wong, Zheng, Su, & Tang (2023). Construction contract risk identification based on knowledge-augmented language model. *arXiv:2309.12626*.

### Tasarım kararları ve dayanakları

| Tasarım kararı | Dayanak |
|---|---|
| Kural tabanlı, deterministik skor; LLM skoru belirlemez | Liu vd., 2025 (ContractEval) |
| Hibrit / TF-IDF getirme (karakter + kelime n-gram) | Kalra vd., 2025; Pipitone & Houir Alami, 2024 |
| Hukuki dayanak / atıf gösterimi | Kalra vd., 2025; Raptopoulos vd., 2025 |
| Denetçi (Critic) ajan, tutarlılık ve atıf kontrolü | Wong vd., 2023; Raptopoulos vd., 2025 |
| Madde düzeyi değerlendirme, P / R / F1 | Lippi vd., 2019; Lagioia vd., 2022 |
| Madde kategorileri | CUAD (Hendrycks vd., 2021); CLAUDETTE (Lippi vd., 2019); ACORD (Wang vd., 2025) |
| Yerel LLM, gizlilik, fine-tuning yok | Liu vd., 2025; Juttu vd., 2025 |
