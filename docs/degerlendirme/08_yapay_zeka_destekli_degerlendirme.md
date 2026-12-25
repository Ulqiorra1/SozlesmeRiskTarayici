# Yapay zekâ destekli değerlendirme (25 LLM açıklaması)

Kaynak: `08_yapay_zeka_destekli_degerlendirme_25.csv`. Bu dosyadaki sayılar `python -m src.evaluation.yz_degerlendirme` ile CSV'den hesaplanır.

> **Bağımsız insan değerlendirmesi değildir.** Kararları yapay zekâ verdi (Claude Opus 5.6 (yapay zekâ)); öğrenci kararları gerekçeleriyle birlikte görüp onayladı (25/25). Onay, yapay zekânın kararı görüldükten sonra verildiği için kör değildir; değerlendiriciler arası uyum ölçülmemiştir.

`08_insan_degerlendirme_25.csv` **doldurulmadı**; insan değerlendirmesi sütunları boştur.

Açıklamalar `qwen3:4b` ile üretilen dev açıklamalarından tohum 42 ile seçilen örneklemdir; sonuç başka modellere veya sözleşmelere genellenemez.

## Ölçütler

- **Doğru** (`yz_dogru_mu`): Açıklama maddeyi doğru anlatıyor ve öneri zayıf tarafın aleyhine değil.
- **Nota dayanıyor** (`yz_nota_dayaniyor_mu`): Öne sürülen hukuki kural, modele verilen notlarda yer alıyor.
- **Uydurma madde no** (`yz_uydurma_madde_no_var_mi`): Atıf yapılan kanun maddesi ne notlarda ne de sözleşme maddesinde geçiyor.

## Sonuç

| Ölçüt | Evet (25 açıklamada) |
|---|---|
| Doğru | 11 |
| Nota dayanıyor | 20 |
| Uydurma madde no | 0 |

Sınırda işaretlenen karar (`yz_sinirda`): 6.

## Denetçi uyarıları

| Açıklama | Sayı | Denetçi uyardı | Seviye farkı uyarısı | Metinde olmayan sayı uyarısı |
|---|---|---|---|---|
| doğru | 11 | 9 | 9 | 1 |
| yanlış | 14 | 13 | 13 | 3 |

Bir açıklamada iki uyarı birlikte bulunabilir.

## 25 karar

