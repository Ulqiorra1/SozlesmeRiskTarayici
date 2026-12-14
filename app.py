# app.py
"""Sözleşme Risk Tarayıcı — Streamlit web arayüzü (giriş noktası).

Çalıştırma:
    streamlit run app.py
"""
from __future__ import annotations

import glob
import html
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import config
from src.agents.explainer import load_explanations
from src.agents.orchestrator import Orchestrator
from src.compare import compare_results
from src.human.feedback import FINAL_DECISIONS, false_alarm_stats, save_feedback, save_final_decision
from src.models import KIND_LABELS, Finding, ScanResult
from src.report.html_report import CSS, highlight_clause, finding_spans, render_highlighted_text, render_html
from src.report.json_report import to_json
from src.tools.llm_client import LLMClient, get_llm_client
from src.tools.rag import KnowledgeBase
from src.workflow.reader import DocumentReadError
from src.workflow.cleaner import tr_upper
from src.workflow.scanner import RiskLexicon
from src.workflow.scorer import level_for, level_hint

config.setup_logging()


def _streamlit_version() -> tuple[int, int]:
    try:
        major, minor = st.__version__.split(".")[:2]
        return int(major), int(minor)
    except ValueError:
        return (1, 0)


# Yeni sürümlerde `use_container_width` kaldırıldı; eski sürümlerde `width="stretch"` yok.
STRETCH: dict = {"width": "stretch"} if _streamlit_version() >= (1, 50) else {"use_container_width": True}

st.set_page_config(page_title="Sözleşme Risk Tarayıcı", page_icon="⚖️", layout="wide")


# --------------------------------------------------------------------------
# Kaynaklar (bir kez yüklenir)
# --------------------------------------------------------------------------
@st.cache_resource(show_spinner="Risk sözlüğü yükleniyor…")
def get_lexicon() -> RiskLexicon:
    return RiskLexicon()


@st.cache_resource(show_spinner="Hukuk bilgi tabanı yükleniyor…")
def get_kb() -> KnowledgeBase:
    return KnowledgeBase()


@st.cache_resource(show_spinner=False)
def get_explanations() -> dict:
    return load_explanations()


@st.cache_resource(show_spinner="Yapay zekâ bağlantısı kontrol ediliyor…")
def get_llm() -> LLMClient:
    return get_llm_client()


def get_orchestrator(mode: str) -> Orchestrator:
    return Orchestrator(
        mode,
        lexicon=get_lexicon(),
        kb=get_kb() if mode != "regex" else None,
        llm=get_llm() if mode == "regex_rag_llm" else None,
        explanations=get_explanations(),
    )


# --------------------------------------------------------------------------
# Yardımcılar
# --------------------------------------------------------------------------
def disclaimer_box() -> None:
    st.warning(f"⚖️ {config.DISCLAIMER}")


def gauge(score: float, level: str) -> go.Figure:
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        number={"suffix": " / 100", "font": {"size": 40}},
        title={"text": f"Risk seviyesi: {tr_upper(level)}"},
        gauge={
            "axis": {"range": [0, 100]},
            "bar": {"color": "#1f2933", "thickness": 0.25},
            "steps": [
                {"range": [lo, hi + (1 if hi < 100 else 0)], "color": config.LEVEL_COLORS[name]}
                for lo, hi, name, _ in config.RISK_LEVELS
            ],
        },
    ))
    fig.update_layout(height=280, margin=dict(l=40, r=45, t=50, b=10))
    return fig


def category_bar(result: ScanResult) -> go.Figure:
    labels = [config.CATEGORY_LABELS[k] for k in config.CATEGORIES]
    values = [result.category_scores.get(k, 0.0) for k in config.CATEGORIES]
    colors = [config.LEVEL_COLORS[level_for(v)] for v in values]
    fig = go.Figure(go.Bar(x=values, y=labels, orientation="h", marker_color=colors,
                           text=[f"{v:.0f}" for v in values], textposition="outside"))
    fig.update_layout(height=280, xaxis=dict(range=[0, 110], title="Kategori puanı"),
                      margin=dict(l=10, r=20, t=30, b=10), title="Kategori bazlı skorlar")
    return fig


