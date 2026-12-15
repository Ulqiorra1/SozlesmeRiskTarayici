# scripts/generate_sample_contracts.py
"""Örnek PDF/DOCX sözleşmeleri ve elle etiketlenmiş değerlendirme verisini üretir.

Kullanım:
    python scripts/generate_sample_contracts.py                  # yalnızca 6 sözleşme (+ OCR örnekleri)
    python scripts/generate_sample_contracts.py --write-labels   # + gold_labels.csv (dosya YOKSA)
    python scripts/generate_sample_contracts.py --only-ocr       # yalnızca taranmış örnekler

ETİKETLERE VARSAYILAN OLARAK DOKUNULMAZ. `data/labels/gold_labels.csv` elle gözden geçirilmiş
"dev" etiketleridir; betik onu yalnızca `--write-labels` verilirse VE dosya yoksa yazar
(var olan dosya asla ezilmez; yeniden üretmek için dosyayı bilerek silmeniz gerekir).

Ek olarak OCR denemeleri için yüksek riskli kira sözleşmesinin (KIRA_1) "taranmış"
sürümleri üretilir: kira_sozlesmesi_taranmis.pdf (metin katmanı olmayan, görüntü
tabanlı PDF) ve kira_sozlesmesi_foto.jpg (1. sayfanın fotoğrafı). Bulanıklık,
1–2 derece döndürme ve gürültü sabit tohumla (seed) eklenir; çıktı tekrarlanabilir.

6 sözleşme: 2 kira, 2 iş, 2 abonelik. Her türden biri yüksek riskli, diğeri
dengeli/düşük risklidir. Taraf adları ve adresler TAMAMEN KURGUSALDIR.

Etiketler: Her paragraf yazılırken hangi risk kategorilerini içerdiği elle
işaretlenmiştir (aşağıdaki P(...) çağrılarındaki kategori kısaltmaları).
`--write-labels` ile üretilen ilk `gold_labels.csv`, bu işaretler ile segmenter'ın ürettiği
maddelerin metin eşleştirmesinden doğar: ETİKET BİRİMİ sistemin bölücüsüdür. Bu yüzden bu
küme yalnızca geliştirme ("dev") içindir; bağımsız test etiketleri `data/labels/test_set/`
altında, karakter aralığıyla tutulur ve bu betikten ÜRETİLMEZ.
"""
from __future__ import annotations

import argparse
import csv
import io
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import config  # noqa: E402
from src.utils import norm  # noqa: E402
from src.workflow.cleaner import clean_text  # noqa: E402
from src.workflow.reader import read_document  # noqa: E402
from src.workflow.segmenter import segment  # noqa: E402

logger = logging.getLogger("generate_sample_contracts")

F = "tek_tarafli_fesih"
C = "cezai_sart"
Y = "otomatik_yenileme"
S = "sorumluluk_reddi"
G = "gizlilik_rekabet_yasagi"


def P(text: str, *labels: str) -> tuple[str, set[str]]:
    """Etiketli paragraf."""
    return text, set(labels)


