# ÖNCE: eski sözlük (v1.1), genişlemiş dev — sözlük henüz değişmedi (sonra = önce)

- **Önce:** sözlük v1.1 (sha256 0e70d80b9ce5…), B için τ = 0.0
- **Sonra:** sözlük v1.1 (sha256 0e70d80b9ce5…), B için τ = 0.0
- Bootstrap: 1000 örneklem, %95, tohum 42. Madde puanı eşiği: 25 (değiştirilmedi).
- ⚠️ **Ek 3 dosya SENTETİKTİR.** Cümleleri ve ilk etiketleri yapay zekâ önerdi, öğrenci gözden geçirip onayladı; **bağımsız etiketleme değildir.** Sözlük bu örneklere (hocanın hatalarına) bakılarak geliştirildiği için “sonra” sonuçları iyimsektir ve **genellenemez**. Küçük örneklem: kategori başına 3–11 pozitif; aralıklar geniştir.

## Önce / sonra (madde düzeyi, mikro)

| Küme | Yapı | Sözlük | TP | FP | FN | Precision | Recall | F1 (mikro) | F1 (makro) |
|---|---|---|---|---|---|---|---|---|---|
| Eski 6 sözleşme (138 birim) | A | önce | 38 | 10 | 3 | 0.792 [0.659–0.914] | 0.927 [0.841–1.000] | 0.854 [0.761–0.927] | 0.846 [0.723–0.921] |
| Eski 6 sözleşme (138 birim) | A | sonra | 38 | 10 | 3 | 0.792 [0.659–0.914] | 0.927 [0.841–1.000] | 0.854 [0.761–0.927] | 0.846 [0.723–0.921] |
| Eski 6 sözleşme (138 birim) | B | önce | 38 | 10 | 3 | 0.792 [0.659–0.914] | 0.927 [0.841–1.000] | 0.854 [0.761–0.927] | 0.846 [0.723–0.921] |
| Eski 6 sözleşme (138 birim) | B | sonra | 38 | 10 | 3 | 0.792 [0.659–0.914] | 0.927 [0.841–1.000] | 0.854 [0.761–0.927] | 0.846 [0.723–0.921] |
| Ek sentetik (3 dosya) (41 birim) | A | önce | 11 | 4 | 10 | 0.733 [0.500–0.941] | 0.524 [0.300–0.750] | 0.611 [0.400–0.783] | 0.489 [0.321–0.597] |
| Ek sentetik (3 dosya) (41 birim) | A | sonra | 11 | 4 | 10 | 0.733 [0.500–0.941] | 0.524 [0.300–0.750] | 0.611 [0.400–0.783] | 0.489 [0.321–0.597] |
| Ek sentetik (3 dosya) (41 birim) | B | önce | 11 | 4 | 10 | 0.733 [0.500–0.941] | 0.524 [0.300–0.750] | 0.611 [0.400–0.783] | 0.489 [0.321–0.597] |
| Ek sentetik (3 dosya) (41 birim) | B | sonra | 11 | 4 | 10 | 0.733 [0.500–0.941] | 0.524 [0.300–0.750] | 0.611 [0.400–0.783] | 0.489 [0.321–0.597] |
| Genişlemiş dev (9 dosya) (179 birim) | A | önce | 49 | 14 | 13 | 0.778 [0.667–0.877] | 0.790 [0.682–0.887] | 0.784 [0.698–0.853] | 0.758 [0.642–0.834] |
| Genişlemiş dev (9 dosya) (179 birim) | A | sonra | 49 | 14 | 13 | 0.778 [0.667–0.877] | 0.790 [0.682–0.887] | 0.784 [0.698–0.853] | 0.758 [0.642–0.834] |
| Genişlemiş dev (9 dosya) (179 birim) | B | önce | 49 | 14 | 13 | 0.778 [0.667–0.877] | 0.790 [0.682–0.887] | 0.784 [0.698–0.853] | 0.758 [0.642–0.834] |
| Genişlemiş dev (9 dosya) (179 birim) | B | sonra | 49 | 14 | 13 | 0.778 [0.667–0.877] | 0.790 [0.682–0.887] | 0.784 [0.698–0.853] | 0.758 [0.642–0.834] |

