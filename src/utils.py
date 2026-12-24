# src/utils.py
"""Birden çok modülün paylaştığı küçük yardımcılar (metin normalleştirme, rozet, kaçışlama)."""
from __future__ import annotations

import html
import re
import sys

import config
from src.workflow.cleaner import tr_lower, tr_upper

_WS_RE = re.compile(r"\s+")
_NON_ALNUM_RE = re.compile(r"[^a-zçğıöşüâîû0-9]")
# Markdown'da biçim veya bağlantı/görsel üretebilecek karakterler
_MD_SPECIAL_RE = re.compile(r"([\\`*_{}\[\]()#+\-.!|>~<])")


def norm(text: str, *, lower: bool = False, alnum: bool = False) -> str:
    """Metni karşılaştırma için normalleştirir.

    - Varsayılan: art arda boşlukları teke indirir ve baştaki/sondaki boşlukları atar.
    - `lower=True`: ayrıca Türkçe kurallarına uygun küçük harfe çevirir.
    - `alnum=True`: küçük harfe çevirip harf ve rakam dışındaki her şeyi (boşluklar dahil) atar.
    """
    if alnum:
        return _NON_ALNUM_RE.sub("", tr_lower(text))
    text = _WS_RE.sub(" ", text).strip()
    return tr_lower(text) if lower else text


def badge_html(level: str) -> str:
    """Risk seviyesi rozeti (HTML). Seviye adı kaçışlanır; renk config.LEVEL_COLORS'tan gelir."""
    color = config.LEVEL_COLORS.get(level, config.THEME_MUTED)
    return f'<span class="badge" style="background:{color}">{html.escape(tr_upper(str(level)))}</span>'


def md_escape(text: object) -> str:
    """Metni Streamlit Markdown'ında düz metin olarak gösterilecek şekilde kaçışlar.

    HTML etiketleri, bağlantılar ve görseller (`![x](http://…)` ile veri sızdırma dahil) etkisizleşir.
    """
    return _MD_SPECIAL_RE.sub(r"\\\1", html.escape(str(text), quote=False))


def utf8_stdout() -> None:
    """Windows'ta cp1254 gibi konsol/pipe kodlamalarında "✔" yazımının çökmesini önler."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
