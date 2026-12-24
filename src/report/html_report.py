# src/report/html_report.py
"""Tek dosyalık, CSS gömülü, renkli vurgulu HTML rapor üretici."""
from __future__ import annotations

import html
from pathlib import Path

import config
from src.models import KIND_LABELS, Finding, ScanResult
from src.utils import badge_html
from src.workflow.scorer import level_hint

_CSS_TEMPLATE = """
*{{box-sizing:border-box}}body{{font-family:"Segoe UI",Roboto,"DejaVu Sans",Arial,sans-serif;margin:0;background:{bg};color:{text};line-height:1.5}}
.wrap{{max-width:1100px;margin:0 auto;padding:24px}}
a{{color:{primary}}}
header{{background:{card};border:1px solid {border};color:{text};padding:24px;border-radius:12px;display:flex;gap:24px;align-items:center;flex-wrap:wrap}}
header h1{{margin:0 0 6px;font-size:24px}}header .meta{{color:#b5b5b5;font-size:14px}}
.gauge{{width:150px;height:150px;border-radius:50%;display:flex;align-items:center;justify-content:center;flex-shrink:0}}
.gauge .inner{{width:112px;height:112px;border-radius:50%;background:{card};display:flex;flex-direction:column;align-items:center;justify-content:center}}
.gauge .num{{font-size:36px;font-weight:700}}.gauge .of{{font-size:12px;color:{muted}}}
.badge{{display:inline-block;padding:3px 10px;border-radius:999px;color:#111;font-weight:700;font-size:13px}}
section{{background:{card};border:1px solid {border};border-radius:12px;padding:20px;margin-top:18px}}
h2{{margin-top:0;font-size:19px;border-bottom:1px solid {border};padding-bottom:6px}}
table{{border-collapse:collapse;width:100%;font-size:14px}}th,td{{border-bottom:1px solid {border};padding:7px 8px;text-align:left;vertical-align:top}}
th{{background:#1c1c1c;color:#cfcfcf}}
.bar{{height:10px;border-radius:5px;background:{border};overflow:hidden;min-width:120px}}.bar span{{display:block;height:100%}}
pre.explain{{white-space:pre-wrap;background:#0b0b0b;border:1px solid {border};padding:12px;border-radius:8px;font-size:13px;color:{text}}}
.fulltext{{white-space:pre-wrap;font-size:14px;max-height:none;color:{text}}}
.cl{{border-radius:4px;padding:1px 0;color:#fafafa}}.m{{font-weight:700;text-decoration:underline;text-decoration-thickness:2px}}
.card{{background:{card};border:1px solid {border};border-left:6px solid #666;border-radius:12px;padding:14px 16px;margin:14px 0}}
.card h3{{margin:0 0 6px;font-size:16px}}.card .clause{{border-radius:8px;padding:10px;font-size:14px;white-space:pre-wrap;color:#fafafa}}
.card .lbl{{font-weight:600;color:#9aa5b1;font-size:13px;margin-top:10px}}
.warn{{background:rgba(251,140,0,.12);border:1px solid #6b3d00;border-radius:8px;padding:8px 10px;margin:6px 0;font-size:14px}}
.info{{background:rgba(79,139,249,.12);border:1px solid #23406f;border-radius:8px;padding:8px 10px;margin:6px 0;font-size:14px}}
.note{{font-size:13px;background:#0b0b0b;border:1px solid {border};border-radius:6px;padding:6px 8px;margin:4px 0}}
small{{color:#a0a0a0}}
footer{{margin:22px 0 8px;font-size:11px;color:{muted};text-align:right}}
.legend span{{display:inline-block;margin-right:12px;font-size:13px}}.legend i{{display:inline-block;width:14px;height:14px;border-radius:3px;vertical-align:middle;margin-right:4px}}
.side-by-side{{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:10px}}
.side-by-side>div{{background:{bg};border:1px solid {border};border-radius:8px;padding:10px}}
.side-by-side h4{{margin:0 0 6px;font-size:14px;color:{primary}}}
@media (max-width:700px){{.side-by-side{{grid-template-columns:1fr}}}}
"""


def build_css() -> str:
    """Rapor CSS'i; tema renkleri config.THEME_* sabitlerinden gelir (arayüzle aynı)."""
    return _CSS_TEMPLATE.format(
        bg=config.THEME_BG, card=config.THEME_CARD_BG, border=config.THEME_BORDER,
        text=config.THEME_TEXT, muted=config.THEME_MUTED, primary=config.THEME_PRIMARY,
    )


def _e(text: object) -> str:
    return html.escape(str(text), quote=True)


def _merge_spans(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    merged: list[tuple[int, int]] = []
    for s, e in sorted(spans):
        if merged and s <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))
    return merged


