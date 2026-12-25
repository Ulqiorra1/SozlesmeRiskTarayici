# RAG doğru-not etiketleri (hit@1 / hit@3 için)

**Bu klasördeki şablon boştur.** Ölçüm aracı bu sütunları doldurmaz. Doldurulmuş dev etiketleri `rag_notlari.csv` dosyasındadır (62 satır); bu etiketler **Claude yardımıyla belirlenmiştir, bağımsız insan etiketi değildir**.

| Dosya | Ne |
|---|---|
| `rag_notlari_sablon.csv` | Dev'deki her gold riskli (madde, kategori) için bir satır. `dogru_not_idleri` ve `not` **boş** |
| `kb_notlari.csv` | Geçerli not kimlikleri (`not_id`), başlık, kaynak, kategoriler, varsa `applies_when` koşulu |

## Nasıl doldurulur
1. Şablonu `rag_notlari.csv` adıyla kopyalayın (şablonu bozmayın).
2. Her satırda `clause_text` sütununu okuyun ve bu maddeyi hukuken **en iyi açıklayan / dayanak olan** not(lar)ın `not_id`'sini `dogru_not_idleri` sütununa yazın. Birden çok doğru not olabilir: `;` ile ayırın (ör. `tbk_179_cezai_sart;tbk_27_kesin_hukumsuzluk`).
3. Emin değilseniz boş bırakın (o satır ölçüme girmez) ve `not` sütununa yazın.
4. **Sistemin getirdiği notlara bakmayın** (ne `evaluate` raporlarına ne de uygulamadaki "hukuki dayanak"a). Yoksa ölçüm kendi kendini doğrular.
5. Test kümesi için: `python -m src.evaluation.rag_eval template --set test` (test_set doldurulunca; yalnızca okur).

```bash
python -m src.evaluation.rag_eval measure --set dev --out data/results/rag_hit_dev
```

Etiket yoksa çıktı **"ölçülmedi"** yazar. Bilinmeyen `not_id` açık hata verir.