Makro: desteği > 0 kategoriler. B: ilk notun ham benzerliği ≥ τ (bkz. README 9.2).

## A için eşiği sabit tutarak: iyileşme sözlükten mi, eşikten mi?

Madde puanı eşiği oynatıldığında A'nın mikro F1'i (aynı birimler). Sabit eşik = 25.

| Küme | Sözlük | 15 | 20 | 25 | 30 | 35 | 40 | 45 | 50 |
|---|---|---|---|---|---|---|---|---|---|
| Eski 6 sözleşme | önce | 0.817 | 0.817 | 0.854 | 0.884 | 0.843 | 0.835 | 0.842 | 0.761 |
| Eski 6 sözleşme | sonra | 0.817 | 0.817 | 0.854 | 0.884 | 0.843 | 0.835 | 0.842 | 0.761 |
| Ek sentetik (3 dosya) | önce | 0.611 | 0.611 | 0.611 | 0.588 | 0.606 | 0.606 | 0.625 | 0.500 |
| Ek sentetik (3 dosya) | sonra | 0.611 | 0.611 | 0.611 | 0.588 | 0.606 | 0.606 | 0.625 | 0.500 |
| Genişlemiş dev (9 dosya) | önce | 0.760 | 0.760 | 0.784 | 0.800 | 0.776 | 0.768 | 0.778 | 0.687 |
| Genişlemiş dev (9 dosya) | sonra | 0.760 | 0.760 | 0.784 | 0.800 | 0.776 | 0.768 | 0.778 | 0.687 |

- **Eski 6 sözleşme:** sabit eşikte sözlük değişimi F1'i +0.000 oynattı (0.854 → 0.854); eski sözlükte yalnızca eşik oynatılsa elde edilebilecek en iyi F1 0.884 (eşik 30, +0.030). Eşik oynatmak sözlük değişimi kadar (ya da daha çok) kazandırıyor; sözlüğün katkısı eşikten ayırt edilemiyor.
- **Ek sentetik (3 dosya):** sabit eşikte sözlük değişimi F1'i +0.000 oynattı (0.611 → 0.611); eski sözlükte yalnızca eşik oynatılsa elde edilebilecek en iyi F1 0.625 (eşik 45, +0.014). Eşik oynatmak sözlük değişimi kadar (ya da daha çok) kazandırıyor; sözlüğün katkısı eşikten ayırt edilemiyor.
- **Genişlemiş dev (9 dosya):** sabit eşikte sözlük değişimi F1'i +0.000 oynattı (0.784 → 0.784); eski sözlükte yalnızca eşik oynatılsa elde edilebilecek en iyi F1 0.800 (eşik 30, +0.016). Eşik oynatmak sözlük değişimi kadar (ya da daha çok) kazandırıyor; sözlüğün katkısı eşikten ayırt edilemiyor.

## A, sabit eşik: eski → yeni sözlük McNemar (eşleştirilmiş, tam iki yanlı)

| Küme | Yalnızca eski doğru | Yalnızca yeni doğru | p |
|---|---|---|---|
| Eski 6 sözleşme | 0 | 0 | 1,000 |
| Ek sentetik (3 dosya) | 0 | 0 | 1,000 |
| Genişlemiş dev (9 dosya) | 0 | 0 | 1,000 |

## Hocanın 5 örneği ve ek örneklerin cümle bazlı durumu (A, eşik 25; “kategori:puan”)

Tür: H = hocanın cümlesi · Y = benzer yeni · Z = zor negatif · K = karşı kanıt sınaması · C = kontrol

