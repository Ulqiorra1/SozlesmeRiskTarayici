# Sözleşme Risk Tarayıcı (Contract Risk Scanner)

PDF, Word (DOCX) veya düz metin sözleşmeleri (kira, iş, abonelik vb.) tarayarak **tek taraflı fesih**, **cezai şart**, **otomatik yenileme**, **sorumluluk reddi / sınırlama** ve **gizlilik / rekabet yasağı** gibi riskli olabilecek maddeleri tespit eden; bunları kısa hukuki notlarla (RAG) ilişkilendiren, sade Türkçe ile açıklayan ve sözleşmeyi **0–100 risk skoru** ile raporlayan, Python tabanlı bir dönem projesi prototipidir.

> ⚖️ **Hukuki uyarı:** Bu yazılım bir dönem projesi prototipidir ve **hukuki tavsiye yerine geçmez**. Ürettiği raporlar otomatik analiz sonucudur; önemli kararlar öncesinde mutlaka bir avukata danışınız. **Nihai karar her zaman kullanıcıya aittir.**

**Temel ilke:** Madde adaylarını bulmak ve skoru hesaplamak **kural tabanlı katmanın** (regex + anahtar kelime) işidir. RAG ve LLM yalnızca **açıklama ve ikinci görüş** üretir; LLM skoru **belirlemez, değiştirmez**. Aynı girdi her zaman aynı skoru verir (deterministik). Sistem LLM olmadan da (Ollama kapalıyken) tam çalışır.

---

## İçindekiler

