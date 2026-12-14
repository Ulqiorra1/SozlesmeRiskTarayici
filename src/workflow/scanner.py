# src/workflow/scanner.py
"""Risk sözlüğünü yükleyip maddeleri regex kurallarıyla tarayan modül."""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

from config import CATEGORY_WEIGHTS, LEXICON_PATH
from src.models import Clause, Finding, RuleMatch
from src.workflow.cleaner import tr_lower

logger = logging.getLogger(__name__)

FLAGS = re.IGNORECASE | re.UNICODE


class LexiconError(Exception):
    """Risk sözlüğü yüklenemediğinde veya geçersiz olduğunda fırlatılır."""


@dataclass
class CompiledRule:
    """Önceden derlenmiş tek bir kural."""

    id: str
    pattern: str
    regex: re.Pattern
    weight: float = 0.0
    bonus: float = 0.0
    description: str = ""


@dataclass
class CategoryRules:
    """Bir kategoriye ait derlenmiş kurallar."""

    key: str
    label: str
    weight: float
    description: str
    rules: list[CompiledRule] = field(default_factory=list)
    negative_rules: list[CompiledRule] = field(default_factory=list)
    amplifiers: list[CompiledRule] = field(default_factory=list)


class RiskLexicon:
    """`data/risk_lexicon.json` dosyasını yükler ve regex'leri derler."""

    def __init__(self, path: Path | str = LEXICON_PATH) -> None:
        self.path = Path(path)
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            raise LexiconError(f"Risk sözlüğü bulunamadı: {self.path}") from exc
        except json.JSONDecodeError as exc:
            raise LexiconError(f"Risk sözlüğü geçerli JSON değil: {exc}") from exc
        self.version: str = raw.get("version", "?")
        self.categories: dict[str, CategoryRules] = {}
        for key, cat in raw.get("categories", {}).items():
            self.categories[key] = self._compile_category(key, cat)
        if not self.categories:
            raise LexiconError("Risk sözlüğünde kategori yok.")
        total = sum(c.weight for c in self.categories.values())
        if abs(total - 100) > 1e-6:
            raise LexiconError(f"Kategori ağırlıklarının toplamı 100 olmalı (şu an {total}).")
        for key in CATEGORY_WEIGHTS:
            if key not in self.categories:
                raise LexiconError(f"Sözlükte '{key}' kategorisi eksik.")
        logger.info("Risk sözlüğü yüklendi (v%s, %d kategori).", self.version, len(self.categories))

    @staticmethod
    def _compile(rule: dict, cat_key: str) -> CompiledRule:
        try:
            regex = re.compile(tr_lower(rule["pattern"]), FLAGS)
        except (re.error, KeyError) as exc:
            raise LexiconError(f"{cat_key}/{rule.get('id')}: geçersiz desen ({exc})") from exc
        return CompiledRule(
            id=rule["id"],
            pattern=rule["pattern"],
            regex=regex,
            weight=float(rule.get("weight", 0.0)),
            bonus=float(rule.get("bonus", 0.0)),
            description=rule.get("description", ""),
        )

    def _compile_category(self, key: str, cat: dict) -> CategoryRules:
        return CategoryRules(
            key=key,
            label=cat.get("label", key),
            weight=float(cat.get("weight", 0)),
            description=cat.get("description", ""),
            rules=[self._compile(r, key) for r in cat.get("rules", [])],
            negative_rules=[self._compile(r, key) for r in cat.get("negative_rules", [])],
            amplifiers=[self._compile(r, key) for r in cat.get("amplifiers", [])],
        )

    def label(self, key: str) -> str:
        return self.categories[key].label if key in self.categories else key