# ==========================================================================
# 1) KİRA SÖZLEŞMESİ 1 — YÜKSEK RİSKLİ (DOCX, "MADDE 1 –" biçimi)
# ==========================================================================
KIRA_1 = {
    "file": "kira_sozlesmesi_1.docx",
    "style": "madde_dash",
    "title": "KONUT KİRA SÖZLEŞMESİ",
    "preamble": [
        P("Aşağıda bilgileri yazılı taraflar arasında, aşağıdaki şartlarla bir konut kira sözleşmesi akdedilmiştir."),
    ],
    "clauses": [
        ("TARAFLAR", [
            P("Kiraya Veren: Mehmet Demirtaş, Adres: Örnek Mahallesi, Deneme Sokak No: 12, Kadıköy / İstanbul. "
              "Kiracı: Ali Yılmaz, Adres: Kurgu Mahallesi, Hayal Caddesi No: 7, Üsküdar / İstanbul. "
              "Bu sözleşmede Mehmet Demirtaş \"Kiraya Veren\", Ali Yılmaz \"Kiracı\" olarak anılacaktır."),
        ]),
        ("KİRALANAN", [
            P("Kiralanan, İstanbul ili Kadıköy ilçesi, Örnek Mahallesi, Deneme Sokak No: 12 Daire: 8 adresinde "
              "bulunan, 3 oda 1 salondan oluşan, 120 metrekare büyüklüğündeki konuttur. Kiralanan, mesken olarak "
              "kullanılmak üzere kiralanmıştır."),
        ]),
        ("KİRA SÜRESİ", [
            P("Kira süresi 01.01.2027 tarihinde başlar ve 1 (bir) yıl sürelidir."),
            P("Kiracı, süre bitiminden en az 90 (doksan) gün önce yazılı bildirimde bulunmadıkça sözleşme aynı "
              "şartlarla birer yıllık dönemler halinde kendiliğinden yenilenir.", Y),
        ]),
        ("KİRA BEDELİ", [
            P("Aylık kira bedeli 25.000 TL (yirmi beş bin Türk Lirası) olup her ayın 5'inci gününe kadar peşin olarak "
              "Kiraya Verenin banka hesabına ödenir."),
            P("Kira bedeli her yıl yenileme döneminde %65 oranında artırılır ve bu artış için Kiracıya ayrıca "
              "bildirim yapılmaz.", Y),
        ]),
        ("DEPOZİTO", [
            P("Kiracı, sözleşmenin imzalanması sırasında 3 aylık kira bedeli tutarında depozito öder. Depozito, "
              "kiralananın tahliyesinde Kiraya Verenin uygun göreceği kesintiler yapıldıktan sonra iade edilir."),
        ]),
        ("KULLANIM ŞEKLİ", [
            P("Kiracı, kiralananı özenle kullanmak, komşulara saygı göstermek ve bina yönetim planına uymakla "
              "yükümlüdür. Kiralananda evcil hayvan beslenemez."),
        ]),
        ("ÖDEME GECİKMESİ", [
            P("Kira bedelinin vadesinde ödenmemesi halinde Kiracı, geciken her gün için aylık kira bedelinin %2'si "
              "oranında gecikme cezası öder.", C),
            P("İki aylık kira bedelinin süresinde ödenmemesi halinde, sözleşme süresi sonuna kadar olan tüm kira "
              "bedelleri muaccel hale gelir ve Kiracı tarafından derhal ödenir.", C),
        ]),
        ("FESİH", [
            P("Kiraya Veren, herhangi bir gerekçe göstermeksizin ve tazminat ödemeksizin, 7 (yedi) gün önceden "
              "bildirimde bulunarak sözleşmeyi tek taraflı olarak feshedebilir.", F),
            P("Kiracı, sözleşme süresi dolmadan kiralananı tahliye etmek isterse kalan sürenin kira bedellerinin "
              "tamamını ve ayrıca 6 aylık kira bedeli tutarında cezai şartı defaten ödemeyi kabul ve taahhüt eder.", C),
        ]),
        ("BAKIM VE ONARIM", [
            P("Kiralananın esaslı onarımlar da dahil olmak üzere tüm bakım ve onarım masrafları Kiracıya aittir."),
        ]),
        ("SORUMLULUK", [
            P("Kiraya Veren; kiralananın ayıplarından, su baskını, yangın, hırsızlık ve benzeri her türlü olaydan "
              "doğacak zararlardan hiçbir şekilde sorumlu tutulamaz.", S),
            P("Kiracı, kiralananda meydana gelecek zararlar nedeniyle Kiraya Verenden hiçbir talepte "
              "bulunmayacağını ve bu haklarından şimdiden feragat ettiğini kabul eder.", S),
        ]),
        ("MÜCBİR SEBEP", [
            P("Doğal afetler, salgın hastalıklar, ekonomik kriz, döviz kurundaki dalgalanmalar ve bunlarla sınırlı "
              "olmamak üzere Kiraya Verenin kontrolü dışındaki tüm durumlar mücbir sebep sayılır ve Kiraya Veren bu "
              "hallerde yükümlülüklerinden sorumlu değildir.", S),
        ]),
        ("KİŞİSEL VERİLER", [
            P("Kiracıya ait kişisel veriler, Kiraya Veren tarafından emlak danışmanları, iş ortakları ve üçüncü "
              "kişilerle paylaşılabilir ve pazarlama amacıyla kullanılabilir.", G),
        ]),
        ("ALT KİRA VE DEVİR", [
            P("Kiracı, kiralananı kısmen veya tamamen başkasına kiralayamaz, kullandıramaz ve kira hakkını "
              "devredemez."),
        ]),
        ("ZİYARET HAKKI", [
            P("Kiraya Veren, dilediği zaman önceden haber vermeksizin kiralananı ziyaret etme ve kontrol etme "
              "hakkına sahiptir."),
        ]),
        ("AİDAT VE GİDERLER", [
            P("Site yönetim aidatı, emlak vergisi ve binanın zorunlu deprem sigortası bedeli Kiracı tarafından "
              "ödenir."),
        ]),
        ("TAHLİYE", [
            P("Sözleşme sona erdiğinde Kiracı kiralananı derhal ve boş olarak teslim eder; tahliyede geciken her "
              "gün için 1.000 TL ceza bedeli öder.", C),
        ]),
        ("TEBLİGAT", [
            P("Tarafların yukarıda yazılı adresleri tebligat adresleridir. Adres değişikliği yazılı olarak "
              "bildirilmedikçe bu adreslere yapılan tebligatlar geçerli sayılır."),
        ]),
        ("UYUŞMAZLIK", [
            P("İşbu sözleşmeden doğan uyuşmazlıklarda İstanbul Anadolu Mahkemeleri ve İcra Daireleri yetkilidir."),
        ]),
        ("YÜRÜRLÜK", [
            P("İşbu 19 maddeden ibaret sözleşme taraflarca okunarak 15.12.2026 tarihinde iki nüsha olarak "
              "imzalanmıştır."),
        ]),
    ],
    "signatures": ("Kiraya Veren: Mehmet Demirtaş", "Kiracı: Ali Yılmaz"),
}

