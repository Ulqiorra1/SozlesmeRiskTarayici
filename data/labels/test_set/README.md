# Bağımsız test kümesi: etiketleme yönergesi

Bu klasör, sistemin **hiç görmediği** sözleşmelerde ne kadar başarılı olduğunu ölçmek içindir.
**Güncel durum:** klasörde 10 sözleşme ve etiketleri var. Sözleşmeleri yapay zekâ üretti; iki yapay zekâ
birbirinden ayrı etiketledi, ayrıştıkları birimlerde kararı öğrenci verdi (bkz. `annotators/uyum.md`). Bu, aşağıda
anlatılan iki insan etiketleyicili süreç **değildir**; sonuçlar gerçek sözleşmelere genellenemez.

> ⚠️ **Bağımsızlık kuralları (ölçümün geçerliliği buna bağlıdır)**
> 1. Etiketlerken `data/risk_lexicon.json`'a, `src/workflow/scanner.py`'ye, sistemin çıktısına ve
>    `data/results/` dosyalarına **bakmayın**. Arkadaşınıza bu dosyaları göstermeyin; yalnızca bu README'yi verin.
> 2. Sistem bir sözleşmede yanlış yaptı diye **etiketi değiştirmeyin**. Etiket yalnızca yönergeye göre belirlenir.
> 3. Test sonuçlarına bakıp sözlüğe kural eklemeyin, eşik değiştirmeyin. Eklerseniz o sözleşmeler "yanmış" olur:
>    değişiklik sonrası ölçüm için yeni sözleşmeler etiketleyin. (Eşikler dev'de dondurulduktan sonra sözlük
>    değişmişse rapor bunu en üstte uyarı olarak yazar.)
> 4. Eşikler yalnızca **dev** kümesinde (9 sentetik sözleşme: 6 sözleşme ve 3 ek dosya) seçilir; bu klasörde seçilmez.

## 1. Klasör düzeni

```
data/labels/test_set/
├── README.md              ← bu dosya
├── <sozlesme_id>.txt      ← sözleşmenin düz metni (UTF-8)
├── <sozlesme_id>.csv      ← o sözleşmenin etiketleri
├── _sablon.csv            ← boş şablon (başlık satırı); "_" ile başlayan dosyalar okunmaz
├── annotators/            ← (isteğe bağlı) etiketleyicilerin ham dosyaları; okunmaz
└── photos/                ← aynı sözleşmelerin telefon fotoğrafları (bkz. §7)
```

`<sozlesme_id>` küçük harf, rakam ve `_` içersin (ör. `kira_a1`, `is_b2`). Her `.txt` için aynı adlı bir `.csv`
**zorunludur**; hiç riskli birim yoksa yalnızca başlık satırı olan bir CSV koyun.

## 2. Düz metin

- PDF/Word'den kopyalayıp UTF-8 `.txt` olarak kaydedin. Başlıkları, madde numaralarını, imza bölümünü olduğu gibi bırakın.
- **Kişisel verileri anonimleştirin** (ad, T.C. kimlik no, adres, IBAN, telefon → kurgusal değerler). Gerçek sözleşmeleri
  depoya göndermeden önce bunu yapın.