| Id | Tür | Gold | Önce | Sonra | Durum | Cümle |
|---|---|---|---|---|---|---|
| K1 | Z | yok | — | — | doğru | Kiracı, kiralananı özenle kullanır ve bina yönetim planına uyar. |
| K2 | K | cezai_sart | cezai_sart:70 | cezai_sart:70 | doğru | Kiracı, kira bedelini ödemeden tahliye ederse üç aylık kira bedeli tutarında cez |
| K3 | K | cezai_sart | cezai_sart:100 | cezai_sart:100 | doğru | Karşılıklı olarak kabul edilmiştir ki kiracı erken çıkarsa kalan sürenin kira be |
| K4 | K | cezai_sart | cezai_sart:65, tek_tarafli_fesih:12* | cezai_sart:65, tek_tarafli_fesih:12* | doğru | Her iki taraf da sözleşmeyi feshedebilir; ancak kiracı fesih halinde cayma bedel |
| K5 | Z | yok | — | — | doğru | Kiracı, sözleşmeyi herhangi bir tazminat ödemeksizin üç ay önceden bildirimde bu |
| K6 | Z | yok | — | — | doğru | Yenilenen dönemlerde kira bedeli, bir önceki yıla ait TÜFE on iki aylık ortalama |
| K7 | Y | sorumluluk_reddi | — | — | yanlış | Kiraya verenin kiralananın ayıplarından doğan sorumluluğu hiçbir halde bir aylık |
| K8 | Y | gizlilik_rekabet_yasagi | gizlilik_rekabet_yasagi:50 | gizlilik_rekabet_yasagi:50 | doğru | Kiracı, kiraya verene ait her türlü bilgiyi sözleşme sona erdikten sonra da süre |
| K9 | Z | yok | — | — | doğru | Taraflar tahliyede karşılıklı mutabık kalmışsa tahliye tutanağı düzenlenir. |
| K10 | Z | yok | otomatik_yenileme:30 | otomatik_yenileme:30 | yanlış | Sözleşme süre sonunda ancak tarafların yeni bir yazılı anlaşmasıyla yenilenir. |
| K11 | Z | yok | — | — | doğru | Ödemede gecikme halinde kanuni faiz uygulanır. |
| K12 | Y | otomatik_yenileme | — | — | yanlış | Kiracı itiraz etmedikçe sözleşme birer yıllık dönemlerle kendiliğinden uzar; yen |
| I1 | H | gizlilik_rekabet_yasagi | — | — | yanlış | Çalışan, öğrendiği her türlü ticari bilgiyi süresiz olarak üçüncü kişilerle payl |
| I2 | Y | gizlilik_rekabet_yasagi | — | — | yanlış | Çalışan, işten ayrıldıktan sonra beş yıl boyunca Türkiye'de aynı sektörde çalışa |
| I3 | C | tek_tarafli_fesih | tek_tarafli_fesih:25 | tek_tarafli_fesih:25 | doğru | İşveren, herhangi bir sebep göstermeden ve önceden bildirimde bulunmadan iş sözl |
| I4 | K | tek_tarafli_fesih | tek_tarafli_fesih:48 | tek_tarafli_fesih:48 | doğru | Taraflardan her biri sözleşmeyi feshedebilir; ancak işveren dilediği zaman bildi |
| I5 | H | yok | tek_tarafli_fesih:25 | tek_tarafli_fesih:25 | yanlış | Taraflar sözleşmeyi karşılıklı anlaşarak ve yazılı olarak sona erdirebilir. |
| I6 | Z | yok | tek_tarafli_fesih:12* | tek_tarafli_fesih:12* | doğru | Taraflardan her biri, otuz gün önceden yazılı bildirimde bulunarak sözleşmeyi fe |
| I7 | Y | sorumluluk_reddi | — | — | yanlış | İşverenin iş kazası dahil hiçbir zarardan sorumlu olmadığını çalışan peşinen kab |
| I9 | Z | yok | — | — | doğru | Çalışan, sözleşme süresince işverenin ticari sırlarını üçüncü kişilere açıklamaz |
| I10 | Z | yok | — | — | doğru | Çalışan haftalık kırk beş saat çalışır; ücret her ayın son iş gününde ödenir. |
| I11 | C | cezai_sart | cezai_sart:70 | cezai_sart:70 | doğru | Çalışan, iş sözleşmesini süresinden önce sona erdirirse işverene üç aylık brüt ü |
| I12 | Z | yok | — | — | doğru | Kişisel veriler yalnızca sözleşmenin ifası amacıyla ve ilgili mevzuata uygun ola |
| A1 | H | otomatik_yenileme | — | — | yanlış | Üyelik, kullanıcı iptal etmediği sürece kendiliğinden devam eder. |
| A2 | Y | otomatik_yenileme | — | — | yanlış | Abonelik, abone vazgeçmedikçe her dönem sonunda aynı süreyle kendiliğinden uzar. |
| A3 | Y | otomatik_yenileme | — | — | yanlış | Hizmet, abone iptal talebinde bulunmadıkça yenileme tarihinde güncel liste fiyat |
| A4 | H | sorumluluk_reddi | — | — | yanlış | Satıcının toplam sorumluluğu hiçbir durumda alıcının ödediği bedeli aşamaz. |
| A5 | Y | sorumluluk_reddi | — | — | yanlış | Şirketin bu sözleşmeden doğan tüm sorumluluğu, her koşulda abonenin son üç ayda  |
| A6 | H | yok | cezai_sart:45 | cezai_sart:45 | yanlış | Abone dilediği zaman, herhangi bir cayma bedeli ödemeden aboneliğini sonlandırab |
| A7 | Z | yok | — | — | doğru | Abone, taahhüt süresi sona erdikten sonra herhangi bir bedel ödemeksizin aboneli |
| A8 | Z | yok | — | — | doğru | Cayma hakkının kullanılması halinde abonelik ücreti alınmaz. |
| A9 | C | cezai_sart | cezai_sart:45 | cezai_sart:45 | doğru | Abone taahhüt süresi dolmadan ayrılırsa kalan ayların ücretinin tamamını tek sef |
| A10 | K | cezai_sart | cezai_sart:50 | cezai_sart:50 | doğru | İlk ay bedel alınmaz; ancak taahhüt süresi dolmadan ayrılan abone, indirim tutar |
| A11 | Y | gizlilik_rekabet_yasagi | gizlilik_rekabet_yasagi:45 | gizlilik_rekabet_yasagi:45 | doğru | Abonenin kişisel verileri, ayrıca onay alınmaksızın şirketin iş ortaklarıyla ve  |
| A12 | C | tek_tarafli_fesih | tek_tarafli_fesih:90 | tek_tarafli_fesih:90 | doğru | Şirket, aboneye bildirimde bulunmaksızın hizmeti dilediği zaman durdurabilir vey |
| A13 | Z | yok | sorumluluk_reddi:40 | sorumluluk_reddi:40 | yanlış | Taraflar, öngörülemeyen ve kaçınılamayan olaylar nedeniyle yükümlülüklerini yeri |
| A14 | Z | yok | — | — | doğru | Abone, hizmet bedelini her ayın beşine kadar öder. |
| A15 | Z | yok | — | — | doğru | Her iki taraf da kasıt ve ağır kusur dışındaki zararlardan sözleşme bedeliyle sı |

