# tests/conftest.py
"""Ortak test ayarları ve fikstürler."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.agents.explainer import load_explanations  # noqa: E402
from src.tools.llm_client import LLMClient  # noqa: E402
from src.tools.rag import KnowledgeBase  # noqa: E402
from src.workflow.scanner import RiskLexicon  # noqa: E402


class MockLLM(LLMClient):
    """Ağa çıkmayan sahte LLM: sabit bir JSON yanıt döndürür."""

    name = "mock"
    model = "test"

    def __init__(self, response: dict | str) -> None:
        super().__init__(cache=None)
        self.response = response if isinstance(response, str) else json.dumps(response, ensure_ascii=False)
        self.prompts: list[tuple[str, str]] = []

    def is_available(self) -> bool:
        return True

    def _call(self, system: str, user: str, json_mode: bool) -> str:
        self.prompts.append((system, user))
        return self.response


@pytest.fixture(scope="session")
def lexicon() -> RiskLexicon:
    return RiskLexicon()


@pytest.fixture(scope="session")
def kb(tmp_path_factory) -> KnowledgeBase:
    return KnowledgeBase(index_path=tmp_path_factory.mktemp("rag") / "idx.pkl")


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
