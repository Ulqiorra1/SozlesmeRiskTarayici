# Skor: eşik altı bulgular ve skorun davranışı

Sözlük v1.4. Eşik (`config.CLAUSE_RISK_THRESHOLD`) = 25. **Kategori ve toplam skor yalnızca eşik ve üstü bulgulardan hesaplanır**; eşik altı bulgular “düşük puanlı eşleşme” olarak listede/raporda görünür, skora girmez. Formül değiştirilmedi. Sayıların hepsi gerçek tarama çıktısıdır; örnek sözleşmeler sentetik cümlelerden kurulmuştur.

## Eşik altı bulguların skordan çıkarılmasının etkisi (dev sözleşmeleri)

| Sözleşme | Riskli madde | Düşük puanlı eşleşme | Toplam (eski) | Toplam (yeni) | Seviye (eski → yeni) |
|---|---|---|---|---|---|
| abonelik_sozlesmesi_1.docx | 14 | 0 | 95.9 | 95.9 | kritik → kritik |
| abonelik_sozlesmesi_2.pdf | 1 | 3 | 32.0 | 32.0 | orta → orta |
| ek_dev_abonelik_sentetik.txt | 9 | 1 | 75.2 | 74.6 | kritik → yüksek **← seviye değişti** |
| ek_dev_is_sentetik.txt | 6 | 2 | 64.0 | 64.0 | yüksek → yüksek |
| ek_dev_kira_sentetik.txt | 6 | 2 | 80.0 | 80.0 | kritik → kritik |
| is_sozlesmesi_1.docx | 14 | 0 | 83.0 | 83.0 | kritik → kritik |
| is_sozlesmesi_2.pdf | 2 | 3 | 80.0 | 80.0 | kritik → kritik |
| kira_sozlesmesi_1.docx | 11 | 0 | 90.4 | 90.4 | kritik → kritik |
| kira_sozlesmesi_2.pdf | 3 | 3 | 72.0 | 72.0 | yüksek → yüksek |

**Seviyesi değişen sözleşme:** `ek_dev_abonelik_sentetik.txt` (75.2 kritik → 74.6 yüksek).

Kategori puanı değişenler (eski → yeni):

- `abonelik_sozlesmesi_2.pdf` · Sorumluluk Reddi / Sınırlama: 20.0 → 0.0
- `abonelik_sozlesmesi_2.pdf` · Gizlilik / Rekabet Yasağı: 21.9 → 0.0
- `ek_dev_abonelik_sentetik.txt` · Sorumluluk Reddi / Sınırlama: 84.8 → 81.8
- `ek_dev_is_sentetik.txt` · Tek Taraflı Fesih: 55.0 → 51.2
- `ek_dev_kira_sentetik.txt` · Tek Taraflı Fesih: 12.5 → 0.0
- `ek_dev_kira_sentetik.txt` · Otomatik Yenileme: 82.2 → 80.0
- `is_sozlesmesi_2.pdf` · Tek Taraflı Fesih: 41.2 → 37.5
- `kira_sozlesmesi_2.pdf` · Tek Taraflı Fesih: 28.4 → 25.0
- `kira_sozlesmesi_2.pdf` · Sorumluluk Reddi / Sınırlama: 43.0 → 40.0

## Skor örneği 1: riskli maddeler sabit, risksiz madde ekleniyor

Sabit riskli maddeler: A12, I11, A4 (fesih, cezai şart, sorumluluk reddi).

| Risksiz madde | Riskli madde | En yüksek madde puanı | Ağırlıklı ortalama | 0,8 × en yüksek | **Toplam** | Seviye | Toplamı belirleyen |
|---|---|---|---|---|---|---|---|
| 0 | 3 | 90.0 | 55.0 | 72.0 | **72.0** | yüksek | 0,8 × en yüksek madde (taban) |
| 3 | 3 | 90.0 | 55.0 | 72.0 | **72.0** | yüksek | 0,8 × en yüksek madde (taban) |
| 6 | 3 | 90.0 | 55.0 | 72.0 | **72.0** | yüksek | 0,8 × en yüksek madde (taban) |
| 12 | 3 | 90.0 | 55.0 | 72.0 | **72.0** | yüksek | 0,8 × en yüksek madde (taban) |
| 24 | 3 | 90.0 | 55.0 | 72.0 | **72.0** | yüksek | 0,8 × en yüksek madde (taban) |
| 48 | 3 | 90.0 | 55.0 | 72.0 | **72.0** | yüksek | 0,8 × en yüksek madde (taban) |

