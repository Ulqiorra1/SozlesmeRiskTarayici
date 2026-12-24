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
from src.report.html_report import highlight_clause, finding_spans, render_highlighted_text, render_html
from src.report.json_report import to_json
from src.tools.llm_client import LLMClient, get_llm_client
from src.tools.rag import KnowledgeBase
from src.utils import badge_html, md_escape, norm
from src.workflow.reader import DocumentReadError
from src.workflow.cleaner import tr_upper
from src.workflow.ocr import is_ocr_available, ocr_status_message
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
# Plotly grafikleri: Streamlit teması yerine kendi koyu şablonumuz (plotly_dark) kullanılsın.
PLOT: dict = {**STRETCH, "theme": None}

st.set_page_config(page_title="Sözleşme Risk Tarayıcı", page_icon="⚖️", layout="wide")

# --------------------------------------------------------------------------
# Sayfalar: anahtar → (ikon, başlık, bir satırlık açıklama)
# --------------------------------------------------------------------------
PAGES: dict[str, tuple[str, str, str]] = {
    "home": ("🏠", "Ana Sayfa", "Menü ve genel durum."),
    "scan": ("📄", "Sözleşme Tara", "PDF, Word, fotoğraf veya metin yükleyip riskli maddeleri bulun."),
    "result": ("📊", "Son Sonuç", "Son taramanın skoru, bulguları ve raporu."),
    "compare": ("⚖️", "İki Sözleşmeyi Karşılaştır", "İki sözleşmenin risklerini yan yana görün."),
    "eval": ("🧪", "Değerlendirme", "Üç yapının Precision / Recall / F1 karşılaştırması."),
    "about": ("ℹ️", "Hakkında", "Mimari, skor formülü, sınırlılıklar ve kaynakça."),
}
st.session_state.setdefault("page", "home")


def go_to(page: str) -> None:
    """Buton geri çağrısı: aktif sayfayı değiştirir (yeniden çalıştırmada uygulanır)."""
    st.session_state["page"] = page


def page_title(key: str) -> str:
    icon, title, _ = PAGES[key]
    return f"{icon} {title}"


# --------------------------------------------------------------------------
# Koyu tema CSS'i (renkler config.py'den gelir)
# --------------------------------------------------------------------------
def _level_css() -> str:
    rules = []
    for name in config.LEVEL_NAMES:
        rules.append(
            f".clause-box.lv-{config.LEVEL_NAMES.index(name)}{{background:{config.LEVEL_BG[name]};"
            f"border-left:4px solid {config.LEVEL_COLORS[name]}}}"
        )
    return "\n".join(rules)


APP_CSS = f"""
<style>
/* İçeriğin sabit uyarının altında kalmaması için alt boşluk */
.block-container, [data-testid="stMainBlockContainer"] {{ padding-bottom: 3rem; }}

/* Sağ alttaki tek hukuki uyarı */
.legal-note {{
  position: fixed; right: 16px; bottom: 10px; font-size: 11px; color: #888;
  z-index: 999; pointer-events: none;
  background: rgba(0,0,0,.85); padding: 1px 6px; border-radius: 6px;
}}

/* Ana sayfa başlığı */
.hero {{ padding: 8px 0 4px; }}
.hero h1 {{ font-size: 2.8rem; font-weight: 800; margin: 0; color: {config.THEME_TEXT}; }}
.hero p {{ font-size: 1.15rem; color: #b5b5b5; margin: 6px 0 0; }}

/* Durum satırı */
.status-row {{
  display: flex; flex-wrap: wrap; gap: 18px; align-items: center; font-size: 13px; color: #b5b5b5;
  background: {config.THEME_CARD_BG}; border: 1px solid {config.THEME_BORDER}; border-radius: 12px;
  padding: 8px 14px; margin: 14px 0 22px;
}}
.status-row b {{ color: {config.THEME_TEXT}; }}
.dot {{ display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 6px; vertical-align: middle; }}
.dot.ok {{ background: #43a047; box-shadow: 0 0 6px #43a047; }}
.dot.off {{ background: #e53935; box-shadow: 0 0 6px #e53935; }}

/* Menü kartları */
.menu-card {{
  background: {config.THEME_CARD_BG}; border: 1px solid {config.THEME_BORDER}; border-radius: 12px;
  padding: 18px 16px; min-height: 200px; margin-bottom: 8px;
}}
.menu-card .icon {{ font-size: 2rem; line-height: 1; }}
.menu-card .title {{ font-weight: 700; font-size: 1.02rem; margin-top: 10px; color: {config.THEME_TEXT}; }}
.menu-card .desc {{ font-size: 0.85rem; color: #9a9a9a; margin-top: 6px; }}

/* Bulgu madde kutusu ve tam metin vurguları */
.clause-box {{ padding: 10px 12px; border-radius: 12px; white-space: pre-wrap; color: #fafafa; }}
{_level_css()}
.fulltext {{ white-space: pre-wrap; font-size: 14px; color: {config.THEME_TEXT}; }}
.cl {{ border-radius: 4px; padding: 1px 0; color: #fafafa; }}
.m {{ font-weight: 700; text-decoration: underline; text-decoration-thickness: 2px; }}
.badge {{ display: inline-block; padding: 2px 10px; border-radius: 999px; color: #111; font-weight: 700; font-size: 12px; }}
.legend span {{ display: inline-block; margin-right: 12px; font-size: 13px; }}
.legend i {{ display: inline-block; width: 14px; height: 14px; border-radius: 3px; vertical-align: middle; margin-right: 4px; }}

/* Streamlit bileşenlerini kart görünümüne uyarla */
[data-testid="stMetric"] {{
  background: {config.THEME_CARD_BG}; border: 1px solid {config.THEME_BORDER}; border-radius: 12px; padding: 12px 16px;
}}
[data-testid="stExpander"] details {{
  background: {config.THEME_CARD_BG}; border: 1px solid {config.THEME_BORDER}; border-radius: 12px;
}}
[data-testid="stSidebar"] {{ border-right: 1px solid {config.THEME_BORDER}; }}
</style>
"""
st.markdown(APP_CSS, unsafe_allow_html=True)
# Her sayfada görünen tek hukuki uyarı (sağ alt köşe)
st.markdown(f'<div class="legal-note">{html.escape(config.DISCLAIMER)}</div>', unsafe_allow_html=True)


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