1. [Mimari](#1-mimari)
2. [Kurulum](#2-kurulum)
3. [Ollama kurulumu (isteğe bağlı)](#3-ollama-kurulumu-isteğe-bağlı)
4. [Örnek veri üretimi](#4-örnek-veri-üretimi)
5. [Çalıştırma](#5-çalıştırma)
6. [Risk skoru formülü](#6-risk-skoru-formülü)
7. [Risk sözlüğüne kural, bilgi tabanına not ekleme](#7-risk-sözlüğüne-kural-bilgi-tabanına-not-ekleme)
8. [Değerlendirme](#8-değerlendirme)
9. [Testler](#9-testler)
10. [Sınırlılıklar](#10-sınırlılıklar)
11. [Gelecek çalışmalar](#11-gelecek-çalışmalar)
12. [Sıfırdan çalıştırma: adım adım](#12-sıfırdan-çalıştırma-adım-adım)
13. [Sık karşılaşılan hatalar ve çözümleri](#13-sık-karşılaşılan-hatalar-ve-çözümleri)
14. [Kaynakça](#14-kaynakça)

---

## 1. Mimari

```mermaid
flowchart TD
    IN["Giriş: PDF • DOCX • TXT • Streamlit • örnek klasör"] --> W
    subgraph W["[1] WORKFLOW KATMANI — kural tabanlı, skoru ÜRETİR"]
        R[Dosya okuma] --> CL[Temizleme ve bölme] --> SC[Kategori taraması<br/>5 kategori, regex] --> EX[Tutar / süre / tarih çıkarımı] --> SK[Risk skoru 0–100]
    end
    W -- "bulgular + kural skoru" --> A
    subgraph A["[2] AGENT KATMANI — Orkestratör; skoru DEĞİŞTİRMEZ"]
        RS[Araştırmacı ajan<br/>RAG] --> EP[Açıklayıcı ajan<br/>LLM / hazır metin] --> CR[Denetçi ajan<br/>Critic]
    end
    A -- "açıklamalı sonuç" --> H
    subgraph H["[3] İNSAN KATMANI — nihai karar kullanıcıda"]
        H1[İmzala / müzakere et / avukata danış] --- H2[Doğru tespit / yanlış alarm geri bildirimi] --- H3[Renkli vurgulu rapor]
    end
    T["[4] ARAÇ / MODEL: pdfplumber • PyPDF2 • python-docx • re • TF-IDF (scikit-learn) • Ollama / OpenAI-uyumlu • Streamlit"] -.-> W & A
    D["[5] VERİ: sözleşmeler • risk sözlüğü • hukuk bilgi tabanı • açıklama metinleri • sonuçlar"] -.-> W & A
```

ASCII özeti:

```
Giriş kanalları: PDF • Word (DOCX) • Streamlit web arayüzü • örnek sözleşme klasörü
        ↓
[1] WORKFLOW (sabit, kural tabanlı, önce çalışır; skoru bu katman üretir)
    Dosya okuma → Temizleme ve bölme → Kategori taraması (5 kategori, regex)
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
| **1. Workflow** | `src/workflow/reader.py`, `cleaner.py`, `segmenter.py`, `scanner.py`, `extractor.py`, `scorer.py`, `pipeline.py` | Belgeyi okur, temizler (sayfa no, tekrarlayan üst/alt bilgi, satır kopmaları, Türkçe güvenli küçük harf), maddelere böler, 5 kategoride regex taraması yapar, tutar/süre/tarih/oran çıkarır ve **tek başına** 0–100 skoru hesaplar. |
| **2. Agent** | `src/agents/base.py`, `researcher.py`, `explainer.py`, `critic.py`, `orchestrator.py` | **Araştırmacı** her bulgu için bilgi tabanından hukuki not getirir; **Açıklayıcı** LLM (yoksa hazır metin) ile sade açıklama ve öneri yazar; **Denetçi** kural seviyesi ile LLM görüşünü karşılaştırır, ayrışma ve doğrulanmamış atıf uyarıları üretir. **Orkestratör**, ajanlardan önce ve sonra skorun aynı olduğunu `assert` ile doğrular. |
| **3. İnsan** | `src/human/feedback.py`, `app.py` | Kullanıcı her bulguyu “doğru tespit / yanlış alarm” olarak işaretler; nihai kararını (“İmzalayacağım / Müzakere edeceğim / Avukata danışacağım / Karar vermedim”) kaydeder. Kayıtlar `data/feedback/feedback.jsonl` dosyasına yazılır. |
| **4. Araç / Model** | `src/tools/rag.py`, `llm_client.py`, `prompts.py` | TF-IDF hibrit getirici (karakter 3–5 n-gram + kelime), Ollama / OpenAI-uyumlu / Null LLM istemcisi, LLM yanıt önbelleği, istem şablonları. |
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
│   ├── workflow/           # reader, cleaner, segmenter, scanner, extractor, scorer, pipeline
│   ├── agents/             # base, researcher, explainer, critic, orchestrator
│   ├── tools/              # rag, llm_client, prompts
│   ├── human/feedback.py
│   ├── report/             # html_report, json_report
│   ├── compare.py          # iki sözleşmeyi karşılaştırma
│   └── evaluation/         # metrics, evaluate
├── data/
│   ├── risk_lexicon.json, explanations.json
│   ├── knowledge_base/     # 18 kısa hukuki not (.md)
│   ├── contracts/          # 6 örnek sözleşme (2 kira, 2 iş, 2 abonelik)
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

> 🔒 **Gizlilik:** Yüklenen sözleşme metni, `LLM_PROVIDER=openai` seçilmedikçe **hiçbir harici servise gönderilmez**. OpenAI-uyumlu sağlayıcı seçildiğinde arayüz “Metniniz harici bir API'ye gönderilecek” uyarısı gösterir. `openai` Python paketi isteğe bağlıdır; kurulu değilse istekler `requests` ile doğrudan yapılır.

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

Alternatif modeller: `llama3.1:8b`, `gemma2:9b` (`.env` içinde `OLLAMA_MODEL` ile değiştirin). LLM çağrıları `temperature=0.1`, `seed=42` ve JSON biçimiyle yapılır; yanıtlar `data/results/llm_cache.json` içinde önbelleğe alınır, böylece aynı madde tekrar tarandığında LLM yeniden çağrılmaz. LLM yalnızca madde puanı **≥ 25** olan bulgular için çağrılır.

**Ollama olmadan çalıştırma:** Hiçbir şey yapmanıza gerek yok. Ollama'ya ulaşılamazsa sistem otomatik olarak `NullLLMClient`'a düşer ve `data/explanations.json` içindeki kategori + sözleşme türüne özel hazır açıklamaları kullanır. LLM'i tamamen kapatmak için `.env` içinde `LLM_PROVIDER=none` yazın.

---

## 4. Örnek veri üretimi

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

PDF'ler Türkçe karakterler için **DejaVuSans** fontuyla üretilir (sistemde yoksa matplotlib içindeki kopya kullanılır). Tüm taraf adları ve adresler kurgusaldır.

**Etiketler hakkında:** Her paragrafın hangi risk kategorilerini içerdiği betik içinde elle işaretlenmiştir (`P("…", C)` gibi). `gold_labels.csv`, bu işaretler ile bölücünün ürettiği maddeler metin önekiyle hizalanarak oluşturulur; tarayıcının tahminleri etiketlere karışmaz. Etiketler (138 madde, 39 riskli) geçicidir: **Etiketler proje ekibi tarafından elle gözden geçirilip düzeltilmelidir; değerlendirmenin geçerliliği buna bağlıdır.**

---

## 5. Çalıştırma

### Web arayüzü

```bash
streamlit run app.py
```

Sekmeler: **📄 Tara** (dosya yükle / örnek seç / metin yapıştır) · **📊 Sonuç** (gösterge, kategori grafiği, filtrelenebilir bulgular, vurgulu tam metin, geri bildirim, nihai karar, HTML/JSON indirme, ajan izi) · **⚖️ Karşılaştır** · **🧪 Değerlendirme** · **ℹ️ Hakkında**.

### Komut satırı

```bash
python cli.py scan data/contracts/kira_sozlesmesi_1.docx --mode regex_rag_llm --html out.html --json out.json
```

```bash
python cli.py scan-dir data/contracts --mode regex
```

```bash
python cli.py compare data/contracts/kira_sozlesmesi_1.docx data/contracts/kira_sozlesmesi_2.pdf
```

```bash
python cli.py evaluate --modes regex regex_rag regex_rag_llm
```

```bash
python cli.py build-index
```

Konsol çıktısı `rich` kuruluysa renkli tablolarla, değilse düz metinle gösterilir. `scan --save` JSON'u `data/results/{dosya}_{zaman}.json` olarak kaydeder.

---

## 6. Risk skoru formülü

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
- **Negatif kurallar:** “taraflardan her biri”, “haklı/geçerli neden”, “KVKK'ya uygun”, “kusurları oranında”, “TÜFE” vb. Riski siler değil, **yarıya** indirir.
- **ext — çıkarılan değer bonusu** (eşikler `config.py` içinde; toplam en fazla 0,3):

| Koşul | Kategori | Bonus |
|---|---|---|
| Cezai şart tutarı ≥ 100.000 TL / ≥ 25.000 TL | Cezai şart | +0,3 / +0,2 |
| Aylık bedelin ≥ 3 katı (“3 aylık kira bedeli”) | Cezai şart | +0,2 |
| Bildirim süresi ≤ 7 gün / ≤ 15 gün | Tek taraflı fesih, otomatik yenileme | +0,3 / +0,15 |
| Rekabet yasağı süresi > 2 yıl (TBK m. 444–447 ile ilişkili) | Gizlilik / rekabet | +0,3 |
| Yıllıklandırılmış faiz/artış oranı ≥ %50 (“aylık %8” → %96) | Cezai şart, otomatik yenileme | +0,2 |

**Kategori puanı:** $\text{kat}_k = \min\big(100,\ \max_i s_i + 0{,}15 \sum_{j \ne \max} s_j\big)$

**Toplam skor:** $\text{toplam} = \sum_k \frac{w_k}{100}\,\text{kat}_k$ — ağırlıklar: tek taraflı fesih **25**, cezai şart **25**, sorumluluk reddi **20**, otomatik yenileme **15**, gizlilik/rekabet **15** (toplam 100). Sonuç tek ondalığa yuvarlanır.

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

Toplam = 0,25·100 + 0,25·86,5 + 0,20·100 + 0,15·88,2 + 0,15·70 = **90,4 → Kritik (uzmana danış)**

Arayüz ve HTML rapordaki **“Skor nasıl hesaplandı?”** bölümü bu dökümü her sözleşme için otomatik üretir (`explain_score()`).

---

## 7. Risk sözlüğüne kural, bilgi tabanına not ekleme

### Yeni regex kuralı

`data/risk_lexicon.json` içinde ilgili kategoriye ekleyin:

```json
{"id": "CS-13", "pattern": "vazgeçme\\s+bedel\\w*", "weight": 0.8, "description": "Vazgeçme bedeli"}
```

- Desenler, metin **`tr_lower()`** ile küçültüldükten sonra `re.IGNORECASE | re.UNICODE` ile uygulanır; desenleri küçük harfle yazın. (`tr_lower`, “İ→i”, “I→ı” dönüşümünü doğru yapar ve metnin uzunluğunu korur; bu sayede eşleşme konumları orijinal metne birebir karşılık gelir.)
- Türkçe çekim eklerini kapsamak için `\w*` veya alternatifler kullanın: `fesh(ed|et)(ebilir|me\s+hakkı)`.
- JSON içinde ters bölü işaretleri çift yazılır (`\\s`).
- `weight`: 0,4 (zayıf ipucu) – 1,0 (açık ifade). `negative_rules` girdileri ağırlık almaz (puanı yarıya indirir); `amplifiers` girdileri `bonus` alır.
- Kategori ağırlıklarının (`weight`) toplamı 100 olmalıdır; aksi halde `LexiconError` fırlatılır.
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

`contract_types` isteğe bağlıdır (kira / iş / abonelik); belirtilirse aynı türdeki sözleşmelerde nota küçük bir bonus (+0,1), farklı türlerde ceza (−0,1) uygulanır. Bilgi tabanı değiştiğinde (dosya özetleri değişir) RAG indeksi otomatik yeniden kurulur; elle kurmak için `python cli.py build-index`.

### Geri bildirimlerin kullanımı

`python -m src.human.feedback` komutu, kural bazında “kabul / yanlış alarm” sayılarını ve yanlış alarm oranını gösterir. Bu bilgi **gelecekte kural ağırlıklarını elle ayarlamak için** kullanılabilir; sistem ağırlıkları otomatik olarak değiştirmez.

---

## 8. Değerlendirme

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

Çıktılar `data/results/` altına yazılır: `evaluation_{zaman}.csv` (özet), `evaluation_detail_{zaman}.csv` (kategori bazlı TP/FP/FN, P/R/F1) ve `evaluation_{zaman}.md`. Arayüzdeki **🧪 Değerlendirme** sekmesi son sonucu tablo ve gruplu çubuk grafik olarak gösterir.

**Tablo nasıl okunur?**

- **Precision:** Sistemin “riskli” dediği maddelerin ne kadarı gerçekten riskli (yanlış alarm ne kadar az).
- **Recall:** Gerçekten riskli maddelerin ne kadarı bulundu.
- **F1 (mikro):** Tüm kategorilerin TP/FP/FN'leri toplanarak; **F1 (makro):** kategori F1'lerinin ortalaması.
- **Kaçırma oranı** = FN / (TP + FN): gerçekte riskli olup sistemin “risk yok” dediği maddelerin oranı (Liu vd., 2025'te açık kaynaklı LLM'lerin sıkça düştüğü hata türü).
- **Ort. süre (sn)** ve **LLM çağrısı:** maliyet/verim karşılaştırması.

**Geliştirme ortamında elde edilen sonuç** (138 madde; LLM erişilemediği için (C) hazır metinlerle çalıştı):

| Yapı | Precision | Recall | F1 (mikro) | F1 (makro) | Kaçırma oranı | Ort. süre (sn) |
|---|---|---|---|---|---|---|
| Yalnızca regex | 0,720 | 0,878 | 0,791 | 0,785 | 0,122 | 0,07 |
| Regex + RAG | 0,720 | 0,878 | 0,791 | 0,785 | 0,122 | 0,07 |
| Regex + RAG + LLM | (Ollama çalışırken yeniden ölçülmeli) | | | | | |

Yorum: Kural tabanlı tarayıcı yüksek recall (düşük kaçırma oranı) sağlıyor; yanlış alarmların büyük kısmı dengeli sözleşmelerdeki karşılıklı/sınırlı maddelerden (ör. tazminatlı 1 yıllık rekabet yasağı, kanuni 15 günlük yenileme bildirimi) geliyor. Kategori bonusu nedeniyle RAG'in getirdiği en iyi not neredeyse her zaman bulgu kategorisiyle uyumlu olduğundan (B), bu veri setinde (A) ile aynı sonucu verdi. Bu yanlış alarmlar tam da (C)'deki LLM ikinci görüşünün azaltması beklenen türdendir; Ollama kurulu bir makinede `python cli.py evaluate` ile ölçülmelidir.

---

## 9. Testler

```bash
pytest -v
```

`tests/` altında 100'den fazla test vardır: bölücü (farklı başlık biçimleri, alt maddeler, kısaltmalarda bölünmeme, PDF satır kaydırması), tarayıcı (her kategori için pozitif/negatif cümleler, `tr_lower`), çıkarıcı (`"150.000,00 TL"→150000.0`, `"on beş (15) gün"→15`, `"1 Ocak 2027"→2027-01-01`, `"yüzde yirmi"→20`), skorlayıcı (deterministiklik, 24/25/49/50/74/75 sınırları, ağırlık toplamı), RAG (“cezai şart” sorgusunda TBK m. 179 notunun ilk sırada gelmesi, önbelleğin yenilenmesi), ajanlar (`NullLLMClient` ile tam akış, sahte LLM ile Denetçi uyarıları, skorun ajanlardan sonra değişmemesi, bozuk JSON'da hazır metne düşme) ve metrikler (elle hesaplanmış P/R/F1). Testler ağa çıkmaz.

---

## 10. Sınırlılıklar

- **OCR yok:** Taranmış (görüntü) PDF'lerden metin çıkarılamaz; sistem anlamlı bir hata mesajı verir.
- **Türkçe kural seti sınırlı:** Farklı ifade biçimleri kaçırılabilir (ör. “bunun yanında … indirimlerini iade etmekle yükümlüdür”) veya bağlamdan bağımsız eşleşmeler yanlış alarm üretebilir.
- **Etiketli veri küçük ve kurgusal:** 6 sözleşme, 138 madde; etiketler proje ekibince gözden geçirilmelidir. Sonuçlar genellenemez.
- **LLM halüsinasyon riski:** LLM uydurma kaynak veya sayı üretebilir; Denetçi ajan, bilgi tabanında olmayan atıfları ve madde metninde geçmeyen sayıları işaretleyerek bu riski **kısmen** azaltır.
- **Hukuki tavsiye değildir.** Mevzuat değişebilir; bilgi tabanındaki notlar genel niteliktedir.

## 11. Gelecek çalışmalar

- Türkçe hukuk alanına özgü gömme/dil modelleriyle (ör. Uğur vd., 2026 — Mecellem) **yoğun (dense) getirme** ve TF-IDF ile hibrit sıralama.
- CUAD (Hendrycks vd., 2021) ve ACORD (Wang vd., 2025) benzeri, uzmanlarca etiketlenmiş **Türkçe sözleşme veri seti**.
- Kullanıcı geri bildirimleriyle **kural ağırlıklarının** (insan denetiminde) ayarlanması.
- Taranmış belgeler için **OCR** desteği.

---

## 12. Sıfırdan çalıştırma: adım adım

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
python cli.py build-index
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

(İsteğe bağlı, LLM için) ayrı bir terminalde:

```bash
ollama pull qwen2.5:7b-instruct
```

```bash
ollama serve
```

## 13. Sık karşılaşılan hatalar ve çözümleri

| Sorun | Neden / Çözüm |
|---|---|
| Kenar çubuğunda “🔴 Bağlı değil — Ollama'ya bağlanılamadı” | Ollama çalışmıyor. `ollama serve` ile başlatın, `OLLAMA_HOST` değerini kontrol edin, sonra arayüzde **🔄 Bağlantıyı yeniden dene**'ye basın. Sistem bu arada hazır metinlerle çalışmaya devam eder. |
| “Ollama çalışıyor ama '…' modeli yüklü değil” | `ollama pull qwen2.5:7b-instruct` (veya `.env` içindeki `OLLAMA_MODEL`) çalıştırın. |
| LLM yanıtları çok yavaş / zaman aşımı | 7B model CPU'da yavaş olabilir; daha küçük bir model seçin veya `config.LLM_TIMEOUT_SECONDS` değerini artırın. Yanıtlar önbelleğe alındığı için ikinci tarama hızlıdır. |
| `ModuleNotFoundError: No module named 'src'` veya `'config'` | Komutları **proje kök klasöründen** çalıştırın (`python cli.py …`, `streamlit run app.py`, `python -m src.evaluation.evaluate`). Sanal ortamın etkin olduğundan emin olun. |
| `ModuleNotFoundError: No module named 'sklearn'` vb. | `pip install -r requirements.txt` komutunu sanal ortam etkinken tekrar çalıştırın. |
| Üretilen PDF'te Türkçe karakterler bozuk (■ veya ?) | DejaVuSans bulunamamış. `pip install matplotlib` ile font kopyasını edinin ya da sisteme DejaVu fontlarını kurun, sonra örnek veriyi yeniden üretin. |
| Kendi PDF'inizden okunan metinde Türkçe karakterler bozuk | PDF'in gömülü font eşlemesi hatalı olabilir; belgeyi Word'den yeniden PDF'e aktarın veya DOCX olarak yükleyin. |
| “Taranmış (görüntü) PDF olabilir, OCR bu prototipte desteklenmiyor” | Belge görüntüden oluşuyor. Harici bir OCR aracıyla metne çevirip TXT/DOCX olarak yükleyin. |
| “Desteklenmeyen dosya türü” | Yalnızca `.pdf`, `.docx`, `.txt` desteklenir (eski `.doc` biçimini Word'de `.docx` olarak kaydedin). |
| `LexiconError: … geçersiz desen` | `risk_lexicon.json` içine eklenen regex hatalı; JSON'da ters bölüleri çift yazdığınızdan emin olun. |
| Değerlendirme sekmesinde “Gerekli dosya bulunamadı” | Önce `python scripts/generate_sample_contracts.py` çalıştırın. |
| Windows'ta konsolda Türkçe karakterler bozuk | PowerShell'de `chcp 65001` çalıştırın veya Windows Terminal kullanın. |

---

## 14. Kaynakça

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