Gözlem: risksiz madde sayısı 0 → 48 olurken toplam skor 72.0 → 72.0 (**değişmedi**: formül sözleşme uzunluğuna değil, kategori puanlarına ve en yüksek madde puanına bakar; seyrelme yok).

## Skor örneği 2: aynı kategoriden riskli madde sayısı artıyor (hepsi cezai şart)

| Riskli madde (cezai şart) | Riskli madde | En yüksek madde puanı | Ağırlıklı ortalama | 0,8 × en yüksek | **Toplam** | Seviye | Toplamı belirleyen |
|---|---|---|---|---|---|---|---|
| 1 | 1 | 70.0 | 17.5 | 56.0 | **56.0** | yüksek | 0,8 × en yüksek madde (taban) |
| 2 | 2 | 70.0 | 19.2 | 56.0 | **56.0** | yüksek | 0,8 × en yüksek madde (taban) |
| 3 | 3 | 70.0 | 21.8 | 56.0 | **56.0** | yüksek | 0,8 × en yüksek madde (taban) |
| 4 | 4 | 100.0 | 25.0 | 80.0 | **80.0** | kritik | 0,8 × en yüksek madde (taban) |
| 5 | 5 | 100.0 | 25.0 | 80.0 | **80.0** | kritik | 0,8 × en yüksek madde (taban) |
| 6 | 6 | 100.0 | 25.0 | 80.0 | **80.0** | kritik | 0,8 × en yüksek madde (taban) |

Gözlem: 1 → 6 riskli maddede toplam 56.0 → 80.0. Toplamın ilk değiştiği nokta 4. madde: en yüksek madde puanı 100.0 olunca 0,8 × en yüksek terimi devreye giriyor. Aynı kategorideki ek maddeler kategori puanına yalnızca 0,15 katsayısıyla eklenir ve kategori ağırlığı (25) ile çarpılır; toplamı asıl oynatan en yüksek madde puanıdır.

## Skor örneği 3: farklı kategorilerden riskli madde ekleniyor

| Riskli madde (her biri farklı kategori) | Riskli madde | En yüksek madde puanı | Ağırlıklı ortalama | 0,8 × en yüksek | **Toplam** | Seviye | Toplamı belirleyen |
|---|---|---|---|---|---|---|---|
| 1 | 1 | 90.0 | 22.5 | 72.0 | **72.0** | yüksek | 0,8 × en yüksek madde (taban) |
| 2 | 2 | 90.0 | 40.0 | 72.0 | **72.0** | yüksek | 0,8 × en yüksek madde (taban) |
| 3 | 3 | 90.0 | 55.0 | 72.0 | **72.0** | yüksek | 0,8 × en yüksek madde (taban) |
| 4 | 4 | 90.0 | 67.0 | 72.0 | **72.0** | yüksek | 0,8 × en yüksek madde (taban) |
| 5 | 5 | 90.0 | 79.0 | 72.0 | **79.0** | kritik | ağırlıklı ortalama |

Gözlem: yeni bir kategorinin devreye girmesi ağırlıklı ortalamayı artırır; ortalama, en yüksek maddeden gelen tabanı aşana kadar toplam tabanda kalır.

## Hocanın gözlemi: 16 maddenin 7'si riskli

Gerçek çıktı: 16 madde, 7 riskli → toplam **86.5** (kritik). Toplam, madde sayısına değil kategori puanlarına ve en yüksek madde puanına bağlıdır; çok sayıda riskli madde farklı kategorilerdeyse hızla yükselir. (Hocanın 16 maddesi elimizde olmadığı için sayı birebir aynı değildir; hocanın denemesinde 7 riskli madde 80 / kritik vermişti.)