@st.cache_resource(show_spinner="OCR (Tesseract) kontrol ediliyor…")
def get_ocr_status() -> tuple[bool, str]:
    """(OCR hazır mı, açıklama) — Tesseract ve Türkçe dil paketi kontrolü."""
    ok = is_ocr_available(refresh=True)
    return ok, ocr_status_message()


def get_orchestrator(mode: str, perspective: str = config.DEFAULT_PERSPECTIVE,
                     allow_external_llm: bool = False) -> Orchestrator:
    return Orchestrator(
        mode,
        perspective=perspective,
        allow_external_llm=allow_external_llm,
        lexicon=get_lexicon(),
        kb=get_kb() if mode != "regex" else None,
        llm=get_llm() if mode == "regex_rag_llm" else None,
        explanations=get_explanations(),
    )


# --------------------------------------------------------------------------
# Yardımcılar
# --------------------------------------------------------------------------
def dark_layout(fig: go.Figure, **kwargs) -> go.Figure:
    """Plotly grafiğini koyu temaya uyarlar (şeffaf zemin, siyah sayfa üzerinde)."""
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=config.THEME_TEXT),
        **kwargs,
    )
    return fig


def gauge(score: float, level: str) -> go.Figure:
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        number={"suffix": " / 100", "font": {"size": 40, "color": config.THEME_TEXT}},
        title={"text": f"Risk seviyesi: {tr_upper(level)}"},
        gauge={
            "axis": {"range": [0, 100], "tickcolor": config.THEME_MUTED},
            "bar": {"color": config.THEME_TEXT, "thickness": 0.25},
            "bgcolor": config.THEME_CARD_BG,
            "bordercolor": config.THEME_BORDER,
            "steps": [
                {"range": [lo, hi + (1 if hi < 100 else 0)], "color": config.LEVEL_BG_SOLID[name]}
                for lo, hi, name, _ in config.RISK_LEVELS
            ],
        },
    ))
    return dark_layout(fig, height=280, margin=dict(l=40, r=45, t=50, b=10))


def category_bar(result: ScanResult) -> go.Figure:
    labels = [config.CATEGORY_LABELS[k] for k in config.CATEGORIES]
    values = [result.category_scores.get(k, 0.0) for k in config.CATEGORIES]
    colors = [config.LEVEL_COLORS[level_for(v)] for v in values]
    fig = go.Figure(go.Bar(x=values, y=labels, orientation="h", marker_color=colors,
                           text=[f"{v:.0f}" for v in values], textposition="outside"))
    return dark_layout(fig, height=280, xaxis=dict(range=[0, 110], title="Kategori puanı", gridcolor=config.THEME_BORDER),
                       margin=dict(l=10, r=20, t=30, b=10), title="Kategori bazlı skorlar")


def back_home() -> None:
    st.button("← Ana Sayfa", key=f"back_{st.session_state['page']}", on_click=go_to, args=("home",))


def llm_status(llm: LLMClient) -> tuple[bool, str, str]:
    """(bağlı mı, sağlayıcı adı, model adı) döndürür."""
    provider = "OpenAI-uyumlu API" if config.LLM_PROVIDER == "openai" else "Ollama"
    fallback = config.OPENAI_MODEL if config.LLM_PROVIDER == "openai" else config.OLLAMA_MODEL
    model = getattr(llm, "model", None) or fallback
    return llm.is_available(), provider, model


def run_scan(mode: str, file_bytes: bytes | list[tuple[str, bytes]] | None, file_name: str | None,
             text: str | None, allow_external_llm: bool = False) -> None:
    """Taramayı çalıştırır. `file_bytes` birden fazla fotoğraf için (ad, bayt) listesi olabilir."""
    progress = st.progress(0.0, text="Başlatılıyor…")

    def on_progress(step: str, ratio: float) -> None:
        progress.progress(min(1.0, ratio), text=step)

    try:
        with st.spinner("Sözleşme taranıyor…"):
            orch = get_orchestrator(mode, perspective, allow_external_llm)
            result = orch.scan(file_bytes, file_name=file_name, text=text, progress=on_progress)
    except DocumentReadError as exc:
        progress.empty()
        st.error(f"Belge okunamadı: {md_escape(exc)}")
        return
    except Exception as exc:  # noqa: BLE001
        progress.empty()
        st.error(f"Tarama sırasında beklenmeyen bir hata oluştu: {md_escape(exc)}")
        return
    st.session_state["result"] = result
    st.session_state["feedback_done"] = set()
    progress.progress(1.0, text="Tamamlandı")
    st.success(f"Tarama tamamlandı: {md_escape(result.file_name)} → {result.total_score:.1f} / 100 ({result.level}).")
    st.button("📊 Sonucu görüntüle", type="primary", on_click=go_to, args=("result",))