def run_scan(mode: str, file_bytes: bytes | None, file_name: str | None, text: str | None) -> None:
    progress = st.progress(0.0, text="Başlatılıyor…")

    def on_progress(step: str, ratio: float) -> None:
        progress.progress(min(1.0, ratio), text=step)

    try:
        with st.spinner("Sözleşme taranıyor…"):
            orch = get_orchestrator(mode)
            result = orch.scan(file_bytes, file_name=file_name, text=text, progress=on_progress)
    except DocumentReadError as exc:
        progress.empty()
        st.error(f"Belge okunamadı: {exc}")
        return
    except Exception as exc:  # noqa: BLE001
        progress.empty()
        st.error(f"Tarama sırasında beklenmeyen bir hata oluştu: {exc}")
        return
    st.session_state["result"] = result
    st.session_state["feedback_done"] = set()
    progress.progress(1.0, text="Tamamlandı")
    st.success(f"Tarama tamamlandı: {result.file_name} → {result.total_score:.1f} / 100 ({result.level}). "
               "Sonuçlar için **📊 Sonuç** sekmesine geçin.")


def render_finding(result: ScanResult, f: Finding, idx: int) -> None:
    emoji = config.LEVEL_EMOJI[f.severity]
    cat = config.CATEGORY_LABELS.get(f.category, f.category)
    with st.expander(f"{emoji} {f.clause.label} · {cat} · {f.clause_score:.0f} puan ({f.severity})"):
        bg = config.LEVEL_BG[f.severity]
        st.markdown(
            f'<div style="background:{bg};padding:10px;border-radius:8px;white-space:pre-wrap">'
            f"{highlight_clause(f.clause.text, finding_spans([f]))}</div>",
            unsafe_allow_html=True,
        )
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Çıkarılan değerler**")
            if f.extracted:
                for v in f.extracted:
                    st.markdown(f"- {KIND_LABELS.get(v.kind, v.kind)}: **{v.display()}**  \n  _“{v.raw}”_")
            else:
                st.caption("Yapılandırılmış değer bulunamadı.")
            st.markdown("**Eşleşen kurallar**")
            st.caption(", ".join(sorted({m.rule_id + (" (−)" if m.kind == "negative" else " (+)" if m.kind == "amplifier" else "")
                                         for m in f.matches})))
            b = f.score_breakdown
            st.caption(f"Puan: taban {b.get('base', 0):.2f} + artırıcı {b.get('amp', 0):.2f} + "
                       f"değer {b.get('ext', 0):.2f}, çarpan {b.get('neg', 1):.1f}")
        with c2:
            st.markdown("**Sade açıklama**")
            st.write(f.explanation)
            st.markdown("**Öneri**")
            st.write(f.suggestion)
        st.markdown("**Hukuki dayanak**")
        if f.legal_notes:
            for n in f.legal_notes:
                st.markdown(f"- **{n.source}** — {n.title}  \n  <small>{html.escape(n.text)}</small>",
                            unsafe_allow_html=True)
        else:
            st.caption("Bu modda hukuki dayanak getirilmedi (Yalnızca regex).")
        st.markdown("**Yapay zekâ ikinci görüşü**")
        if f.llm_opinion:
            op = f.llm_opinion
            st.markdown(f"{config.LEVEL_EMOJI[op.level]} Seviye: **{op.level}** · Riskli mi: "
                        f"**{'Evet' if op.is_risky else 'Hayır'}** · _{op.provider}_")
            st.write(op.explanation)
            if op.cited_sources:
                st.caption("Atıflar: " + ", ".join(op.cited_sources))
        else:
            st.caption("Yapay zekâ görüşü yok (LLM kapalı, bu mod LLM içermiyor veya madde puanı eşiğin altında).")
        if f.critic_warning:
            st.warning(f"Denetçi: {f.critic_warning}")

        key = f"{f.clause.id}_{f.category}"
        done: set = st.session_state.setdefault("feedback_done", set())
        if key in done:
            st.info("Geri bildiriminiz kaydedildi. Teşekkürler!")
        else:
            note = st.text_input("Not (isteğe bağlı)", key=f"note_{key}_{idx}")
            b1, b2 = st.columns(2)
            rule_ids = sorted({m.rule_id for m in f.positive_matches})
            if b1.button("✅ Doğru tespit", key=f"ok_{key}_{idx}"):
                save_feedback(result.file_name, f.clause.id, f.category, "kabul", note, rule_ids)
                f.user_feedback = "kabul"
                done.add(key)
                st.rerun()
            if b2.button("❌ Yanlış alarm", key=f"fa_{key}_{idx}"):
                save_feedback(result.file_name, f.clause.id, f.category, "yanlis_alarm", note, rule_ids)
                f.user_feedback = "yanlis_alarm"
                done.add(key)
                st.rerun()