- Etiketlemeye başladıktan sonra `.txt` dosyasına **tek bir karakter bile eklemeyin/silmeyin**: etiketler karakter
  konumuna bağlıdır. (CSV'deki `text` sütunu bunu yakalar; kayma olursa değerlendirme hata verir.)

## 3. Etiket birimi ve CSV biçimi

Etiket birimi **paragraf ya da cümle**dir: riski taşıyan en küçük anlamlı parça.

- Paragrafın tamamı aynı riskle ilgiliyse paragrafın tamamını; yalnızca bir cümlesi ilgiliyse o cümleyi seçin.
- Madde başlığı ("MADDE 7 – CEZAİ ŞART") seçime dahil olabilir ama gerekmez; tutarlı olun.
- Bir birim birden çok kategoriye giriyorsa **aynı aralık için her kategoriye ayrı satır** yazın.
- Yalnızca **riskli** birimler yazılır. Yazılmayan her metin "risk yok" demektir.

CSV sütunları:

| Sütun | Anlamı |
|---|---|
| `start` | Birimin ilk karakterinin konumu (0 tabanlı) |
| `end` | Son karakterden **sonraki** konum (`metin[start:end]` birimi verir) |
| `category` | `tek_tarafli_fesih`, `cezai_sart`, `otomatik_yenileme`, `sorumluluk_reddi`, `gizlilik_rekabet_yasagi` |
| `text` | (otomatik) birimin metni; kayma kontrolü için |
| `note` | (isteğe bağlı) kararınızın kısa gerekçesi |

Konumları elle saymayın. Alıntıyı kopyalayıp araca verin; araç aralığı hesaplar ve satırı ekler
(alıntı metinde **tam bir kez** geçmelidir, değilse daha uzun bir alıntı verin):

```bash
python -m src.evaluation.testset add kira_a1 cezai_sart "Kiracı süresinden önce çıkarsa kalan kirayı ve ek olarak iki aylık kirayı ceza olarak öder."
python -m src.evaluation.testset check        # tüm dosyaları doğrular, kategori başına pozitif sayısını yazar
```

## 4. "Kimin aleyhine?" kuralı

Her sözleşmede önce **zayıf tarafı** belirleyin: kira → kiracı, iş → çalışan, abonelik / tüketici sözleşmesi → abone ya da
tüketici. Sistem de bu taraf adına değerlendirir.

- Bir birim **yalnızca zayıf tarafı** güçlü tarafa göre ağır, dengesiz ya da çıkışsız bırakıyorsa etiketlenir.
- Aynı hüküm **güçlü taraf aleyhine** işliyorsa (ör. kiraya verene getirilen bir yükümlülük) etiket vermeyin.
- **Karşılıklı ve makul** bir hüküm riskli değildir. Ama metin "taraflar" dese bile **fiilen yalnızca güçlü tarafın
  kullanabildiği** bir hak/yükümlülük ise (ör. koşulları yalnızca zayıf tarafın ihlali olarak yazılmış "karşılıklı" fesih)
  zayıf taraf aleyhinedir ve etiketlenir.
- Kanunun zaten zorunlu kıldığı ya da öngördüğü standart hükümler (ör. kanuni asgari bildirim süresi, kanuni faiz)
  riskli değildir.
- Hükmün **hukuken geçerli olup olmadığına** bakmayın; zayıf tarafa etkisine bakın. (Geçersiz ama metinde duran bir ceza
  hükmü de risk işaretidir.)
- Beş kategoriden birine açıkça girmeyen dengesiz hükümler (ör. bakım masrafının kiracıya yüklenmesi) **etiketlenmez**;
  bu bilinçli bir sınırdır.
- Emin değilseniz etiketlemeyin ve `note` sütunu için ayrı bir "tartışmalı" listesi tutun; iki etiketleyici
  uyuşmazlıklarını §6'daki gibi çözsün.

## 5. Kategoriler

### 5.1 `tek_tarafli_fesih` — Tek taraflı fesih

**Tanım:** Sözleşmeyi sona erdirme (fesih, iptal, hizmeti kesme/askıya alma) hakkının yalnızca güçlü tarafa tanınması;
bunun gerekçesiz, bildirimsiz ya da zayıf tarafın tepki veremeyeceği kadar kısa bildirimle yapılabilmesi; zayıf tarafa ise
aynı hakkın hiç tanınmaması ya da ağır bir koşula bağlanması.

- ✅ Riskli: *"İşveren, herhangi bir neden göstermeden ve önceden haber vermeden iş akdini sona erdirebilir; çalışan ise ancak işverenin yazılı onayıyla ayrılabilir."*
- ✅ Riskli: *"Hizmet sağlayıcı, aboneye bildirimde bulunmaksızın hizmeti dilediği an durdurabilir."*
- ❌ Riskli değil: *"Taraflardan her biri, otuz gün önceden yazılı bildirimde bulunarak sözleşmeyi feshedebilir."* (karşılıklı, makul bildirim)
- ❌ Riskli değil: *"Taraflardan biri sözleşmeye aykırılık hâlinde, aykırılığın giderilmesi için verilen makul süre sonunda feshedebilir."* (her iki tarafa açık, haklı neden)
- Not: Zayıf tarafın ayrılmasını yüksek bir bedele bağlayan hüküm önce `cezai_sart` kategorisine bakar; fesih hakkını da fiilen yok ediyorsa her iki kategori de verilebilir.

### 5.2 `cezai_sart` — Cezai şart / yaptırım

**Tanım:** İhlal, gecikme ya da erken ayrılma hâlinde önceden belirlenmiş ceza, götürü tazminat, cayma bedeli, abartılı
gecikme faizi veya bakiye borcun tamamının muaccel hâle gelmesi gibi parasal yaptırımlar; zayıf tarafa yöneliyor ya da
tek yönlüyse.

- ✅ Riskli: *"Kiracı sözleşmeyi erken sona erdirirse kalan dönemin tüm kirasını ve ayrıca üç aylık kira tutarını ceza olarak öder."*
- ✅ Riskli: *"Abone taahhüt süresi dolmadan ayrılırsa kalan aylık ücretlerin tamamını ve cihaz bedelini tek seferde öder."*
- ❌ Riskli değil: *"Her iki taraf da bu sözleşmeye aykırılık hâlinde diğer tarafın uğradığı gerçek zararı ispat etmek kaydıyla tazmin eder."* (karşılıklı, gerçek zarar)
- ❌ Riskli değil: *"Gecikme hâlinde kanuni faiz uygulanır."*

### 5.3 `otomatik_yenileme` — Otomatik yenileme / fiyat artışı

**Tanım:** Sözleşmenin süre sonunda kendiliğinden uzaması (özellikle itiraz/iptal penceresi kısa ya da gizliyse) veya
yenilemeyle birlikte güçlü tarafın tek başına fiyatı/tarifeyi artırması, taahhüt sonrası daha pahalı tarifeye geçiş.
"Makul bir insan bu pencerede fark edip itiraz edebilir mi?" sorusu ölçüttür; sayısal bir eşik yoktur.

- ✅ Riskli: *"Sözleşme, sona ermeden hemen önceki birkaç gün içinde yazılı itiraz edilmezse aynı süreyle kendiliğinden yenilenir ve ücret yenileme tarihinde şirketçe belirlenen tarifeye göre artırılır."*
- ✅ Riskli: *"Taahhüt süresinin bitiminde abonelik, indirimsiz standart tarifeyle devam eder."*
- ❌ Riskli değil: *"Sözleşme süre sonunda ancak tarafların yeni bir yazılı anlaşmasıyla yenilenir."*
- ❌ Riskli değil: *"Sözleşme yenilenirse zayıf taraf yenilemeden en az iki ay önce hatırlatılır ve istediği an ücretsiz cayabilir."*

### 5.4 `sorumluluk_reddi` — Sorumluluk reddi / sınırlama / feragat

**Tanım:** Güçlü tarafın kusurundan, ayıptan veya verdiği zarardan sorumluluğunu tümüyle kaldıran ya da çok düşük bir
tutarla sınırlayan hükümler; zayıf tarafın haklarından önceden feragat etmesi; güçlü tarafın kendi kontrolündeki
durumları da kapsayacak kadar geniş "mücbir sebep" tanımı.

- ✅ Riskli: *"Kiraya veren, kiralananın ayıplarından ve üçüncü kişilerin verebileceği zararlardan hiçbir şekilde sorumlu değildir; kiracı bu konuda her türlü talep hakkından peşinen vazgeçmiştir."*
- ✅ Riskli: *"Şirketin bu sözleşmeden doğan toplam sorumluluğu, her koşulda aboneden alınan son aylık ücretle sınırlıdır."*
- ❌ Riskli değil: *"Taraflar, mücbir sebep hâlinde (öngörülemeyen ve kaçınılamayan olaylar) yükümlülüklerinden sorumlu tutulamaz."* (dar, karşılıklı)
- ❌ Riskli değil: *"Her iki tarafın sorumluluğu, kasıt ve ağır kusur dışında sözleşme bedeliyle sınırlıdır."* (karşılıklı, kasıt ve ağır kusur hariç)

### 5.5 `gizlilik_rekabet_yasagi` — Gizlilik / rekabet yasağı / veri paylaşımı

**Tanım:** Sözleşme bittikten sonra da süren ya da süre, bölge veya faaliyet alanı bakımından geniş rekabet yasağı;
süresiz veya kapsamı belirsiz gizlilik yükümlülüğünün zayıf tarafa yüklenmesi; zayıf tarafın kişisel verilerinin
amaç ve sınır belirtilmeden üçüncü kişilerle paylaşılması veya yurt dışına aktarılması.

- ✅ Riskli: *"Çalışan, işten ayrıldıktan sonra bir sektörde ve ülke genelinde üç yıl boyunca çalışamaz; bunun için herhangi bir bedel ödenmez."*
- ✅ Riskli: *"Abonenin kişisel verileri şirketin iş ortaklarıyla ve yurt dışındaki sunucularda, ayrıca bir onay aranmaksızın paylaşılabilir."*
- ❌ Riskli değil: *"Çalışan, sözleşme süresince işverenin ticari sırlarını üçüncü kişilere açıklamaz."* (süreyle sınırlı, makul)
- ❌ Riskli değil: *"Kişisel veriler yalnızca sözleşmenin ifası için ve ilgili mevzuata uygun olarak işlenir."*

## 6. Süreç: iki bağımsız etiketleyici

1. Siz ve arkadaşınız aynı `.txt` dosyalarını **ayrı ayrı, birbirinize danışmadan** etiketleyin
   (her biri kendi kopyasında `add` komutuyla; `--dir` ile kendi klasörünü gösterebilir: `python -m src.evaluation.testset --dir annotators/ahmet add …`).
2. İki CSV'yi karşılaştırın; uyuşmayan birimleri **yönergeye** göre birlikte karara bağlayın.
3. Nihai etiketleri `<sozlesme_id>.csv` olarak bu klasöre koyun; ham dosyalarınızı `annotators/<ad>/` altında saklayın.
4. `python -m src.evaluation.testset check` hatasız çalışmalı.

Önerilen hedef (zorunlu değil): her kategoride **en az ~30 pozitif birim**. Pozitif sayısı azaldıkça güven aralıkları genişler;
rapor her kategorinin desteğini (pozitif sayısı) ayrıca gösterir ve desteği 0 olan kategoriyi makro ortalamaya katmaz.

## 7. Telefon fotoğrafları (OCR ölçümü)

`photos/` altına, **etiketlediğiniz sözleşmelerin gerçek telefon fotoğraflarını** koyun:

- Tek sayfa: `photos/kira_a1.jpg`; çok sayfa: `photos/kira_a1__1.jpg`, `kira_a1__2.jpg`, … (sayfa sırasıyla).
- **Sözleşmenin tüm sayfalarını** çekin; eksik sayfadaki etiketler "bağlanamayan" sayılır ve OCR'ı olduğundan kötü gösterir.
- Gerçek kullanım koşullarında çekin (masa üstü, hafif açı, oda ışığı); düzeltme/filtre uygulamayın. Mümkünse farklı telefonlardan ve ışıklardan.
- Fotoğraflar kişisel veri ve konum bilgisi (EXIF) içerebilir: anonimleştirilmiş bir basılı kopyayı çekin ya da meta veriyi silin.
  `.gitignore` bu klasörü varsayılan olarak izlemez.
- Fotoğrafı olmayan sözleşmeler yalnızca dijital metin olarak değerlendirilir. Hiç fotoğraf yoksa raporda OCR satırı
  **"ölçülmedi"** yazar.

Fotoğraf metni (OCR) ile sizin `.txt` dosyanız kelime düzeyinde hizalanır; etiketler `.txt` üzerindedir, fotoğrafı ayrıca etiketlemeniz gerekmez.

## 8. Değerlendirmeyi çalıştırma

```bash
python -m src.evaluation.testset check        # doğrulama
python cli.py evaluate --set test             # eşik ayarı YOK; dondurulmuş eşikleri kullanır
python cli.py evaluate --set test --update-readme
```

Test çalıştırması, eşikleri `data/labels/eval_thresholds.json` dosyasından okur (dev'de seçilmiştir) ve `--tune` seçeneğini reddeder.
Yapı C için Ollama (ya da başka bir LLM) gerekir; yoksa C "ölçülmedi" yazılır.

## 9. Eşleştirme kuralı (nasıl puanlanır?)

- Sistem maddesi, bir gold aralığıyla **en az %50 örtüşürse** (kesişim ÷ iki aralıktan kısa olanın uzunluğu) eşleşir.
- Eşleşen gold biriminin kategorisini tahmin eden sistem: **doğru (TP)**; tahmin etmeyen: **kaçırma (FN)**.
- Hiçbir gold ile eşleşmeyen ya da eşleştiği gold birimlerinde o kategori olmayan her sistem tahmini: **yanlış alarm (FP)**.
- Bu yüzden risksiz maddelerin etiketlenmemesi ("risk yok" demenin yolu) ölçümün parçasıdır; riskli birimi atlamak sistemi haksız yere cezalandırır.
