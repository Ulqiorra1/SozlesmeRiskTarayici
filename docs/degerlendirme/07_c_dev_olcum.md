# C yapısı (regex + RAG + LLM): dev ölçümü

- **Tarih:** 2026-12-25T00:53:56
- **Model:** `qwen3:4b` (Q4_K_M), digest `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`, Ollama 0.40.25
- **Ayarlar:** sıcaklık 0, tohum 42, düşünme kapalı, çağrı başına zaman aşımı 60 sn; devre kesici ve toplam süre sınırı ölçümde kapalı
- **Eşikler (yalnızca dev'de):** B için τ = 0.0 (değişmedi); C silme eşiği = 30
- **Dondurulan sürüm:** sözlük **v1.4** (sha256 `b9bf7081d675…`), skorlayıcı (sha256 `a97c9fb27a25…`), skor sabitleri (sha256 `4b1990a5fd6c…`), tespit zinciri: 9 dosya + 15 sabit (özet sha256 `5b0b9750f716…`) — ✔ dondurulmuş sürümle aynı (2026-12-24T20:47:15)
- **Sınıflandırma:** 179 madde; zaman aşımı 0, bozuk cevap 0, sunucu hatası 0; yeniden istenip düzelen 0; toplam 18.9 dk, medyan 6.1 sn. Cevapsız maddede C = B.
- **Açıklama:** 68 bulgu; zaman aşımı 0, bozuk cevap 0, sunucu hatası 0; yeniden istenip düzelen 0; toplam 14.9 dk, medyan 13.0 sn. Denetçi 56 açıklamada uyarı verdi.

**Kapsam:** C'ye ait bütün sayılar tek ve küçük bir modele (`qwen3:4b`, Q4_K_M) ve bu istemlere aittir. Başka LLM'ler ölçülmedi; sonuç bütün LLM'lere genellenemez.

> C'nin silme eşiği bu dev kümesinde seçildi ve aynı kümede ölçüldü; küme sentetiktir. Sayılar **iyimserdir**, genellenemez. Ek sentetik satırlar bağımsız etiketlenmemiştir.

## Eski 6 sözleşme: 6 belge, 138 birim

| Yapı | Precision | Recall | F1 (mikro) | F1 (makro) | TP | FP | FN |
|---|---|---|---|---|---|---|---|
| A: Yalnızca regex | 0.809 [0.677–0.932] | 0.927 [0.841–1.000] | 0.864 [0.769–0.936] | 0.854 [0.728–0.929] | 38 | 9 | 3 |
| B: Regex + RAG | 0.809 [0.677–0.932] | 0.927 [0.841–1.000] | 0.864 [0.769–0.936] | 0.854 [0.728–0.929] | 38 | 9 | 3 |
| C: Regex + RAG + LLM | 0.464 [0.357–0.573] | 0.951 [0.880–1.000] | 0.624 [0.520–0.721] | 0.628 [0.514–0.718] | 39 | 45 | 2 |

| McNemar | Yalnızca ilki doğru | Yalnızca ikincisi doğru | p |
|---|---|---|---|
| A–B | 0 | 0 | 1,000 |
| A–C | 37 | 2 | <0,001 |
| B–C | 37 | 2 | <0,001 |

| LLM'in B üzerindeki etkisi | Toplam | Doğru tahmin | Yanlış alarm |
|---|---|---|---|
| Sildiği | 1 | 0 (silinmesi hata) | 1 (silinmesi isabet) |
| Eklediği | 38 | 1 (isabet) | 37 (hata) |

Kuralın hiç eşleşmediği maddelerde eklenen: 37.

## Ek sentetik (3 dosya): 3 belge, 41 birim

| Yapı | Precision | Recall | F1 (mikro) | F1 (makro) | TP | FP | FN |
|---|---|---|---|---|---|---|---|
| A: Yalnızca regex | 1.000 [1.000–1.000] | 1.000 [1.000–1.000] | 1.000 [1.000–1.000] | 1.000 [1.000–1.000] | 21 | 0 | 0 |
| B: Regex + RAG | 1.000 [1.000–1.000] | 1.000 [1.000–1.000] | 1.000 [1.000–1.000] | 1.000 [1.000–1.000] | 21 | 0 | 0 |
| C: Regex + RAG + LLM | 0.677 [0.526–0.833] | 1.000 [1.000–1.000] | 0.808 [0.690–0.909] | 0.818 [0.698–0.923] | 21 | 10 | 0 |

| McNemar | Yalnızca ilki doğru | Yalnızca ikincisi doğru | p |
|---|---|---|---|
| A–B | 0 | 0 | 1,000 |
| A–C | 10 | 0 | 0,002 |
| B–C | 10 | 0 | 0,002 |

| LLM'in B üzerindeki etkisi | Toplam | Doğru tahmin | Yanlış alarm |
|---|---|---|---|
| Sildiği | 0 | 0 (silinmesi hata) | 0 (silinmesi isabet) |
| Eklediği | 10 | 0 (isabet) | 10 (hata) |

Kuralın hiç eşleşmediği maddelerde eklenen: 8.

## Tüm dev (9 dosya): 9 belge, 179 birim

| Yapı | Precision | Recall | F1 (mikro) | F1 (makro) | TP | FP | FN |
|---|---|---|---|---|---|---|---|
| A: Yalnızca regex | 0.868 [0.778–0.945] | 0.952 [0.900–1.000] | 0.908 [0.848–0.956] | 0.902 [0.833–0.952] | 59 | 9 | 3 |
| B: Regex + RAG | 0.868 [0.778–0.945] | 0.952 [0.900–1.000] | 0.908 [0.848–0.956] | 0.902 [0.833–0.952] | 59 | 9 | 3 |
| C: Regex + RAG + LLM | 0.522 [0.434–0.611] | 0.968 [0.925–1.000] | 0.678 [0.599–0.753] | 0.684 [0.592–0.755] | 60 | 55 | 2 |

| McNemar | Yalnızca ilki doğru | Yalnızca ikincisi doğru | p |
|---|---|---|---|
| A–B | 0 | 0 | 1,000 |
| A–C | 47 | 2 | <0,001 |
| B–C | 47 | 2 | <0,001 |

| LLM'in B üzerindeki etkisi | Toplam | Doğru tahmin | Yanlış alarm |
|---|---|---|---|
| Sildiği | 1 | 0 (silinmesi hata) | 1 (silinmesi isabet) |
| Eklediği | 48 | 1 (isabet) | 47 (hata) |

Kuralın hiç eşleşmediği maddelerde eklenen: 45.

## Silme eşiği ızgarası (tüm dev)

| Eşik | Precision | Recall | F1 (mikro) | Tahmin |
|---|---|---|---|---|
| 0 | 0.517 | 0.968 | 0.674 | 116 |
| 30 ← seçilen | 0.522 | 0.968 | 0.678 | 115 |
| 40 | 0.522 | 0.968 | 0.678 | 115 |
| 50 | 0.522 | 0.968 | 0.678 | 115 |
| 60 | 0.522 | 0.968 | 0.678 | 115 |
| 70 | 0.518 | 0.952 | 0.670 | 114 |
| 80 | 0.513 | 0.935 | 0.663 | 113 |
| 101 | 0.505 | 0.903 | 0.647 | 111 |

Eşik 0: LLM hiç silemez; 101: her zaman silebilir. Ekleme her eşikte açıktır.

## Kategori bazında (tüm dev)

| Kategori | Destek | Yapı | TP | FP | FN | F1 |
|---|---|---|---|---|---|---|
| Tek Taraflı Fesih | 9 | A | 9 | 4 | 0 | 0.818 |
| Tek Taraflı Fesih | 9 | B | 9 | 4 | 0 | 0.818 |
| Tek Taraflı Fesih | 9 | C | 9 | 20 | 0 | 0.474 |
| Cezai Şart | 17 | A | 16 | 1 | 1 | 0.941 |
| Cezai Şart | 17 | B | 16 | 1 | 1 | 0.941 |
| Cezai Şart | 17 | C | 16 | 4 | 1 | 0.865 |
| Sorumluluk Reddi / Sınırlama | 15 | A | 14 | 2 | 1 | 0.903 |
| Sorumluluk Reddi / Sınırlama | 15 | B | 14 | 2 | 1 | 0.903 |
| Sorumluluk Reddi / Sınırlama | 15 | C | 15 | 17 | 0 | 0.638 |
| Otomatik Yenileme | 9 | A | 8 | 1 | 1 | 0.889 |
| Otomatik Yenileme | 9 | B | 8 | 1 | 1 | 0.889 |
| Otomatik Yenileme | 9 | C | 8 | 9 | 1 | 0.615 |
| Gizlilik / Rekabet Yasağı | 12 | A | 12 | 1 | 0 | 0.960 |
| Gizlilik / Rekabet Yasağı | 12 | B | 12 | 1 | 0 | 0.960 |
| Gizlilik / Rekabet Yasağı | 12 | C | 12 | 5 | 0 | 0.828 |

Ham cevaplar: `07_c_dev_yanitlar.jsonl`. İnsan değerlendirmesi örneklemi (25 bulgu, tohum 42): `08_insan_degerlendirme_25.csv`.