def _dedupe_overlaps(matches: list[RuleMatch]) -> list[RuleMatch]:
    """Çakışan pozitif eşleşmelerden yalnızca en ağır olanı tutar."""
    ordered = sorted(matches, key=lambda m: (-m.weight, m.span[0]))
    kept: list[RuleMatch] = []
    for m in ordered:
        if any(m.span[0] < k.span[1] and k.span[0] < m.span[1] for k in kept):
            continue
        kept.append(m)
    return sorted(kept, key=lambda m: m.span[0])


def _find(rule: CompiledRule, lowered: str, original: str, cat: str, kind: str) -> list[RuleMatch]:
    out = []
    for m in rule.regex.finditer(lowered):
        if m.end() == m.start():
            continue
        out.append(
            RuleMatch(
                category=cat,
                rule_id=rule.id,
                pattern=rule.pattern,
                matched_text=original[m.start():m.end()],
                span=(m.start(), m.end()),
                weight=rule.weight if kind == "positive" else rule.bonus,
                kind=kind,  # type: ignore[arg-type]
            )
        )
    return out


def scan_clause(clause: Clause, lexicon: RiskLexicon) -> list[Finding]:
    """Bir maddeyi tüm kategoriler için tarar; pozitif eşleşme olan her kategori için bulgu döndürür.

    Bir madde birden fazla kategoriye düşebilir. Negatif kurallar ve artırıcılar
    da `matches` listesine (kind="negative"/"amplifier") eklenir; puanlamayı
    `scorer` modülü yapar.
    """
    lowered = tr_lower(clause.text)
    findings: list[Finding] = []
    for key, cat in lexicon.categories.items():
        positives: list[RuleMatch] = []
        for rule in cat.rules:
            positives.extend(_find(rule, lowered, clause.text, key, "positive"))
        if not positives:
            continue
        positives = _dedupe_overlaps(positives)
        negatives: list[RuleMatch] = []
        for rule in cat.negative_rules:
            negatives.extend(_find(rule, lowered, clause.text, key, "negative")[:1])
        amplifiers: list[RuleMatch] = []
        for rule in cat.amplifiers:
            amplifiers.extend(_find(rule, lowered, clause.text, key, "amplifier")[:1])
        findings.append(Finding(clause=clause, category=key, matches=positives + negatives + amplifiers))
    return findings


def scan_clauses(clauses: list[Clause], lexicon: RiskLexicon) -> list[Finding]:
    """Tüm maddeleri tarar."""
    findings: list[Finding] = []
    for clause in clauses:
        findings.extend(scan_clause(clause, lexicon))
    return findings


CONTRACT_TYPE_KEYWORDS: dict[str, list[str]] = {
    "kira": ["kira", "kiracı", "kiraya veren", "kiralanan", "mecur", "depozito", "taşınmaz"],
    "iş": ["işçi", "işveren", "iş sözleşmesi", "ücret", "çalışan", "mesai", "personel"],
    "abonelik": ["abone", "abonelik", "taahhüt", "hizmet sağlayıcı", "tarife", "üyelik", "paket"],
}


def detect_contract_type(text: str) -> str:
    """Başlık (ilk 300 karakter, 5 kat ağırlık) ve anahtar kelime sıklığıyla sözleşme türünü tahmin eder."""
    lowered = tr_lower(text)
    head = lowered[:300]
    scores: dict[str, float] = {}
    for kind, words in CONTRACT_TYPE_KEYWORDS.items():
        score = 0.0
        for w in words:
            pattern = re.compile(r"\b" + re.escape(w))
            score += len(pattern.findall(lowered)) + 5 * len(pattern.findall(head))
        scores[kind] = score
    best = max(scores, key=lambda k: scores[k])
    return best if scores[best] >= 3 else "bilinmiyor"


if __name__ == "__main__":
    lex = RiskLexicon()
    c = Clause(0, "Madde 1", None, "Kiraya veren, herhangi bir gerekçe göstermeksizin sözleşmeyi derhal feshedebilir.", 0, 80)
    for f in scan_clause(c, lex):
        print(f.category, [(m.rule_id, m.kind, m.matched_text) for m in f.matches])
