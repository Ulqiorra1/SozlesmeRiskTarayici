# Değerlendirme sonuçları — DEV (geliştirme, sentetik) kümesi

Tarih: 2026-12-24T19:33:23 · Belge: 6 · Etiketli birim: 138 · Hiçbir gold ile eşleşmeyen sistem maddesi (yanlış alarm havuzu): 0 · Sistem maddesi bağlanamayan gold birimi: 0

- **Hizalama:** sistem maddesi ile gold aralığı ≥ %50 örtüşürse eşleşir (kesişim / kısa olan aralığın uzunluğu); gold ile eşleşmeyen tahmin = yanlış alarm (FP).
- **Eşikler (dev'de seçildi, dondurulmuş):** B için ham benzerlik τ = 0.0; C için LLM silme eşiği = seçilmedi (dev'de LLM yoktu). Seçim ölçütü: dev kümesinde en yüksek mikro-F1; eşitlikte daha küçük eşik (daha az müdahale).
- **Güven aralığı:** 1000 örneklemli yüzdelik bootstrap, %95, birimler üzerinden yerine koyarak (tohum 42); yapılar aynı örneklemleri paylaşır. Makro ortalamaya yalnızca desteği > 0 olan kategoriler girer.
- **Sözlük:** sürüm 1.1 (sha256 0e70d80b9ce5…)

## Genel sonuçlar (mikro; makro = desteği > 0 kategorilerin ortalaması)

| Yapı | Precision | Recall | F1 (mikro) | F1 (makro) |
|---|---|---|---|---|
| A: Yalnızca regex | 0.792 [0.659–0.914] | 0.927 [0.841–1.000] | 0.854 [0.761–0.927] | 0.846 [0.723–0.921] |
| B: Regex + RAG | 0.792 [0.659–0.914] | 0.927 [0.841–1.000] | 0.854 [0.761–0.927] | 0.846 [0.723–0.921] |
| C: Regex + RAG + LLM | **ölçülmedi** | **ölçülmedi** | **ölçülmedi** | **ölçülmedi** |

Hücre biçimi: nokta tahmini [%95 aralık].

## Kategori bazlı sonuçlar (destek = gold pozitif birim sayısı)

| Kategori | Destek | Yapı | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|---|---|
| Tek Taraflı Fesih | 6 | A | 6 | 4 | 0 | 0.600 [0.286–0.909] | 1.000 [1.000–1.000] | 0.750 [0.444–0.952] |
| Tek Taraflı Fesih | 6 | B | 6 | 4 | 0 | 0.600 [0.286–0.909] | 1.000 [1.000–1.000] | 0.750 [0.444–0.952] |
| Cezai Şart | 11 | A | 10 | 2 | 1 | 0.833 [0.571–1.000] | 0.909 [0.700–1.000] | 0.870 [0.667–1.000] |
| Cezai Şart | 11 | B | 10 | 2 | 1 | 0.833 [0.571–1.000] | 0.909 [0.700–1.000] | 0.870 [0.667–1.000] |
| Sorumluluk Reddi / Sınırlama | 11 | A | 10 | 2 | 1 | 0.833 [0.583–1.000] | 0.909 [0.692–1.000] | 0.870 [0.667–1.000] |
| Sorumluluk Reddi / Sınırlama | 11 | B | 10 | 2 | 1 | 0.833 [0.583–1.000] | 0.909 [0.692–1.000] | 0.870 [0.667–1.000] |
| Otomatik Yenileme | 5 | A | 4 | 1 | 1 | 0.800 [0.286–1.000] | 0.800 [0.333–1.000] | 0.800 [0.333–1.000] |
| Otomatik Yenileme | 5 | B | 4 | 1 | 1 | 0.800 [0.286–1.000] | 0.800 [0.333–1.000] | 0.800 [0.333–1.000] |
| Gizlilik / Rekabet Yasağı | 8 | A | 8 | 1 | 0 | 0.889 [0.665–1.000] | 1.000 [1.000–1.000] | 0.941 [0.799–1.000] |
| Gizlilik / Rekabet Yasağı | 8 | B | 8 | 1 | 0 | 0.889 [0.665–1.000] | 1.000 [1.000–1.000] | 0.941 [0.799–1.000] |