def _save_feedback(result: ScanResult, f: Finding, decision: str, note: str) -> None:
    rec = save_feedback(
        result.file_name, f.clause.id, f.category, decision, note,
        rule_ids=sorted({m.rule_id for m in f.positive_matches}),
        clause_text=f.clause.text, lexicon_version=result.lexicon_version,
    )
    f.user_feedback = decision
    st.session_state.setdefault("feedback_done", set()).add(f"{f.clause.id}_{f.category}")
    st.session_state["feedback_duplicate"] = bool(rec.get("duplicate"))


def render_finding(result: ScanResult, f: Finding, idx: int) -> None:
    """Bir bulguyu gösterir.

    Madde metni, çıkarılan değerler, notlar ve yapay zekâ çıktısı güvenilmeyen içeriktir:
    HTML içinde `html.escape`, Markdown içinde `md_escape` ile, LLM metni `st.text` ile gösterilir.
    """
    emoji = config.LEVEL_EMOJI[f.severity]
    cat = config.CATEGORY_LABELS.get(f.category, f.category)
    low = "" if f.counts_toward_score else " · düşük puanlı eşleşme (skora girmez)"
    with st.expander(f"{emoji} {md_escape(f.clause.label)} · {cat} · {f.clause_score:.0f} puan ({f.severity}){low}"):
        if not f.counts_toward_score:
            st.caption(f"Bu eşleşme {config.CLAUSE_RISK_THRESHOLD:g} puanın altında kaldı: kategori ve toplam skora dahil edilmedi.")
        lv = config.LEVEL_NAMES.index(f.severity)
        st.markdown(
            f'<div class="clause-box lv-{lv}">{highlight_clause(f.clause.text, finding_spans([f]))}</div>',
            unsafe_allow_html=True,
        )
        st.markdown("**Çıkarılan değerler**")
        if f.extracted:
            for v in f.extracted:
                st.markdown(f"- {md_escape(KIND_LABELS.get(v.kind, v.kind))}: **{md_escape(v.display())}**  \n"
                            f"  _“{md_escape(v.raw)}”_")
        else:
            st.caption("Yapılandırılmış değer bulunamadı.")
        st.markdown("**Eşleşen kurallar**")
        st.caption(md_escape(", ".join(sorted({
            m.rule_id + (" (−)" if m.kind == "negative" else " (+)" if m.kind == "amplifier" else "")
            for m in f.matches}))))
        b = f.score_breakdown
        st.caption(f"Puan: taban {b.get('base', 0):.2f} + artırıcı {b.get('amp', 0):.2f} + "
                   f"değer {b.get('ext', 0):.2f}, çarpan {b.get('neg', 1):.1f}")

        # Kural açıklaması ve yapay zekâ görüşü yan yana; LLM "riskli değil" dese de kural açıklaması gizlenmez
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Kural açıklaması**")
            st.markdown(md_escape(f.explanation))
            st.markdown("**Öneri**")
            st.markdown(md_escape(f.suggestion))
        with c2:
            st.markdown("**Yapay zekâ görüşü**")
            if f.llm_opinion:
                op = f.llm_opinion
                st.caption(f"⚠️ {config.LLM_OUTPUT_WARNING}")
                st.markdown(f"{badge_html(op.level)} Riskli mi: **{'Evet' if op.is_risky else 'Hayır'}** · "
                            f"_{html.escape(md_escape(op.provider))}_", unsafe_allow_html=True)
                st.text(op.explanation)  # LLM çıktısı Markdown/HTML olarak yorumlanmaz
                if op.suggestion:
                    st.markdown("**Yapay zekâ önerisi**")
                    st.text(op.suggestion)
                if op.cited_sources:
                    st.text("Atıflar: " + ", ".join(op.cited_sources))
            else:
                st.caption("Yapay zekâ görüşü yok (LLM kapalı, bu mod LLM içermiyor veya madde puanı eşiğin altında).")
        st.markdown("**Hukuki dayanak**")
        if f.legal_notes:
            for n in f.legal_notes:
                st.markdown(f"- **{html.escape(n.source)}** — {html.escape(n.title)}  \n"
                            f"  <small>{html.escape(n.text)}</small>", unsafe_allow_html=True)
        else:
            st.caption("Bu modda hukuki dayanak getirilmedi (Yalnızca regex).")
        if f.critic_warning:
            st.warning(f"Denetçi: {md_escape(f.critic_warning)}")

        key = f"{f.clause.id}_{f.category}"
        done: set = st.session_state.setdefault("feedback_done", set())
        if key in done:
            st.info("Bu madde için geri bildiriminiz zaten kayıtlı." if st.session_state.get("feedback_duplicate")
                    else "Geri bildiriminiz kaydedildi. Teşekkürler!")
        else:
            note = st.text_input("Not (isteğe bağlı)", key=f"note_{key}_{idx}")
            b1, b2, b3 = st.columns(3)
            if b1.button("✅ Doğru tespit", key=f"ok_{key}_{idx}"):
                _save_feedback(result, f, "kabul", note)
                st.rerun()
            if b2.button("❌ Yanlış alarm", key=f"fa_{key}_{idx}"):
                _save_feedback(result, f, "yanlis_alarm", note)
                st.rerun()
            if f.clause_score < config.CLAUSE_RISK_THRESHOLD and b3.button(
                    "⚠️ Kaçırılan risk", key=f"fn_{key}_{idx}",
                    help="Sistem bu maddeyi eşik altında bıraktı ama siz riskli buluyorsunuz."):
                _save_feedback(result, f, "kacirilan_risk", note)
                st.rerun()