# --------------------------------------------------------------------------
# Kenar çubuğu
# --------------------------------------------------------------------------
with st.sidebar:
    st.title("⚖️ Sözleşme Risk Tarayıcı")
    mode_label = st.radio(
        "Çalışma modu",
        [config.MODE_LABELS[m] for m in config.MODES],
        index=2,
        help="Skor her modda aynıdır; modlar yalnızca açıklama ve hukuki dayanak katmanlarını değiştirir.",
    )
    mode = {v: k for k, v in config.MODE_LABELS.items()}[mode_label]
    st.markdown("---")
    st.subheader("Yapay zekâ (LLM) durumu")
    llm = get_llm()
    if llm.is_available():
        st.markdown(f"🟢 Bağlı: **{llm.display_name}**")
        if llm.name == "openai":
            st.error("Dikkat: OpenAI-uyumlu sağlayıcı seçili. Metniniz harici bir API'ye gönderilecek.")
    else:
        st.markdown("🔴 Bağlı değil")
        st.caption(getattr(llm, "status_message", "") or "Hazır açıklama metinleri kullanılacak.")
    if st.button("🔄 Bağlantıyı yeniden dene"):
        get_llm.clear()
        st.rerun()
    st.markdown("---")
    st.caption(config.DISCLAIMER)

tab_scan, tab_result, tab_compare, tab_eval, tab_about = st.tabs(
    ["📄 Tara", "📊 Sonuç", "⚖️ Karşılaştır", "🧪 Değerlendirme", "ℹ️ Hakkında"]
)

# --------------------------------------------------------------------------
# 1) Tara
# --------------------------------------------------------------------------
with tab_scan:
    st.header("Sözleşme tara")
    disclaimer_box()
    source = st.radio("Girdi kaynağı", ["Dosya yükle", "Örnek sözleşme seç", "Metin yapıştır"], horizontal=True)
    file_bytes: bytes | None = None
    file_name: str | None = None
    text: str | None = None
    if source == "Dosya yükle":
        up = st.file_uploader("PDF, Word (DOCX) veya TXT dosyası", type=["pdf", "docx", "txt"])
        if up is not None:
            file_bytes, file_name = up.getvalue(), up.name
    elif source == "Örnek sözleşme seç":
        samples = sorted(p.name for p in config.CONTRACTS_DIR.glob("*") if p.suffix.lower() in config.SUPPORTED_EXTENSIONS)
        if not samples:
            st.info("Örnek sözleşme yok. Önce `python scripts/generate_sample_contracts.py` komutunu çalıştırın.")
        else:
            choice = st.selectbox("Örnek sözleşme", samples)
            file_name = choice
            file_bytes = (config.CONTRACTS_DIR / choice).read_bytes()
    else:
        text = st.text_area("Sözleşme metni", height=260, placeholder="Sözleşme metnini buraya yapıştırın…") or None
        file_name = "yapistirilan_metin.txt"
    if mode == "regex_rag_llm" and llm.name == "openai" and llm.is_available():
        st.error("Metniniz harici bir API'ye (OpenAI-uyumlu) gönderilecek.")
    ready = bool(file_bytes) or bool(text and text.strip())
    if st.button("🔍 Taramayı Başlat", type="primary", disabled=not ready):
        run_scan(mode, file_bytes if text is None else None, file_name, text)