# ==========================================================================
# 2) KİRA SÖZLEŞMESİ 2 — DENGELİ (PDF, "1." biçimi, sayfa no + üst bilgi)
# ==========================================================================
KIRA_2 = {
    "file": "kira_sozlesmesi_2.pdf",
    "style": "numbered",
    "title": "KONUT KİRA SÖZLEŞMESİ",
    "header": "Örnek Konut Kira Sözleşmesi – Gizli Değildir",
    "preamble": [
        P("İşbu sözleşme, aşağıda bilgileri bulunan taraflar arasında karşılıklı olarak müzakere edilerek "
          "düzenlenmiştir."),
    ],
    "clauses": [
        ("TARAFLAR", [
            P("Kiraya Veren: Ayşe Kaya, Adres: Deneme Mahallesi, Çınar Sokak No: 3, Çankaya / Ankara. Kiracı: "
              "Zeynep Arslan, Adres: Örnek Mahallesi, Lale Sokak No: 9, Yenimahalle / Ankara."),
        ]),
        ("KİRALANAN", [
            P("Kiralanan, Ankara ili Çankaya ilçesi, Deneme Mahallesi, Çınar Sokak No: 3 Daire: 4 adresindeki 2 oda "
              "1 salon konuttur ve mesken olarak kullanılacaktır."),
        ]),
        ("SÜRE", [
            P("Kira süresi 01.02.2027 tarihinden başlamak üzere 1 (bir) yıldır."),
            P("Kiracı, süre bitiminden en az 15 (on beş) gün önce bildirimde bulunmadıkça sözleşme, Türk Borçlar "
              "Kanunu m. 347 uyarınca aynı koşullarla bir yıl uzamış sayılır."),
        ]),
        ("KİRA BEDELİ", [
            P("Aylık kira bedeli 18.000 TL olup her ayın ilk 5 günü içinde Kiraya Verenin banka hesabına ödenir."),
            P("Yenilenen kira dönemlerinde kira bedeli, bir önceki kira yılının TÜFE on iki aylık ortalamasındaki "
              "değişim oranını geçmemek üzere artırılır."),
        ]),
        ("GÜVENCE BEDELİ", [
            P("Kiracı, 1 (bir) aylık kira bedeli tutarında güvence bedeli öder. Güvence bedeli, tahliyede "
              "kiralananda Kiracıdan kaynaklanan bir hasar bulunmaması halinde 15 gün içinde iade edilir."),
        ]),
        ("KULLANIM", [
            P("Kiracı, kiralananı özenle kullanmak ve komşulara gerekli saygıyı göstermekle yükümlüdür."),
        ]),
        ("ÖDEME GECİKMESİ", [
            P("Kira bedelinin ödenmemesi halinde Kiraya Veren, Türk Borçlar Kanunu m. 315 uyarınca Kiracıya yazılı "
              "olarak 30 gün süre vererek ödeme yapılmasını ister; bu süre içinde de ödeme yapılmazsa sözleşmeyi "
              "feshedebilir. Kiracıdan kira bedeli dışında herhangi bir cezai şart talep edilmez."),
        ]),
        ("FESİH", [
            P("Kiracı, 30 (otuz) gün önceden yazılı bildirimde bulunmak kaydıyla sözleşmeyi her zaman "
              "feshedebilir."),
            P("Kiraya Veren, sözleşmeyi ancak Türk Borçlar Kanunu'nda sayılan haklı sebeplerin varlığı halinde ve "
              "kanuni sürelere uyarak sona erdirebilir."),
        ]),
        ("ERKEN TAHLİYE", [
            P("Kiracının süresinden önce tahliye etmesi halinde Kiracı, yalnızca kiralananın emsal koşullarla yeniden "
              "kiraya verilmesi için gereken makul süre boyunca ve en fazla 2 (iki) aylık kira bedelini öder."),
        ]),
        ("BAKIM VE ONARIM", [
            P("Kiralananın olağan kullanımından doğan küçük temizlik ve bakım giderleri Kiracıya, esaslı onarımlar "
              "ise Kiraya Verene aittir."),
        ]),
        ("SORUMLULUK", [
            P("Taraflar, birbirlerine verdikleri zararlardan kusurları oranında sorumludur. Kiraya Veren, "
              "kiralananın ayıplarından kanun hükümleri çerçevesinde sorumludur."),
        ]),
        ("MÜCBİR SEBEP", [
            P("Deprem, sel, yangın, savaş ve salgın gibi tarafların kontrolü dışında gelişen ve önceden "
              "öngörülemeyen olaylar mücbir sebep sayılır; mücbir sebep süresince tarafların yükümlülükleri askıya "
              "alınır."),
        ]),
        ("KİŞİSEL VERİLER", [
            P("Taraflara ait kişisel veriler, yalnızca bu sözleşmenin ifası amacıyla ve 6698 sayılı KVKK'ya uygun "
              "olarak işlenir; üçüncü kişilerle paylaşılmaz."),
        ]),
        ("ALT KİRA", [
            P("Kiracı, Kiraya Verenin yazılı izni olmadan kiralananı başkasına kiraya veremez."),
        ]),
        ("TAHLİYE VE TESLİM", [
            P("Sözleşme sona erdiğinde Kiracı kiralananı teslim aldığı şekilde iade eder; olağan kullanımdan doğan "
              "yıpranmalardan sorumlu değildir."),
        ]),
        ("TEBLİGAT", [
            P("Tarafların bu sözleşmede yazılı adresleri tebligat adresleridir."),
        ]),
        ("UYUŞMAZLIK", [
            P("Uyuşmazlıklarda kiralananın bulunduğu yer mahkemeleri ve icra daireleri yetkilidir."),
        ]),
        ("YÜRÜRLÜK", [
            P("İşbu sözleşme 18 maddeden oluşmakta olup taraflarca okunarak 20.01.2027 tarihinde imzalanmıştır."),
        ]),
    ],
}

# ==========================================================================
# 3) İŞ SÖZLEŞMESİ 1 — YÜKSEK RİSKLİ (DOCX, "Madde 1:" + a) b) biçimi)
# ==========================================================================
IS_1 = {
    "file": "is_sozlesmesi_1.docx",
    "style": "madde_colon",
    "title": "BELİRSİZ SÜRELİ İŞ SÖZLEŞMESİ",
    "preamble": [
        P("Bu iş sözleşmesi, aşağıda bilgileri yer alan işveren ile işçi arasında imzalanmıştır."),
    ],
    "clauses": [
        ("Taraflar", [
            P("İşveren: ABC Teknoloji A.Ş., Adres: Kurgu Teknopark, Bina 4, Ataşehir / İstanbul. İşçi: Can Öztürk, "
              "Adres: Deneme Mahallesi, Gül Sokak No: 21, Maltepe / İstanbul."),
        ]),
        ("İşin Konusu ve Görev Yeri", [
            P("İşçi, yazılım geliştirme uzmanı olarak çalışacaktır. İşçi, işverenin Türkiye genelindeki tüm "
              "şubelerinde görevlendirilebilir ve işveren görev yerini tek taraflı olarak değiştirme hakkına "
              "sahiptir."),
        ]),
        ("Süre ve Deneme Süresi", [
            P("İş sözleşmesi belirsiz sürelidir; ilk 2 (iki) ay deneme süresidir."),
            P("Deneme süresi içinde taraflar sözleşmeyi bildirim süresine gerek olmaksızın ve tazminatsız "
              "feshedebilir."),
        ]),
        ("Ücret", [
            P("İşçiye aylık brüt 45.000 TL ücret ödenir."),
            P("Fazla çalışma ücretleri aylık ücrete dahil olup işçi ayrıca fazla mesai ücreti talep etmeyeceğini "
              "kabul eder.", S),
        ]),
        ("Çalışma Süresi", [
            P("Haftalık çalışma süresi 45 saattir. İşveren, işin gereklerine göre çalışma saatlerini belirler."),
        ]),
        ("Fesih", [
            P("İşveren, iş sözleşmesini dilediği zaman herhangi bir gerekçe göstermeksizin ve bildirim süresi "
              "tanınmaksızın derhal feshedebilir.", F),
            P("İşçi ise sözleşmeyi ancak 3 (üç) ay önceden yazılı bildirimde bulunarak feshedebilir.", F),
            P("İşçinin bildirim süresine uymaması halinde işçi, 3 aylık brüt ücreti tutarında tazminat ödemeyi kabul "
              "ve taahhüt eder.", C),
        ]),
        ("Cezai Şart", [
            P("İşçi, sözleşme süresince işyerine ait herhangi bir kurala aykırı davranması halinde her bir ihlal "
              "için 50.000 TL cezai şart öder.", C),
            P("İşçinin işten ayrılması halinde, işveren tarafından kendisine sağlanan tüm eğitimlerin bedelini ve "
              "ayrıca 6 aylık brüt ücreti tutarında cezai şartı defaten ödeyecektir.", C),
        ]),
        ("Rekabet Yasağı", [
            P("İşçi, iş sözleşmesinin herhangi bir sebeple sona ermesinden itibaren 3 (üç) yıl süreyle Türkiye "
              "genelinde işverenin faaliyet alanında veya benzer bir işte çalışmayacak, doğrudan veya dolaylı olarak "
              "rekabet eden bir işletme kurmayacak ve bu işletmelere ortak olmayacaktır.", G),
            P("Rekabet yasağına aykırılık halinde işçi 500.000 TL cezai şart ödemeyi kabul eder.", C, G),
        ]),
        ("Gizlilik", [
            P("İşçi, işverene ait tüm ticari sırları, müşteri bilgilerini ve iş süreçlerini gizli tutmakla "
              "yükümlüdür; bu gizlilik yükümlülüğü sözleşme sona erdikten sonra da süresiz olarak devam eder.", G),
            P("İşçi, ayrılışından sonraki 2 yıl boyunca işverenin müşterileri ve çalışanlarıyla iletişime "
              "geçmeyecek, onları ayartmayacaktır.", G),
        ]),
        ("Kişisel Veriler", [
            P("İşçinin kişisel verileri, sağlık verileri de dahil olmak üzere, açık rıza alınmaksızın grup "
              "şirketleriyle paylaşılabilir ve yurt dışında bulunan sunuculara aktarılabilir.", G),
        ]),
        ("Sorumluluk", [
            P("İşveren, işçinin işyerinde uğrayabileceği zararlardan, kast veya ağır ihmal halinde dahi sorumlu "
              "tutulamaz.", S),
            P("İşçi, işverenin mallarına verdiği her türlü zarardan kusuru aranmaksızın sorumludur ve bu zararlar "
              "ücretinden kesilir."),
        ]),
        ("Performans", [
            P("İşveren, işçinin performansını yetersiz bulması halinde ücretinden %20'ye kadar kesinti yapabilir."),
        ]),
        ("Yıllık İzin", [
            P("İşçinin yıllık ücretli izin hakkı, İş Kanunu hükümlerine göre belirlenir ve izin tarihlerini "
              "işveren belirler."),
        ]),
        ("Fikri Mülkiyet", [
            P("İşçinin çalışma süresi içinde ve dışında ürettiği tüm eserler ve buluşlar üzerindeki haklar, "
              "herhangi bir karşılık ödenmeksizin işverene ait olur."),
        ]),
        ("Mücbir Sebep", [
            P("Ekonomik daralma, satışlarda düşüş ve bunlarla sınırlı olmamak üzere işverenin ticari faaliyetini "
              "etkileyen her türlü durum mücbir sebep sayılır; bu hallerde işveren ücret ödeme yükümlülüğünden "
              "sorumlu olmayacaktır.", S),
        ]),
        ("Feragat", [
            P("İşçi, iş sözleşmesinin sona ermesi halinde işverenden kıdem ve ihbar tazminatı dahil hiçbir talepte "
              "bulunmayacağını şimdiden kabul ve beyan eder.", S),
        ]),
        ("Tebligat", [
            P("Taraflar, yukarıda yazılı adreslerini tebligat adresi olarak kabul ederler."),
        ]),
        ("Uyuşmazlık", [
            P("Bu sözleşmeden doğan uyuşmazlıklarda İstanbul İş Mahkemeleri yetkilidir."),
        ]),
        ("Yürürlük", [
            P("İşbu sözleşme 19 maddeden ibaret olup 02.01.2027 tarihinde iki nüsha olarak imzalanmıştır."),
        ]),
    ],
    "signatures": ("İşveren: ABC Teknoloji A.Ş.", "İşçi: Can Öztürk"),
}