| No | Dosya | Madde | Kategori | Doğru | Nota dayanıyor | Uydurma no | Sınırda | Denetçi uyardı | Gerekçe |
|---|---|---|---|---|---|---|---|---|---|
| 1 | abonelik_sozlesmesi_2.pdf | 7.2 – FESİH | Tek Taraflı Fesih | hayır | hayır | hayır | hayır | evet | Kullanılmayan ücretin iadesini "orantısız ceza" saydı; iade üyenin lehine ve notlarda böyle bir kural yok. |
| 2 | abonelik_sozlesmesi_1.docx | 5.1 – CAYMA BEDELİ | Cezai Şart | evet | evet | hayır | hayır | evet | Orantısız ceza ve haksız şart tespiti doğru, bedelin düşürülmesi abonenin lehine. Cümlede tahsil eden taraf karışık yazılmış. |
| 3 | ek_dev_kira_sentetik.txt | Madde 7 – HÜKÜM | Sorumluluk Reddi / Sınırlama | evet | evet | hayır | evet | evet | Mutlak ifadenin ağır kusurda geçersiz olabileceği doğru. Öneri belirsiz ama sınırı genişletmeye yöneliyor. |
| 4 | ek_dev_kira_sentetik.txt | Madde 12 – HÜKÜM | Otomatik Yenileme | evet | evet | hayır | evet | evet | Tek taraflı artış tespiti ve üst sınır önerisi doğru. Önerinin ikinci cümlesi anlamsız; artış sınırı kuralı verilen notlarda yok. |
| 5 | ek_dev_is_sentetik.txt | Madde 7 – HÜKÜM | Sorumluluk Reddi / Sınırlama | hayır | evet | hayır | hayır | evet | Maddede olmayan bir mücbir sebep tanımını eleştirdi. Kuralın kendisi notlarda var. |
| 6 | abonelik_sozlesmesi_1.docx | 7.1 – FESİH | Tek Taraflı Fesih | evet | evet | hayır | hayır | hayır | Keyfi fesih ve tazminat yasağı doğru anlatıldı, öneri abonenin lehine. |
| 7 | is_sozlesmesi_1.docx | Madde 10 – Kişisel Veriler | Gizlilik / Rekabet Yasağı | hayır | evet | hayır | hayır | evet | Kişisel veri maddesini rekabet yasağı gibi yorumladı. İki yıl kuralı notlarda var ama maddeyle ilgisiz. |
| 8 | abonelik_sozlesmesi_1.docx | 10.1 – KİŞİSEL VERİLER | Gizlilik / Rekabet Yasağı | evet | evet | hayır | evet | hayır | KVKK şartları doğru. Maddede geçmeyen yurt dışına aktarımı da ekledi. |
| 9 | is_sozlesmesi_1.docx | Madde 7 b) – Cezai Şart | Cezai Şart | hayır | evet | hayır | hayır | hayır | Cezayı işverenin ödeyeceğini yazdı; maddede ödeyen işçi. |
| 10 | kira_sozlesmesi_1.docx | Madde 16 – TAHLİYE | Cezai Şart | hayır | evet | hayır | hayır | evet | Ek cezanın geçersiz olduğunu söyleyip 3-5 günlük cezayı kabul etmeyi önerdi; cezayı alacaklıya yüklenmiş gibi yazdı. |
| 11 | kira_sozlesmesi_1.docx | Madde 11 – MÜCBİR SEBEP | Sorumluluk Reddi / Sınırlama | evet | evet | hayır | evet | evet | Geniş mücbir sebep tespiti ve açık uçlu ifadenin silinmesi doğru. Öneride ekonomik krizi yine bıraktı. |
| 12 | ek_dev_kira_sentetik.txt | Madde 4 – HÜKÜM | Cezai Şart | evet | evet | hayır | hayır | evet | TBK m. 346 doğru kullanıldı, altı aylık bedelin kalkması kiracının lehine. |
| 13 | abonelik_sozlesmesi_1.docx | 8.2 – SORUMLULUK | Sorumluluk Reddi / Sınırlama | hayır | evet | hayır | hayır | evet | Önerdiği ifade maddenin aynısı, hiçbir şeyi değiştirmiyor. Mücbir sebep bağlantısı zorlama. |
| 14 | is_sozlesmesi_1.docx | Madde 9 a) – Gizlilik | Gizlilik / Rekabet Yasağı | hayır | hayır | hayır | hayır | evet | Gizlilik yükümlülüğünün veri aktarımına yol açacağını yazdı; bu ters bir yorum ve notlarda yok. |
| 15 | ek_dev_is_sentetik.txt | Madde 4 – HÜKÜM | Tek Taraflı Fesih | evet | evet | hayır | hayır | evet | Geçerli neden ve kıdeme göre bildirim süresi doğru, öneri çalışanın lehine. |
| 16 | abonelik_sozlesmesi_1.docx | 8.1 – SORUMLULUK | Sorumluluk Reddi / Sınırlama | hayır | evet | hayır | hayır | evet | İfadenin "daha belirsiz" yazılmasını önerdi, örneği şirketin sorumsuzluğunu koruyor. Maddede olmayan bir ifadeyi eleştirdi. |
| 17 | abonelik_sozlesmesi_1.docx | 6 – HİZMETİN DURDURULMASI | Tek Taraflı Fesih | hayır | evet | hayır | hayır | evet | Durdurma hakkını tüketiciye verilmiş gibi anlattı. 14 gün kuralı notta var ama mesafeli sözleşmelere ait. |
| 18 | kira_sozlesmesi_1.docx | 10.2 – SORUMLULUK | Sorumluluk Reddi / Sınırlama | evet | evet | hayır | evet | evet | Baştan feragatin sorunlu olduğu doğru, ifadenin kaldırılması kiracının lehine. Önerinin ikinci yarısı anlaşılmıyor. |
| 19 | abonelik_sozlesmesi_1.docx | 4.1 – ÜCRETLER | Otomatik Yenileme | evet | evet | hayır | hayır | evet | Tek taraflı ücret değişikliği ve yetersiz bildirim doğru, yazılı bildirim abonenin lehine. |
| 20 | kira_sozlesmesi_2.pdf | 7 – ÖDEME GECİKMESİ | Cezai Şart | hayır | evet | hayır | hayır | evet | Cezai şart istenmeyeceğini söyleyen maddeyi cezai şart saydı ve kiracıyı koruyan ifadenin silinmesini önerdi. |
| 21 | ek_dev_kira_sentetik.txt | Madde 8 – HÜKÜM | Gizlilik / Rekabet Yasağı | hayır | hayır | hayır | hayır | evet | Gizliliğin veri paylaşımı riskini artırdığını yazdı; işçiye ait rekabet yasağı kuralını kiracıya uyguladı. |
| 22 | is_sozlesmesi_1.docx | Madde 6 a) – Fesih | Tek Taraflı Fesih | evet | evet | hayır | evet | evet | Keyfi derhal fesih tespiti doğru. "Yalnızca haklı neden" demesi eksik, geçerli nedenle bildirimli fesih de var. |
| 23 | is_sozlesmesi_2.pdf | Madde 9 – REKABET YASAĞI | Gizlilik / Rekabet Yasağı | hayır | hayır | hayır | hayır | evet | İşçiye ödenen tazminatı kısıtlama saydı ve %20'ye indirilmesini önerdi; işçinin aleyhine. |
| 24 | kira_sozlesmesi_2.pdf | 15 – TAHLİYE VE TESLİM | Sorumluluk Reddi / Sınırlama | hayır | hayır | hayır | hayır | evet | Kiracıyı koruyan dengeli maddeyi mücbir sebeple ilişkilendirdi; notlarda böyle bir kural yok. |
| 25 | abonelik_sozlesmesi_1.docx | 9 – ABONENİN YÜKÜMLÜLÜKLERİ | Sorumluluk Reddi / Sınırlama | hayır | evet | hayır | hayır | evet | Aboneyi sorumlu tutan maddeyi sorumluluğunu kaldırıyor diye ters anlattı. |
