# C yapısı: 3 maddelik ön deneme ve açıklama sınırlılıkları

Tarih: 2026-12-25 · model `qwen3:4b` (digest `359d7dd4bcda…`) · Ollama 0.40.25 · sıcaklık 0, tohum 42.
Ham çıktının tamamı: [`06_c_deneme_ham.txt`](06_c_deneme_ham.txt). Maddeler `kira_sozlesmesi_1.docx` içindendir.
Promptlar bu denemeye bakılarak **değiştirilmedi**. Gözlemler tek ve küçük bir modele (`qwen3:4b`) aittir; bütün
LLM'lere genellenemez.

| Madde | Düşünme | Sınıflandırma | Süre: sınıflandırma + açıklama |
|---|---|---|---|
| 8.2 (kalan kiraların tamamı + 6 aylık cezai şart) | kapalı | `tek_tarafli_fesih` (yanlış; doğrusu `cezai_sart`) | 7,2 + 10,9 sn |
| 8.1 (kiraya veren 7 gün önce gerekçesiz fesheder) | kapalı | `tek_tarafli_fesih` (doğru) | 7,2 + 13,9 sn |
| 2 (kiralananın adresi) | kapalı | boş (doğru) | 4,5 sn |
| 8.2 | açık | `cezai_sart` (doğru) | 65,7 + 121,4 sn |

Düşünme, süreyi yaklaşık 9–11 kat artırdığı ve 60 sn zaman aşımını geçtiği için kapatıldı.

## Sınırlılıklar: yapay zekâ açıklaması ciddi hata yapabiliyor

1. **Kullanıcı aleyhine öneri (madde 8.2).** Açıklama TBK m. 346'ya göre bu koşulların geçersiz olduğunu söylüyor,
   öneri ise kiracıya “erken fesih halinde **yalnızca kalan sürenin kira bedellerini ödemeyi kabul edin**” diyor.
   Kalan kiraların tamamını ödemeyi kabul etmek kiracı aleyhinedir; öneri yanlıştır.
2. **Nottaki sürenin yanlış tarafa uygulanması (madde 8.1).** Bilgi notundaki 15 günlük süre **kiracının**
   uzatmayı önlemek için yapacağı bildirime aittir. Model bunu kiraya verenin gerekçesiz feshi için asgari süre gibi
   sunup “bildirim süresini en az on beş güne çıkarın” dedi.

**Denetçi iki hatayı da yakalamadı.** Her iki açıklama için yalnızca “kural seviyesi ile yapay zekâ seviyesi arasında
bir kademe fark var” bilgisini verdi. Denetçi seviye farkını, bilinmeyen kaynak atfını ve metinde olmayan sayıları
denetler; açıklamanın veya önerinin hukuken doğru olup olmadığını denetlemez. Uyarı vermemesi açıklamanın doğru
olduğu anlamına gelmez.

Bu yüzden arayüzde ve raporda yapay zekâ açıklamasının yanında “Yapay zekâ açıklaması yanlış olabilir, hukuki tavsiye
değildir.” uyarısı gösterilir.