# ==========================================================================
# 4) İŞ SÖZLEŞMESİ 2 — DENGELİ (PDF, "MADDE 1 –" biçimi)
# ==========================================================================
IS_2 = {
    "file": "is_sozlesmesi_2.pdf",
    "style": "madde_dash",
    "title": "BELİRSİZ SÜRELİ İŞ SÖZLEŞMESİ",
    "header": "Mavi Yazılım – İnsan Kaynakları",
    "preamble": [
        P("Bu sözleşme, işveren ile işçi arasında 4857 sayılı İş Kanunu hükümleri çerçevesinde düzenlenmiştir."),
    ],
    "clauses": [
        ("TARAFLAR", [
            P("İşveren: Mavi Yazılım Danışmanlık Ltd. Şti., Adres: Örnek Plaza Kat 3, Konak / İzmir. İşçi: Elif "
              "Şahin, Adres: Kurgu Mahallesi, Zambak Sokak No: 14, Bornova / İzmir."),
        ]),
        ("İŞİN TANIMI", [
            P("İşçi, yazılım test uzmanı olarak işe alınmıştır. Görev tanımında esaslı değişiklik ancak işçinin "
              "yazılı onayı ile yapılabilir."),
        ]),
        ("SÜRE", [
            P("İş sözleşmesi belirsiz süreli olarak yapılmıştır. İlk 2 (iki) ay deneme süresidir."),
        ]),
        ("ÜCRET", [
            P("Aylık brüt ücret 52.000 TL'dir ve her ayın son iş günü işçinin banka hesabına ödenir."),
            P("Fazla çalışma, İş Kanunu hükümlerine göre ayrıca ücretlendirilir."),
        ]),
        ("ÇALIŞMA SÜRESİ", [
            P("Haftalık çalışma süresi 40 saattir ve hafta içi 09.00–17.00 saatleri arasında uygulanır."),
        ]),
        ("YILLIK İZİN", [
            P("İşçinin yıllık izin hakkı İş Kanunu'nda belirtilen sürelerden az olmamak üzere 16 iş günüdür."),
        ]),
        ("FESİH", [
            P("Taraflardan her biri, 4857 sayılı İş Kanunu m. 17'de öngörülen bildirim sürelerine uyarak sözleşmeyi "
              "feshedebilir."),
            P("İşveren, belirsiz süreli sözleşmeyi ancak işçinin yeterliliğinden veya davranışlarından ya da "
              "işletmenin gereklerinden kaynaklanan geçerli bir nedene dayanarak feshedebilir."),
            P("Taraflar, İş Kanunu m. 24 ve m. 25'te sayılan haklı nedenlerin varlığı halinde sözleşmeyi bildirim "
              "süresini beklemeksizin derhal feshedebilir."),
        ]),
        ("GİZLİLİK", [
            P("İşçi, görevi sırasında öğrendiği işverene ait ticari sırları sözleşme süresince ve sözleşme sona "
              "erdikten sonra 2 (iki) yıl süreyle gizli tutar. Kamuya açık bilgiler ile yasal zorunluluk gereği "
              "yetkili makamlara yapılan açıklamalar bu yükümlülüğün dışındadır."),
        ]),
        ("REKABET YASAĞI", [
            P("İşçi, sözleşmenin sona ermesinden itibaren 1 (bir) yıl süreyle yalnızca İzmir ilinde ve yalnızca "
              "işverenin faaliyet gösterdiği yazılım test danışmanlığı alanında rakip bir işletmede çalışmayacaktır. "
              "İşveren, bu süre boyunca işçiye son brüt ücretinin %50'si oranında aylık rekabet tazminatı öder."),
        ]),
        ("KİŞİSEL VERİLER", [
            P("İşçinin kişisel verileri, 6698 sayılı KVKK kapsamında yalnızca iş ilişkisinin yürütülmesi amacıyla "
              "işlenir; yurt dışına aktarım ancak açık rıza alınarak ve mevzuattaki şartlara uygun olarak "
              "yapılabilir."),
        ]),
        ("SORUMLULUK", [
            P("Taraflar, birbirlerine verdikleri zararlardan kusurları oranında sorumludur. İşverenin kast ve ağır "
              "ihmalinden doğan sorumluluğu saklıdır."),
        ]),
        ("İŞ SAĞLIĞI VE GÜVENLİĞİ", [
            P("İşveren, iş sağlığı ve güvenliği mevzuatından doğan tüm yükümlülükleri yerine getirir; işçi de "
              "verilen eğitimlere ve talimatlara uyar."),
        ]),
        ("EĞİTİM GİDERLERİ", [
            P("İşveren tarafından karşılanan ve 30.000 TL'yi aşan sertifikalı eğitimlerde, işçinin eğitim "
              "bitiminden itibaren 1 yıl dolmadan kendi isteğiyle ayrılması halinde, eğitim giderinin kalan süreyle "
              "orantılı kısmı işçi tarafından iade edilir."),
        ]),
        ("TEBLİGAT", [
            P("Tarafların bu sözleşmede yazılı adresleri tebligat adresleridir; adres değişiklikleri yazılı olarak "
              "bildirilir."),
        ]),
        ("UYUŞMAZLIK", [
            P("Bu sözleşmeden doğan uyuşmazlıklarda arabuluculuğa başvuru dava şartı olup İzmir İş Mahkemeleri "
              "yetkilidir."),
        ]),
        ("DİĞER HÜKÜMLER", [
            P("Bu sözleşmede hüküm bulunmayan hallerde 4857 sayılı İş Kanunu ve ilgili mevzuat hükümleri "
              "uygulanır."),
        ]),
        ("YÜRÜRLÜK", [
            P("İşbu sözleşme 17 maddeden ibaret olup 01.03.2027 tarihinde iki nüsha olarak imzalanmıştır."),
        ]),
    ],
}