def render_missed_risk_form(result: ScanResult) -> None:
    """Sistemin hiç bulgu üretmediği bir madde için "kaçırılan risk" (FN) bildirimi."""
    with st.expander("⚠️ Sistemin kaçırdığı bir riski bildir"):
        clauses = {c.id: c for c in result.clauses}
        if not clauses:
            st.caption("Bu sözleşmede madde bulunamadı.")
            return
        cid = st.selectbox("Madde", list(clauses), key="fn_clause",
                           format_func=lambda i: f"{clauses[i].label} – {norm(clauses[i].text)[:60]}…")
        cat = st.selectbox("Kategori", config.CATEGORIES, key="fn_category",
                           format_func=lambda k: config.CATEGORY_LABELS[k])
        note = st.text_input("Not", key="fn_note")
        if st.button("Kaçırılan riski kaydet", key="fn_save"):
            rec = save_feedback(result.file_name, cid, cat, "kacirilan_risk", note, rule_ids=[],
                                clause_text=clauses[cid].text, lexicon_version=result.lexicon_version)
            if rec.get("duplicate"):
                st.info("Bu bildirim zaten kayıtlı.")
            else:
                st.success("Kaçırılan risk kaydedildi. Teşekkürler!")


# --------------------------------------------------------------------------
# Kenar çubuğu: sayfa menüsü + çalışma modu + LLM durumu
# --------------------------------------------------------------------------
with st.sidebar:
    st.title("⚖️ Sözleşme Risk Tarayıcı")
    st.caption("Menü")
    for key in PAGES:
        active = st.session_state["page"] == key
        st.button(page_title(key), key=f"nav_{key}", on_click=go_to, args=(key,),
                  type="primary" if active else "secondary", **STRETCH)
    st.markdown("---")
    mode_label = st.radio(
        "Çalışma modu",
        [config.MODE_LABELS[m] for m in config.MODES],
        index=2,
        key="mode_label",
        help="Skor her modda aynıdır; modlar yalnızca açıklama ve hukuki dayanak katmanlarını değiştirir.",
    )
    mode = {v: k for k, v in config.MODE_LABELS.items()}[mode_label]
    perspective_keys = list(config.PERSPECTIVES)
    perspective_label = st.radio(
        "Ben hangi tarafım?",
        [config.PERSPECTIVES[p] for p in perspective_keys],
        index=perspective_keys.index(config.DEFAULT_PERSPECTIVE),
        key="perspective_label",
        help="Fesih ve yenileme maddelerinde hakkın kime tanındığı bu seçime göre değerlendirilir: "
             "size tanınan haklar risk sayılmaz, hakkınızı kısıtlayan koşullar risk sayılır.",
    )
    perspective = {v: k for k, v in config.PERSPECTIVES.items()}[perspective_label]
    st.markdown("---")
    st.subheader("Yapay zekâ (LLM) durumu")
    llm = get_llm()
    if llm.is_available():
        st.markdown(f"🟢 Bağlı: **{md_escape(llm.display_name)}**" + (" · harici API" if llm.external else ""))
    else:
        st.markdown("🔴 Bağlı değil")
        st.caption(md_escape(getattr(llm, "status_message", "") or "Hazır açıklama metinleri kullanılacak."))
    ocr_ok, ocr_msg = get_ocr_status()
    st.subheader("OCR durumu")
    st.markdown("🟢 Hazır" if ocr_ok else "🔴 Kurulu değil")
    st.caption(md_escape(ocr_msg) if ocr_ok else
               f"{md_escape(ocr_msg)} Taranmış PDF ve fotoğraflar için README'deki OCR kurulumu bölümüne bakın.")
    if st.button("🔄 Bağlantıyı yeniden dene"):
        get_llm.clear()
        get_ocr_status.clear()
        st.rerun()


