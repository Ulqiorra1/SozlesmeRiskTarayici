# RAG getirme kalitesi (hit@k) — DEV kümesi

Gold pozitif: 62 · etiketlenen: 61 · ölçülen: 58 · sistemin bulgu üretmediği (ölçüme girmeyen): 3

| Sıralama | hit@1 | hit@3 |
|---|---|---|
| Sistem (Araştırmacı ajan: kategori + tür bonusu, applies_when) | 0.793 [0.690–0.879] | 0.914 [0.845–0.983] |
| Bonussuz (yalnızca metin benzerliği) | 0.655 [0.534–0.776] | 0.862 [0.775–0.948] |
| Rastgele (aynı kategorili notlar arasında, beklenen) | 0.278 | 0.698 |

| Risk türü | n | sistem hit@1 | sistem hit@3 |
|---|---|---|---|
| Tek Taraflı Fesih | 9 | 0.333 [0.000–0.667] | 1.000 [1.000–1.000] |
| Cezai Şart | 16 | 0.938 [0.812–1.000] | 0.938 [0.812–1.000] |
| Sorumluluk Reddi / Sınırlama | 14 | 0.929 [0.786–1.000] | 0.929 [0.786–1.000] |
| Otomatik Yenileme | 8 | 0.750 [0.500–1.000] | 0.875 [0.625–1.000] |
| Gizlilik / Rekabet Yasağı | 11 | 0.818 [0.545–1.000] | 0.818 [0.545–1.000] |

| Sözleşme türü | n | sistem hit@1 | sistem hit@3 |
|---|---|---|---|
| abonelik | 22 | 0.773 [0.591–0.909] | 0.864 [0.727–1.000] |
| iş | 19 | 0.737 [0.526–0.895] | 0.947 [0.842–1.000] |
| kira | 17 | 0.882 [0.706–1.000] | 0.941 [0.824–1.000] |

| Etiketlenen not sayısı | n | sistem hit@1 | sistem hit@3 |
|---|---|---|---|
| Tek doğru notlu | 16 | 0.812 [0.562–1.000] | 0.875 [0.688–1.000] |
| Çok doğru notlu | 42 | 0.786 [0.643–0.905] | 0.929 [0.833–1.000] |

## Doğru notun ilk 3'te gelmediği maddeler (5)

| Dosya | Madde | Kategori | Doğru not(lar) | Gelen ilk 3 | Metin |
|---|---|---|---|---|---|
| abonelik_sozlesmesi_1.docx | 4.1 | Otomatik Yenileme | tbk_20_25_gik, tkhk_5_haksiz_sart | tkhk_48_cayma, abonelik_taahhut, otomatik_yenileme_genel | 4. ÜCRETLER 4.1 Şirket, tarife ve ücretleri dilediği zaman değiştirme hakkına sahiptir; yeni ücretler internet sitesinde yayımlandığı tarihte yürürlüğe girer. |
| abonelik_sozlesmesi_1.docx | 4.2 | Cezai Şart | tbk_179_cezai_sart, tkhk_5_haksiz_sart | abonelik_taahhut, tkhk_48_cayma, tbk_346_kiraci_aleyhine | 4.2 Fatura bedelinin son ödeme tarihine kadar ödenmemesi halinde aylık %8 gecikme faizi uygulanır. |
| abonelik_sozlesmesi_1.docx | 13 | Sorumluluk Reddi / Sınırlama | tbk_27_kesin_hukumsuzluk, tkhk_5_haksiz_sart | tbk_115_sorumsuzluk, tbk_20_25_gik, abonelik_taahhut | 13. FERAGAT Abone, hizmetle ilgili olarak Şirkete karşı herhangi bir dava açmayacağını ve hiçbir talepte bulunmayacağını kabul eder. |
| ek_dev_kira_sentetik.txt | Madde 8 | Gizlilik / Rekabet Yasağı | tbk_20_25_gik | tbk_347_kira_fesih, tbk_444_447_rekabet_yasagi, tkhk_5_haksiz_sart | MADDE 8 – HÜKÜM Kiracı, kiraya verene ait her türlü bilgiyi sözleşme sona erdikten sonra da süresiz olarak gizli tutmakla yükümlüdür. |
| is_sozlesmesi_1.docx | Madde 9 a) | Gizlilik / Rekabet Yasağı | tbk_20_25_gik | tbk_444_447_rekabet_yasagi, tkhk_5_haksiz_sart, kvkk_5_8_9 | Madde 9: Gizlilik a) İşçi, işverene ait tüm ticari sırları, müşteri bilgilerini ve iş süreçlerini gizli tutmakla yükümlüdür; bu gizlilik yükümlülüğü sözleşme so |

## Ölçüme girmeyen etiketli maddeler (sistem bulgu üretmedi)

- abonelik_sozlesmesi_1.docx, madde 5.2, Cezai Şart: 5.2 Bunun yanında abone, kendisine sağlanan modem ve kurulum indirimlerini de iade etmekle yükümlüdür.
- abonelik_sozlesmesi_1.docx, madde 7.2, Otomatik Yenileme: 7.2 Abone, aboneliğini ancak taahhüt süresinin sonunda ve en az 60 (altmış) gün önceden yazılı olarak bildirmek kaydıyla sona erdirebilir.
- is_sozlesmesi_1.docx, madde Madde 4 b), Sorumluluk Reddi / Sınırlama: b) Fazla çalışma ücretleri aylık ücrete dahil olup işçi ayrıca fazla mesai ücreti talep etmeyeceğini kabul eder.

> hit@k = doğru notlardan en az biri ilk k sırada. Aralıklar %95 bootstrap (maddeler üzerinden). Doğru not etiketleri Claude yardımıyla belirlenmiştir; bağımsız insan etiketi değildir. Küçük n'de oranlar oynaktır. Alt grup aralıkları geniştir; hit@k = 1,000 olan grupta bootstrap aralığı tek noktaya iner, bu belirsizlik olmadığı anlamına gelmez.

## Not: TKHK madde numarası düzeltmesi

`abonelik_taahhut` notunun kaynağındaki "m. 51" (paket tur) "m. 52" yapıldı. Ölçüm yinelendi; hit@1, hit@3, kırılımlar ve ıskalanan maddeler **değişmedi**. `07_c_dev_yanitlar.jsonl` ve `08_insan_degerlendirme_25.csv` içindeki açıklamalar düzeltmeden **önce**, notta "m. 51" yazarken üretildi.