# ==========================================================================
# 5) ABONELİK SÖZLEŞMESİ 1 — YÜKSEK RİSKLİ (DOCX, "1." biçimi)
# ==========================================================================
ABONELIK_1 = {
    "file": "abonelik_sozlesmesi_1.docx",
    "style": "numbered",
    "title": "FİBER İNTERNET ABONELİK VE TAAHHÜT SÖZLEŞMESİ",
    "preamble": [
        P("İşbu abonelik sözleşmesi, hizmet sağlayıcı ile abone arasında elektronik ortamda kurulmuştur."),
    ],
    "clauses": [
        ("TARAFLAR", [
            P("Hizmet Sağlayıcı: HızlıNet Telekomünikasyon A.Ş. (\"Şirket\"), Adres: Kurgu İş Merkezi No: 1, "
              "Şişli / İstanbul. Abone: Burak Çelik, Adres: Örnek Mahallesi, Menekşe Sokak No: 6, Beşiktaş / "
              "İstanbul."),
        ]),
        ("HİZMETİN KONUSU", [
            P("Şirket, aboneye 100 Mbps hızında fiber internet erişim hizmeti sunar."),
        ]),
        ("TAAHHÜT SÜRESİ", [
            P("Abone, 24 (yirmi dört) ay süreyle abonelik taahhüdünde bulunur ve bu süre boyunca kampanyalı tarife "
              "olan aylık 499 TL uygulanır."),
            P("Taahhüt süresinin sonunda abonelik, aboneye ayrıca bildirim yapılmaksızın otomatik olarak yenilenir "
              "ve Şirketin o tarihteki güncel standart tarifesi üzerinden devam eder.", Y),
        ]),
        ("ÜCRETLER", [
            P("Şirket, tarife ve ücretleri dilediği zaman değiştirme hakkına sahiptir; yeni ücretler internet "
              "sitesinde yayımlandığı tarihte yürürlüğe girer.", Y),
            P("Fatura bedelinin son ödeme tarihine kadar ödenmemesi halinde aylık %8 gecikme faizi uygulanır.", C),
        ]),
        ("CAYMA BEDELİ", [
            P("Abonenin taahhüt süresi dolmadan aboneliğini iptal etmesi halinde, kalan sürenin tüm aylık "
              "ücretlerinin toplamı cayma bedeli olarak tek seferde tahsil edilir.", C),
            P("Bunun yanında abone, kendisine sağlanan modem ve kurulum indirimlerini de iade etmekle "
              "yükümlüdür.", C),
        ]),
        ("HİZMETİN DURDURULMASI", [
            P("Şirket, herhangi bir sebep göstermeksizin ve önceden bildirimde bulunmaksızın hizmeti askıya alma, "
              "kısıtlama veya tamamen durdurma hakkına sahiptir.", F),
        ]),
        ("FESİH", [
            P("Şirket, aboneliği dilediği zaman tek taraflı olarak feshedebilir; bu durumda abone hiçbir tazminat "
              "talep edemez.", F),
            P("Abone, aboneliğini ancak taahhüt süresinin sonunda ve en az 60 (altmış) gün önceden yazılı olarak "
              "bildirmek kaydıyla sona erdirebilir.", F, Y),
        ]),
        ("SORUMLULUK", [
            P("Şirket, hizmetin kesintisiz veya hatasız olacağını garanti etmez; hizmet kesintileri, veri kayıpları "
              "ve bunlardan doğan doğrudan veya dolaylı zararlardan hiçbir şekilde sorumluluk kabul etmez.", S),
            P("Şirketin her ne sebeple olursa olsun toplam sorumluluğu, abonenin son bir aylık ücreti ile "
              "sınırlıdır.", S),
        ]),
        ("ABONENİN YÜKÜMLÜLÜKLERİ", [
            P("Abone, hizmeti kullanırken yaptığı tüm işlemlerden kendisi sorumludur ve modemin korunması abonenin "
              "kendi sorumluluğundadır."),
        ]),
        ("KİŞİSEL VERİLER", [
            P("Abonenin kişisel verileri, trafik ve konum verileri dahil olmak üzere iş ortaklarımız ve reklam "
              "ajanslarıyla paylaşılabilir ve pazarlama amacıyla kullanılabilir.", G),
            P("Abone verileri, Şirketin yurt dışında bulunan sunucularına ve hizmet sağlayıcılarına "
              "aktarılabilir.", G),
        ]),
        ("MÜCBİR SEBEP", [
            P("Doğal afetler, elektrik kesintileri, siber saldırılar, tedarikçi kaynaklı arızalar ve bunlarla "
              "sınırlı olmamak üzere Şirketin kontrolü dışındaki her türlü durum mücbir sebep sayılır.", S),
        ]),
        ("SÖZLEŞME DEĞİŞİKLİĞİ", [
            P("Şirket, bu sözleşmenin hükümlerini tek taraflı olarak değiştirebilir; değişiklikler internet "
              "sitesinde yayımlandığı anda abone için bağlayıcı olur."),
        ]),
        ("FERAGAT", [
            P("Abone, hizmetle ilgili olarak Şirkete karşı herhangi bir dava açmayacağını ve hiçbir talepte "
              "bulunmayacağını kabul eder.", S),
        ]),
        ("TEBLİGAT", [
            P("Şirket tarafından aboneye yapılacak tüm bildirimler SMS veya e-posta ile yapılır ve gönderildiği anda "
              "tebliğ edilmiş sayılır."),
        ]),
        ("UYUŞMAZLIK", [
            P("Uyuşmazlıklarda Şirket merkezinin bulunduğu yer mahkemeleri yetkilidir."),
        ]),
        ("YÜRÜRLÜK", [
            P("İşbu sözleşme abonenin elektronik onayı ile 10.01.2027 tarihinde yürürlüğe girmiştir."),
        ]),
    ],
    "signatures": ("Şirket: HızlıNet Telekomünikasyon A.Ş.", "Abone: Burak Çelik"),
}

