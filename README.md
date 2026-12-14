# Sözleşme Risk Tarayıcı (Contract Risk Scanner)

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
| **5. Veri** | `data/` | Örnek sözleşmeler, `risk_lexicon.json`, `knowledge_base/*.md`, `explanations.json`, `labels/gold_labels.csv`, `results/`. |

**Çalışma modları** (skor her modda aynıdır):

| Mod | İçerik |
|---|---|
| `regex` | Yalnızca workflow + hazır açıklama metinleri |
| `regex_rag` | + Araştırmacı ajan (hukuki dayanak) |
| `regex_rag_llm` (önerilen) | + Araştırmacı + Açıklayıcı (LLM) + Denetçi |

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
│   ├── labels/gold_labels.csv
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
| `OLLAMA_HOST`, `OLLAMA_MODEL` | Varsayılan `http://localhost:11434`, `qwen2.5:7b-instruct` |
| `OPENAI_BASE_URL`, `OPENAI_API_KEY`, `OPENAI_MODEL` | OpenAI, Groq, LM Studio vb. uyumlu uç noktalar |
| `LOG_LEVEL` | `DEBUG`, `INFO`, `WARNING`, `ERROR` |
| `TESSERACT_CMD` | Tesseract OCR programının tam yolu. Boşsa önce PATH'te, sonra `C:\Program Files\Tesseract-OCR\tesseract.exe` yolunda aranır (bkz. [OCR kurulumu](#4-ocr-kurulumu-taranmış-pdf-ve-fotoğraflar)). |