def highlight_clause(text: str, spans: list[tuple[int, int]]) -> str:
    """Madde metnini kaçışlayıp eşleşen ifadeleri kalın + altı çizili yapar."""
    out: list[str] = []
    pos = 0
    valid = [sp for sp in spans if 0 <= sp[0] < sp[1] <= len(text)]
    widened = []
    for s, e in valid:  # vurguyu kelime sonuna kadar uzat ("fesh" → "feshedebilir")
        while e < len(text) and text[e].isalpha():
            e += 1
        widened.append((s, e))
    for s, e in _merge_spans(widened):
        out.append(_e(text[pos:s]))
        out.append(f'<span class="m">{_e(text[s:e])}</span>')
        pos = e
    out.append(_e(text[pos:]))
    return "".join(out)


def finding_spans(findings: list[Finding]) -> list[tuple[int, int]]:
    return [m.span for f in findings for m in f.matches if m.kind == "positive"]


def render_highlighted_text(result: ScanResult) -> str:
    """Sözleşmenin tam metnini, bulgu içeren maddeleri seviye rengiyle vurgulayarak döndürür."""
    by_clause: dict[int, list[Finding]] = {}
    for f in result.findings:
        by_clause.setdefault(f.clause.id, []).append(f)
    text = result.full_text
    out: list[str] = []
    pos = 0
    for clause in sorted(result.clauses, key=lambda c: c.start):
        findings = by_clause.get(clause.id)
        if not findings or clause.start < pos:
            continue
        worst = max(findings, key=lambda f: f.clause_score)
        color = config.LEVEL_BG[worst.severity]
        border = config.LEVEL_COLORS[worst.severity]
        cats = ", ".join(sorted({config.CATEGORY_LABELS.get(f.category, f.category) for f in findings}))
        out.append(_e(text[pos:clause.start]))
        out.append(
            f'<span class="cl" id="c{clause.id}" title="{_e(cats)} – {worst.clause_score:.0f} puan" '
            f'style="background:{color};box-shadow:inset 3px 0 0 {border}">'
            f"{highlight_clause(clause.text, finding_spans(findings))}</span>"
        )
        pos = clause.end
    out.append(_e(text[pos:]))
    return "".join(out)


def render_values(finding: Finding) -> str:
    if not finding.extracted:
        return "<em>Yapılandırılmış değer bulunamadı.</em>"
    items = "".join(
        f"<li>{_e(KIND_LABELS.get(v.kind, v.kind))}: <b>{_e(v.display())}</b> <small>(“{_e(v.raw)}”)</small></li>"
        for v in finding.extracted
    )
    return f"<ul>{items}</ul>"


def render_finding_card(finding: Finding) -> str:
    color = config.LEVEL_COLORS[finding.severity]
    cat = config.CATEGORY_LABELS.get(finding.category, finding.category)
    rules = ", ".join(sorted({f"{m.rule_id}" + (" (negatif)" if m.kind == "negative" else " (artırıcı)" if m.kind == "amplifier" else "")
                              for m in finding.matches}))
    notes = "".join(
        f'<div class="note"><b>{_e(n.source)}</b> – {_e(n.title)}: {_e(n.text)}</div>' for n in finding.legal_notes
    ) or "<em>Bu modda hukuki dayanak getirilmedi (Yalnızca regex).</em>"
    if finding.llm_opinion:
        op = finding.llm_opinion
        llm = (
            f'<div class="warn">{_e(config.LLM_OUTPUT_WARNING)}</div>'
            f"{badge_html(op.level)} Riskli mi: <b>{'Evet' if op.is_risky else 'Hayır'}</b> "
            f"<small>({_e(op.provider)})</small><div>{_e(op.explanation)}</div>"
            + (f"<div><b>Öneri:</b> {_e(op.suggestion)}</div>" if op.suggestion else "")
            + (f"<small>Atıflar: {_e(', '.join(op.cited_sources))}</small>" if op.cited_sources else "")
        )
    else:
        llm = "<em>Yapay zekâ görüşü yok (LLM kapalı, bu mod LLM içermiyor veya madde puanı eşiğin altında).</em>"
    critic = f'<div class="warn">{_e(finding.critic_warning)}</div>' if finding.critic_warning else ""
    page = f" · Sayfa {finding.clause.page}" if finding.clause.page else ""
    b = finding.score_breakdown
    return f"""
<div class="card" style="border-left-color:{color}">
  <h3>{_e(finding.clause.label)} · {_e(cat)} {badge_html(finding.severity)} <small>{finding.clause_score:.1f} puan{page}</small></h3>
  <div class="clause" style="background:{config.LEVEL_BG[finding.severity]}">{highlight_clause(finding.clause.text, finding_spans([finding]))}</div>
  <div class="lbl">Eşleşen kurallar</div><div>{_e(rules)}</div>
  <div class="lbl">Puan dökümü</div><div>taban {b.get('base', 0):.2f} + artırıcı {b.get('amp', 0):.2f} + değer {b.get('ext', 0):.2f}, çarpan {b.get('neg', 1):.1f}</div>
  <div class="lbl">Çıkarılan değerler</div>{render_values(finding)}
  <div class="side-by-side">
    <div><h4>Kural açıklaması</h4><div>{_e(finding.explanation)}</div><div><b>Öneri:</b> {_e(finding.suggestion)}</div></div>
    <div><h4>Yapay zekâ görüşü</h4>{llm}</div>
  </div>
  <div class="lbl">Hukuki dayanak</div>{notes}
  {critic}
</div>"""