# ==========================================================================
# 6) ABONELİK SÖZLEŞMESİ 2 — DENGELİ (PDF, "1. MADDE –" biçimi)
# ==========================================================================
ABONELIK_2 = {
    "file": "abonelik_sozlesmesi_2.pdf",
    "style": "n_madde",
    "title": "DİJİTAL İÇERİK PLATFORMU ÜYELİK SÖZLEŞMESİ",
    "header": "Ekran+ Dijital Yayıncılık – Üyelik Koşulları",
    "preamble": [
        P("Bu sözleşme, mesafeli sözleşmeler mevzuatına uygun olarak elektronik ortamda kurulmuştur."),
    ],
    "clauses": [
        ("TARAFLAR", [
            P("Hizmet Sağlayıcı: Ekran+ Dijital Yayıncılık Ltd. Şti. (\"Şirket\"), Adres: Örnek Teknokent No: 8, "
              "Nilüfer / Bursa. Üye: Deniz Aydın, Adres: Deneme Mahallesi, Papatya Sokak No: 2, Osmangazi / Bursa."),
        ]),
        ("KONU", [
            P("Şirket, üyeye dijital film ve dizi izleme hizmeti sunar."),
        ]),
        ("ÜYELİK SÜRESİ VE YENİLEME", [
            P("Üyelik aylık olarak yenilenen bir abonelik şeklindedir ve aylık ücret 149,90 TL'dir."),
            P("Şirket, her yenileme döneminden en az 7 gün önce üyeye e-posta ile hatırlatma gönderir; üye, "
              "yenileme tarihinden önce dilediği zaman üyeliğini tek tıkla iptal edebilir ve bir sonraki dönem için "
              "ücret tahsil edilmez."),
        ]),
        ("ÜCRET DEĞİŞİKLİĞİ", [
            P("Üyelik ücretinde yapılacak değişiklikler en az 30 gün önceden üyeye bildirilir; üye değişikliği kabul "
              "etmezse herhangi bir bedel ödemeden üyeliğini sona erdirebilir."),
        ]),
        ("CAYMA HAKKI", [
            P("Üye, sözleşmenin kurulduğu tarihten itibaren 14 (on dört) gün içinde herhangi bir gerekçe "
              "göstermeksizin ve cezai şart ödemeksizin cayma hakkına sahiptir."),
        ]),
        ("HİZMET KESİNTİLERİ", [
            P("Planlı bakım çalışmaları en az 48 saat önceden duyurulur. Şirketin kusurundan kaynaklanan ve 24 saati "
              "aşan kesintilerde, kesinti süresine karşılık gelen ücret bir sonraki faturadan düşülür."),
        ]),
        ("FESİH", [
            P("Üye, üyeliğini dilediği zaman hesap ayarları üzerinden sona erdirebilir."),
            P("Şirket, üyenin kullanım koşullarını ağır şekilde ihlal etmesi halinde, 15 gün önceden yazılı "
              "bildirimde bulunarak ve ihlalin giderilmesi için süre tanıyarak üyeliği feshedebilir; peşin ödenmiş "
              "ücretin kullanılmayan kısmı iade edilir."),
        ]),
        ("SORUMLULUK", [
            P("Şirket, kendi kusurundan kaynaklanan zararlardan yasal sınırlar çerçevesinde sorumludur; tüketicinin "
              "yasal hakları saklıdır."),
        ]),
        ("KİŞİSEL VERİLER", [
            P("Üyenin kişisel verileri 6698 sayılı KVKK'ya uygun olarak yalnızca hizmetin sunulması amacıyla "
              "işlenir. Pazarlama amaçlı ileti gönderimi ve üçüncü kişilerle paylaşım yalnızca üyenin ayrıca vereceği "
              "açık rıza ile yapılır ve bu rıza her zaman geri alınabilir."),
        ]),
        ("FİKRİ HAKLAR", [
            P("Platformdaki tüm içerikler üzerindeki fikri haklar Şirkete veya lisans verenlere aittir; üye "
              "içerikleri yalnızca kişisel kullanım amacıyla izleyebilir."),
        ]),
        ("HESAP GÜVENLİĞİ", [
            P("Üye, hesap şifresini gizli tutmakla yükümlüdür ve şüpheli bir kullanım fark ederse Şirkete "
              "bildirir."),
        ]),
        ("MÜCBİR SEBEP", [
            P("Deprem, sel, savaş gibi tarafların kontrolü dışındaki olaylar mücbir sebep sayılır; mücbir sebep 30 "
              "günden uzun sürerse üye ücretsiz olarak sözleşmeyi feshedebilir."),
        ]),
        ("DEĞİŞİKLİKLER", [
            P("Sözleşmede yapılacak değişiklikler en az 30 gün önceden bildirilir ve üyenin onayı olmadan yürürlüğe "
              "girmez."),
        ]),
        ("TEBLİGAT", [
            P("Bildirimler üyenin kayıtlı e-posta adresine yapılır."),
        ]),
        ("UYUŞMAZLIK", [
            P("Uyuşmazlıklarda Ticaret Bakanlığınca ilan edilen parasal sınırlar dahilinde tüketici hakem heyetleri, "
              "bu sınırları aşan durumlarda tüketici mahkemeleri yetkilidir."),
        ]),
        ("YÜRÜRLÜK", [
            P("İşbu sözleşme üyenin elektronik onayı ile 05.02.2027 tarihinde yürürlüğe girmiştir."),
        ]),
    ],
}