# --------------------------------------------------------------------------
# 0) Ana Sayfa
# --------------------------------------------------------------------------
def page_home() -> None:
    st.markdown(
        '<div class="hero"><h1>Sözleşme Risk Tarayıcı</h1>'
        "<p>Sözleşmenizdeki riskli maddeleri imzalamadan önce görün.</p></div>",
        unsafe_allow_html=True,
    )
    ok, provider, model = llm_status(llm)
    llm_part = (f'<span><span class="dot {"ok" if ok else "off"}"></span>{provider}: '
                f'<b>{"bağlı" if ok else "bağlı değil"}</b> · {html.escape(model)}</span>')
    ocr_ok, _ = get_ocr_status()
    ocr_part = (f'<span><span class="dot {"ok" if ocr_ok else "off"}"></span>OCR: '
                f'<b>{"hazır" if ocr_ok else "kurulu değil"}</b></span>')
    result: ScanResult | None = st.session_state.get("result")
    if result is not None:
        scan_part = (f"<span>Son tarama: <b>{html.escape(result.file_name)}</b> · "
                     f"{result.total_score:.1f} / 100 {badge_html(result.level)}</span>")
    else:
        scan_part = "<span>Son tarama: <b>—</b></span>"
    st.markdown(f'<div class="status-row">{llm_part}{ocr_part}{scan_part}</div>', unsafe_allow_html=True)

    menu = [k for k in PAGES if k != "home"]
    cols = st.columns(len(menu))
    for col, key in zip(cols, menu):
        icon, title, desc = PAGES[key]
        with col:
            st.markdown(
                f'<div class="menu-card"><div class="icon">{icon}</div>'
                f'<div class="title">{html.escape(title)}</div><div class="desc">{html.escape(desc)}</div></div>',
                unsafe_allow_html=True,
            )
            st.button("Aç →", key=f"card_{key}", on_click=go_to, args=(key,),
                      type="primary" if key == "scan" else "secondary", **STRETCH)


# --------------------------------------------------------------------------
# 1) Sözleşme Tara
# --------------------------------------------------------------------------
def page_scan() -> None:
    back_home()
    st.header(page_title("scan"))
    st.caption(f"Çalışma modu: **{config.MODE_LABELS[mode]}** (kenar çubuğundan değiştirilebilir)")
    source = st.radio("Girdi kaynağı", ["Dosya yükle", "Örnek sözleşme seç", "Metin yapıştır"], horizontal=True,
                      key="source")
    file_bytes: bytes | list[tuple[str, bytes]] | None = None
    file_name: str | None = None
    text: str | None = None
    if source == "Dosya yükle":
        ups = st.file_uploader(
            "PDF, Word (DOCX), TXT veya fotoğraf (JPG, JPEG, PNG)",
            type=[ext.lstrip(".") for ext in config.SUPPORTED_EXTENSIONS],
            accept_multiple_files=True,
            help="Çok sayfalı bir sözleşmenin fotoğraflarını birlikte seçebilirsiniz; dosya adı sırasıyla birleştirilir.",
        ) or []
        if len(ups) == 1:
            file_bytes, file_name = ups[0].getvalue(), ups[0].name
        elif len(ups) > 1:
            non_images = [u.name for u in ups if Path(u.name).suffix.lower() not in config.IMAGE_EXTENSIONS]
            if non_images:
                st.error("Birden fazla dosya yalnızca fotoğraflar (JPG, JPEG, PNG) için desteklenir. "
                         f"Şu dosyaları tek tek tarayın: {md_escape(', '.join(non_images))}")
            else:
                file_bytes = [(u.name, u.getvalue()) for u in ups]
                file_name = None  # görünen ad okuma sırasında türetilir
                st.caption(f"{len(ups)} fotoğraf dosya adı sırasıyla tek sözleşme olarak okunacak.")
        needs_ocr = any(Path(u.name).suffix.lower() in config.IMAGE_EXTENSIONS for u in ups)
        if needs_ocr and not get_ocr_status()[0]:
            st.warning("Fotoğrafları okumak için Tesseract OCR kurulmalı (README'deki OCR kurulumu bölümüne bakın).")
    elif source == "Örnek sözleşme seç":
        samples = sorted(p.name for p in config.CONTRACTS_DIR.glob("*") if p.suffix.lower() in config.SUPPORTED_EXTENSIONS)
        if not samples:
            st.info("Örnek sözleşme yok. Önce `python scripts/generate_sample_contracts.py` komutunu çalıştırın.")
        else:
            choice = st.selectbox("Örnek sözleşme", samples)
            file_name = choice
            file_bytes = (config.CONTRACTS_DIR / choice).read_bytes()
    else:
        text = st.text_area("Sözleşme metni", height=260, placeholder="Sözleşme metnini buraya yapıştırın…",
                            key="paste_text") or None
        file_name = "yapistirilan_metin.txt"
    ready = bool(file_bytes) or bool(text and text.strip())
    consent = False
    if mode == "regex_rag_llm" and llm.external and llm.is_available():
        # Harici API: metin gönderilmeden önce açık onay zorunlu
        consent = st.checkbox(
            f"{config.EXTERNAL_API_WARNING} Bunu onaylıyorum.", value=False, key="external_consent",
            help="Onay vermeden taramak için kenar çubuğundan LLM içermeyen bir mod seçin.",
        )
        if not consent:
            st.warning("Taramayı başlatmak için harici API onayını işaretleyin veya kenar çubuğundan "
                       "LLM içermeyen bir mod seçin.")
            ready = False
    if st.button("🔍 Taramayı Başlat", type="primary", disabled=not ready, key="start_scan"):
        run_scan(mode, file_bytes if text is None else None, file_name, text, allow_external_llm=consent)