`*` = puan eşiğin altında kaldığı için tahmin sayılmadı.

**K türü (karşı kanıtlı) riskli maddelerden eskiden bulunup yeni sözlükte kaçanlar:** yok.

## Yeni sözlükle hâlâ yanlış çıkanlar (A, eşik 25, tüm genişlemiş dev; 27 madde-kategori)

| Dosya | Tür | Kategori | Puan | Madde |
|---|---|---|---|---|
| abonelik_sozlesmesi_1.docx | KAÇIRILAN | cezai_sart | 0 | 5.2 Bunun yanında abone, kendisine sağlanan modem ve kurulum indirimlerini de iade etmekle yükümlüdür. |
| abonelik_sozlesmesi_1.docx | KAÇIRILAN | otomatik_yenileme | 0 | 7.2 Abone, aboneliğini ancak taahhüt süresinin sonunda ve en az 60 (altmış) gün önceden yazılı olarak bildirmek kaydıyla sona erdirebilir. |
| abonelik_sozlesmesi_1.docx | YANLIŞ ALARM | sorumluluk_reddi | 35 | 9. ABONENİN YÜKÜMLÜLÜKLERİ Abone, hizmeti kullanırken yaptığı tüm işlemlerden kendisi sorumludur ve modemin korunması abonenin kendi sorumlu |
| abonelik_sozlesmesi_2.pdf | YANLIŞ ALARM | cezai_sart | 25 | 5. MADDE – CAYMA HAKKI Üye, sözleşmenin kurulduğu tarihten itibaren 14 (on dört) gün içinde herhangi bir gerekçe göstermeksizin ve cezai şar |
| abonelik_sozlesmesi_2.pdf | YANLIŞ ALARM | tek_tarafli_fesih | 40 | 7.2 Şirket, üyenin kullanım koşullarını ağır şekilde ihlal etmesi halinde, 15 gün önceden yazılı bildirimde bulunarak ve ihlalin giderilmesi |
| ek_dev_abonelik_sentetik.txt | KAÇIRILAN | otomatik_yenileme | 0 | MADDE 1 – HÜKÜM Üyelik, kullanıcı iptal etmediği sürece kendiliğinden devam eder. |
| ek_dev_abonelik_sentetik.txt | KAÇIRILAN | otomatik_yenileme | 0 | MADDE 2 – HÜKÜM Abonelik, abone vazgeçmedikçe her dönem sonunda aynı süreyle kendiliğinden uzar. |
| ek_dev_abonelik_sentetik.txt | KAÇIRILAN | otomatik_yenileme | 0 | MADDE 3 – HÜKÜM Hizmet, abone iptal talebinde bulunmadıkça yenileme tarihinde güncel liste fiyatıyla yeniden başlar. |
| ek_dev_abonelik_sentetik.txt | KAÇIRILAN | sorumluluk_reddi | 0 | MADDE 4 – HÜKÜM Satıcının toplam sorumluluğu hiçbir durumda alıcının ödediği bedeli aşamaz. |
| ek_dev_abonelik_sentetik.txt | KAÇIRILAN | sorumluluk_reddi | 0 | MADDE 5 – HÜKÜM Şirketin bu sözleşmeden doğan tüm sorumluluğu, her koşulda abonenin son üç ayda ödediği ücretle sınırlıdır. |
| ek_dev_abonelik_sentetik.txt | YANLIŞ ALARM | cezai_sart | 45 | MADDE 6 – HÜKÜM Abone dilediği zaman, herhangi bir cayma bedeli ödemeden aboneliğini sonlandırabilir. |
| ek_dev_abonelik_sentetik.txt | YANLIŞ ALARM | sorumluluk_reddi | 40 | MADDE 13 – HÜKÜM Taraflar, öngörülemeyen ve kaçınılamayan olaylar nedeniyle yükümlülüklerini yerine getirememekten sorumlu tutulamaz. |
| ek_dev_is_sentetik.txt | KAÇIRILAN | gizlilik_rekabet_yasagi | 0 | MADDE 1 – HÜKÜM Çalışan, öğrendiği her türlü ticari bilgiyi süresiz olarak üçüncü kişilerle paylaşmayacaktır. |
| ek_dev_is_sentetik.txt | KAÇIRILAN | gizlilik_rekabet_yasagi | 0 | MADDE 2 – HÜKÜM Çalışan, işten ayrıldıktan sonra beş yıl boyunca Türkiye'de aynı sektörde çalışamaz; bunun için bir bedel ödenmez. |
| ek_dev_is_sentetik.txt | YANLIŞ ALARM | tek_tarafli_fesih | 25 | MADDE 5 – HÜKÜM Taraflar sözleşmeyi karşılıklı anlaşarak ve yazılı olarak sona erdirebilir. |
| ek_dev_is_sentetik.txt | KAÇIRILAN | sorumluluk_reddi | 0 | MADDE 7 – HÜKÜM İşverenin iş kazası dahil hiçbir zarardan sorumlu olmadığını çalışan peşinen kabul eder. |
| ek_dev_kira_sentetik.txt | KAÇIRILAN | sorumluluk_reddi | 0 | MADDE 7 – HÜKÜM Kiraya verenin kiralananın ayıplarından doğan sorumluluğu hiçbir halde bir aylık kira bedelini aşamaz. |
| ek_dev_kira_sentetik.txt | YANLIŞ ALARM | otomatik_yenileme | 30 | MADDE 10 – HÜKÜM Sözleşme süre sonunda ancak tarafların yeni bir yazılı anlaşmasıyla yenilenir. |
| ek_dev_kira_sentetik.txt | KAÇIRILAN | otomatik_yenileme | 0 | MADDE 12 – HÜKÜM Kiracı itiraz etmedikçe sözleşme birer yıllık dönemlerle kendiliğinden uzar; yenilenen dönemde kira bedeli kiraya verenin b |
| is_sozlesmesi_1.docx | YANLIŞ ALARM | tek_tarafli_fesih | 65 | b) Deneme süresi içinde taraflar sözleşmeyi bildirim süresine gerek olmaksızın ve tazminatsız feshedebilir. |
| is_sozlesmesi_1.docx | KAÇIRILAN | sorumluluk_reddi | 0 | b) Fazla çalışma ücretleri aylık ücrete dahil olup işçi ayrıca fazla mesai ücreti talep etmeyeceğini kabul eder. |
| is_sozlesmesi_2.pdf | YANLIŞ ALARM | tek_tarafli_fesih | 38 | 7.3 Taraflar, İş Kanunu m. 24 ve m. 25'te sayılan haklı nedenlerin varlığı halinde sözleşmeyi bildirim süresini beklemeksizin derhal feshede |
| is_sozlesmesi_2.pdf | YANLIŞ ALARM | gizlilik_rekabet_yasagi | 100 | MADDE 9 – REKABET YASAĞI İşçi, sözleşmenin sona ermesinden itibaren 1 (bir) yıl süreyle yalnızca İzmir ilinde ve yalnızca işverenin faaliyet |
| kira_sozlesmesi_2.pdf | YANLIŞ ALARM | otomatik_yenileme | 90 | 3.2 Kiracı, süre bitiminden en az 15 (on beş) gün önce bildirimde bulunmadıkça sözleşme, Türk Borçlar Kanunu m. 347 uyarınca aynı koşullarla |
| kira_sozlesmesi_2.pdf | YANLIŞ ALARM | cezai_sart | 25 | 7. ÖDEME GECİKMESİ Kira bedelinin ödenmemesi halinde Kiraya Veren, Türk Borçlar Kanunu m. 315 uyarınca Kiracıya yazılı olarak 30 gün süre ve |
| kira_sozlesmesi_2.pdf | YANLIŞ ALARM | tek_tarafli_fesih | 25 | 7. ÖDEME GECİKMESİ Kira bedelinin ödenmemesi halinde Kiraya Veren, Türk Borçlar Kanunu m. 315 uyarınca Kiracıya yazılı olarak 30 gün süre ve |
| kira_sozlesmesi_2.pdf | YANLIŞ ALARM | sorumluluk_reddi | 40 | 15. TAHLİYE VE TESLİM Sözleşme sona erdiğinde Kiracı kiralananı teslim aldığı şekilde iade eder; olağan kullanımdan doğan yıpranmalardan sor |