# --------------------------------------------------------------------------
# 2) Sonuç
# --------------------------------------------------------------------------
with tab_result:
    result: ScanResult | None = st.session_state.get("result")
    if result is None:
        st.info("Henüz tarama yapılmadı. **📄 Tara** sekmesinden bir sözleşme tarayın.")
    else:
        st.header(f"Sonuç: {result.file_name}")
        risky = result.risky_findings
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Risk skoru", f"{result.total_score:.1f} / 100")
        m2.metric("Seviye", f"{config.LEVEL_EMOJI[result.level]} {tr_upper(result.level)}", level_hint(result.level))
        m3.metric("Riskli madde", len({f.clause.id for f in risky}), f"{len(result.clauses)} maddeden")
        m4.metric("Süre", f"{result.elapsed_seconds:.2f} sn", config.MODE_LABELS[result.mode])
        st.caption(f"Sözleşme türü (tahmini): **{result.contract_type}** · LLM sorgusu: {result.llm_calls}")
        g1, g2 = st.columns(2)
        g1.plotly_chart(gauge(result.total_score, result.level), **STRETCH)
        g2.plotly_chart(category_bar(result), **STRETCH)

        for w in result.warnings:
            (st.warning if w.startswith(("⚠", "⚖", "❓")) else st.info)(w)

        with st.expander("🧮 Skor nasıl hesaplandı?"):
            st.code(result.score_explanation, language=None)

        st.subheader("Bulgular")
        f1, f2, f3 = st.columns([2, 3, 1])
        levels = f1.multiselect("Seviye", config.LEVEL_NAMES, default=["orta", "yüksek", "kritik"])
        cats = f2.multiselect("Kategori", config.CATEGORIES, default=config.CATEGORIES,
                              format_func=lambda k: config.CATEGORY_LABELS[k])
        show_all = f3.checkbox("Eşik altını da göster", value=False)
        shown = [f for f in result.findings if f.severity in levels and f.category in cats
                 and (show_all or f.clause_score >= config.CLAUSE_RISK_THRESHOLD)]
        if not shown:
            st.info("Seçili filtrelere uyan bulgu yok.")
        for i, f in enumerate(shown):
            render_finding(result, f, i)

        st.subheader("Tam metin (vurgulu)")
        with st.expander("Sözleşmenin tamamını göster", expanded=False):
            st.markdown(f"<style>{CSS}</style><div class='fulltext'>{render_highlighted_text(result)}</div>",
                        unsafe_allow_html=True)

        st.subheader("Nihai karar (sizde)")
        st.caption("Sistem karar vermez; yalnızca riskleri gösterir. Yüksek ve kritik maddeleri gözden geçirdikten sonra kararınızı kaydedebilirsiniz.")
        dcol1, dcol2 = st.columns([2, 3])
        decision = dcol1.selectbox("Kararınız", FINAL_DECISIONS, index=3)
        dnote = dcol2.text_input("Not", key="final_note")
        if st.button("Kararı kaydet"):
            save_final_decision(result.file_name, decision, result.total_score, result.level, dnote)
            st.success("Kararınız kaydedildi.")

        st.subheader("Rapor indir")
        d1, d2 = st.columns(2)
        stem = Path(result.file_name).stem
        d1.download_button("📥 HTML raporu indir", render_html(result).encode("utf-8"),
                           file_name=f"{stem}_rapor.html", mime="text/html")
        d2.download_button("📥 JSON indir", to_json(result).encode("utf-8"),
                           file_name=f"{stem}_sonuc.json", mime="application/json")
        with st.expander("🕵️ Ajan izi"):
            st.dataframe(pd.DataFrame(result.trace), **STRETCH)
        disclaimer_box()