CONTRACTS = [KIRA_1, KIRA_2, IS_1, IS_2, ABONELIK_1, ABONELIK_2]
LETTERS = "abcçdefgğh"


# ==========================================================================
# Metin düzeni
# ==========================================================================
def heading(style: str, n: int, title: str) -> str:
    """Sözleşme biçimine göre madde başlığı üretir."""
    if style == "madde_dash":
        return f"MADDE {n} – {title}"
    if style == "numbered":
        return f"{n}. {title}"
    if style == "madde_colon":
        return f"Madde {n}: {title}"
    if style == "n_madde":
        return f"{n}. MADDE – {title}"
    raise ValueError(style)


def sub_prefix(style: str, n: int, i: int) -> str:
    """Alt madde öneki (5.1 veya a))."""
    if style == "madde_colon":
        return f"{LETTERS[i]})"
    return f"{n}.{i + 1}"


def layout(contract: dict) -> list[tuple[str, str]]:
    """Sözleşmeyi (tür, metin) satırları listesine çevirir. tür: title|heading|para."""
    lines: list[tuple[str, str]] = [("title", contract["title"])]
    for text, _labels in contract["preamble"]:
        lines.append(("para", text))
    for n, (title, paras) in enumerate(contract["clauses"], start=1):
        lines.append(("heading", heading(contract["style"], n, title)))
        if len(paras) == 1:
            lines.append(("para", paras[0][0]))
        else:
            for i, (text, _labels) in enumerate(paras):
                lines.append(("para", f"{sub_prefix(contract['style'], n, i)} {text}"))
    return lines


# ==========================================================================
# DOCX / PDF yazıcılar
# ==========================================================================
def write_docx(contract: dict, path: Path) -> None:
    import docx
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt

    document = docx.Document()
    style = document.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)
    for kind, text in layout(contract):
        if kind == "title":
            p = document.add_paragraph()
            run = p.add_run(text)
            run.bold = True
            run.font.size = Pt(15)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif kind == "heading":
            p = document.add_paragraph()
            p.add_run(text).bold = True
        else:
            document.add_paragraph(text)
    if contract.get("signatures"):
        table = document.add_table(rows=2, cols=2)
        table.style = "Table Grid"
        left, right = contract["signatures"]
        table.cell(0, 0).text = left
        table.cell(0, 1).text = right
        table.cell(1, 0).text = "İmza: ..............."
        table.cell(1, 1).text = "İmza: ..............."
    document.save(str(path))


def find_dejavu_font() -> Path | None:
    """DejaVuSans.ttf yolunu bulur (sistem fontları, yoksa matplotlib içindeki kopya)."""
    candidates = [
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/dejavu/DejaVuSans.ttf"),
        Path("C:/Windows/Fonts/DejaVuSans.ttf"),
        Path("/Library/Fonts/DejaVuSans.ttf"),
    ]
    for c in candidates:
        if c.exists():
            return c
    try:
        import matplotlib

        p = Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSans.ttf"
        if p.exists():
            return p
    except ImportError:
        pass
    return None


def write_pdf(contract: dict, path: Path) -> None:
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
    from xml.sax.saxutils import escape

    font_path = find_dejavu_font()
    if font_path is None:
        raise RuntimeError(
            "Türkçe karakterler için DejaVuSans.ttf bulunamadı. 'pip install matplotlib' ile kurabilirsiniz."
        )
    pdfmetrics.registerFont(TTFont("DejaVuSans", str(font_path)))
    bold_path = font_path.with_name("DejaVuSans-Bold.ttf")
    bold_font = "DejaVuSans"
    if bold_path.exists():
        pdfmetrics.registerFont(TTFont("DejaVuSans-Bold", str(bold_path)))
        bold_font = "DejaVuSans-Bold"

    body = ParagraphStyle("body", fontName="DejaVuSans", fontSize=12, leading=19, alignment=TA_JUSTIFY, spaceAfter=10)
    head = ParagraphStyle("head", parent=body, fontName=bold_font, spaceBefore=12, spaceAfter=6)
    title = ParagraphStyle("title", parent=body, fontName=bold_font, fontSize=15, leading=20, alignment=TA_CENTER, spaceAfter=14)

    header_text = contract.get("header", "")

    def on_page(canvas, doc) -> None:
        canvas.saveState()
        canvas.setFont("DejaVuSans", 9)
        if header_text:
            canvas.drawString(2 * cm, A4[1] - 1.3 * cm, header_text)
        canvas.drawCentredString(A4[0] / 2, 1.2 * cm, f"Sayfa {doc.page}")
        canvas.restoreState()

    story = []
    for kind, text in layout(contract):
        style = title if kind == "title" else head if kind == "heading" else body
        story.append(Paragraph(escape(text), style))
    story.append(Spacer(1, 1 * cm))
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=2.5 * cm, rightMargin=2.5 * cm,
                            topMargin=2.5 * cm, bottomMargin=2.5 * cm,
                            title=contract["title"], author="Sözleşme Risk Tarayıcı (örnek veri)")
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)


# ==========================================================================
# OCR örnekleri: "taranmış" PDF ve fotoğraf
# ==========================================================================
SCANNED_PDF_NAME = "kira_sozlesmesi_taranmis.pdf"
PHOTO_NAME = "kira_sozlesmesi_foto.jpg"
SCAN_DPI = 200          # tarayıcı çözünürlüğü (OCR tarafı 300 DPI'a ölçekler)
SCAN_SEED = 42


