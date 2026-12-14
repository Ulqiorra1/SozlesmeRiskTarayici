# src/workflow/perspective.py
"""Taraf perspektifi: bir cümlede hakkın kime tanındığını (öznenin kim olduğunu) bulur.

Kullanıcı arayüzde veya CLI'da hangi taraf olduğunu seçer:
    "zayif" → kiracı / çalışan (işçi) / abone / üye / kullanıcı (varsayılan)
    "guclu" → kiraya veren / işveren / şirket / hizmet sağlayıcı

Fesih ve yenileme kurallarında (risk sözlüğünde `"party_sensitive": true`) her cümlenin
öznesi taraf kelimelerinden çıkarılır:
    - Özne karşı tarafsa veya bir taraf değilse ("taraflar", "sözleşme") → kural olduğu gibi uygulanır.
    - Özne kullanıcının kendisiyse → hak kullanıcı lehinedir, risk sayılmaz; ANCAK cümlede
      kullanıcıyı kısıtlayan bir ifade ("ancak", "yalnızca", "en az 60 gün önce", "taahhüt
      süresi sonunda" — sözlükteki `user_restriction_rules`) varsa risk sayılır.

Özne tespiti sezgiseldir: cümlede ek almamış (yalın hâldeki) ilk taraf kelimesi özne kabul
edilir. "Kiracıya", "kiracının", "Kiracı'nın" gibi ek almış biçimler özne sayılmaz.
"""
from __future__ import annotations

import re

import config

WEAK = "zayif"
STRONG = "guclu"

# tr_lower edilmiş metinde aranır; uzun ifadeler önce denenir
PARTY_TERMS: dict[str, tuple[str, ...]] = {
    WEAK: ("kiracı", "işçi", "çalışan", "personel", "abone", "üye", "kullanıcı", "müşteri", "tüketici", "alıcı"),
    STRONG: ("kiraya veren", "mal sahibi", "ev sahibi", "işveren", "hizmet sağlayıcı", "sağlayıcı", "şirket",
             "operatör", "satıcı"),
}
_TERM_ROLE = {term: role for role, terms in PARTY_TERMS.items() for term in terms}
_LETTERS = "a-zçğıöşüâîû0-9"
_SUBJECT_RE = re.compile(
    rf"(?<![{_LETTERS}])(?P<term>"
    + "|".join(re.escape(t).replace(r"\ ", r"\s+") for t in sorted(_TERM_ROLE, key=len, reverse=True))
    + rf")(?:ler|lar)?(?![{_LETTERS}'’])"
)


def detect_subject(sentence_lowered: str) -> str | None:
    """Cümlenin öznesi olan tarafın rolünü ("zayif" / "guclu") döndürür; taraf yoksa None.

    `sentence_lowered`: `tr_lower` ile küçültülmüş cümle.
    """
    m = _SUBJECT_RE.search(sentence_lowered)
    if not m:
        return None
    return _TERM_ROLE[re.sub(r"\s+", " ", m.group("term"))]


def validate_perspective(perspective: str) -> str:
    """Geçerli bir perspektif değilse ValueError fırlatır."""
    if perspective not in config.PERSPECTIVES:
        raise ValueError(f"Geçersiz taraf: {perspective}. Seçenekler: {list(config.PERSPECTIVES)}")
    return perspective


def subject_is_user(sentence_lowered: str, perspective: str) -> bool | None:
    """Özne kullanıcının kendisi mi? (True: kullanıcı, False: karşı taraf, None: taraf yok)."""
    role = detect_subject(sentence_lowered)
    if role is None:
        return None
    return role == perspective