> 🔒 **Gizlilik:** Yüklenen sözleşme metni, `LLM_PROVIDER=openai` seçilmedikçe **hiçbir harici servise gönderilmez**. OpenAI-uyumlu sağlayıcı seçildiğinde arayüz uyarıyı (`config.EXTERNAL_API_WARNING`) bir **onay kutusuyla** gösterir; onay verilmeden tarama başlatılamaz (CLI'da `--harici-api-onayi` gerekir; verilmezse yalnızca kural tabanlı açıklamalar kullanılır). `openai` Python paketi isteğe bağlıdır; kurulu değilse istekler `requests` ile doğrudan yapılır.

---

## 3. Ollama kurulumu (isteğe bağlı)

1. [ollama.com](https://ollama.com) adresinden Ollama'yı kurun.
2. Modeli indirin:

```bash
ollama pull qwen2.5:7b-instruct
```

3. Sunucuyu başlatın (masaüstü uygulaması zaten başlatıyorsa gerekmez):

```bash
ollama serve
```

Alternatif modeller: `llama3.1:8b`, `gemma2:9b` (`.env` içinde `OLLAMA_MODEL` ile değiştirin). LLM çağrıları `temperature=0.1`, `seed=42` ve JSON biçimiyle yapılır; yanıtlar `data/results/llm_cache.sqlite3` içinde (SQLite, atomik yazım) önbelleğe alınır; anahtar sağlayıcı + model + temperature + seed + istemlerdir. **Yalnızca şemayı geçen yanıtlar** yazılır; şema hatasında 1 kez yeniden istenir. LLM yalnızca madde puanı **≥ 25** olan bulgular için çağrılır. Toplam LLM süresi bir taramada en fazla **180 sn**'dir; **3 ardışık hatadan sonra devre kesici** açılır ve kalan maddeler hazır metinle açıklanır (arayüzde uyarı gösterilir).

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

Bu komut `data/contracts/` altına 6 kurgusal sözleşme (her biri 16–19 ana madde, alt maddelerle 19–28 parça) üretir ve `data/labels/gold_labels.csv` dosyasını yeniden oluşturur:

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

**Etiketler hakkında:** Her paragrafın hangi risk kategorilerini içerdiği betik içinde elle işaretlenmiştir (`P("…", C)` gibi). `gold_labels.csv`, bu işaretler ile bölücünün ürettiği maddeler metin önekiyle hizalanarak oluşturulur; tarayıcının tahminleri etiketlere karışmaz. Etiketler (138 madde, 39 riskli) geçicidir: **Etiketler proje ekibi tarafından elle gözden geçirilip düzeltilmelidir; değerlendirmenin geçerliliği buna bağlıdır.**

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

**Toplam skor:**

$$
\text{ağırlıklı\_ortalama} = \sum_k \frac{w_k}{100}\,\text{kat}_k, \qquad
\text{toplam} = \min\Big(100,\ \max\big(\text{ağırlıklı\_ortalama},\ 0{,}8 \times \max_i s_i\big)\Big)
$$

- $w_k$ kategori ağırlıklarıdır ve **tek kaynağı `data/risk_lexicon.json`** dosyasındaki `weight` alanıdır (şu an: tek taraflı fesih **25**, cezai şart **25**, sorumluluk reddi **20**, otomatik yenileme **15**, gizlilik/rekabet **15**). Toplam 100 değilse sözlük yüklenirken `LexiconError` verilir.
- $\max_i s_i$ sözleşmedeki en yüksek madde puanıdır: tek bir kritik madde ağırlıklı ortalamada “seyrelip” toplamı düşük gösteremez (100 puanlık tek madde → toplam en az 80).
- **Seviye tabanı:** Herhangi bir madde *kritik* (≥ 75) ise sözleşme seviyesi en az **yüksek** olur (`config.CRITICAL_CLAUSE_MIN_LEVEL`).
- Sonuç tek ondalığa yuvarlanır.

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
- `weight`: 0,4 (zayıf ipucu) – 1,0 (açık ifade). `negative_rules` girdileri ağırlık almaz (puanı yarıya indirir); `amplifiers` girdileri `bonus` alır.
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

`contract_types` isteğe bağlıdır (kira / iş / abonelik); belirtilirse aynı türdeki sözleşmelerde nota küçük bir bonus (+0,1), farklı türlerde ceza (−0,1) uygulanır. RAG indeksi her açılışta bellekte yeniden kurulur (diske pickle/joblib yazılmaz), bu yüzden bilgi tabanındaki değişiklikler hemen görülür.

### Geri bildirimlerin kullanımı

`python -m src.human.feedback` komutu, kural bazında “kabul / yanlış alarm / kaçırılan risk” sayılarını ve yanlış alarm oranını gösterir. Bu bilgi **gelecekte kural ağırlıklarını elle ayarlamak için** kullanılabilir; sistem ağırlıkları otomatik olarak değiştirmez.

---

## 9. Değerlendirme

```bash
python cli.py evaluate --modes regex regex_rag regex_rag_llm
```

Üç yapı, elle etiketlenmiş maddeler üzerinde **madde düzeyinde, çok etiketli** olarak karşılaştırılır (Lippi vd., 2019; Lagioia vd., 2022). Gold satırları önce madde numarası + metin öneki ile, eşleşmezse metin önekiyle bulanık (`difflib.SequenceMatcher ≥ 0,85`) eşleştirilir.

**Tahmin kuralı:**

| Yapı | Pozitif sayılma koşulu |
|---|---|
| (A) Yalnızca regex | Kategori eşleşmesi **ve** madde puanı ≥ 25 |
| (B) Regex + RAG | (A) **ve değil** [getirilen en iyi notun kategorileri bulgu kategorisini içermiyor **ve** puan < 40] |
| (C) Regex + RAG + LLM | (B) **ve değil** [LLM `is_risky=false` **ve** puan < 50] |

> ⚠️ (B) ve (C)'deki ayarlamalar **yalnızca değerlendirme tahminidir**; RAG'in ve LLM'in yanlış alarmları azaltma etkisini ölçmek için kullanılır. **Kullanıcıya gösterilen risk skoru hiçbir modda değişmez.**

Çıktılar `data/results/` altına yazılır: `evaluation_{zaman}.csv` (özet), `evaluation_detail_{zaman}.csv` (kategori bazlı TP/FP/FN, P/R/F1) ve `evaluation_{zaman}.md`. Arayüzdeki **🧪 Değerlendirme** sayfası son sonucu tablo ve gruplu çubuk grafik olarak gösterir.

**OCR'ın etkisi (`--include-ocr`):** Aynı sözleşmenin dijital sürümü (`kira_sozlesmesi_1.docx`) ile taranmış sürümü (`kira_sozlesmesi_taranmis.pdf`, OCR ile okunur) **aynı elle etiketlerle** değerlendirilir ve P/R/F1 yan yana raporlanır. OCR hatası nedeniyle hizalanamayan maddeler “Eşleşmeyen madde” sütununda görünür ve kaçırılmış sayılır. Sonuç `ocr_evaluation_{zaman}.csv` dosyasına ve `.md` raporuna eklenir; arayüzde “OCR karşılaştırmasını da yap” seçeneğiyle çalıştırılabilir. Tesseract gerektirir.

```bash
python -m src.evaluation.evaluate --include-ocr
```

Geliştirme ortamındaki sonuç (Tesseract 5.3.4, `tur+eng`; üç yapıda da aynı):

| Sürüm | Precision | Recall | F1 (mikro) | Eşleşmeyen madde | Risk skoru | OCR güveni |
|---|---|---|---|---|---|---|
| Dijital (DOCX) | 1,000 | 1,000 | 1,000 | 0 | 90,4 | — |
| Taranmış PDF (OCR) | 1,000 | 1,000 | 1,000 | 0 | 87,4 | %95 |

OCR ön işleme, görüntüyü DPI bilgisinden bağımsız olarak en fazla **2480 px** genişliğe (A4 @ 300 DPI) büyütür; daha geniş görüntüler büyütülmez.

Yorum: Bu örnekte OCR madde düzeyindeki tespitleri değiştirmedi; toplam skordaki küçük fark, bazı değerlerin (ör. “%2” oranı) OCR'da hatalı okunup değer bonusunun düşmesinden kaynaklanıyor. Örnek, temiz bir yazıcı çıktısından üretildiği için gerçek telefon fotoğraflarında sonuçlar daha düşük olabilir.

**Tablo nasıl okunur?**

- **Precision:** Sistemin “riskli” dediği maddelerin ne kadarı gerçekten riskli (yanlış alarm ne kadar az).
- **Recall:** Gerçekten riskli maddelerin ne kadarı bulundu.
- **F1 (mikro):** Tüm kategorilerin TP/FP/FN'leri toplanarak; **F1 (makro):** kategori F1'lerinin ortalaması.
- **Kaçırma oranı** = FN / (TP + FN): gerçekte riskli olup sistemin “risk yok” dediği maddelerin oranı (Liu vd., 2025'te açık kaynaklı LLM'lerin sıkça düştüğü hata türü).
- **Ort. süre (sn)** ve **LLM çağrısı:** maliyet/verim karşılaştırması.

**Geliştirme ortamında elde edilen sonuç** (138 madde, kiracı/çalışan/abone perspektifi; LLM erişilemediği için (C) hazır metinlerle çalıştı):

| Yapı | Precision | Recall | F1 (mikro) | F1 (makro) | Kaçırma oranı | Ort. süre (sn) |
|---|---|---|---|---|---|---|
| Yalnızca regex | 0,792 | 0,927 | 0,854 | 0,846 | 0,073 | 0,08 |
| Regex + RAG | 0,792 | 0,927 | 0,854 | 0,846 | 0,073 | 0,07 |
| Regex + RAG + LLM | (Ollama çalışırken yeniden ölçülmeli) | | | | | |

Kategori bazında (regex): tek taraflı fesih P 0,600 / R 1,000 (önceki sürüm: 0,333 / 0,667), cezai şart 0,833 / 0,909, otomatik yenileme 0,800 / 0,800, sorumluluk reddi 0,833 / 0,909, gizlilik/rekabet 0,889 / 1,000.

> ⚠️ **Döngüsellik uyarısı:** Önceki sürüm P 0,720 / R 0,878 / F1 0,791 idi. Artış büyük ölçüde taraf perspektifinden ve olumsuz fiil işlenmesinden geliyor; sözlüğe eklenen kalıplar test sözleşmelerinden kopyalanmamış genel kalıplardır, ancak kurallar yine **aynı 138 maddelik etiketli küme** gözetilerek gözden geçirilmiştir. Bu sayılar bağımsız bir test kümesi sonucu değildir; genellenebilirlik için ayrı, daha büyük bir etiketli küme gerekir. Kalan hatalara örnek: kanuni 15 günlük yenileme bildirimi (TBK m. 347) kiracıya yük olarak sayılıyor; “taraflar … haklı nedenle derhal feshedebilir” (öznesi “taraflar”) ve deneme süresindeki karşılıklı fesih hâlâ yanlış alarm veriyor.

Yorum: Kural tabanlı tarayıcı yüksek recall (düşük kaçırma oranı) sağlıyor; yanlış alarmların büyük kısmı dengeli sözleşmelerdeki karşılıklı/sınırlı maddelerden (ör. tazminatlı 1 yıllık rekabet yasağı, kanuni 15 günlük yenileme bildirimi) geliyor. Kategori bonusu nedeniyle RAG'in getirdiği en iyi not neredeyse her zaman bulgu kategorisiyle uyumlu olduğundan (B), bu veri setinde (A) ile aynı sonucu verdi. Bu yanlış alarmlar tam da (C)'deki LLM ikinci görüşünün azaltması beklenen türdendir; Ollama kurulu bir makinede `python cli.py evaluate` ile ölçülmelidir.

---

## 10. Testler

```bash
pytest -v
```

`tests/` altında 200'den fazla test vardır: bölücü (farklı başlık biçimleri, alt maddeler, kısaltmalarda bölünmeme, PDF satır kaydırması), tarayıcı (her kategori için pozitif/negatif cümleler, `tr_lower`), çıkarıcı (`"150.000,00 TL"→150000.0`, `"on beş (15) gün"→15`, `"1 Ocak 2027"→2027-01-01`, `"yüzde yirmi"→20`), skorlayıcı (deterministiklik, 24/25/49/50/74/75 sınırları, ağırlık toplamı), RAG (“cezai şart” sorgusunda TBK m. 179 notunun ilk sırada gelmesi, önbelleğin yenilenmesi), ajanlar (`NullLLMClient` ile tam akış, sahte LLM ile Denetçi uyarıları, skorun ajanlardan sonra değişmemesi, bozuk JSON'da hazır metne düşme) metrikler (elle hesaplanmış P/R/F1) ve OCR (`tests/test_ocr.py`: taranmış PDF'ten “cezai şart” ve “fesih” okunması, taramanın en az 3 kategori bulması, fotoğrafların dosya adı sırasıyla birleştirilmesi, OCR temizlik kuralları, Tesseract yokken anlaşılır hata). `tests/test_review_fixes.py` inceleme raporundaki hataların regresyon testlerini içerir (tek kritik maddenin toplamı düşük gösterememesi, ağırlıkların tek kaynağı, ondalık/ardışık süreler ve dövizli tutarlar, rekabet yasağı bağlamı, olumsuz fiiller ve aynı cümle kuralı, taraf perspektifi, sözlük genelleme kalıpları, Ollama etiket kontrolü, OCR büyütme sınırı). Tesseract gerektiren OCR testleri, Tesseract veya Türkçe dil paketi yoksa otomatik atlanır. Testler ağa çıkmaz.

---

## 11. Sınırlılıklar

- **OCR sınırlı:** Taranmış PDF ve fotoğraflar Tesseract ile okunur; **el yazısında başarı düşüktür**, **düşük çözünürlüklü, bulanık, gölgeli veya eğik (±5°'den fazla) fotoğraflarda** okuma hataları artar. Tablo ve çok sütunlu sayfa düzenleri satır sırasını bozabilir. OCR hataları madde bölmeyi ve tutar/süre çıkarımını etkileyebilir; önemli maddeler asıl belgeden kontrol edilmelidir.
- **Türkçe kural seti sınırlı:** Farklı ifade biçimleri kaçırılabilir (ör. “bunun yanında … indirimlerini iade etmekle yükümlüdür”) veya bağlamdan bağımsız eşleşmeler yanlış alarm üretebilir.
- **Etiketli veri küçük ve kurgusal:** 6 sözleşme, 138 madde; etiketler proje ekibince gözden geçirilmelidir. Sonuçlar genellenemez.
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
ollama pull qwen2.5:7b-instruct
```

```bash
ollama serve
```

## 14. Sık karşılaşılan hatalar ve çözümleri

| Sorun | Neden / Çözüm |
|---|---|
| Kenar çubuğunda “🔴 Bağlı değil — Ollama'ya bağlanılamadı” | Ollama çalışmıyor. `ollama serve` ile başlatın, `OLLAMA_HOST` değerini kontrol edin, sonra arayüzde **🔄 Bağlantıyı yeniden dene**'ye basın. Sistem bu arada hazır metinlerle çalışmaya devam eder. |
| “Ollama çalışıyor ama '…' modeli yüklü değil” | `ollama pull qwen2.5:7b-instruct` (veya `.env` içindeki `OLLAMA_MODEL`) çalıştırın. |
| LLM yanıtları çok yavaş / zaman aşımı | 7B model CPU'da yavaş olabilir; daha küçük bir model seçin veya `config.LLM_TIMEOUT_SECONDS` değerini artırın. Yanıtlar önbelleğe alındığı için ikinci tarama hızlıdır. |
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
