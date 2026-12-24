# src/tools/rag.py
"""TF-IDF tabanlı hafif hibrit getirici (RAG).

Karakter n-gram (3–5, `char_wb`) ve kelime düzeyi iki TF-IDF vektörleyicisinin
kosinüs benzerlikleri 0,5 / 0,5 ağırlıkla birleştirilir. Türkçenin sondan
eklemeli yapısında karakter n-gramları ek farklılıklarına karşı dayanıklıdır;
kelime düzeyi vektörleyici ise tam terim eşleşmelerini ödüllendirir.

Güvenlik: İndeks diske pickle/joblib ile YAZILMAZ ve diskten yüklenmez (pickle dosyası
değiştirilirse yüklenirken keyfi kod çalıştırabilir). Bilgi tabanı küçük olduğundan TF-IDF
her açılışta bellekte yeniden kurulur (milisaniyeler sürer).
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel

import config
from src.models import LegalNote
from src.workflow.cleaner import tr_lower

logger = logging.getLogger(__name__)

FRONT_MATTER_RE = re.compile(r"^---\s*\n(?P<meta>.*?)\n---\s*\n(?P<body>.*)$", re.DOTALL)


@dataclass
class KnowledgeNote:
    """Bilgi tabanındaki tek bir not."""

    doc_id: str
    title: str
    source: str
    categories: list[str]
    text: str
    path: str = ""
    contract_types: list[str] = field(default_factory=list)
    # İsteğe bağlı koşul (başlıkta `applies_when: <regex>`): not YALNIZCA bulgunun madde metni (küçük harfe
    # çevrilmiş) bu düzenli ifadeyle eşleşirse getirilir. Boşsa koşul yoktur.
    applies_when: str = ""

    def applies_to(self, text: str) -> bool:
        """Not, verilen metin için getirilebilir mi? Koşulsuz notlar her metin için uygundur."""
        return not self.applies_when or re.search(self.applies_when, tr_lower(text)) is not None

    @property
    def index_text(self) -> str:
        """Vektörleştirmede kullanılan metin (başlık iki kez: ağırlıklandırma)."""
        cats = " ".join(config.CATEGORY_LABELS.get(c, c) for c in self.categories)
        return f"{self.title}. {self.title}. {self.source}. {cats}. {self.text}"


def _parse_list(raw: str) -> list[str]:
    """"[a, b]" biçimindeki başlık değerini listeye çevirir."""
    return [c.strip() for c in raw.strip("[] ").split(",") if c.strip()]


def parse_note(path: Path) -> KnowledgeNote:
    """YAML benzeri başlıklı bir Markdown notunu ayrıştırır."""
    content = path.read_text(encoding="utf-8")
    m = FRONT_MATTER_RE.match(content.strip())
    if not m:
        return KnowledgeNote(path.stem, path.stem, "Bilinmiyor", [], content.strip(), str(path))
    meta: dict[str, str] = {}
    for line in m.group("meta").splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip()
    categories = _parse_list(meta.get("categories", "[]"))
    contract_types = _parse_list(meta.get("contract_types", "[]"))
    return KnowledgeNote(
        doc_id=meta.get("id", path.stem),
        title=meta.get("title", path.stem),
        source=meta.get("source", "Bilinmiyor"),
        categories=categories,
        text=m.group("body").strip(),
        path=str(path),
        contract_types=contract_types,
        applies_when=meta.get("applies_when", ""),
    )


class KnowledgeBase:
    """RAG bilgi tabanı: notları yükler, TF-IDF indeksini bellekte kurar ve sorgular."""

    def __init__(self, directory: Path | str = config.KNOWLEDGE_BASE_DIR) -> None:
        self.directory = Path(directory)
        files = sorted(self.directory.glob("*.md"))
        if not files:
            raise FileNotFoundError(f"Bilgi tabanında not bulunamadı: {self.directory}")
        self.notes = [parse_note(p) for p in files]
        for n in self.notes:  # bozuk koşul açılışta, anlaşılır bir hatayla yakalanır
            try:
                re.compile(n.applies_when)
            except re.error as exc:
                raise ValueError(f"{n.doc_id}: geçersiz applies_when düzenli ifadesi: {exc}") from exc
        self._build()

    def _build(self) -> None:
        docs = [n.index_text for n in self.notes]
        self.char_vec = TfidfVectorizer(
            analyzer="char_wb", ngram_range=(3, 5), preprocessor=tr_lower, sublinear_tf=True
        )
        self.word_vec = TfidfVectorizer(
            analyzer="word", preprocessor=tr_lower, token_pattern=r"(?u)\b\w\w+\b", sublinear_tf=True
        )
        self.char_matrix = self.char_vec.fit_transform(docs)
        self.word_matrix = self.word_vec.fit_transform(docs)
        logger.info("RAG indeksi bellekte kuruldu (%d not).", len(self.notes))

    def similarities(self, query: str) -> np.ndarray:
        """Sorgunun tüm notlara hibrit benzerliğini döndürür."""
        char_sim = linear_kernel(self.char_vec.transform([query]), self.char_matrix).ravel()
        word_sim = linear_kernel(self.word_vec.transform([query]), self.word_matrix).ravel()
        return config.RAG_CHAR_WEIGHT * char_sim + config.RAG_WORD_WEIGHT * word_sim

    def retrieve(
        self,
        query: str,
        category: str | None = None,
        k: int = config.RAG_TOP_K,
        contract_type: str | None = None,
        context_text: str | None = None,
    ) -> list[LegalNote]:
        """En ilgili `k` notu döndürür.

        Kategori verilirse o kategoriye etiketli notlara +0,2 bonus eklenir.
        Sözleşme türü verilirse, türü etiketli notlar türle uyuşuyorsa +0,1,
        uyuşmuyorsa -0,1 düzeltme alır (ör. kira maddesine İş Kanunu notu gelmesin).
        Hibrit kosinüs benzerliği 0,05'in altında kalan notlar döndürülmez.
        `applies_when` koşulu olan notlar yalnızca `context_text` (verilmezse sorgu) koşulu sağlıyorsa getirilir.
        """
        if not query.strip():
            return []
        sims = self.similarities(query)
        scored: list[tuple[float, float, KnowledgeNote]] = []
        condition_text = context_text if context_text is not None else query
        for sim, note in zip(sims, self.notes):
            if sim < config.RAG_MIN_SIMILARITY or not note.applies_to(condition_text):
                continue
            bonus = config.RAG_CATEGORY_BONUS if category and category in note.categories else 0.0
            if contract_type and contract_type != "bilinmiyor" and note.contract_types:
                bonus += config.RAG_TYPE_BONUS if contract_type in note.contract_types else -config.RAG_TYPE_BONUS
            scored.append((float(sim) + bonus, float(sim), note))
        scored.sort(key=lambda x: (-x[0], x[2].doc_id))
        return [
            LegalNote(
                doc_id=n.doc_id, title=n.title, source=n.source, text=n.text,
                score=round(s, 4), categories=list(n.categories), raw_similarity=round(raw, 4),
            )
            for s, raw, n in scored[:k]
        ]

    def notes_for_category(self, category: str) -> list[KnowledgeNote]:
        return [n for n in self.notes if category in n.categories]


if __name__ == "__main__":
    config.setup_logging()
    kb = KnowledgeBase()
    for q, c in [("cezai şart", None), ("rekabet yasağı 3 yıl", "gizlilik_rekabet_yasagi"),
                 ("kiraya veren dilediği zaman fesheder", "tek_tarafli_fesih")]:
        print(q, "→", [(n.doc_id, n.score) for n in kb.retrieve(q, c)])
