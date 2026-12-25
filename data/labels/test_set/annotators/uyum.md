# Etiketleyiciler arası uyum

- 10 sözleşme, 178 madde. Sözleşme metinleri **yapay zekâ ile üretilmiştir**, gerçek sözleşme değildir. Test sözleşmelerini projeden ayrı bir sohbette Claude üretti.
- Etiketleyici 1 ve 2 **yapay zekâdır** (Etiketleyici 1 = ChatGPT, Etiketleyici 2 = Gemini). İkisine de aynı yönerge ve aynı istem verildi; sözlüğü ve sistem çıktısını görmediler.
- Uyum birimi: madde x kategori (178 x 5 = 890 karar). **Cohen kappa = 0.850**. İki yapay zekâ arasındaki uyumdur, insanlar arası uyum değildir.
- Ortak 36, yalnızca 1. 10, yalnızca 2. 2. Ayrışan 12 birimde kararı öğrenci verdi (8 riskli, 4 değil). Bu kararlar sistem çıktısı görülmeden verildi.

| Kategori | Etiketleyici 1 | Etiketleyici 2 | Kappa | Nihai |
|---|---|---|---|---|
| tek_tarafli_fesih | 12 | 10 | 0.903 | 11 |
| cezai_sart | 14 | 11 | 0.871 | 11 |
| otomatik_yenileme | 6 | 5 | 0.906 | 6 |
| sorumluluk_reddi | 9 | 8 | 0.815 | 10 |
| gizlilik_rekabet_yasagi | 5 | 4 | 0.658 | 6 |
| Toplam | 46 | 38 | 0.850 | 44 |