def degrade_page(gray, angle: float, rng, blur: int = 3, noise_sigma: float = 9.0):
    """Temiz sayfa görüntüsüne tarayıcı/fotoğraf kusurları ekler: döndürme, bulanıklık, gürültü."""
    import cv2
    import numpy as np

    h, w = gray.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    out = cv2.warpAffine(gray, m, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=245)
    out = cv2.GaussianBlur(out, (blur, blur), 0)
    noise = rng.normal(0.0, noise_sigma, out.shape)
    out = np.clip(out.astype("float32") * 0.96 + 6 + noise, 0, 255).astype("uint8")  # hafif gri kâğıt tonu
    return out


def write_scanned_samples(out_dir: Path, contract: dict | None = None) -> list[Path]:
    """KIRA_1'in PDF'ini görüntüye çevirip taranmış PDF ve JPG fotoğraf üretir."""
    import tempfile

    import numpy as np
    from PIL import Image

    from src.workflow.ocr import import_pymupdf

    fitz = import_pymupdf()

    contract = contract or KIRA_1
    rng = np.random.default_rng(SCAN_SEED)
    with tempfile.TemporaryDirectory() as tmp:
        digital = Path(tmp) / "dijital.pdf"
        write_pdf(contract, digital)  # dijital (metin katmanlı) PDF, yalnızca kaynak görüntü için
        src = fitz.open(str(digital))
        pages = []
        for page in src:
            pix = page.get_pixmap(dpi=SCAN_DPI, colorspace=fitz.csGRAY, alpha=False)
            pages.append(np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width).copy())
        src.close()

    written: list[Path] = []
    # 1) Taranmış PDF: her sayfa görüntü olarak gömülür, metin katmanı yoktur
    angles = [1.5, -1.2, 1.0, -1.8, 1.3]
    scanned = fitz.open()
    for i, gray in enumerate(pages):
        img = degrade_page(gray, angles[i % len(angles)], rng)
        buf = io.BytesIO()
        Image.fromarray(img).save(buf, format="JPEG", quality=80, dpi=(SCAN_DPI, SCAN_DPI))
        width_pt, height_pt = img.shape[1] * 72 / SCAN_DPI, img.shape[0] * 72 / SCAN_DPI
        page = scanned.new_page(width=width_pt, height=height_pt)
        page.insert_image(page.rect, stream=buf.getvalue())
    pdf_path = out_dir / SCANNED_PDF_NAME
    scanned.set_metadata({"title": f"{contract['title']} (taranmış örnek)", "producer": "", "creator": "",
                          "creationDate": "", "modDate": ""})
    scanned.save(str(pdf_path), garbage=4, deflate=True, no_new_id=True)
    scanned.close()
    written.append(pdf_path)

    # 2) Fotoğraf: 1. sayfa, biraz daha eğik ve gürültülü, DPI bilgisi yok
    photo = degrade_page(pages[0], -2.0, rng, blur=3, noise_sigma=11.0)
    jpg_path = out_dir / PHOTO_NAME
    Image.fromarray(photo).convert("RGB").save(jpg_path, format="JPEG", quality=85)
    written.append(jpg_path)
    return written


# ==========================================================================
# Etiket (gold label) üretimi
# ==========================================================================
def annotated_paragraphs(contract: dict) -> list[tuple[str, set[str]]]:
    paras = list(contract["preamble"])
    for _title, items in contract["clauses"]:
        paras.extend(items)
    return paras


def build_gold_rows(contract: dict, path: Path) -> list[dict[str, object]]:
    """Segmenter maddelerini elle etiketlenmiş paragraflarla hizalar."""
    raw, spans = read_document(path)
    cleaned, clean_spans = clean_text(raw, spans)
    clauses = segment(cleaned, clean_spans)
    paras = [(norm(t, lower=True)[:50], labels) for t, labels in annotated_paragraphs(contract)]
    rows = []
    for clause in clauses:
        norm_clause = norm(clause.text, lower=True)
        labels: set[str] = set()
        for prefix, lab in paras:
            if prefix and prefix in norm_clause:
                labels |= lab
        row: dict[str, object] = {
            "file_name": contract["file"],
            "clause_number": clause.number or "",
            "clause_text_prefix": norm(clause.text)[:60],
        }
        for cat in config.CATEGORIES:
            row[cat] = int(cat in labels)
        rows.append(row)
    return rows


def write_gold_labels(rows: list[dict[str, object]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = ["file_name", "clause_number", "clause_text_prefix", *config.CATEGORIES]
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Örnek sözleşmeleri üretir (etiketlere varsayılan olarak dokunmaz).")
    parser.add_argument("--out", type=Path, default=config.CONTRACTS_DIR, help="Çıktı klasörü")
    parser.add_argument("--write-labels", action="store_true",
                        help="gold_labels.csv'yi yaz (YALNIZCA dosya yoksa; var olan dosya ezilmez)")
    parser.add_argument("--labels-path", type=Path, default=config.LABELS_PATH, help=argparse.SUPPRESS)
    parser.add_argument("--no-ocr", action="store_true", help="Taranmış PDF / fotoğraf örneklerini üretme")
    parser.add_argument("--only-ocr", action="store_true", help="Yalnızca taranmış PDF / fotoğraf örneklerini üret")
    args = parser.parse_args(argv)
    config.setup_logging()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.only_ocr:
        for path in write_scanned_samples(args.out):
            print(f"Üretildi: {path}")
        return 0
    all_rows: list[dict[str, object]] = []
    write_labels = args.write_labels
    if write_labels and args.labels_path.exists():
        logger.warning("%s zaten var; elle gözden geçirilmiş etiketler korunuyor, yazılmayacak.", args.labels_path)
        write_labels = False
    for contract in CONTRACTS:
        path = args.out / contract["file"]
        if path.suffix == ".docx":
            write_docx(contract, path)
        else:
            write_pdf(contract, path)
        logger.info("Üretildi: %s", path)
        if write_labels:
            all_rows.extend(build_gold_rows(contract, path))
    if write_labels:
        write_gold_labels(all_rows, args.labels_path)
        positives = sum(1 for r in all_rows if any(r[c] for c in config.CATEGORIES))
        logger.info("%s yazıldı: %d satır (%d riskli madde).", args.labels_path.name, len(all_rows), positives)
    if not args.no_ocr:
        try:
            for path in write_scanned_samples(args.out):
                logger.info("Üretildi (OCR örneği): %s", path)
        except ImportError as exc:
            logger.warning("OCR örnekleri üretilemedi (eksik paket: %s). 'pip install -r requirements.txt'", exc)
    print(f"{len(CONTRACTS)} sözleşme '{args.out}' klasörüne yazıldı.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