def render_html(result: ScanResult) -> str:
    """Tam HTML raporu metin olarak döndürür."""
    color = config.LEVEL_COLORS[result.level]
    pct = max(0.0, min(100.0, result.total_score))
    cat_rows = "".join(
        f"<tr><td>{_e(config.CATEGORY_LABELS[k])}</td><td>{result.category_weights.get(k, 0):g}</td>"
        f"<td>{result.category_scores.get(k, 0):.1f}</td>"
        f'<td><div class="bar"><span style="width:{result.category_scores.get(k, 0):.0f}%;'
        f'background:{config.LEVEL_COLORS[_level(result.category_scores.get(k, 0))]}"></span></div></td>'
        f"<td>{sum(1 for f in result.risky_findings if f.category == k)}</td></tr>"
        for k in config.CATEGORIES
    )
    warnings = "".join(
        f'<div class="{"warn" if w.startswith(("⚠", "⚖", "❓")) else "info"}">{_e(w)}</div>' for w in result.warnings
    ) or '<div class="info">Uyarı yok.</div>'
    ocr_box = ""
    if result.used_ocr:
        conf = result.ocr_confidence or 0.0
        low = conf < config.OCR_LOW_CONFIDENCE
        ocr_box = (
            f'<div class="{"warn" if low else "info"}">🔎 Bu belge OCR ile okundu (ortalama güven %{conf:.0f}; '
            f'OCR uygulanan sayfalar: {_e(", ".join(map(str, result.ocr_pages)))}). Metinde okuma hataları olabilir, '
            "önemli maddeleri asıl belgeden kontrol edin."
            + (" Daha net bir fotoğraf/tarama yüklemeyi deneyin." if low else "")
            + "</div>"
        )
    risky = result.risky_findings
    others = result.low_score_findings
    cards = "".join(render_finding_card(f) for f in risky) or "<p>Eşiği (25 puan) aşan riskli madde bulunamadı.</p>"
    low_cards = "".join(render_finding_card(f) for f in others)
    trace_rows = "".join(
        f"<tr><td>{_e(t.get('agent'))}</td><td>{_e(t.get('step'))}</td><td>{t.get('duration_ms', 0):.1f}</td><td>{_e(t.get('note', ''))}</td></tr>"
        for t in result.trace
    )
    legend = "".join(
        f'<span><i style="background:{config.LEVEL_BG[l]};border:1px solid {config.LEVEL_COLORS[l]}"></i>{l}</span>'
        for l in config.LEVEL_NAMES
    )
    return f"""<!DOCTYPE html>
<html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Sözleşme Risk Raporu – {_e(result.file_name)}</title><style>{build_css()}</style></head>
<body><div class="wrap">
<header>
  <div class="gauge" style="background:conic-gradient({color} {pct * 3.6:.1f}deg,{config.THEME_BORDER} 0deg)">
    <div class="inner"><div class="num">{result.total_score:.0f}</div><div class="of">/ 100</div></div>
  </div>
  <div>
    <h1>Sözleşme Risk Raporu</h1>
    <div class="meta">Dosya: <b>{_e(result.file_name)}</b> · Tür: {_e(result.contract_type)} · Mod: {_e(config.MODE_LABELS.get(result.mode, result.mode))} · Taraf: {_e(config.PERSPECTIVES.get(result.perspective, result.perspective))}</div>
    <div class="meta">Tarih: {_e(result.timestamp)} · Süre: {result.elapsed_seconds:.2f} sn · Madde sayısı: {len(result.clauses)} · Riskli madde: {len({f.clause.id for f in risky})}</div>
    <div style="margin-top:10px">{badge_html(result.level)} <b>{_e(level_hint(result.level))}</b></div>
  </div>
</header>
<section><h2>Uyarılar</h2>{ocr_box}{warnings}</section>
<section><h2>Kategori bazlı skorlar</h2>
<table><tr><th>Kategori</th><th>Ağırlık</th><th>Puan</th><th></th><th>Riskli madde</th></tr>{cat_rows}</table></section>
<section><h2>Skor nasıl hesaplandı?</h2><pre class="explain">{_e(result.score_explanation)}</pre></section>
<section><h2>Riskli maddeler</h2>{cards}</section>
{f'<section><h2>Düşük puanlı eşleşmeler (eşik altı; skora dahil edilmedi)</h2>{low_cards}</section>' if low_cards else ''}
<section><h2>Sözleşme tam metni (vurgulu)</h2><div class="legend">{legend}</div><div class="fulltext">{render_highlighted_text(result)}</div></section>
<section><h2>Ajan izi</h2><table><tr><th>Bileşen</th><th>Adım</th><th>Süre (ms)</th><th>Not</th></tr>{trace_rows}</table></section>
<footer>{_e(config.DISCLAIMER)}</footer>
</div></body></html>"""


def _level(score: float) -> str:
    from src.workflow.scorer import level_for

    return level_for(score)


def save_html(result: ScanResult, path: Path | str) -> Path:
    """HTML raporu dosyaya yazar."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_html(result), encoding="utf-8")
    return path