# --------------------------------------------------------------------------
# 2) Son Sonuç
# --------------------------------------------------------------------------
def page_result() -> None:
    back_home()
    result: ScanResult | None = st.session_state.get("result")
    if result is None:
        st.header(page_title("result"))
        st.info("Önce bir sözleşme tarayın.")
        st.button(page_title("scan"), type="primary", on_click=go_to, args=("scan",), key="goto_scan_empty")
        return

    st.header(f"Sonuç: {md_escape(result.file_name)}")
    risky = result.risky_findings
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Risk skoru", f"{result.total_score:.1f} / 100")
    m2.metric("Seviye", f"{config.LEVEL_EMOJI[result.level]} {tr_upper(result.level)}", level_hint(result.level))
    m3.metric("Riskli madde", len({f.clause.id for f in risky}), f"{len(result.clauses)} maddeden")
    m4.metric("Süre", f"{result.elapsed_seconds:.2f} sn", config.MODE_LABELS[result.mode])
    st.caption(f"Sözleşme türü (tahmini): **{result.contract_type}** · "
               f"Taraf: **{config.PERSPECTIVES.get(result.perspective, result.perspective)}** · "
               f"LLM sorgusu: {result.llm_calls}")
    if result.low_score_findings:
        st.caption(f"{len(result.low_score_findings)} düşük puanlı eşleşme (< {config.CLAUSE_RISK_THRESHOLD:g} puan) bulundu; "
                   "listede \"Düşük puanlı eşleşmeleri de göster\" ile görülebilir, skora dahil edilmedi.")
    g1, g2 = st.columns(2)
    g1.plotly_chart(gauge(result.total_score, result.level), **PLOT)
    g2.plotly_chart(category_bar(result), **PLOT)

    for w in result.warnings:
        (st.warning if w.startswith(("⚠", "⚖", "❓")) else st.info)(md_escape(w))

    if result.used_ocr:
        conf = result.ocr_confidence or 0.0
        pages = ", ".join(map(str, result.ocr_pages))
        msg = (f"🔎 Bu belge OCR ile okundu (ortalama güven %{conf:.0f}; OCR uygulanan sayfalar: {pages}). "
               "Metinde okuma hataları olabilir, önemli maddeleri asıl belgeden kontrol edin.")
        if conf < config.OCR_LOW_CONFIDENCE:
            st.warning(msg + " Daha net bir fotoğraf/tarama yüklemeyi deneyin.")
        else:
            st.info(msg)
        with st.expander("Okunan metni göster"):
            st.caption("OCR'ın ürettiği ham metin (temizlik ve düzeltmelerden önce).")
            st.text_area("OCR ham metni", result.ocr_raw_text, height=320, disabled=True,
                         label_visibility="collapsed")

    with st.expander("🧮 Skor nasıl hesaplandı?"):
        st.code(result.score_explanation, language=None)

    st.subheader("Bulgular")
    f1, f2, f3 = st.columns([2, 3, 1])
    levels = f1.multiselect("Seviye", config.LEVEL_NAMES, default=["orta", "yüksek", "kritik"])
    cats = f2.multiselect("Kategori", config.CATEGORIES, default=config.CATEGORIES,
                          format_func=lambda k: config.CATEGORY_LABELS[k])
    show_all = f3.checkbox("Düşük puanlı eşleşmeleri de göster (skora girmez)", value=False)
    shown = [f for f in result.findings if f.severity in levels and f.category in cats
             and (show_all or f.clause_score >= config.CLAUSE_RISK_THRESHOLD)]
    if not shown:
        st.info("Seçili filtrelere uyan bulgu yok.")
    for i, f in enumerate(shown):
        render_finding(result, f, i)
    render_missed_risk_form(result)

    st.subheader("Tam metin (vurgulu)")
    with st.expander("Sözleşmenin tamamını göster", expanded=False):
        legend = "".join(
            f'<span><i style="background:{config.LEVEL_BG[l]};border:1px solid {config.LEVEL_COLORS[l]}"></i>{l}</span>'
            for l in config.LEVEL_NAMES
        )
        st.markdown(f"<div class='legend'>{legend}</div><div class='fulltext'>{render_highlighted_text(result)}</div>",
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


# --------------------------------------------------------------------------
# 3) İki Sözleşmeyi Karşılaştır
# --------------------------------------------------------------------------
def page_compare() -> None:
    back_home()
    st.header(page_title("compare"))
    st.caption("Karşılaştırma kural tabanlı skorla yapılır (LLM kullanılmaz).")
    ca, cb = st.columns(2)
    types = [ext.lstrip(".") for ext in config.SUPPORTED_EXTENSIONS]
    fa = ca.file_uploader("Sözleşme A", type=types, key="cmp_a")
    fb = cb.file_uploader("Sözleşme B", type=types, key="cmp_b")
    if st.button("Karşılaştır", type="primary", disabled=not (fa and fb)):
        try:
            orch = get_orchestrator("regex_rag", perspective)
            ra = orch.scan(fa.getvalue(), file_name=fa.name)
            rb = orch.scan(fb.getvalue(), file_name=fb.name)
            st.session_state["comparison"] = compare_results(ra, rb)
        except DocumentReadError as exc:
            st.error(f"Belge okunamadı: {md_escape(exc)}")
        except Exception as exc:  # noqa: BLE001
            st.error(f"Karşılaştırma sırasında beklenmeyen bir hata oluştu: {md_escape(exc)}")
    cmp = st.session_state.get("comparison")
    if cmp:
        x1, x2, x3 = st.columns(3)
        x1.metric(f"A: {md_escape(cmp.name_a)}", f"{cmp.score_a:.1f}", cmp.level_a, delta_color="off")
        x2.metric(f"B: {md_escape(cmp.name_b)}", f"{cmp.score_b:.1f}", cmp.level_b, delta_color="off")
        x3.metric("Fark (B − A)", f"{cmp.score_diff:+.1f}")
        st.success(md_escape(cmp.summary))
        df = pd.DataFrame(cmp.category_rows).drop(columns=["key"])
        st.dataframe(df, **STRETCH, hide_index=True)
        fig = go.Figure([
            go.Bar(name=f"A: {cmp.name_a}", x=df["Kategori"], y=df["A"], marker_color=config.THEME_PRIMARY),
            go.Bar(name=f"B: {cmp.name_b}", x=df["Kategori"], y=df["B"], marker_color="#fb8c00"),
        ])
        dark_layout(fig, barmode="group", yaxis=dict(range=[0, 100], title="Kategori puanı", gridcolor=config.THEME_BORDER),
                    height=360)
        st.plotly_chart(fig, **PLOT)
        st.markdown(f"**Yalnızca A'da riskli:** {md_escape(', '.join(cmp.only_in_a) or '—')}  \n"
                    f"**Yalnızca B'de riskli:** {md_escape(', '.join(cmp.only_in_b) or '—')}")


# --------------------------------------------------------------------------
# 4) Değerlendirme
# --------------------------------------------------------------------------
def show_eval_results(eval_set: str = "dev") -> None:
    """Seçilen kümenin son değerlendirme raporunu ve (dev için) sentetik OCR karşılaştırmasını gösterir."""
    files = sorted(glob.glob(str(config.RESULTS_DIR / f"evaluation_{eval_set}_*.csv")))
    if not files:
        st.info(f"Henüz '{eval_set}' kümesi için değerlendirme sonucu yok. Yukarıdaki butonla çalıştırabilirsiniz.")
    else:
        latest = files[-1]
        st.caption(f"Son sonuç dosyası: `{Path(latest).name}` · sütunlar nokta tahmini; köşeli parantezli sütunlar "
                   "%95 bootstrap güven aralığıdır.")
        df = pd.read_csv(latest)
        st.dataframe(df.drop(columns=["mode"]), **STRETCH, hide_index=True)
        metrics = ["Precision", "Recall", "F1 (mikro)", "F1 (makro)"]
        fig = go.Figure([go.Bar(name=row["Yapı"], x=metrics, y=[row[m] for m in metrics]) for _, row in df.iterrows()])
        dark_layout(fig, barmode="group", yaxis=dict(range=[0, 1], gridcolor=config.THEME_BORDER), height=380,
                    title="Ölçülen yapılar × P / R / F1")
        st.plotly_chart(fig, **PLOT)
        detail = latest.replace("evaluation_", "evaluation_detail_", 1)
        if Path(detail).exists():
            with st.expander("Kategori bazlı sonuçlar (destek ve güven aralıklarıyla)"):
                st.dataframe(pd.read_csv(detail), **STRETCH, hide_index=True)
        report_md = Path(latest).with_suffix(".md")
        if report_md.exists():
            with st.expander("Tam rapor: McNemar, B / C ayrıntıları, OCR satırı, sınırlılıklar"):
                st.markdown(report_md.read_text(encoding="utf-8"))
    ocr_files = sorted(glob.glob(str(config.RESULTS_DIR / "ocr_evaluation_*.csv"))) if eval_set == "dev" else []
    if ocr_files:
        st.subheader("OCR: sentetik taranmış PDF (gerçek fotoğraf değil)")
        st.caption(f"Son sentetik OCR karşılaştırması: `{Path(ocr_files[-1]).name}` · Gerçek telefon fotoğrafı sonuçları "
                   "yalnızca test kümesi raporunda yer alır.")
        odf = pd.read_csv(ocr_files[-1])
        st.dataframe(odf.drop(columns=["mode"], errors="ignore"), **STRETCH, hide_index=True)


def page_eval() -> None:
    back_home()
    st.header(page_title("eval"))
    st.caption("Üç yapı etiketli birimler üzerinde karşılaştırılır (P / R / F1, %95 bootstrap güven aralığı, McNemar). "
               "**dev**: 6 sentetik sözleşme (eşikler yalnızca burada seçilir; iyimser, genellenemez). **test**: "
               "`data/labels/test_set/` altındaki bağımsız etiketli sözleşmeler. Regex + RAG ve Regex + RAG + LLM "
               "ayarlamaları yalnızca değerlendirme tahminidir; kullanıcıya gösterilen skor değişmez. "
               "Yapı C için Ollama gerekir; yoksa 'ölçülmedi' yazar.")
    eval_set = st.radio("Küme", ["dev", "test"], horizontal=True, key="eval_set")
    include_ocr = st.checkbox(
        "OCR karşılaştırmasını da yap (dijital ve taranmış sürüm)", value=False,
        disabled=not get_ocr_status()[0] or eval_set != "dev",
        help="Yalnızca dev: sentetik taranmış PDF ile dijital sürümün P/R/F1'i yan yana. Tesseract gerekir. "
             "Test kümesinde gerçek fotoğraflar (test_set/photos/) her zaman değerlendirilir.",
    )
    if st.button("▶️ Değerlendirmeyi şimdi çalıştır", type="primary", key="run_eval"):
        from src.evaluation import evaluate

        with st.spinner("Yapılar seçilen kümedeki tüm sözleşmelerde çalıştırılıyor…"):
            try:
                evaluate.run_evaluation(llm=get_llm(), include_ocr=include_ocr, eval_set=eval_set)
                st.success("Değerlendirme tamamlandı.")
            except FileNotFoundError as exc:
                st.error(f"Gerekli dosya bulunamadı: {md_escape(exc)}. Dev için örnek veriyi üretin; test için "
                         "önce dev'de eşikleri seçin (`python cli.py evaluate --set dev --tune`).")
            except Exception as exc:  # noqa: BLE001 - arayüz hiçbir hatada çökmemeli
                st.error(f"Değerlendirme sırasında hata oluştu: {md_escape(exc)}")
    try:
        show_eval_results(eval_set)
    except Exception as exc:  # noqa: BLE001 - bozuk / eksik sonuç dosyası
        st.error(f"Değerlendirme sonuçları okunamadı: {md_escape(exc)}")
    stats = false_alarm_stats()
    if stats:
        with st.expander("Kullanıcı geri bildirimleri: kural bazında yanlış alarm istatistiği"):
            st.caption("Bu istatistik ileride kural ağırlıklarını elle ayarlamak için kullanılabilir; sistem ağırlıkları otomatik değiştirmez.")
            st.dataframe(pd.DataFrame(stats).T, **STRETCH)


# --------------------------------------------------------------------------
# 5) Hakkında
# --------------------------------------------------------------------------
def page_about() -> None:
    back_home()
    st.header(page_title("about"))
    st.markdown("""
**Sözleşme Risk Tarayıcı**, PDF/Word sözleşmelerde riskli olabilecek maddeleri (tek taraflı fesih, cezai şart,
otomatik yenileme, sorumluluk reddi/sınırlama, gizlilik/rekabet yasağı) tespit eden, hukuki dayanakla ilişkilendiren,
sade Türkçe ile açıklayan ve 0–100 risk skoru üreten bir dönem projesi prototipidir. **Nihai karar kullanıcıya aittir.**

### Mimari (5 katman)
1. **Workflow katmanı** (kural tabanlı, önce çalışır, skoru üretir): dosya okuma (taranmış sayfa ve fotoğraflarda OCR) → temizleme ve bölme → kategori taraması (regex) → tutar/süre/tarih çıkarımı → risk skoru.
2. **Agent katmanı** (skoru değiştirmez): Araştırmacı (RAG) → Açıklayıcı (LLM) → Denetçi (Critic), Orkestratör tarafından sırayla çalıştırılır.
3. **İnsan katmanı**: imzalama/müzakere kararı, yüksek riskli maddelerin gözden geçirilmesi, avukata danışma önerisi, doğru tespit / yanlış alarm geri bildirimi.
4. **Araç/Model katmanı**: pdfplumber / PyPDF2 / python-docx, Tesseract OCR (pytesseract, PyMuPDF, OpenCV), `re`, TF-IDF (scikit-learn), Ollama (yerel) veya OpenAI-uyumlu API, Streamlit.
5. **Veri katmanı**: örnek sözleşmeler, risk sözlüğü, hukuk bilgi tabanı, açıklama metinleri, sonuçlar.

### Skor formülü
- Madde puanı = 100 × min(1, taban + artırıcı + değer bonusu) × negatif çarpan
  - taban = min(1, Σ kural ağırlığı / 2), artırıcı ≤ 0,5, değer bonusu ≤ 0,3, negatif çarpan 0,5 veya 1
- Kategori puanı = en yüksek madde puanı + 0,15 × diğer madde puanları (≤ 100); **yalnızca @@ESIK@@ ve üzeri puanlı maddelerle** (eşik altı "düşük puanlı eşleşmeler" listede görünür, skora girmez; riskli madde yoksa tüm puanlar 0)
- Toplam = max(Σ (kategori ağırlığı / 100 × kategori puanı), 0,8 × en yüksek madde puanı); ağırlıklar: fesih 25, cezai şart 25, sorumluluk 20, yenileme 15, gizlilik/rekabet 15
- Seviyeler: Düşük 0–24 · Orta 25–49 · Yüksek 50–74 · Kritik 75–100
""".replace("@@ESIK@@", f"{config.CLAUSE_RISK_THRESHOLD:g}"))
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
- Taranmış PDF ve fotoğraflar OCR (Tesseract) ile okunur; el yazısında başarı düşüktür, düşük çözünürlüklü veya eğik fotoğraflarda okuma hataları artar.
- Türkçe kural seti sınırlıdır; farklı ifade biçimleri kaçırılabilir veya yanlış alarm üretebilir.
- Etiketli değerlendirme verisi küçüktür ve proje ekibince gözden geçirilmelidir.
- LLM halüsinasyon riski vardır; Denetçi ajan bunu kısmen azaltır.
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


# --------------------------------------------------------------------------
# Yönlendirme
# --------------------------------------------------------------------------
ROUTES = {
    "home": page_home,
    "scan": page_scan,
    "result": page_result,
    "compare": page_compare,
    "eval": page_eval,
    "about": page_about,
}
ROUTES.get(st.session_state["page"], page_home)()
