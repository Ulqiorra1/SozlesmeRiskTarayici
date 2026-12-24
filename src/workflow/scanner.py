# src/workflow/scanner.py
"""Risk sözlüğünü yükleyip maddeleri regex kurallarıyla tarayan modül.

Tarama kuralları:
- Pozitif kural eşleşmeleri bulunur; tetik fiili olumsuz olan eşleşmeler ("feshedemez",
  "sona erdiremez", "sınırlanamaz", "sınırlı değildir") atılır. Bir cümledeki aynı
  kategoriye ait tetik fiillerin hepsi olumsuzsa o cümledeki diğer ipuçları
  ("gerekçe göstermeksizin" gibi) da atılır.
- `"party_sensitive": true` kategorilerde (fesih, yenileme) taraf perspektifi uygulanır
  (bkz. `src/workflow/perspective.py`).
- Negatif kurallar yalnızca bir pozitif eşleşmeyle AYNI CÜMLEDE eşleşirse dikkate alınır;
  maddenin başka bir cümlesine eklenen "taraflardan her biri …" puanı düşürmez.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

import config
from config import LEXICON_PATH
from src.models import Clause, Finding, RuleMatch
from src.workflow.cleaner import tr_lower
from src.workflow.perspective import subject_is_user, validate_perspective
from src.workflow.segmenter import sentence_spans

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
    # Yalnızca negatif kurallarda: True ise kuralın eşleşmesiyle ÖRTÜŞEN pozitif eşleşmeler sayılmaz
    # (terim doğrudan olumsuzlanıyor: "cezai şart ödemeksizin"). Puanı yarıya indirmez, terimin kendisini eler.
    suppresses_positives: bool = False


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
    # Taraf perspektifi: hak kullanıcıya tanınmışsa yalnızca bu kısıtlama kuralları risk sayılır
    party_sensitive: bool = False
    user_restriction_rules: list[CompiledRule] = field(default_factory=list)
    # "replace": kısıtlama varsa yalnızca kısıtlama kuralları sayılır (hak var ama sınırlı — fesih);
    # "keep": asıl kurallar da korunur (mekanizma yine işler, yük kullanıcıda — otomatik yenileme)
    user_restriction_mode: str = "replace"


_ESCAPE_OR_TEXT = re.compile(r"\\.|[^\\]+", re.DOTALL)


def _lower_pattern(pattern: str) -> str:
    """Desendeki harfleri `tr_lower` ile küçültür; kaçış dizilerine (\\S, \\W, \\D, \\B…) dokunmaz.

    Tüm deseni küçültmek `\\S`'yi `\\s`'ye çevirip kuralın anlamını sessizce değiştirirdi.
    """
    return "".join(
        part if part.startswith("\\") else tr_lower(part) for part in _ESCAPE_OR_TEXT.findall(pattern)
    )


class RiskLexicon:
    """`data/risk_lexicon.json` dosyasını yükler ve regex'leri derler.

    Kategori ağırlıklarının TEK kaynağı bu dosyadır (`weights`); toplamları 100 olmalıdır.
    """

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
        missing = [k for k in config.CATEGORIES if k not in self.categories]
        if missing:
            raise LexiconError(f"Sözlükte şu kategoriler eksik: {', '.join(missing)}.")
        unknown = [k for k in self.categories if k not in config.CATEGORIES]
        if unknown:
            raise LexiconError(f"Sözlükte tanımsız kategori: {', '.join(unknown)} (config.CATEGORIES'e ekleyin).")
        total = sum(c.weight for c in self.categories.values())
        if abs(total - 100) > 1e-6:
            raise LexiconError(f"Kategori ağırlıklarının toplamı 100 olmalı (şu an {total:g}).")
        logger.info("Risk sözlüğü yüklendi (v%s, %d kategori).", self.version, len(self.categories))

    @property
    def weights(self) -> dict[str, float]:
        """Kategori ağırlıkları (toplam 100) — skor hesabının tek ağırlık kaynağı."""
        return {k: self.categories[k].weight for k in config.CATEGORIES}

    @staticmethod
    def _compile(rule: dict, cat_key: str) -> CompiledRule:
        try:
            regex = re.compile(_lower_pattern(rule["pattern"]), FLAGS)
        except (re.error, KeyError) as exc:
            raise LexiconError(f"{cat_key}/{rule.get('id')}: geçersiz desen ({exc})") from exc
        return CompiledRule(
            id=rule["id"],
            pattern=rule["pattern"],
            regex=regex,
            weight=float(rule.get("weight", 0.0)),
            bonus=float(rule.get("bonus", 0.0)),
            description=rule.get("description", ""),
            suppresses_positives=bool(rule.get("suppresses_positives", False)),
        )

    def _compile_category(self, key: str, cat: dict) -> CategoryRules:
        try:
            weight = float(cat["weight"])
        except (KeyError, TypeError, ValueError) as exc:
            raise LexiconError(f"'{key}' kategorisinin geçerli bir 'weight' değeri yok.") from exc
        return CategoryRules(
            key=key,
            label=cat.get("label", key),
            weight=weight,
            description=cat.get("description", ""),
            rules=[self._compile(r, key) for r in cat.get("rules", [])],
            negative_rules=[self._compile(r, key) for r in cat.get("negative_rules", [])],
            amplifiers=[self._compile(r, key) for r in cat.get("amplifiers", [])],
            party_sensitive=bool(cat.get("party_sensitive", False)),
            user_restriction_rules=[self._compile(r, key) for r in cat.get("user_restriction_rules", [])],
            user_restriction_mode=self._restriction_mode(key, cat),
        )

    @staticmethod
    def _restriction_mode(key: str, cat: dict) -> str:
        mode = cat.get("user_restriction_mode", "replace")
        if mode not in ("replace", "keep"):
            raise LexiconError(f"'{key}': user_restriction_mode 'replace' veya 'keep' olmalı (şu an {mode!r}).")
        return mode

    def label(self, key: str) -> str:
        return self.categories[key].label if key in self.categories else key


# --------------------------------------------------------------------------
# Olumsuz tetik fiiller
# --------------------------------------------------------------------------
_WORD_RE = re.compile(r"[^\W\d_]+")
# "-mez/-maz", "-emez/-amaz" (yeterlilik olumsuzu), "-meyecek/-mayacak" ve "-mezse" gibi devamları
_NEG_SUFFIX = re.compile(r"(?:[ae]?m[ae]z|[ae]?m[ae]y[ae]c[ae][kğ])\w*$")
# (kelime kökü, kategori): tek kelimelik tetik fiiller
_TRIGGER_STEMS: tuple[tuple[str, str], ...] = (
    ("fesh", "tek_tarafli_fesih"),
    ("bitir", "tek_tarafli_fesih"),
    ("sınırlandır", "sorumluluk_reddi"),
    ("sınırla", "sorumluluk_reddi"),
    ("sınırlı", "sorumluluk_reddi"),
    ("yenilen", "otomatik_yenileme"),
    ("uzatıl", "otomatik_yenileme"),
    ("uza", "otomatik_yenileme"),
)
# (isim, fiil kökleri, kategori): iki kelimelik tetikler ("iptal edemez", "sona erdiremez", "son veremez")
_LIGHT_VERBS: tuple[tuple[str, tuple[str, ...], str], ...] = (
    ("iptal", ("ed", "et"), "tek_tarafli_fesih"),
    ("sona", ("erdir",), "tek_tarafli_fesih"),
    ("son", ("ver",), "tek_tarafli_fesih"),
)


@dataclass
class _Trigger:
    category: str
    start: int
    end: int
    negated: bool


def _triggers(lowered: str, start: int = 0, end: int | None = None) -> list[_Trigger]:
    """[start, end) aralığındaki tetik fiilleri ve olumsuz olup olmadıklarını bulur."""
    words = [(m.start(), m.end(), m.group()) for m in _WORD_RE.finditer(lowered, start, len(lowered) if end is None
                                                                        else end)]
    out: list[_Trigger] = []
    skip_next = False
    for i, (s, e, w) in enumerate(words):
        if skip_next:
            skip_next = False
            continue
        nxt = words[i + 1] if i + 1 < len(words) else None
        category = None
        verb, verb_end, after = w, e, nxt
        for noun, stems, cat in _LIGHT_VERBS:
            if w == noun and nxt and nxt[2].startswith(stems):
                category, verb, verb_end = cat, nxt[2], nxt[1]
                after = words[i + 2] if i + 2 < len(words) else None
                skip_next = True
                break
        if category is None:
            category = next((cat for stem, cat in _TRIGGER_STEMS if w.startswith(stem)), None)
        if category is None:
            continue
        negated = bool(_NEG_SUFFIX.search(verb)) or bool(after and after[2].startswith("değil"))
        out.append(_Trigger(category, s, verb_end, negated))
    return out


def _match_negated(lowered: str, span: tuple[int, int]) -> bool:
    """Eşleşmenin bittiği kelime (veya "iptal edemez" gibi kelime çifti) olumsuz bir tetik fiil mi?"""
    end = span[1]
    word_start = end
    while word_start > 0 and lowered[word_start - 1].isalpha():
        word_start -= 1
    window_end = min(len(lowered), end + 40)
    for t in _triggers(lowered, word_start, window_end):
        if t.start <= end - 1 < t.end or t.start == word_start:
            return t.negated
    return False


def _sentence_of(spans: list[tuple[int, int]], pos: int) -> int:
    for i, (s, e) in enumerate(spans):
        if s <= pos < e:
            return i
    return len(spans) - 1


# --------------------------------------------------------------------------
# Tarama
# --------------------------------------------------------------------------
def _dedupe_overlaps(matches: list[RuleMatch]) -> list[RuleMatch]:
    """Çakışan pozitif eşleşmelerden yalnızca en ağır olanı tutar."""
    ordered = sorted(matches, key=lambda m: (-m.weight, m.span[0]))
    kept: list[RuleMatch] = []
    for m in ordered:
        if any(m.span[0] < k.span[1] and k.span[0] < m.span[1] for k in kept):
            continue
        kept.append(m)
    return sorted(kept, key=lambda m: m.span[0])


def _find(rule: CompiledRule, lowered: str, original: str, cat: str, kind: str,
          start: int = 0, end: int | None = None) -> list[RuleMatch]:
    out = []
    for m in rule.regex.finditer(lowered, start, len(lowered) if end is None else end):
        if m.end() == m.start():
            continue
        out.append(
            RuleMatch(
                category=cat,
                rule_id=rule.id,
                pattern=rule.pattern,
                matched_text=original[m.start():m.end()],
                span=(m.start(), m.end()),
                weight=rule.weight if kind in ("positive",) else rule.bonus,
                kind=kind,  # type: ignore[arg-type]
            )
        )
    return out


def _drop_negated(positives: list[RuleMatch], lowered: str, sentences: list[tuple[int, int]],
                  category: str) -> list[RuleMatch]:
    """Olumsuz tetik fiilli eşleşmeleri ve tetikleri tamamen olumsuz cümlelerdeki eşleşmeleri atar."""
    kept = [m for m in positives if not _match_negated(lowered, m.span)]
    negated_sentences = set()
    for i, (s, e) in enumerate(sentences):
        triggers = [t for t in _triggers(lowered, s, e) if t.category == category]
        if triggers and all(t.negated for t in triggers):
            negated_sentences.add(i)
    return [m for m in kept if _sentence_of(sentences, m.span[0]) not in negated_sentences]


def _apply_perspective(
    positives: list[RuleMatch], cat: CategoryRules, lowered: str, original: str,
    sentences: list[tuple[int, int]], perspective: str,
) -> tuple[list[RuleMatch], bool]:
    """Taraf perspektifini uygular. (kalan_pozitifler, yalnızca_kısıtlama_kuralı_mı) döndürür.

    Cümlenin öznesi kullanıcıysa hak kullanıcı lehinedir: o cümledeki pozitifler atılır.
    Cümlede kullanıcıyı kısıtlayan ifade varsa risk sayılır: "replace" kipinde yalnızca kısıtlama
    eşleşmeleri, "keep" kipinde asıl eşleşmeler + kısıtlama eşleşmeleri.
    """
    by_sentence: dict[int, list[RuleMatch]] = {}
    for m in positives:
        by_sentence.setdefault(_sentence_of(sentences, m.span[0]), []).append(m)
    kept: list[RuleMatch] = []
    restriction_only = True
    for idx, matches in sorted(by_sentence.items()):
        s, e = sentences[idx]
        if subject_is_user(lowered[s:e], perspective) is not True:
            kept.extend(matches)  # karşı taraf veya taraf yok → kural olduğu gibi
            restriction_only = False
            continue
        restrictions: list[RuleMatch] = []
        for rule in cat.user_restriction_rules:
            restrictions.extend(_find(rule, lowered, original, cat.key, "positive", s, e)[:1])
        if restrictions and cat.user_restriction_mode == "keep":
            kept.extend(matches)
            restriction_only = False
        kept.extend(restrictions)
    return kept, restriction_only and bool(kept)


def scan_clause(clause: Clause, lexicon: RiskLexicon, perspective: str = config.DEFAULT_PERSPECTIVE) -> list[Finding]:
    """Bir maddeyi tüm kategoriler için tarar; pozitif eşleşme kalan her kategori için bulgu döndürür.

    Bir madde birden fazla kategoriye düşebilir. Negatif kurallar ve artırıcılar
    da `matches` listesine (kind="negative"/"amplifier") eklenir; puanlamayı
    `scorer` modülü yapar.

    Args:
        perspective: Kullanıcının tarafı ("zayif" / "guclu"); fesih ve yenileme kurallarını etkiler.
    """
    validate_perspective(perspective)
    lowered = tr_lower(clause.text)
    sentences = sentence_spans(lowered)
    findings: list[Finding] = []
    for key, cat in lexicon.categories.items():
        positives: list[RuleMatch] = []
        for rule in cat.rules:
            positives.extend(_find(rule, lowered, clause.text, key, "positive"))
        positives = _drop_negated(positives, lowered, sentences, key)
        restriction_only = False
        if cat.party_sensitive and positives:
            positives, restriction_only = _apply_perspective(
                positives, cat, lowered, clause.text, sentences, perspective
            )
        if not positives:
            continue
        positives = _dedupe_overlaps(positives)
        # Doğrudan olumsuzlanan terimler ("cezai şart ödemeksizin"): örtüşen pozitif eşleşmeler sayılmaz
        for rule in cat.negative_rules:
            if not rule.suppresses_positives:
                continue
            for neg in _find(rule, lowered, clause.text, key, "negative"):
                in_risky = {_sentence_of(sentences, m.span[0]) for m in positives}
                if _sentence_of(sentences, neg.span[0]) in in_risky:
                    positives = [m for m in positives if not (m.span[0] < neg.span[1] and neg.span[0] < m.span[1])]
        if not positives:
            continue
        risky_sentences = [sentences[i] for i in {_sentence_of(sentences, m.span[0]) for m in positives}]

        def same_sentence(m: RuleMatch) -> bool:
            return any(m.span[0] < e and s < m.span[1] for s, e in risky_sentences)

        negatives: list[RuleMatch] = []
        for rule in cat.negative_rules:
            if rule.suppresses_positives:
                continue  # yalnızca kendi terimini eler; kalan eşleşmelerin puanını yarıya indirmez
            negatives.extend([m for m in _find(rule, lowered, clause.text, key, "negative") if same_sentence(m)][:1])
        amplifiers: list[RuleMatch] = []
        if not restriction_only:  # kullanıcı lehine ifadeler ("dilediği zaman") kısıtlamayı büyütmez
            for rule in cat.amplifiers:
                amplifiers.extend(_find(rule, lowered, clause.text, key, "amplifier")[:1])
        findings.append(Finding(clause=clause, category=key, matches=positives + negatives + amplifiers))
    return findings


def scan_clauses(clauses: list[Clause], lexicon: RiskLexicon,
                 perspective: str = config.DEFAULT_PERSPECTIVE) -> list[Finding]:
    """Tüm maddeleri tarar."""
    findings: list[Finding] = []
    for clause in clauses:
        findings.extend(scan_clause(clause, lexicon, perspective))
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
    for sample in (
        "Kiraya veren, herhangi bir gerekçe göstermeksizin sözleşmeyi derhal feshedebilir.",
        "Kiraya veren sözleşmeyi tek taraflı olarak feshedemez.",
        "Üye, üyeliğini dilediği zaman sona erdirebilir.",
    ):
        c = Clause(0, "Madde 1", None, sample, 0, len(sample))
        print(sample)
        for f in scan_clause(c, lex):
            print("  ", f.category, [(m.rule_id, m.kind, m.matched_text) for m in f.matches])
