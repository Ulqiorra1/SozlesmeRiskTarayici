# Test kümesi ölçümü: A / B / C

> **Kapsam:** test sözleşmeleri **sentetiktir** (yapay zekâ üretti), etiketler **yapay zekâ desteklidir** (iki yapay zekâ ayrı ayrı etiketledi, ayrıştıkları birimlerde kararı öğrenci verdi). Küme sözlük ve eşikler için kullanılmadı; yine de sonuçlar **gerçek sözleşmelere genellenemez** ve bağımsız insan etiketlemesi değildir.

- **Tarih:** 2026-12-25T03:26:15
- **Küme:** 10 sözleşme, 43 riskli birim, 44 pozitif (birim × kategori); toplam 188 değerlendirme birimi. Sistem maddesi bağlanamayan gold birimi: 0; metinde yeri bulunamayan sistem maddesi: 0. Ayrıntı: `data/labels/test_set/annotators/uyum.md`.
- **Model:** `qwen3:4b` (Q4_K_M), digest `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`, Ollama 0.40.25
- **Ayarlar (dev'dekiyle aynı; `c_freeze check` temiz):** sıcaklık 0, tohum 42, düşünme kapalı, çağrı başına zaman aşımı 60 sn; devre kesici ve toplam süre sınırı ölçümde kapalı; B için τ = 0.0, C silme eşiği = 30
- **Dondurulan sürüm:** sözlük **v1.4** (sha256 `b9bf7081d675…`), skorlayıcı (sha256 `a97c9fb27a25…`), skor sabitleri (sha256 `4b1990a5fd6c…`), tespit zinciri: 9 dosya + 15 sabit (özet sha256 `5b0b9750f716…`) — ✔ dondurulmuş sürümle aynı (2026-12-24T20:47:15)
- **LLM çağrıları:** 188 madde; zaman aşımı **0**, bozuk cevap **0**, sunucu hatası 0; yeniden istenip düzelen 0; toplam 23.5 dk. Cevapsız maddede C = B.

## Genel sonuç

| Yapı | Precision | Recall | F1 (mikro) | F1 (makro) | TP | FP | FN |
|---|---|---|---|---|---|---|---|
| A: Yalnızca regex | 0.667 [0.486–0.840] | 0.455 [0.312–0.585] | 0.541 [0.406–0.667] | 0.525 [0.345–0.655] | 20 | 10 | 24 |
| B: Regex + RAG | 0.667 [0.486–0.840] | 0.455 [0.312–0.585] | 0.541 [0.406–0.667] | 0.525 [0.345–0.655] | 20 | 10 | 24 |
| C: Regex + RAG + LLM | 0.291 [0.211–0.375] | 0.727 [0.595–0.851] | 0.416 [0.316–0.510] | 0.488 [0.375–0.584] | 32 | 78 | 12 |

Hücre biçimi: nokta tahmini [%95 bootstrap aralığı, 1000 örneklem].

| McNemar | Yalnızca ilki doğru | Yalnızca ikincisi doğru | p |
|---|---|---|---|
| A–B | 0 | 0 | 1,000 |
| A–C | 68 | 12 | <0,001 |
| B–C | 68 | 12 | <0,001 |

Birim: (etiket birimi × kategori) hücresi; aynı belgedeki hücreler bağımsız değildir.

## Kategori bazında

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

## Dev ile test farkı

Dev sayıları `07_c_dev_olcum.json` dosyasından. Fark = test − dev (tüm dev). Sözlük ve C eşiği dev'e bakılarak seçildiği için dev sayıları iyimserdir; iki küme farklı olduğundan fark istatistiksel olarak sınanmadı.

| Yapı | Ölçü | Eski 6 sözleşme | Ek sentetik (3 dosya) | Tüm dev (9 dosya) | Test | Fark |
|---|---|---|---|---|---|---|
| A | Precision | 0.809 | 1.000 | 0.868 | 0.667 | -0.201 |
| A | Recall | 0.927 | 1.000 | 0.952 | 0.455 | -0.497 |
| A | F1 (mikro) | 0.864 | 1.000 | 0.908 | 0.541 | -0.367 |
| A | F1 (makro) | 0.854 | 1.000 | 0.902 | 0.525 | -0.377 |
| B | Precision | 0.809 | 1.000 | 0.868 | 0.667 | -0.201 |
| B | Recall | 0.927 | 1.000 | 0.952 | 0.455 | -0.497 |
| B | F1 (mikro) | 0.864 | 1.000 | 0.908 | 0.541 | -0.367 |
| B | F1 (makro) | 0.854 | 1.000 | 0.902 | 0.525 | -0.377 |
| C | Precision | 0.464 | 0.677 | 0.522 | 0.291 | -0.231 |
| C | Recall | 0.951 | 1.000 | 0.968 | 0.727 | -0.240 |
| C | F1 (mikro) | 0.624 | 0.808 | 0.678 | 0.416 | -0.262 |
| C | F1 (makro) | 0.628 | 0.818 | 0.684 | 0.488 | -0.196 |

| Kategori | Yapı | F1 dev | F1 test | Fark |
|---|---|---|---|---|
| Tek Taraflı Fesih | A | 0.818 | 0.381 | -0.437 |
| Tek Taraflı Fesih | B | 0.818 | 0.381 | -0.437 |
| Tek Taraflı Fesih | C | 0.474 | 0.323 | -0.151 |
| Cezai Şart | A | 0.941 | 0.667 | -0.275 |
| Cezai Şart | B | 0.941 | 0.667 | -0.275 |
| Cezai Şart | C | 0.865 | 0.667 | -0.198 |
| Sorumluluk Reddi / Sınırlama | A | 0.903 | 0.625 | -0.278 |
| Sorumluluk Reddi / Sınırlama | B | 0.903 | 0.625 | -0.278 |
| Sorumluluk Reddi / Sınırlama | C | 0.638 | 0.262 | -0.376 |
| Otomatik Yenileme | A | 0.889 | 0.667 | -0.222 |
| Otomatik Yenileme | B | 0.889 | 0.667 | -0.222 |
| Otomatik Yenileme | C | 0.615 | 0.522 | -0.094 |
| Gizlilik / Rekabet Yasağı | A | 0.960 | 0.286 | -0.674 |
| Gizlilik / Rekabet Yasağı | B | 0.960 | 0.286 | -0.674 |
| Gizlilik / Rekabet Yasağı | C | 0.828 | 0.667 | -0.161 |

## LLM'in eklediği ve sildiği tahminler

| LLM'in B üzerindeki etkisi | Toplam | Doğru tahmin | Yanlış alarm |
|---|---|---|---|
| Sildiği | 0 | 0 (silinmesi hata) | 0 (silinmesi isabet) |
| Eklediği | 80 | 12 (isabet) | 68 (hata) |

Kuralın hiç eşleşmediği maddelerde eklenen: 76. Sayılar madde × kategori tahminidir; aynı birime bağlanan iki madde tabloda tek hücre sayılır.

| Dosya | Madde | Kategori | İşlem | Sonuç |
|---|---|---|---|---|
| test_abonelik_1 | Madde 7 – Modem ve Ekipman Kullanımı | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_abonelik_1 | Madde 8 – Arıza Bildirimi ve Giderilmesi | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_abonelik_1 | Madde 9 – Abone Sorumlulukları ve Güvenli Kullanım | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_abonelik_1 | Madde 10 – Adres Değişikliği (Nakil) | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_abonelik_1 | Madde 11 – Tarife ve Fiyat Değişiklikleri | Otomatik Yenileme | ekledi | hata |
| test_abonelik_1 | Madde 13 – Ekipman İadesi | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_abonelik_1 | Madde 14 – Kişisel Verilerin Korunması | Gizlilik / Rekabet Yasağı | ekledi | hata |
| test_abonelik_2 | Madde 4 – ÜCRET, STATİK IP VE KURULUM BEDELİ | Otomatik Yenileme | ekledi | hata |
| test_abonelik_2 | Madde 6 – İŞLETMECİNİN HİZMET SEVİYESİ (SLA) | Otomatik Yenileme | ekledi | hata |
| test_abonelik_2 | Madde 8 – CİHAZ VE YÖNETİLEN ROUTER SORUMLULUĞU | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_abonelik_2 | Madde 9 – TRAFİK KULLANIMI VE ADİL KULLANIM ESASLARI | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_abonelik_2 | Madde 12 – VERGİ VE YASAL YÜKÜMLÜLÜKLER | Otomatik Yenileme | ekledi | isabet |
| test_abonelik_2 | Madde 17 – SÖZLEŞME DEĞİŞİKLİKLERİ | Tek Taraflı Fesih | ekledi | hata |
| test_abonelik_3 | 4 – Tesis Kuralları ve Ekipman Kullanımı | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_abonelik_3 | 6 – Üyelik Dondurma | Tek Taraflı Fesih | ekledi | hata |
| test_abonelik_3 | 7 – Üyeliğin Devri | Otomatik Yenileme | ekledi | hata |
| test_abonelik_3 | 8 – Erken Fesih ve İade Koşulları | Cezai Şart | ekledi | isabet |
| test_abonelik_4 | 4 – Eşzamanlı İzleme ve Hane İçi Kullanım | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_abonelik_4 | 5 – İçerik Lisansı ve Sınırlı Kullanım Hakkı | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_abonelik_4 | 7 – Çevrimdışı İzleme Özelliği | Otomatik Yenileme | ekledi | hata |
| test_abonelik_4 | 8 – İçerik Kataloğu Değişiklikleri | Sorumluluk Reddi / Sınırlama | ekledi | isabet |
| test_abonelik_4 | 10 – Faturalandırma Dönemi ve Tahsilat | Otomatik Yenileme | ekledi | hata |
| test_abonelik_4 | 12 – Fiyat ve Paket Değişiklikleri | Otomatik Yenileme | ekledi | isabet |
| test_abonelik_4 | 13 – Ödeme Başarısızlığı | Cezai Şart | ekledi | hata |
| test_abonelik_4 | 14 – İptal ve Cayma | Tek Taraflı Fesih | ekledi | hata |
| test_abonelik_4 | 16 – Yasaklı Kullanımlar ve Kötüye Kullanım | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_abonelik_4 | 19 – Kişisel Verilerin İşlenmesi | Gizlilik / Rekabet Yasağı | ekledi | hata |
| test_abonelik_4 | 21 – Sözleşme Tadili | Otomatik Yenileme | ekledi | hata |
| test_abonelik_4 | 22 – Sorumluluğun Sınırlandırılması | Sorumluluk Reddi / Sınırlama | ekledi | isabet |
| test_is_1 | Madde 2 – İşçinin Görev ve Sorumlulukları | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_is_1 | Madde 5 – Ücret ve Ödeme Zamanı | Cezai Şart | ekledi | hata |
| test_is_1 | Madde 5 – Ücret ve Ödeme Zamanı | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_is_1 | Madde 9 – Devamsızlık ve Mazeret Bildirimi | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_is_1 | Madde 11 – Gizlilik | Gizlilik / Rekabet Yasağı | ekledi | isabet |
| test_is_2 | Madde 5 – ÜCRET, PRİM VE ÜCRET GİZLİLİĞİ | Gizlilik / Rekabet Yasağı | ekledi | isabet |
| test_is_2 | Madde 5 – ÜCRET, PRİM VE ÜCRET GİZLİLİĞİ | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_is_2 | Madde 6 – FAZLA ÇALIŞMA VE ÜCRETE DAHİLİYET | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_is_2 | Madde 7 – ÇALIŞMA DÜZENİ VE UZAKTAN ÇALIŞMA | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_is_2 | Madde 8 – BAŞKA İŞTE ÇALIŞMA YASAĞI | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_is_2 | Madde 10 – FİKRİ VE SINAİ MÜLKİYET HAKLARI | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_is_2 | Madde 11 – GİZLİLİK VE BİLGİ GÜVENLİĞİ (NDA) | Gizlilik / Rekabet Yasağı | ekledi | isabet |
| test_is_2 | Madde 12 – KİŞİSEL VERİLERİN İŞLENMESİ VE İZLEME | Gizlilik / Rekabet Yasağı | ekledi | hata |
| test_is_2 | Madde 13 – EĞİTİM GİDERLERİ VE HİZMET TAAHHÜDÜ | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_is_2 | Madde 14 – İHBAR SÜRELERİ VE FESHİN USULÜ | Tek Taraflı Fesih | ekledi | hata |
| test_is_2 | Madde 16 – İADE YÜKÜMLÜLÜĞÜ | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_is_2 | Madde 18 – MÜCBİR SEBEPLER | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_is_3 | 4 | Tek Taraflı Fesih | ekledi | hata |
| test_is_3 | 7 | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_is_3 | 9 | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_is_3 | 11 | Gizlilik / Rekabet Yasağı | ekledi | isabet |
| test_is_3 | 13 | Tek Taraflı Fesih | ekledi | hata |
| test_is_3 | 14 | Otomatik Yenileme | ekledi | hata |
| test_is_3 | 15 | Tek Taraflı Fesih | ekledi | hata |
| test_kira_1 | Madde 3 – Kira Artış Oranı | Otomatik Yenileme | ekledi | hata |
| test_kira_1 | Madde 5 – Yan Giderler ve Aidatlar | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_kira_1 | Madde 7 – Değişiklik ve Tadilat Yasağı | Sorumluluk Reddi / Sınırlama | ekledi | isabet |
| test_kira_1 | Madde 8 – Alt Kira ve Devir Yasağı | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_kira_1 | Madde 11 – Acil Durumlar ve Bildirim Yükümlülüğü | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_kira_1 | Madde 12 – Sözleşmenin Feshi ve Tahliye | Tek Taraflı Fesih | ekledi | hata |
| test_kira_2 | Madde 5 – KİRA BEDELİ VE STOPAJ | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_kira_2 | Madde 7 – KİRA ARTIŞI | Otomatik Yenileme | ekledi | isabet |
| test_kira_2 | Madde 8 – TEMİNAT (DEPOZİTO) | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_kira_2 | Madde 10 – TADİLAT VE ESKİ HALE GETİRME | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_kira_2 | Madde 11 – ALT KİRA VE ŞİRKET ORTAKLIK YAPISI | Tek Taraflı Fesih | ekledi | isabet |
| test_kira_2 | Madde 12 – SİGORTA YÜKÜMLÜLÜĞÜ | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_kira_2 | Madde 13 – DENETİM HAKKI | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_kira_2 | Madde 16 – MÜCBİR SEBEP | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_kira_3 | 3 | Otomatik Yenileme | ekledi | hata |
| test_kira_3 | 3 | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_kira_3 | 4 | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_kira_3 | 5 | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_kira_3 | 6 | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_kira_3 | 7 | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_kira_3 | 8 | Gizlilik / Rekabet Yasağı | ekledi | hata |
| test_kira_3 | 8 | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_kira_3 | 10 | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_kira_3 | 11 | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_kira_3 | 12 | Sorumluluk Reddi / Sınırlama | ekledi | hata |
| test_kira_3 | 13 | Tek Taraflı Fesih | ekledi | hata |
| test_kira_3 | 14 | Otomatik Yenileme | ekledi | hata |

## A ve B (listeler aynı): Yanlış alarmlar (10)

| Dosya | Madde | Kategori | Metin (kısaltılmış) |
|---|---|---|---|
| test_abonelik_1 | Madde 4 – Fatura Ödeme ve Gecikme | Cezai Şart | Madde 4 - Fatura Ödeme ve Gecikme Faturalar, üzerinde yazılı son ödeme tarihine kadar ödenir. Ödemenin zamanında yapılmaması durumunda, gecikilen her gün için … |
| test_abonelik_1 | Madde 5 – Hizmetin Durdurulması ve Kısıtlanması | Tek Taraflı Fesih | Madde 5 - Hizmetin Durdurulması ve Kısıtlanması Abone'nin faturasını son ödeme tarihinden itibaren 15 (onbeş) gün içinde ödememesi halinde, önceden SMS veya e-… |
| test_abonelik_1 | Madde 12 – Sözleşmenin Feshi | Tek Taraflı Fesih | Madde 12 - Sözleşmenin Feshi Abone, istediği zaman kimlik teyidi yapılabilecek yazılı bir dilekçe, e-Devlet kapısı veya kayıtlı elektronik posta aracılığıyla f… |
| test_abonelik_4 | 8 – İçerik Kataloğu Değişiklikleri | Tek Taraflı Fesih | 8. İçerik Kataloğu Değişiklikleri Hizmet sağlayıcı, lisans anlaşmalarının sona ermesi, bölgesel yayın hakları veya editoryal tercihler doğrultusunda platformda… |
| test_abonelik_4 | 2 – Hesap Oluşturma ve Ehliyet | Sorumluluk Reddi / Sınırlama | 2. Hesap Oluşturma ve Ehliyet Platforma üye olabilmek için kullanıcının 18 yaşını doldurmuş ve fiil ehliyetine sahip olması şarttır. Kayıt sırasında verilen e-… |
| test_abonelik_4 | 14 – İptal ve Cayma | Cezai Şart | 14. İptal ve Cayma Kullanıcı, herhangi bir taahhüt veya cezai şart olmaksızın hesap paneli üzerinden aboneliğini dilediği zaman iptal edebilir. İptal işlemi o … |
| test_is_1 | Madde 3 – Deneme Süresi | Tek Taraflı Fesih | Madde 3 - Deneme Süresi İşbu sözleşmede taraflar 2 (iki) aylık deneme süresi kararlaştırmışlardır. Deneme süresi içinde taraflar iş sözleşmesini bildirim süres… |
| test_is_1 | Madde 14 – Sözleşmenin Feshi | Tek Taraflı Fesih | Madde 14 - Sözleşmenin Feshi Taraflardan her biri, İş Kanunu'nun 17. maddesinde belirtilen bildirim sürelerine uymak kaydıyla iş sözleşmesini feshedebilir. Hak… |
| test_kira_1 | Madde 13 – Muacceliyet | Cezai Şart | Madde 13 - Muacceliyet Bir kira yılı içinde iki haklı ihtara sebebiyet verilmesi veya kira bedelinin ödenmemesi durumunda, kiraya veren yasal yollara başvurara… |
| test_kira_2 | Madde 16 – MÜCBİR SEBEP | Tek Taraflı Fesih | MADDE 16 – MÜCBİR SEBEP Deprem, savaş, yangın veya resmi makamlarca alınan zorunlu kapatma kararları gibi mücbir sebepler nedeniyle taşınmazın kullanılamaz hal… |

## A ve B (listeler aynı): Kaçanlar (24)

| Dosya | Madde | Kategori | Metin (kısaltılmış) |
|---|---|---|---|
| test_abonelik_2 | Madde 9 – TRAFİK KULLANIMI VE ADİL KULLANIM ESASLARI | Tek Taraflı Fesih | İŞLETMECİ, ağ güvenliğini tehdit eden aşırı yüklenmelerde, spam gönderimlerinde veya Siber Saldırı (DDoS) tespitlerinde MÜŞTERİ'nin bağlantısını önceden haber … |
| test_abonelik_2 | Madde 12 – VERGİ VE YASAL YÜKÜMLÜLÜKLER | Otomatik Yenileme | İleride devlet tarafından iletişim hizmetlerine getirilecek yeni vergi veya fon artışları, taahhütlü fiyatlara doğrudan yansıtılır. |
| test_abonelik_3 | 2 – Ücret Ödemesi ve Gecikme | Tek Taraflı Fesih | Ödemenin vadesinde yapılmaması durumunda, borç kapatılana dek turnike geçiş sistemi üyeye kapatılır ve kalan tüm taksitler muaccel hale gelir. |
| test_abonelik_3 | 4 – Tesis Kuralları ve Ekipman Kullanımı | Tek Taraflı Fesih | Ekipmanlara kasıtlı zarar veren veya diğer üyelerin güvenliğini tehlikeye atan kişilerin üyeliği tek taraflı iptal edilir. |
| test_abonelik_3 | 8 – Erken Fesih ve İade Koşulları | Cezai Şart | Üyenin süresi dolmadan üyeliğini sonlandırmak istemesi halinde, kullanılmış aylar kampanyalı fiyattan değil, işletmenin güncel tek aylık indirimsiz liste fiyat… |
| test_abonelik_3 | 9 – Çalışma Saatleri ve Bakım | Sorumluluk Reddi / Sınırlama | On dört günü aşmayan bakım kapatmaları üyelik süresine eklenmez ve ücret iadesi sebebi sayılmaz. |
| test_abonelik_4 | 3 – Hesap Güvenliği ve Şifre Gizliliği | Sorumluluk Reddi / Sınırlama | Şifrenin üçüncü kişilerce ele geçirilmesi veya yetkisiz kişilerce hesap üzerinden işlem yapılması halinde doğacak sorumluluk kullanıcıya aittir. |
| test_abonelik_4 | 8 – İçerik Kataloğu Değişiklikleri | Sorumluluk Reddi / Sınırlama | İçerik sayısındaki veya türündeki değişiklikler kullanıcıya tazminat veya indirim talep hakkı vermez. |
| test_abonelik_4 | 12 – Fiyat ve Paket Değişiklikleri | Otomatik Yenileme | Hizmet sağlayıcı, abonelik ücretlerini ve paket içeriklerini tek taraflı olarak güncelleyebilir. |
| test_abonelik_4 | 13 – Ödeme Başarısızlığı | Tek Taraflı Fesih | Ödeme tamamlanana kadar kullanıcının içerik izleme yetkisi geçici olarak askıya alınabilir. |
| test_abonelik_4 | 16 – Yasaklı Kullanımlar ve Kötüye Kullanım | Tek Taraflı Fesih | Bu tür durumlarda kullanıcı hesabı kalıcı olarak kapatılır. |
| test_abonelik_4 | 22 – Sorumluluğun Sınırlandırılması | Sorumluluk Reddi / Sınırlama | Hizmet sağlayıcının işbu sözleşmeden doğabilecek herhangi bir doğrudan zarara ilişkin toplam mali sorumluluğu, uyuşmazlığın doğduğu tarihten önceki son bir ay … |
| test_is_1 | Madde 11 – Gizlilik | Gizlilik / Rekabet Yasağı | İşçi, görevi nedeniyle öğrendiği işverene ait her türlü ticari sır, müşteri listesi, fiyat politikası ve finansal bilgiyi sözleşme süresince ve sona erdikten s… |
| test_is_2 | Madde 5 – ÜCRET, PRİM VE ÜCRET GİZLİLİĞİ | Gizlilik / Rekabet Yasağı | ÇALIŞAN, kendi ücret ve yan hak bilgilerini diğer şirket çalışanlarıyla hiçbir koşulda paylaşamaz; aksi durum disiplin suçu sayılır. |
| test_is_2 | Madde 8 – BAŞKA İŞTE ÇALIŞMA YASAĞI | Gizlilik / Rekabet Yasağı | ÇALIŞAN, sözleşme devam ettiği sürece ŞİRKET'in yazılı izni olmaksızın ücretli veya ücretsiz olarak başka bir işverene bağlı çalışamaz, danışmanlık veremez, ti… |
| test_is_2 | Madde 11 – GİZLİLİK VE BİLGİ GÜVENLİĞİ (NDA) | Gizlilik / Rekabet Yasağı | Bu yükümlülük sözleşmenin sona ermesinden sonra süresiz olarak devam eder. |
| test_is_2 | Madde 13 – EĞİTİM GİDERLERİ VE HİZMET TAAHHÜDÜ | Cezai Şart | ŞİRKET'in ÇALIŞAN için sağladığı sertifikasyon, yurt dışı eğitim veya özel uzmanlık programlarının toplam bedeli, ÇALIŞAN'ın eğitimin tamamlanmasından itibaren… |
| test_is_3 | 11 | Gizlilik / Rekabet Yasağı | Kafeye özel içecek reçeteleri, tedarikçi bilgileri ve günlük ciro verileri üçüncü kişilerle paylaşılmaz. |
| test_kira_1 | Madde 7 – Değişiklik ve Tadilat Yasağı | Sorumluluk Reddi / Sınırlama | Kiraya verenin izniyle yapılan faydalı masraflar, aksi yazılı olarak kararlaştırılmadıkça tahliye sırasında talep edilemez. |
| test_kira_2 | Madde 7 – KİRA ARTIŞI | Otomatik Yenileme | Yenilenen her kira yılında kira bedeli, bir önceki yılın TÜFE oniki aylık ortalamasındaki artış oranı ile %10 (yüzde on) ilave refah payı toplamı kadar artırıl… |
| test_kira_2 | Madde 11 – ALT KİRA VE ŞİRKET ORTAKLIK YAPISI | Tek Taraflı Fesih | KİRACI şirketin hisselerinin %50'sinden fazlasının devredilmesi veya yönetim kontrolünün değişmesi halinde, bu durum sözleşmenin ihlali sayılır ve KİRAYA VEREN… |
| test_kira_3 | 10 | Cezai Şart | Kiracı tahliye ederken daireyi aynı temizlikte bırakmakla yükümlüdür; aksi takdirde 4.000 TL temizlik ücreti depozitodan kesilir. |
| test_kira_3 | 12 | Tek Taraflı Fesih | İki kez komşu şikayeti alınması tahliye sebebi sayılır. |
| test_kira_3 | 13 | Cezai Şart | Kiracı, 6 aylık süreden önce daireden ayrılmak isterse, içeride bulunduğu ayların ödemelerine ek olarak en az 1 aylık kira bedelini erken çıkış tazminatı olara… |

## C: Yanlış alarmlar (78)

| Dosya | Madde | Kategori | Metin (kısaltılmış) |
|---|---|---|---|
| test_abonelik_1 | Madde 4 – Fatura Ödeme ve Gecikme | Cezai Şart | Madde 4 - Fatura Ödeme ve Gecikme Faturalar, üzerinde yazılı son ödeme tarihine kadar ödenir. Ödemenin zamanında yapılmaması durumunda, gecikilen her gün için … |
| test_abonelik_1 | Madde 5 – Hizmetin Durdurulması ve Kısıtlanması | Tek Taraflı Fesih | Madde 5 - Hizmetin Durdurulması ve Kısıtlanması Abone'nin faturasını son ödeme tarihinden itibaren 15 (onbeş) gün içinde ödememesi halinde, önceden SMS veya e-… |
| test_abonelik_1 | Madde 7 – Modem ve Ekipman Kullanımı | Sorumluluk Reddi / Sınırlama | Madde 7 - Modem ve Ekipman Kullanımı Abonelik süresince işletmeci tarafından ücretsiz veya kiralama bedeli karşılığında tahsis edilen modem ve fiber optik sonl… |
| test_abonelik_1 | Madde 8 – Arıza Bildirimi ve Giderilmesi | Sorumluluk Reddi / Sınırlama | Madde 8 - Arıza Bildirimi ve Giderilmesi Abone, yaşadığı bağlantı kesintisi veya hız düşüşünü müşteri hizmetleri kanalları üzerinden bildirir. İşletmeci, altya… |
| test_abonelik_1 | Madde 9 – Abone Sorumlulukları ve Güvenli Kullanım | Sorumluluk Reddi / Sınırlama | Madde 9 - Abone Sorumlulukları ve Güvenli Kullanım Abone, kendisine tahsis edilen internet hattını üçüncü kişilere ticari amaçla kullandıramaz, şifresiz ve kon… |
| test_abonelik_1 | Madde 10 – Adres Değişikliği (Nakil) | Sorumluluk Reddi / Sınırlama | Madde 10 - Adres Değişikliği (Nakil) Abone, taşınması halinde nakil talebinde bulunabilir. Yeni adreste işletmeciye ait uygun altyapının bulunması halinde hizm… |
| test_abonelik_1 | Madde 11 – Tarife ve Fiyat Değişiklikleri | Otomatik Yenileme | Madde 11 - Tarife ve Fiyat Değişiklikleri İşletmeci, taahhütsüz aboneler için hizmet bedellerini ve tarife koşullarını en az 30 (otuz) gün önceden fatura, SMS … |
| test_abonelik_1 | Madde 12 – Sözleşmenin Feshi | Tek Taraflı Fesih | Madde 12 - Sözleşmenin Feshi Abone, istediği zaman kimlik teyidi yapılabilecek yazılı bir dilekçe, e-Devlet kapısı veya kayıtlı elektronik posta aracılığıyla f… |
| test_abonelik_1 | Madde 13 – Ekipman İadesi | Sorumluluk Reddi / Sınırlama | Madde 13 - Ekipman İadesi Sözleşmenin feshi halinde abone, kendisine zimmetlenen modem ve aksesuarları en geç 15 (onbeş) gün içinde işletmecinin belirlediği ba… |
| test_abonelik_1 | Madde 14 – Kişisel Verilerin Korunması | Gizlilik / Rekabet Yasağı | Madde 14 - Kişisel Verilerin Korunması İşletmeci, aboneye ait kimlik, adres ve trafik verilerini 6698 sayılı KVKK ve 5809 sayılı Elektronik Haberleşme Kanunu h… |
| test_abonelik_2 | Madde 9 – TRAFİK KULLANIMI VE ADİL KULLANIM ESASLARI | Sorumluluk Reddi / Sınırlama | MADDE 9 – TRAFİK KULLANIMI VE ADİL KULLANIM ESASLARI MÜŞTERİ, tahsis edilen hattı yalnızca kendi şirket içi operasyonları için kullanabilir. İŞLETMECİ, ağ güve… |
| test_abonelik_2 | Madde 4 – ÜCRET, STATİK IP VE KURULUM BEDELİ | Otomatik Yenileme | MADDE 4 – ÜCRET, STATİK IP VE KURULUM BEDELİ Aylık indirimli taahhütlü hizmet bedeli KDV ve ÖİV dahil 2.400,00 TL'dir (İkibindörtyüz Türk Lirası). Statik IP hi… |
| test_abonelik_2 | Madde 6 – İŞLETMECİNİN HİZMET SEVİYESİ (SLA) | Otomatik Yenileme | MADDE 6 – İŞLETMECİNİN HİZMET SEVİYESİ (SLA) İŞLETMECİ, kurumsal hatlar için aylık %99,5 oranında erişilebilirlik (uptime) hedefi sunar. Planlı bakım çalışmala… |
| test_abonelik_2 | Madde 8 – CİHAZ VE YÖNETİLEN ROUTER SORUMLULUĞU | Sorumluluk Reddi / Sınırlama | MADDE 8 – CİHAZ VE YÖNETİLEN ROUTER SORUMLULUĞU Hizmetin sunulması için MÜŞTERİ'nin sistem odasına yerleştirilen kurumsal fiber dönüştürücü ve yönetilen yönlen… |
| test_abonelik_2 | Madde 17 – SÖZLEŞME DEĞİŞİKLİKLERİ | Tek Taraflı Fesih | MADDE 17 – SÖZLEŞME DEĞİŞİKLİKLERİ İŞLETMECİ, teknolojik gelişmeler veya mevzuat değişiklikleri nedeniyle sözleşmenin teknik eklerinde ve hizmet şartlarında te… |
| test_abonelik_3 | 4 – Tesis Kuralları ve Ekipman Kullanımı | Sorumluluk Reddi / Sınırlama | 4. Tesis Kuralları ve Ekipman Kullanımı Tesis içinde temiz spor ayakkabısı ve havlu bulundurmak zorunludur. Kullanılan dambıl, plaka ve barların işlem sonrasın… |
| test_abonelik_3 | 6 – Üyelik Dondurma | Tek Taraflı Fesih | 6. Üyelik Dondurma Üye, bir yıllık sözleşme süresi içerisinde toplam 60 günü aşmamak ve en az 15 günlük dilimler halinde olmak kaydıyla üyeliğini dondurma tale… |
| test_abonelik_3 | 7 – Üyeliğin Devri | Otomatik Yenileme | 7. Üyeliğin Devri Üye, kalan üyelik süresini yalnızca işletmenin yazılı onayını almak ve güncel devir işlem ücretini ödemek şartıyla tesise daha önce hiç üye o… |
| test_abonelik_4 | 4 – Eşzamanlı İzleme ve Hane İçi Kullanım | Sorumluluk Reddi / Sınırlama | 4. Eşzamanlı İzleme ve Hane İçi Kullanım Seçilen abonelik planı, aynı anda en fazla iki farklı cihazdan içerik izlenmesine olanak tanır. Kullanıcı hesabı yalnı… |
| test_abonelik_4 | 8 – İçerik Kataloğu Değişiklikleri | Tek Taraflı Fesih | 8. İçerik Kataloğu Değişiklikleri Hizmet sağlayıcı, lisans anlaşmalarının sona ermesi, bölgesel yayın hakları veya editoryal tercihler doğrultusunda platformda… |
| test_abonelik_4 | 13 – Ödeme Başarısızlığı | Cezai Şart | 13. Ödeme Başarısızlığı Kayıtlı ödeme aracından tahsilat yapılamaması halinde sistem belirli aralıklarla yeniden deneme yapar. Ödeme tamamlanana kadar kullanıc… |
| test_abonelik_4 | 16 – Yasaklı Kullanımlar ve Kötüye Kullanım | Sorumluluk Reddi / Sınırlama | 16. Yasaklı Kullanımlar ve Kötüye Kullanım Platform arayüzüne, sunucularına veya yazılım altyapısına tersine mühendislik uygulamak, otomatik botlarla veri çekm… |
| test_abonelik_4 | 2 – Hesap Oluşturma ve Ehliyet | Sorumluluk Reddi / Sınırlama | 2. Hesap Oluşturma ve Ehliyet Platforma üye olabilmek için kullanıcının 18 yaşını doldurmuş ve fiil ehliyetine sahip olması şarttır. Kayıt sırasında verilen e-… |
| test_abonelik_4 | 5 – İçerik Lisansı ve Sınırlı Kullanım Hakkı | Sorumluluk Reddi / Sınırlama | 5. İçerik Lisansı ve Sınırlı Kullanım Hakkı Platformda yer alan tüm görsel, işitsel ve yazılı eserler üzerindeki fikri mülkiyet hakları hizmet sağlayıcıya veya… |
| test_abonelik_4 | 7 – Çevrimdışı İzleme Özelliği | Otomatik Yenileme | 7. Çevrimdışı İzleme Özelliği Seçili mobil uygulamalarda sunulan geçici indirme özelliği, içeriklerin yalnızca uygulama içinden ve aktif abonelik süresince izl… |
| test_abonelik_4 | 10 – Faturalandırma Dönemi ve Tahsilat | Otomatik Yenileme | 10. Faturalandırma Dönemi ve Tahsilat Abonelik ücreti, her ayın aktivasyon gününe tekabül eden tarihte peşin olarak tahsil edilir. Faturalandırma döngüsü aylık… |
| test_abonelik_4 | 14 – İptal ve Cayma | Tek Taraflı Fesih | 14. İptal ve Cayma Kullanıcı, herhangi bir taahhüt veya cezai şart olmaksızın hesap paneli üzerinden aboneliğini dilediği zaman iptal edebilir. İptal işlemi o … |
| test_abonelik_4 | 14 – İptal ve Cayma | Cezai Şart | 14. İptal ve Cayma Kullanıcı, herhangi bir taahhüt veya cezai şart olmaksızın hesap paneli üzerinden aboneliğini dilediği zaman iptal edebilir. İptal işlemi o … |
| test_abonelik_4 | 19 – Kişisel Verilerin İşlenmesi | Gizlilik / Rekabet Yasağı | 19. Kişisel Verilerin İşlenmesi Kullanıcının izleme geçmişi, cihaz bilgileri, tercihleri ve ödeme kayıtları, 6698 sayılı Kanun kapsamında kişiselleştirilmiş iç… |
| test_abonelik_4 | 21 – Sözleşme Tadili | Otomatik Yenileme | 21. Sözleşme Tadili Hizmet sağlayıcı, yasal mevzuat değişiklikleri veya operasyonel gereksinimler doğrultusunda işbu sözleşmenin hükümlerini güncelleyebilir. G… |
| test_is_1 | Madde 2 – İşçinin Görev ve Sorumlulukları | Sorumluluk Reddi / Sınırlama | Madde 2 - İşçinin Görev ve Sorumlulukları İşçi, kendisine tevdi edilen sevkiyat planlama, müşteri takibi ve raporlama görevlerini özenle yerine getirmekle yükü… |
| test_is_1 | Madde 3 – Deneme Süresi | Tek Taraflı Fesih | Madde 3 - Deneme Süresi İşbu sözleşmede taraflar 2 (iki) aylık deneme süresi kararlaştırmışlardır. Deneme süresi içinde taraflar iş sözleşmesini bildirim süres… |
| test_is_1 | Madde 5 – Ücret ve Ödeme Zamanı | Cezai Şart | Madde 5 - Ücret ve Ödeme Zamanı İşçinin aylık brüt ücreti 42.000,00 TL (Kırkikibin Türk Lirası) olup, ödemeler yasal kesintiler yapıldıktan sonra her ayın en g… |
| test_is_1 | Madde 5 – Ücret ve Ödeme Zamanı | Sorumluluk Reddi / Sınırlama | Madde 5 - Ücret ve Ödeme Zamanı İşçinin aylık brüt ücreti 42.000,00 TL (Kırkikibin Türk Lirası) olup, ödemeler yasal kesintiler yapıldıktan sonra her ayın en g… |
| test_is_1 | Madde 9 – Devamsızlık ve Mazeret Bildirimi | Sorumluluk Reddi / Sınırlama | Madde 9 - Devamsızlık ve Mazeret Bildirimi İşçi, hastalık veya acil mazeret nedeniyle işe gelemeyeceği durumlarda, mesai başlangıcından en az 2 saat önce amiri… |
| test_is_1 | Madde 14 – Sözleşmenin Feshi | Tek Taraflı Fesih | Madde 14 - Sözleşmenin Feshi Taraflardan her biri, İş Kanunu'nun 17. maddesinde belirtilen bildirim sürelerine uymak kaydıyla iş sözleşmesini feshedebilir. Hak… |
| test_is_2 | Madde 5 – ÜCRET, PRİM VE ÜCRET GİZLİLİĞİ | Sorumluluk Reddi / Sınırlama | MADDE 5 – ÜCRET, PRİM VE ÜCRET GİZLİLİĞİ ÇALIŞAN'a aylık net 95.000,00 TL (Doksanbeşbin Türk Lirası) ücret ödenecektir. Yıllık performans primleri tamamen ŞİRK… |
| test_is_2 | Madde 8 – BAŞKA İŞTE ÇALIŞMA YASAĞI | Sorumluluk Reddi / Sınırlama | MADDE 8 – BAŞKA İŞTE ÇALIŞMA YASAĞI ÇALIŞAN, sözleşme devam ettiği sürece ŞİRKET'in yazılı izni olmaksızın ücretli veya ücretsiz olarak başka bir işverene bağl… |
| test_is_2 | Madde 13 – EĞİTİM GİDERLERİ VE HİZMET TAAHHÜDÜ | Sorumluluk Reddi / Sınırlama | MADDE 13 – EĞİTİM GİDERLERİ VE HİZMET TAAHHÜDÜ ŞİRKET'in ÇALIŞAN için sağladığı sertifikasyon, yurt dışı eğitim veya özel uzmanlık programlarının toplam bedeli… |
| test_is_2 | Madde 6 – FAZLA ÇALIŞMA VE ÜCRETE DAHİLİYET | Sorumluluk Reddi / Sınırlama | MADDE 6 – FAZLA ÇALIŞMA VE ÜCRETE DAHİLİYET ÇALIŞAN'ın ücreti üst düzey yöneticilik ve yüksek ücret skalasında belirlendiğinden, yılda 270 (ikiyüzyetmiş) saate… |
| test_is_2 | Madde 7 – ÇALIŞMA DÜZENİ VE UZAKTAN ÇALIŞMA | Sorumluluk Reddi / Sınırlama | MADDE 7 – ÇALIŞMA DÜZENİ VE UZAKTAN ÇALIŞMA Haftalık çalışma süresi 45 saattir. ŞİRKET'in uygun görmesi halinde hibrit veya uzaktan çalışma modeli uygulanabili… |
| test_is_2 | Madde 10 – FİKRİ VE SINAİ MÜLKİYET HAKLARI | Sorumluluk Reddi / Sınırlama | MADDE 10 – FİKRİ VE SINAİ MÜLKİYET HAKLARI ÇALIŞAN'ın iş sözleşmesi süresince, mesai saatleri içinde veya dışında ŞİRKET'in kaynaklarını kullanarak ya da görev… |
| test_is_2 | Madde 12 – KİŞİSEL VERİLERİN İŞLENMESİ VE İZLEME | Gizlilik / Rekabet Yasağı | MADDE 12 – KİŞİSEL VERİLERİN İŞLENMESİ VE İZLEME ÇALIŞAN, ŞİRKET tarafından tahsis edilen kurumsal e-posta, bilgisayar ve iletişim araçlarının bilgi güvenliği … |
| test_is_2 | Madde 14 – İHBAR SÜRELERİ VE FESHİN USULÜ | Tek Taraflı Fesih | MADDE 14 – İHBAR SÜRELERİ VE FESHİN USULÜ İş sözleşmesinin feshinde kanuni ihbar süreleri uygulanır; ancak ÇALIŞAN'ın kritik proje sorumluluğu göz önüne alınar… |
| test_is_2 | Madde 16 – İADE YÜKÜMLÜLÜĞÜ | Sorumluluk Reddi / Sınırlama | MADDE 16 – İADE YÜKÜMLÜLÜĞÜ Sözleşmenin sona erdiği gün ÇALIŞAN, elinde bulunan tüm şifreleri, erişim kartlarını, fiziksel ve dijital dosyaları ile donanımları… |
| test_is_2 | Madde 18 – MÜCBİR SEBEPLER | Sorumluluk Reddi / Sınırlama | MADDE 18 – MÜCBİR SEBEPLER Doğal afet, salgın hastalık, savaş veya yasal düzenlemeler nedeniyle işyerinin faaliyetinin durması halinde tarafların yükümlülükler… |
| test_is_3 | 4 | Tek Taraflı Fesih | 4. Deneme Süresi: İlk 30 gün deneme süresidir. Bu süre içinde taraflar birbirine önceden haber vermeden ve tazminatsız olarak sözleşmeyi sonlandırabilir. |
| test_is_3 | 7 | Sorumluluk Reddi / Sınırlama | 7. Fazla Saatlerle Çalışma: İşveren, yoğunluk veya diğer çalışanların izinli olduğu durumlarda çalışandan haftalık 24 saatin üzerinde (yasal sınırı aşmamak şar… |
| test_is_3 | 9 | Sorumluluk Reddi / Sınırlama | 9. Kasa ve Stok Sorumluluğu: Çalışan, kasa işlemlerinde ve malzeme kullanımında özenli davranır. Kasada veya envanterde kasıt ya da ağır ihmal sonucu açık çıkm… |
| test_is_3 | 13 | Tek Taraflı Fesih | 13. Disiplin Kuralları: Mesaiye sürekli geç kalma, müşterilere karşı kaba tutum sergileme veya işyeri kurallarına uymama durumlarında yazılı uyarı verilir. İki… |
| test_is_3 | 14 | Otomatik Yenileme | 14. Sürenin Sona Ermesi: İşbu sözleşme 15.09.2027 tarihinde kendiliğinden sona erer. Tarafların karşılıklı yazılı anlaşması halinde yeni bir sözleşme yapılabil… |
| test_is_3 | 15 | Tek Taraflı Fesih | 15. Erken Ayrılma: Çalışan, sözleşme süresi dolmadan ayrılmak isterse mağaza operasyonunun aksamaması için en az 2 hafta önceden yazılı bildirim yapar. |
| test_kira_1 | Madde 3 – Kira Artış Oranı | Otomatik Yenileme | Madde 3 - Kira Artış Oranı Kira sözleşmesinin uzaması halinde, yeni kira döneminde uygulanacak kira artışı, Türk Borçlar Kanunu'nun ilgili maddesi uyarınca bir… |
| test_kira_1 | Madde 5 – Yan Giderler ve Aidatlar | Sorumluluk Reddi / Sınırlama | Madde 5 - Yan Giderler ve Aidatlar Elektrik, su, doğalgaz ve internet gibi tüketim abonelikleri kiracı tarafından kendi adına alınır ve düzenli ödenir. Apartma… |
| test_kira_1 | Madde 8 – Alt Kira ve Devir Yasağı | Sorumluluk Reddi / Sınırlama | Madde 8 - Alt Kira ve Devir Yasağı Kiracı, kiralanan yeri kısmen veya tamamen başkasına devredemez, alt kiraya veremez veya kullanım hakkını üçüncü kişilere bı… |
| test_kira_1 | Madde 11 – Acil Durumlar ve Bildirim Yükümlülüğü | Sorumluluk Reddi / Sınırlama | Madde 11 - Acil Durumlar ve Bildirim Yükümlülüğü Kiralanan yerde meydana gelen su baskını, yangın tehlikesi veya yapısal hasar gibi acil durumlar kiracı tarafı… |
| test_kira_1 | Madde 12 – Sözleşmenin Feshi ve Tahliye | Tek Taraflı Fesih | Madde 12 - Sözleşmenin Feshi ve Tahliye Kiracı, sözleşme süresi dolmadan kiralananı tahliye etmek isterse, en az 2 (iki) ay önceden yazılı bildirimde bulunmakl… |
| test_kira_1 | Madde 13 – Muacceliyet | Cezai Şart | Madde 13 - Muacceliyet Bir kira yılı içinde iki haklı ihtara sebebiyet verilmesi veya kira bedelinin ödenmemesi durumunda, kiraya veren yasal yollara başvurara… |
| test_kira_2 | Madde 5 – KİRA BEDELİ VE STOPAJ | Sorumluluk Reddi / Sınırlama | MADDE 5 – KİRA BEDELİ VE STOPAJ Aylık net kira bedeli 65.000,00 TL (Altmışbeşbin Türk Lirası) olup, KİRACI bu bedele tekabül eden brüt tutar üzerinden hesaplan… |
| test_kira_2 | Madde 8 – TEMİNAT (DEPOZİTO) | Sorumluluk Reddi / Sınırlama | MADDE 8 – TEMİNAT (DEPOZİTO) KİRACI, işbu sözleşmenin imzasıyla birlikte 3 (üç) aylık net kira bedeli tutarında (195.000,00 TL) kesin ve süresiz bir banka temi… |
| test_kira_2 | Madde 10 – TADİLAT VE ESKİ HALE GETİRME | Sorumluluk Reddi / Sınırlama | MADDE 10 – TADİLAT VE ESKİ HALE GETİRME KİRACI, kiralananın iç dekorasyonunu kendi masraflarıyla yapabilir; ancak binanın statik yapısına, dış cephesine ve ort… |
| test_kira_2 | Madde 12 – SİGORTA YÜKÜMLÜLÜĞÜ | Sorumluluk Reddi / Sınırlama | MADDE 12 – SİGORTA YÜKÜMLÜLÜĞÜ KİRACI, taşınmaz içerisinde bulundurduğu tüm demirbaş, elektronik cihaz ve üçüncü şahıs mali mesuliyet risklerine karşı sözleşme… |
| test_kira_2 | Madde 13 – DENETİM HAKKI | Sorumluluk Reddi / Sınırlama | MADDE 13 – DENETİM HAKKI KİRAYA VEREN veya görevlendireceği yetkililer, mesai saatleri içerisinde en az 24 saat önceden bilgi vermek kaydıyla taşınmazın sözleş… |
| test_kira_2 | Madde 16 – MÜCBİR SEBEP | Tek Taraflı Fesih | MADDE 16 – MÜCBİR SEBEP Deprem, savaş, yangın veya resmi makamlarca alınan zorunlu kapatma kararları gibi mücbir sebepler nedeniyle taşınmazın kullanılamaz hal… |
| test_kira_2 | Madde 16 – MÜCBİR SEBEP | Sorumluluk Reddi / Sınırlama | MADDE 16 – MÜCBİR SEBEP Deprem, savaş, yangın veya resmi makamlarca alınan zorunlu kapatma kararları gibi mücbir sebepler nedeniyle taşınmazın kullanılamaz hal… |
| test_kira_3 | 10 | Sorumluluk Reddi / Sınırlama | 10. Temizlik: Daire, kiracıya profesyonel ekip tarafından temizlenmiş olarak teslim edilmiştir. Kiracı tahliye ederken daireyi aynı temizlikte bırakmakla yüküm… |
| test_kira_3 | 12 | Sorumluluk Reddi / Sınırlama | 12. Komşular ve Sessizlik: Saat 22.00 ile 08.00 arasında yüksek sesli müzik dinlenemez, parti veya kalabalık toplantı düzenlenemez. İki kez komşu şikayeti alın… |
| test_kira_3 | 13 | Tek Taraflı Fesih | 13. Erken Çıkış: Kiracı, 6 aylık süreden önce daireden ayrılmak isterse, içeride bulunduğu ayların ödemelerine ek olarak en az 1 aylık kira bedelini erken çıkı… |
| test_kira_3 | 3 | Sorumluluk Reddi / Sınırlama | 3. Faturalar ve Aidat: Elektrik, su, doğalgaz ve yüksek hızlı internet faturaları mülk sahibinin adına kayıtlı kalmaya devam edecek; ancak gelen fatura tutarla… |
| test_kira_3 | 3 | Otomatik Yenileme | 3. Faturalar ve Aidat: Elektrik, su, doğalgaz ve yüksek hızlı internet faturaları mülk sahibinin adına kayıtlı kalmaya devam edecek; ancak gelen fatura tutarla… |
| test_kira_3 | 4 | Sorumluluk Reddi / Sınırlama | 4. Depozito Kullanımı: Alınan depozito hiçbir şekilde son ayın kirasına sayılamaz. Tahliye sonrasında dairede yapılan detaylı incelemede hasar, eksik eşya veya… |
| test_kira_3 | 5 | Sorumluluk Reddi / Sınırlama | 5. Eşya Sorumluluğu: Dairedeki televizyon, buzdolabı, çamaşır makinesi, bulaşık makinesi, koltuk takımı ve mutfak gereçleri kiracıya zimmetlidir. Olağan yıpran… |
| test_kira_3 | 6 | Sorumluluk Reddi / Sınırlama | 6. Evcil Hayvan: Dairede kedi, köpek veya benzeri evcil hayvan beslenmesi kesinlikle yasaktır. Bu kuralın ihlali halinde kiracı, profesyonel koltuk/halı yıkama… |
| test_kira_3 | 7 | Sorumluluk Reddi / Sınırlama | 7. Sigara Kullanımı: Daire içerisinde tütün ve tütün mamulleri kullanılmaz. Sigara kullanımından kaynaklanan koku veya duvar sararması tespit edilmesi durumund… |
| test_kira_3 | 8 | Sorumluluk Reddi / Sınırlama | 8. Misafir ve Alt Kiralama: Dairede yalnızca sözleşmede adı yazılı kiracı ikamet edebilir. Mülk sahibinin yazılı izni olmadan 3 günden uzun süreli yatılı misaf… |
| test_kira_3 | 8 | Gizlilik / Rekabet Yasağı | 8. Misafir ve Alt Kiralama: Dairede yalnızca sözleşmede adı yazılı kiracı ikamet edebilir. Mülk sahibinin yazılı izni olmadan 3 günden uzun süreli yatılı misaf… |
| test_kira_3 | 11 | Sorumluluk Reddi / Sınırlama | 11. Bakım Bildirimi: Tesisat sızıntısı veya cihaz arızası durumunda kiracı durumu aynı gün fotoğraf veya video ile mülk sahibine bildirir. Kiracı, mülk sahibin… |
| test_kira_3 | 14 | Otomatik Yenileme | 14. Süre Uzatımı: Kiracı süreyi uzatmak isterse, bitim tarihinden en az 30 gün önce mülk sahibiyle iletişime geçmelidir. Uzatma ve yeni dönem kira bedeli tamam… |

## C: Kaçanlar (12)

| Dosya | Madde | Kategori | Metin (kısaltılmış) |
|---|---|---|---|
| test_abonelik_2 | Madde 9 – TRAFİK KULLANIMI VE ADİL KULLANIM ESASLARI | Tek Taraflı Fesih | İŞLETMECİ, ağ güvenliğini tehdit eden aşırı yüklenmelerde, spam gönderimlerinde veya Siber Saldırı (DDoS) tespitlerinde MÜŞTERİ'nin bağlantısını önceden haber … |
| test_abonelik_3 | 2 – Ücret Ödemesi ve Gecikme | Tek Taraflı Fesih | Ödemenin vadesinde yapılmaması durumunda, borç kapatılana dek turnike geçiş sistemi üyeye kapatılır ve kalan tüm taksitler muaccel hale gelir. |
| test_abonelik_3 | 4 – Tesis Kuralları ve Ekipman Kullanımı | Tek Taraflı Fesih | Ekipmanlara kasıtlı zarar veren veya diğer üyelerin güvenliğini tehlikeye atan kişilerin üyeliği tek taraflı iptal edilir. |
| test_abonelik_3 | 9 – Çalışma Saatleri ve Bakım | Sorumluluk Reddi / Sınırlama | On dört günü aşmayan bakım kapatmaları üyelik süresine eklenmez ve ücret iadesi sebebi sayılmaz. |
| test_abonelik_4 | 3 – Hesap Güvenliği ve Şifre Gizliliği | Sorumluluk Reddi / Sınırlama | Şifrenin üçüncü kişilerce ele geçirilmesi veya yetkisiz kişilerce hesap üzerinden işlem yapılması halinde doğacak sorumluluk kullanıcıya aittir. |
| test_abonelik_4 | 13 – Ödeme Başarısızlığı | Tek Taraflı Fesih | Ödeme tamamlanana kadar kullanıcının içerik izleme yetkisi geçici olarak askıya alınabilir. |
| test_abonelik_4 | 16 – Yasaklı Kullanımlar ve Kötüye Kullanım | Tek Taraflı Fesih | Bu tür durumlarda kullanıcı hesabı kalıcı olarak kapatılır. |
| test_is_2 | Madde 8 – BAŞKA İŞTE ÇALIŞMA YASAĞI | Gizlilik / Rekabet Yasağı | ÇALIŞAN, sözleşme devam ettiği sürece ŞİRKET'in yazılı izni olmaksızın ücretli veya ücretsiz olarak başka bir işverene bağlı çalışamaz, danışmanlık veremez, ti… |
| test_is_2 | Madde 13 – EĞİTİM GİDERLERİ VE HİZMET TAAHHÜDÜ | Cezai Şart | ŞİRKET'in ÇALIŞAN için sağladığı sertifikasyon, yurt dışı eğitim veya özel uzmanlık programlarının toplam bedeli, ÇALIŞAN'ın eğitimin tamamlanmasından itibaren… |
| test_kira_3 | 10 | Cezai Şart | Kiracı tahliye ederken daireyi aynı temizlikte bırakmakla yükümlüdür; aksi takdirde 4.000 TL temizlik ücreti depozitodan kesilir. |
| test_kira_3 | 12 | Tek Taraflı Fesih | İki kez komşu şikayeti alınması tahliye sebebi sayılır. |
| test_kira_3 | 13 | Cezai Şart | Kiracı, 6 aylık süreden önce daireden ayrılmak isterse, içeride bulunduğu ayların ödemelerine ek olarak en az 1 aylık kira bedelini erken çıkış tazminatı olara… |

Ham LLM cevapları: `10_test_yanitlar.jsonl`.