# --------------------------------------------------------------------------
# 3) Karşılaştır
# --------------------------------------------------------------------------
with tab_compare:
    st.header("İki sözleşmeyi karşılaştır")
    st.caption("Karşılaştırma kural tabanlı skorla yapılır (LLM kullanılmaz).")
    ca, cb = st.columns(2)
    fa = ca.file_uploader("Sözleşme A", type=["pdf", "docx", "txt"], key="cmp_a")
    fb = cb.file_uploader("Sözleşme B", type=["pdf", "docx", "txt"], key="cmp_b")
    if st.button("Karşılaştır", disabled=not (fa and fb)):
        try:
            orch = get_orchestrator("regex_rag")
            ra = orch.scan(fa.getvalue(), file_name=fa.name)
            rb = orch.scan(fb.getvalue(), file_name=fb.name)
            st.session_state["comparison"] = compare_results(ra, rb)
        except DocumentReadError as exc:
            st.error(f"Belge okunamadı: {exc}")
    cmp = st.session_state.get("comparison")
    if cmp:
        x1, x2, x3 = st.columns(3)
        x1.metric(f"A: {cmp.name_a}", f"{cmp.score_a:.1f}", cmp.level_a, delta_color="off")
        x2.metric(f"B: {cmp.name_b}", f"{cmp.score_b:.1f}", cmp.level_b, delta_color="off")
        x3.metric("Fark (B − A)", f"{cmp.score_diff:+.1f}")
        st.success(cmp.summary)
        df = pd.DataFrame(cmp.category_rows).drop(columns=["key"])
        st.dataframe(df, **STRETCH, hide_index=True)
        fig = go.Figure([
            go.Bar(name=f"A: {cmp.name_a}", x=df["Kategori"], y=df["A"]),
            go.Bar(name=f"B: {cmp.name_b}", x=df["Kategori"], y=df["B"]),
        ])
        fig.update_layout(barmode="group", yaxis=dict(range=[0, 100], title="Kategori puanı"), height=360)
        st.plotly_chart(fig, **STRETCH)
        st.markdown(f"**Yalnızca A'da riskli:** {', '.join(cmp.only_in_a) or '—'}  \n"
                    f"**Yalnızca B'de riskli:** {', '.join(cmp.only_in_b) or '—'}")

# --------------------------------------------------------------------------
# 4) Değerlendirme
# --------------------------------------------------------------------------
with tab_eval:
    st.header("Karşılaştırmalı değerlendirme (P / R / F1)")
    st.caption("Üç yapı elle etiketlenmiş maddeler üzerinde karşılaştırılır. Regex + RAG ve Regex + RAG + LLM "
               "yapılarındaki ayarlamalar yalnızca değerlendirme tahminidir; kullanıcıya gösterilen skor değişmez.")
    if st.button("▶️ Değerlendirmeyi şimdi çalıştır"):
        from src.evaluation.evaluate import run_evaluation

        with st.spinner("Üç yapı tüm örnek sözleşmelerde çalıştırılıyor…"):
            try:
                run_evaluation(llm=get_llm())
                st.success("Değerlendirme tamamlandı.")
            except FileNotFoundError as exc:
                st.error(f"Gerekli dosya bulunamadı: {exc}. Önce örnek veriyi üretin.")
    files = sorted(f for f in glob.glob(str(config.RESULTS_DIR / "evaluation_*.csv")) if "detail" not in f)
    if not files:
        st.info("Henüz değerlendirme sonucu yok. Yukarıdaki butonla çalıştırabilirsiniz.")
    else:
        latest = files[-1]
        st.caption(f"Son sonuç dosyası: `{Path(latest).name}`")
        df = pd.read_csv(latest)
        st.dataframe(df.drop(columns=["mode"]), **STRETCH, hide_index=True)
        metrics = ["Precision", "Recall", "F1 (mikro)", "F1 (makro)"]
        fig = go.Figure([go.Bar(name=row["Yapı"], x=metrics, y=[row[m] for m in metrics]) for _, row in df.iterrows()])
        fig.update_layout(barmode="group", yaxis=dict(range=[0, 1]), height=380, title="3 yapı × P / R / F1")
        st.plotly_chart(fig, **STRETCH)
        detail = latest.replace("evaluation_", "evaluation_detail_")
        if Path(detail).exists():
            with st.expander("Kategori bazlı sonuçlar"):
                st.dataframe(pd.read_csv(detail), **STRETCH, hide_index=True)
    stats = false_alarm_stats()
    if stats:
        with st.expander("Kullanıcı geri bildirimleri: kural bazında yanlış alarm istatistiği"):
            st.caption("Bu istatistik ileride kural ağırlıklarını elle ayarlamak için kullanılabilir; sistem ağırlıkları otomatik değiştirmez.")
            st.dataframe(pd.DataFrame(stats).T, **STRETCH)

