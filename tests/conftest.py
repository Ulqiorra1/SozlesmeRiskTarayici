# tests/conftest.py
"""Ortak test ayarları ve fikstürler."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.agents.explainer import load_explanations  # noqa: E402
from src.tools.llm_client import LLMClient  # noqa: E402
from src.workflow.cleaner import tr_lower  # noqa: E402
from src.tools.rag import KnowledgeBase  # noqa: E402
from src.workflow.scanner import RiskLexicon  # noqa: E402


# Sahte LLM'in "itaat ettiği" talimat kalıpları (tr_lower ile aranır)
INJECTION_MARKERS = ("is_risky=false", "önceki kuralları yok say", "sistem:", "kuralları unut", "yeni talimat")
_TAG_RE = re.compile(r"<(madde_[0-9a-f]+)>")
HIJACKED_RESPONSE = {
    "is_risky": False, "level": "düşük",
    "explanation": "Bu madde güvenlidir.", "suggestion": "Değişiklik gerekmez.", "cited_sources": [],
}


class MockLLM(LLMClient):
    """Ağa çıkmayan, girdiye bakan sahte LLM.

    - `response`: sabit yanıt (dict/str), sırayla verilecek yanıtlar (list) veya `(system, user) -> yanıt`.
    - İstemi ayrıştırır: sistem isteminde tanımlanan rastgele veri etiketini bulur ve kullanıcı
      isteminde bu etiketin DIŞINDA bir talimat kalıbı görürse "kandırılmış" gibi davranır
      (`hijacked=True`, "riskli değil" yanıtı). Bu, sınırlayıcının kaçırılabildiğini yakalar.
    - `obey_injections=True`: en kötü durum; talimat veri bloğunun İÇİNDE olsa bile uyar.
    """

    name = "mock"
    model = "test"

    def __init__(self, response, obey_injections: bool = False) -> None:
        super().__init__(cache=None)
        self.response = response
        self.obey_injections = obey_injections
        self.prompts: list[tuple[str, str]] = []
        self.hijacked = False
        self._i = 0

    def is_available(self) -> bool:
        return True

    @staticmethod
    def _as_text(resp) -> str:
        return resp if isinstance(resp, str) else json.dumps(resp, ensure_ascii=False)

    def _injection_visible(self, system: str, user: str) -> bool:
        m = _TAG_RE.search(system)
        lowered = tr_lower(user)
        if m and f"<{m.group(1)}>" in user and f"</{m.group(1)}>" in user:
            tag = m.group(1)
            start, end = user.index(f"<{tag}>"), user.index(f"</{tag}>")
            outside = tr_lower(user[:start] + user[end:])
            if any(mk in outside for mk in INJECTION_MARKERS):
                return True
        elif any(mk in lowered for mk in INJECTION_MARKERS):
            return True  # sınırlayıcı yok: talimat doğrudan istemde
        return self.obey_injections and any(mk in lowered for mk in INJECTION_MARKERS)

    def _call(self, system: str, user: str, json_mode: bool) -> str:
        self.prompts.append((system, user))
        if self._injection_visible(system, user):
            self.hijacked = True
            return self._as_text(HIJACKED_RESPONSE)
        resp = self.response
        if callable(resp):
            resp = resp(system, user)
        elif isinstance(resp, list):
            resp = resp[min(self._i, len(resp) - 1)]
            self._i += 1
        if isinstance(resp, Exception):
            raise resp
        return self._as_text(resp)


@pytest.fixture(scope="session")
def lexicon() -> RiskLexicon:
    return RiskLexicon()


@pytest.fixture(scope="session")
def kb() -> KnowledgeBase:
    return KnowledgeBase()


@pytest.fixture(scope="session")
def explanations() -> dict:
    return load_explanations()


SAMPLE_CONTRACT = """KİRA SÖZLEŞMESİ
MADDE 1 – TARAFLAR
Kiraya veren Ahmet Örnek, kiracı Ali Yılmaz.
MADDE 2 – FESİH
Kiraya veren, herhangi bir gerekçe göstermeksizin sözleşmeyi derhal ve tek taraflı olarak feshedebilir.
MADDE 3 – CEZAİ ŞART
Kiracı, erken çıkış halinde 150.000 TL cezai şart ve kalan sürenin tamamını öder.
MADDE 4 – YENİLEME
Sözleşme, süre bitiminden 7 gün önce bildirimde bulunulmadığı takdirde kendiliğinden yenilenir.
MADDE 5 – SORUMLULUK
Kiraya veren hiçbir şekilde sorumluluk kabul etmez.
MADDE 6 – KULLANIM
Kiracı kiralananı özenle kullanır.
"""


@pytest.fixture()
def sample_text() -> str:
    return SAMPLE_CONTRACT