Desteği 0 olan kategoriler (makroya katılmadı): yok

## Yapılar arası karşılaştırma (McNemar, tam iki yanlı)

| Karşılaştırma | Yalnızca ilki doğru | Yalnızca ikincisi doğru | p |
|---|---|---|---|
| A–B | 0 | 0 | 1,000 |
| A–C | – | – | ölçülmedi |

Birim: (etiket birimi × kategori) hücresi; sonuç = tahminin gold'a eşit olup olmaması. Aynı belgedeki hücreler bağımsız değildir; p değerleri yol göstericidir.

## B yapısı: A'dan neden farklı / aynı?

B, A'nın 48 tahmininden her birine, getirilen ilk notun **bonussuz ham benzerliğine** bakar; τ = 0.0 altında kalanı düşürür.
- Ham benzerlik, doğru (TP) tahminler: n=38, min 0.134, medyan 0.298, ort. 0.294, maks 0.486
- Ham benzerlik, yanlış alarm (FP) tahminler: n=10, min 0.202, medyan 0.265, ort. 0.333, maks 0.536
- τ altında kalıp düşürülen: **0** (bunların 0'i doğru tahmin, 0'i yanlış alarm).
- **B, A ile aynı çıktı:** hiçbir tahminin ham benzerliği τ'nun altında değil (en düşük = 0.134). RAG bu veride ayırt edici bilgi eklemiyor.
- İlk notun kategorisi bulgu kategorisiyle uyumlu: %98 (kategori bonusu sıralamayı zaten bu yöne çektiği için bu uyum ayırt edici değildir; bu yüzden B'de bonussuz ham benzerlik kullanılır).

## C yapısı: LLM

- **Ollama (veya başka bir LLM) gereklidir.** Yapılandırılmış model: `ollama:qwen2.5:7b-instruct`; çalışan model: `yok (erişilemedi)`. Önbellek: kapalı; sıcaklık 0.1, tohum 42.
- **C ölçülmedi.** LLM erişilemedi → C ölçülmedi. Ollama gerekir (model: ollama:qwen2.5:7b-instruct). Ollama'ya bağlanılamadı (http://localhost:11434): ConnectionError Hazır açıklama metinleri kullanılacak.

## OCR: gerçek telefon fotoğrafları

| Satır | Sonuç |
|---|---|
| OCR (gerçek telefon fotoğrafı) | **ölçülmedi** — fotoğraflar yalnızca test kümesinde (test_set/photos/) değerlendirilir |

## Sınırlılıklar

- **Küçük örneklem, sentetik dev kümesi:** 6 kurgusal sözleşme, 138 etiketli birim; kategori başına pozitif sayısı Tek Taraflı Fesih 6, Cezai Şart 11, Sorumluluk Reddi / Sınırlama 11, Otomatik Yenileme 5, Gizlilik / Rekabet Yasağı 8 (yukarıdaki *Destek* sütunu). Güven aralıkları geniştir; aralıklar örtüşen yapılar arasındaki farklar anlamlı sayılamaz.
- Dev etiketleri, sistemin kendi bölücüsünün ürettiği maddelerle hizalanarak üretilmiştir (etiket birimi = sistem birimi). Bu, hizalama hatasını yapay olarak sıfıra yaklaştırır; bağımsız test kümesi bu yüzden ayrıdır.
- Sözlük kuralları ve eşikler bu kümeye bakılarak geliştirilmiştir; bu sayılar genellenebilir performans değil, **geliştirme (iyimser) sonuçlarıdır**.
- Birimler aynı sözleşmelerden geldiği için bootstrap aralıkları (birim düzeyinde yeniden örnekleme) gerçek belirsizlikten dar gösterir.