# --------------------------------------------------------------------------
# 5) Hakkında
# --------------------------------------------------------------------------
with tab_about:
    st.header("Hakkında")
    disclaimer_box()
    st.markdown("""
**Sözleşme Risk Tarayıcı**, PDF/Word sözleşmelerde riskli olabilecek maddeleri (tek taraflı fesih, cezai şart,
otomatik yenileme, sorumluluk reddi/sınırlama, gizlilik/rekabet yasağı) tespit eden, hukuki dayanakla ilişkilendiren,
sade Türkçe ile açıklayan ve 0–100 risk skoru üreten bir dönem projesi prototipidir. **Nihai karar kullanıcıya aittir.**

### Mimari (5 katman)
1. **Workflow katmanı** (kural tabanlı, önce çalışır, skoru üretir): dosya okuma → temizleme ve bölme → kategori taraması (regex) → tutar/süre/tarih çıkarımı → risk skoru.
2. **Agent katmanı** (skoru değiştirmez): Araştırmacı (RAG) → Açıklayıcı (LLM) → Denetçi (Critic), Orkestratör tarafından sırayla çalıştırılır.
3. **İnsan katmanı**: imzalama/müzakere kararı, yüksek riskli maddelerin gözden geçirilmesi, avukata danışma uyarısı, doğru tespit / yanlış alarm geri bildirimi.
4. **Araç/Model katmanı**: pdfplumber / PyPDF2 / python-docx, `re`, TF-IDF (scikit-learn), Ollama (yerel) veya OpenAI-uyumlu API, Streamlit.
5. **Veri katmanı**: örnek sözleşmeler, risk sözlüğü, hukuk bilgi tabanı, açıklama metinleri, sonuçlar.

### Skor formülü
- Madde puanı = 100 × min(1, taban + artırıcı + değer bonusu) × negatif çarpan
  - taban = min(1, Σ kural ağırlığı / 2), artırıcı ≤ 0,5, değer bonusu ≤ 0,3, negatif çarpan 0,5 veya 1
- Kategori puanı = en yüksek madde puanı + 0,15 × diğer madde puanları (≤ 100)
- Toplam = Σ (kategori ağırlığı / 100 × kategori puanı); ağırlıklar: fesih 25, cezai şart 25, sorumluluk 20, yenileme 15, gizlilik/rekabet 15
- Seviyeler: Düşük 0–24 · Orta 25–49 · Yüksek 50–74 · Kritik 75–100
""")
    st.subheader("Tasarım kararları ve dayandığı çalışmalar")
    st.table(pd.DataFrame([
        ["Kural tabanlı, deterministik skor (LLM skoru belirlemez)", "Liu vd., 2025 (ContractEval)"],
        ["Hibrit / TF-IDF getirme (karakter + kelime n-gram)", "Kalra vd., 2025; Pipitone & Houir Alami, 2024"],
        ["Hukuki dayanak / atıf gösterimi", "Kalra vd., 2025; Raptopoulos vd., 2025"],
        ["Denetçi (Critic) ajan ve tutarlılık kontrolü", "Wong vd., 2023; Raptopoulos vd., 2025"],
        ["Çok ajanlı orkestrasyon", "Raptopoulos vd., 2025 (PAKTON)"],
        ["Madde düzeyi değerlendirme, P / R / F1", "Lippi vd., 2019; Lagioia vd., 2022"],
        ["Madde kategorileri", "Hendrycks vd., 2021 (CUAD); Lippi vd., 2019 (CLAUDETTE); Wang vd., 2025 (ACORD)"],
        ["Yerel LLM ve gizlilik, fine-tuning yok", "Liu vd., 2025; Juttu vd., 2025"],
        ["Risk/sorumluluk analizi için NLP + kural yaklaşımı", "Dikmen vd., 2025; Topollai vd., 2025"],
    ], columns=["Tasarım kararı", "Dayanak"]))
    st.subheader("Sınırlılıklar")
    st.markdown("""
- Taranmış (görüntü) PDF'ler için OCR desteklenmez.
- Türkçe kural seti sınırlıdır; farklı ifade biçimleri kaçırılabilir veya yanlış alarm üretebilir.
- Etiketli değerlendirme verisi küçüktür ve proje ekibince gözden geçirilmelidir.
- LLM halüsinasyon riski vardır; Denetçi ajan bunu kısmen azaltır.
- **Hukuki tavsiye değildir.**
""")
    st.subheader("Kaynakça")
    st.markdown("""
- Chalkidis vd. (2022). LexGLUE: A benchmark dataset for legal language understanding in English. ACL 2022.
- Dikmen, Eken, Erol & Birgonul (2025). Automated construction contract analysis for risk and responsibility assessment using NLP and ML. *Computers in Industry, 166*, 104251.
- Hendrycks, Burns, Chen & Ball (2021). CUAD: An expert-annotated NLP dataset for legal contract review. NeurIPS 2021 Datasets & Benchmarks.
- Juttu vd. (2025). Text to Trust: Evaluating fine-tuning and LoRA trade-offs in language models for unfair terms of service detection. arXiv:2510.22531.
- Kalra vd. (2025). HyPA-RAG: A hybrid parameter adaptive retrieval-augmented generation system for AI legal and policy applications. NAACL 2025 Industry Track.
- Koreeda & Manning (2021). ContractNLI: A dataset for document-level natural language inference for contracts. Findings of EMNLP 2021.
- Lagioia, Jabłonowska, Liepina & Drazewski (2022). AI in search of unfairness in consumer contracts: The terms of service landscape. *Journal of Consumer Policy, 45*, 481–536.
- Lippi vd. (2019). CLAUDETTE: An automated detector of potentially unfair clauses in online terms of service. *Artificial Intelligence and Law*.
- Liu, Li, Ma, Zhao & Du (2025). ContractEval: Benchmarking LLMs for clause-level legal risk identification in commercial contracts. NLLP 2025.
- Pipitone & Houir Alami (2024). LegalBench-RAG: A benchmark for retrieval-augmented generation in the legal domain. arXiv:2408.10343.
- Raptopoulos, Filandrianos, Lymperaiou & Stamou (2025). PAKTON: A multi-agent framework for question answering in long legal agreements. EMNLP 2025.
- Topollai vd. (2025). Streamlining industrial contract management with retrieval-augmented LLMs. arXiv:2511.14671.
- Uğur vd. (2026). Mecellem models: Turkish models trained from scratch and continually pre-trained for the legal domain. arXiv:2601.16018.
- Wang vd. (2025). ACORD: An expert-annotated dataset for legal contract clause retrieval. arXiv:2501.06582.
- Wong, Zheng, Su & Tang (2023). Construction contract risk identification based on knowledge-augmented language model. arXiv:2309.12626.
""")
