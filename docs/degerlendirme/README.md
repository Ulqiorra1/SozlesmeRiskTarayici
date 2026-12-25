# Değerlendirme kayıtları

Hoca değerlendirmesi sonrası düzeltmelerin **önce/sonra** kıyası için dondurulmuş kayıtlar. `data/results/` git'e girmediği için burada tutulur.

| Dosya | Ne |
|---|---|
| `00_dev_baslangic_6_sozlesme.md/.json` | Düzeltmelerden önceki dev sonucu (6 sentetik sözleşme, 138 birim), commit `8b181fc` durumu |
| `risk_lexicon_v1.1_baslangic.json` | O sonucu üreten risk sözlüğü (v1.1). "Önce" ölçümleri bu dosyayla tekrarlanır |

Bu kayıtlar sentetik dev kümesine aittir; genellenebilir başarı ölçüsü değildir.

## Ek sentetik dev örnekleri (hoca değerlendirmesi sonrası)

| Dosya | Ne |
|---|---|
| `data/labels/ek_dev_kaynak.csv` | 38 cümlenin etiketlerinin **tek kaynağı** (id, cümle, kategori, tür, gerekçe) |
| `data/contracts/ek_dev_{kira,is,abonelik}_sentetik.txt` | Bu cümlelerden `scripts/ek_dev_uret.py` ile üretilen 3 sentetik sözleşme |
| `data/labels/gold_labels.csv` | Eski 138 satır bayt bayt aynı; sonuna 41 satır eklendi |
| `01_once_genisletilmis_dev.md/.json` | **Önce** ölçümü: eski sözlük (v1.1), genişlemiş dev (179 birim). Sözlük bu commit'te değişmedi |

Tür kodları: **H** hocanın belgesindeki cümle · **Y** benzer yeni örnek · **Z** zor negatif · **K** karşı kanıt sınaması (riskli ama “karşılıklı / ödemeden / bedel alınmaz” gibi sözcük içerir) · **C** kontrol.

> **Sentetiktir ve bağımsız değildir.** Cümleleri ve ilk etiketleri yapay zekâ önerdi; öğrenci gözden geçirip onayladı. Bağımsız etiketleme değildir. Etiketler sözlük değişmeden önce donduruldu; sonuca bakılarak değiştirilmedi. Sözlük bu örneklere bakılarak geliştirileceği için sonuçlar iyimser olur ve genellenemez.

## Sözlük düzeltmeleri: ara ve son ölçüm

| Dosya | Ne |
|---|---|
| `02_ara_1b_yeni_kaliplar.md/.json` | Ara ölçüm: yalnızca yeni **pozitif** kalıplar (sözlük v1.2) |
| `03_onceki_sonra_son.md/.json` | **Son** önce/sonra: v1.1 → v1.4, eski 6 sözleşme / ek sentetik / genişlemiş dev ayrı satırlar; A için eşik duyarlılığı; hocanın 5 örneğinin cümle bazlı durumu; hâlâ yanlış çıkanlar |

Yeniden üretmek: `python -m src.evaluation.onceki_sonra --old docs/degerlendirme/risk_lexicon_v1.1_baslangic.json --old-tau 0.0 --out docs/degerlendirme/03_onceki_sonra_son`

## C yapısı (LLM) dev ölçümü

| Dosya | Ne |
|---|---|
| `06_c_deneme.md`, `06_c_deneme_ham.txt` | 3 maddelik ön deneme, ham çıktı ve açıklama sınırlılıkları |
| `07_c_dev_olcum.md/.json` | A / B / C dev tablosu (eski 6, ek sentetik, tüm dev), McNemar, LLM'in sildiği/eklediği; model digest ve ayarlar |
| `07_c_dev_yanitlar.jsonl` | Ölçümdeki tüm ham LLM cevapları (süre ve durumla) |
| `08_insan_degerlendirme_25.csv` | Tohum 42 ile seçilen 25 açıklama; `dogru_mu`, `nota_dayaniyor_mu`, `uydurma_madde_no_var_mi` sütunları insan doldurur. **Doldurulmadı**, boş bırakıldı |
| `08_yapay_zeka_destekli_degerlendirme_25.csv/.md` | Aynı 25 açıklamanın yapay zekâ destekli değerlendirmesi (kararlar Claude Opus 5.6, öğrenci onayladı); bağımsız insan değerlendirmesi değildir. Rapor: `python -m src.evaluation.yz_degerlendirme` |

Yeniden üretmek: `python -m src.evaluation.c_olcum` (kayıtlı cevapları `data/results/c_olcum/` altından sürdürür; baştan ölçmek için o dosyayı silin).

## Test kümesi ölçümü

| Dosya | Ne |
|---|---|
| `10_test_olcum.md/.json` | 10 sentetik sözleşmede A / B / C: aralıklar, McNemar, kategori, dev–test farkı, LLM'in ekledikleri, yanlış alarm ve kaçanların tam listesi |
| `10_test_yanitlar.jsonl` | Test ölçümündeki ham LLM cevapları |

Sözleşmeler sentetik, etiketler yapay zekâ desteklidir; gerçek sözleşmelere genellenemez. Yeniden üretmek: `python cli.py evaluate --set test --llm-checkpoint data/results/c_olcum/test_yanitlar.jsonl --update-readme`, ardından `python -m src.evaluation.test_olcum`.

## RAG getirme kalitesi

| Dosya | Ne |
|---|---|
| `09_rag_hit_dev.md/.json` | hit@1 / hit@3; doğru not etiketleri Claude yardımıyla belirlendi, bağımsız insan etiketi değildir (`data/labels/rag_labels/rag_notlari.csv`); "tek / çok notlu" = bir maddeye yazılan doğru not sayısı |
