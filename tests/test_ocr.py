# tests/test_ocr.py
"""OCR (taranmış PDF / fotoğraf) testleri.

Tesseract gerektiren testler, Tesseract veya Türkçe dil paketi kurulu değilse
`pytest.mark.skipif` ile atlanır. OCR temizliği ve "Tesseract yok" davranışı
testleri her ortamda çalışır.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

import config
from src.agents.orchestrator import Orchestrator
from src.workflow import ocr, reader
from src.workflow.cleaner import clean_text, fix_ocr_errors, tr_lower
from src.workflow.reader import DocumentReadError, read_document, read_document_ex

ROOT = Path(__file__).resolve().parents[1]
SCANNED_PDF = config.CONTRACTS_DIR / "kira_sozlesmesi_taranmis.pdf"
PHOTO = config.CONTRACTS_DIR / "kira_sozlesmesi_foto.jpg"

OCR_READY = ocr.is_ocr_available()
needs_ocr = pytest.mark.skipif(not OCR_READY, reason="Tesseract OCR veya Türkçe dil paketi (tur) kurulu değil")


def _load_generator():
    spec = importlib.util.spec_from_file_location("gen", ROOT / "scripts" / "generate_sample_contracts.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


@pytest.fixture(scope="module")
def scanned_samples(tmp_path_factory) -> tuple[Path, Path]:
    """Taranmış PDF ve fotoğraf örnekleri (yoksa geçici klasöre üretilir)."""
    if SCANNED_PDF.exists() and PHOTO.exists():
        return SCANNED_PDF, PHOTO
    out = tmp_path_factory.mktemp("ocr_samples")
    pdf, jpg = _load_generator().write_scanned_samples(out)
    return pdf, jpg


@pytest.fixture(scope="module")
def scanned_read(scanned_samples) -> reader.ReadResult:
    return read_document_ex(scanned_samples[0])


# --------------------------------------------------------------------------
# Tesseract gerektiren testler
# --------------------------------------------------------------------------
@needs_ocr
def test_scanned_pdf_has_no_text_layer(scanned_samples):
    assert all(len(p.strip()) < config.OCR_MIN_PAGE_CHARS for p in reader._extract_pdf_text(scanned_samples[0].read_bytes()))


@needs_ocr
def test_scanned_pdf_reads_key_terms(scanned_read):
    assert scanned_read.used_ocr
    assert scanned_read.ocr_pages and scanned_read.ocr_pages[0] == 1
    assert scanned_read.ocr_confidence is not None and 0 < scanned_read.ocr_confidence <= 100
    cleaned, _ = clean_text(scanned_read.text, scanned_read.page_spans, ocr=True)
    low = tr_lower(cleaned)
    assert "cezai şart" in low
    assert "fesih" in low


@needs_ocr
def test_scanned_pdf_scan_finds_at_least_three_categories(scanned_samples, lexicon, kb, explanations):
    result = Orchestrator("regex_rag", lexicon=lexicon, kb=kb, explanations=explanations).scan(scanned_samples[0])
    assert result.used_ocr
    assert result.ocr_confidence is not None
    assert result.ocr_raw_text
    categories = {f.category for f in result.risky_findings}
    assert len(categories) >= 3, categories
    assert result.to_dict()["used_ocr"] is True


@needs_ocr
def test_photo_is_read_with_ocr(scanned_samples):
    res = read_document_ex(scanned_samples[1])
    assert res.used_ocr and res.ocr_pages == [1]
    assert "kira" in tr_lower(res.text)


@needs_ocr
def test_multiple_photos_are_joined_in_file_name_order(scanned_samples):
    data = scanned_samples[1].read_bytes()
    res = read_document_ex([("sayfa10.jpg", data), ("sayfa2.jpg", data)])
    assert res.ocr_pages == [1, 2]
    assert len(res.page_spans) == 2
    assert res.ocr_text.index("sayfa2.jpg") < res.ocr_text.index("sayfa10.jpg")


@needs_ocr
def test_ocr_image_returns_text_and_confidence(scanned_samples):
    from PIL import Image

    text, conf = ocr.ocr_image(Image.open(scanned_samples[1]))
    assert text.strip()
    assert 0 <= conf <= 100


@needs_ocr
def test_digital_pdf_does_not_use_ocr():
    pdf = config.CONTRACTS_DIR / "kira_sozlesmesi_2.pdf"
    if not pdf.exists():
        pytest.skip("Örnek PDF yok")
    res = read_document_ex(pdf)
    assert not res.used_ocr and res.ocr_confidence is None and res.ocr_pages == []


# --------------------------------------------------------------------------
# Her ortamda çalışan testler
# --------------------------------------------------------------------------
def test_missing_tesseract_gives_clear_error_for_scanned_pdf(scanned_samples, monkeypatch):
    monkeypatch.setattr(ocr, "is_ocr_available", lambda refresh=False: False)
    with pytest.raises(DocumentReadError) as exc:
        read_document(scanned_samples[0])
    assert "Tesseract OCR kurulmalı" in str(exc.value)


def test_missing_tesseract_gives_clear_error_for_photo(scanned_samples, monkeypatch):
    monkeypatch.setattr(ocr, "is_ocr_available", lambda refresh=False: False)
    with pytest.raises(DocumentReadError, match="Tesseract OCR kurulmalı"):
        read_document_ex(scanned_samples[1])


def test_multiple_files_must_be_images():
    with pytest.raises(DocumentReadError, match="yalnızca fotoğraflar"):
        read_document_ex([("a.txt", b"metin"), ("b.jpg", b"x")])


def test_unsupported_extension_message_lists_images():
    with pytest.raises(DocumentReadError, match="JPG"):
        read_document(b"x", "belge.gif")


def test_preprocess_image_returns_binary(scanned_samples):
    pytest.importorskip("cv2")
    import numpy as np
    from PIL import Image

    out = ocr.preprocess_image(Image.open(scanned_samples[1]))
    assert out.ndim == 2
    assert set(np.unique(out)) <= {0, 255}


def test_estimate_skew_detects_rotation():
    cv2 = pytest.importorskip("cv2")
    import numpy as np

    img = np.full((600, 800), 255, dtype=np.uint8)
    for y in range(60, 560, 30):
        cv2.line(img, (60, y), (740, y), 0, 3)
    m = cv2.getRotationMatrix2D((400, 300), 2.0, 1.0)
    rotated = cv2.warpAffine(img, m, (800, 600), borderValue=255)
    assert abs(ocr.estimate_skew(rotated) + 2.0) <= 0.5


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Madcle 7 – CEZAİ ŞART", "Madde 7 – CEZAİ ŞART"),
        ("Maclde 3", "Madde 3"),
        ("MADCLE 4 – FESİH", "MADDE 4 – FESİH"),
        ("Madde l – TARAFLAR", "Madde 1 – TARAFLAR"),
        ("bedel l0.0O0 TL olup", "bedel 10.000 TL olup"),
        ("tutar 25. 000T L dir", "tutar 25.000 TL dir"),
        ("tutar 5.000 T L", "tutar 5.000 TL"),
        ("i 3.2 Kiracı", "3.2 Kiracı"),
        ("halinde | yenilenir", "halinde yenilenir"),
        ("söz-\nleşme", "sözleşme"),
    ],
)
def test_fix_ocr_errors(raw, expected):
    assert fix_ocr_errors(raw) == expected


def test_fix_ocr_errors_drops_symbol_only_lines():
    assert fix_ocr_errors("MADDE 1\n~ |\n—\nmetin") == "MADDE 1\n\nmetin"


def test_fix_ocr_errors_keeps_normal_words():
    text = "Kira bedeli 25.000 TL'dir. I. BÖLÜM Ölçü Maddeler Ilık"
    assert fix_ocr_errors(text) == text


def test_ocr_fixes_only_applied_when_used_ocr():
    raw = "Madcle 1 – FESİH\nKiraya Veren sözleşmeyi feshedebilir."
    assert "Madcle" in clean_text(raw)[0]
    assert "Madde 1" in clean_text(raw, ocr=True)[0]
