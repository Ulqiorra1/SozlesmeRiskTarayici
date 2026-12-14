# src/workflow/ocr.py
"""Taranmış PDF'ler ve sözleşme fotoğrafları için OCR (Tesseract) modülü.

- PDF sayfaları PyMuPDF (fitz) ile görüntüye çevrilir; poppler / pdf2image gerekmez.
- Görüntüler OpenCV ile ön işlenir: gri tonlama → gürültü azaltma → 300 DPI'a
  ölçekleme → adaptif eşikleme → eğiklik düzeltme.
- Tesseract dışarıdan kurulan bir programdır. Yolu `config.TESSERACT_CMD` ile
  verilebilir; boşsa PATH'te, sonra Windows varsayılan yolunda aranır.
"""
from __future__ import annotations

import logging
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Union

import config

logger = logging.getLogger(__name__)

OCR_MISSING_MESSAGE = (
    "Bu belge taranmış görünüyor. Okumak için Tesseract OCR kurulmalı "
    "(README'deki OCR kurulumu bölümüne bakın)."
)

# A4 sayfanın 300 DPI'daki yaklaşık genişliği (piksel); DPI bilgisi olmayan fotoğraflar için
A4_WIDTH_300DPI = 2480
MAX_UPSCALE = 3.0
DESKEW_MAX_ANGLE = 5.0
DESKEW_STEP = 0.25


class OcrUnavailableError(RuntimeError):
    """Tesseract veya Türkçe dil paketi bulunamadığında fırlatılır."""


@dataclass
class OcrPageResult:
    """Tek bir görüntünün OCR sonucu."""

    text: str
    confidence: float  # 0–100; kelime yoksa 0
    n_words: int


# --------------------------------------------------------------------------
# Tesseract bulma ve kullanılabilirlik
# --------------------------------------------------------------------------
_STATUS: dict[str, object] = {}


def resolve_tesseract_cmd() -> str | None:
    """Tesseract programının yolunu bulur: TESSERACT_CMD → PATH → Windows varsayılanı."""
    if config.TESSERACT_CMD:
        return config.TESSERACT_CMD if Path(config.TESSERACT_CMD).exists() or shutil.which(config.TESSERACT_CMD) else None
    found = shutil.which("tesseract")
    if found:
        return found
    if Path(config.TESSERACT_WINDOWS_DEFAULT).exists():
        return config.TESSERACT_WINDOWS_DEFAULT
    return None


def _configure() -> bool:
    """pytesseract'ı bulunan Tesseract yoluna yönlendirir; bulunamazsa False döner."""
    try:
        import pytesseract
    except ImportError:
        _STATUS["message"] = "pytesseract paketi kurulu değil (pip install -r requirements.txt)."
        return False
    cmd = resolve_tesseract_cmd()
    if cmd is None:
        _STATUS["message"] = "Tesseract programı bulunamadı (TESSERACT_CMD ayarını veya PATH'i kontrol edin)."
        return False
    pytesseract.pytesseract.tesseract_cmd = cmd
    return True


def is_ocr_available(refresh: bool = False) -> bool:
    """Tesseract kurulu mu ve Türkçe ("tur") dil paketi var mı kontrol eder (sonuç önbelleğe alınır)."""
    if not refresh and "available" in _STATUS:
        return bool(_STATUS["available"])
    available = False
    _STATUS["message"] = ""
    if _configure():
        try:
            import pytesseract

            langs = set(pytesseract.get_languages(config=""))
            if config.OCR_REQUIRED_LANG in langs:
                available = True
                _STATUS["message"] = f"Tesseract {pytesseract.get_tesseract_version()} · diller: {', '.join(sorted(langs))}"
            else:
                _STATUS["message"] = "Tesseract kurulu ancak Türkçe dil paketi (tur) yok."
        except Exception as exc:  # noqa: BLE001 - program bozuk/çalışmıyor olabilir
            _STATUS["message"] = f"Tesseract çalıştırılamadı: {exc}"
    _STATUS["available"] = available
    if not available:
        logger.info("OCR kullanılamıyor: %s", _STATUS["message"])
    return available


def ocr_status_message() -> str:
    """Son kullanılabilirlik kontrolünün açıklaması."""
    is_ocr_available()
    return str(_STATUS.get("message", ""))


def _require_ocr() -> None:
    if not is_ocr_available():
        raise OcrUnavailableError(OCR_MISSING_MESSAGE)


# --------------------------------------------------------------------------
# Görüntü ön işleme (OpenCV)
# --------------------------------------------------------------------------
ImageLike = Union["Image.Image", "np.ndarray", bytes]  # noqa: F821


def _to_gray_array(img: ImageLike):
    """PIL görüntüsü, numpy dizisi veya baytı gri tonlamalı numpy dizisine çevirir."""
    import cv2
    import numpy as np
    from PIL import Image, ImageOps

    if isinstance(img, (bytes, bytearray)):
        from src.workflow.reader import open_image_safely  # piksel sınırı + sıkıştırma bombası koruması

        img = open_image_safely(bytes(img))
    if isinstance(img, Image.Image):
        img = ImageOps.exif_transpose(img)  # telefon fotoğraflarındaki döndürme bilgisi
        if img.mode not in ("L", "RGB"):
            img = img.convert("RGB")
        arr = np.array(img)
    else:
        arr = np.asarray(img)
    if arr.ndim == 3:
        arr = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
    return arr.astype("uint8")


def _image_dpi(img: ImageLike) -> float | None:
    try:
        dpi = img.info.get("dpi")  # type: ignore[union-attr]
        if dpi and float(dpi[0]) > 1:
            return float(dpi[0])
    except AttributeError:
        pass
    return None


def estimate_skew(binary) -> float:
    """İkili (beyaz zemin, siyah yazı) görüntünün eğiklik açısını derece olarak tahmin eder.

    Yatay izdüşüm profili yöntemi: Görüntü küçük açılarla döndürülür; satır
    toplamlarının varyansı en yüksek olan açı (satırların en net ayrıldığı açı) seçilir.
    """
    import cv2
    import numpy as np

    h, w = binary.shape[:2]
    scale = min(1.0, 1000.0 / max(h, w))
    small = cv2.resize(binary, (max(1, int(w * scale)), max(1, int(h * scale))), interpolation=cv2.INTER_AREA)
    ink = (255 - small).astype("float32")
    if ink.sum() == 0:
        return 0.0
    center = (small.shape[1] / 2, small.shape[0] / 2)
    best_angle, best_score = 0.0, -1.0
    for angle in np.arange(-DESKEW_MAX_ANGLE, DESKEW_MAX_ANGLE + 1e-9, DESKEW_STEP):
        m = cv2.getRotationMatrix2D(center, float(angle), 1.0)
        rotated = cv2.warpAffine(ink, m, (small.shape[1], small.shape[0]), flags=cv2.INTER_NEAREST, borderValue=0)
        score = float(np.var(rotated.sum(axis=1)))
        if score > best_score:
            best_angle, best_score = float(angle), score
    return best_angle


def _rotate(gray, angle: float):
    import cv2

    if abs(angle) < 1e-6:
        return gray
    h, w = gray.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    return cv2.warpAffine(gray, m, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=255)


def preprocess_image(img: ImageLike, dpi: float | None = None):
    """OCR öncesi ön işleme; ikili (siyah-beyaz) numpy dizisi döndürür.

    Adımlar: gri tonlama → gürültü azaltma (median) → gerekirse 300 DPI'a ölçekleme
    → adaptif eşikleme → eğiklik düzeltme (deskew).
    """
    import cv2

    dpi = dpi or _image_dpi(img)
    gray = _to_gray_array(img)
    gray = cv2.medianBlur(gray, 3)

    h, w = gray.shape[:2]
    if dpi:
        factor = config.OCR_DPI / dpi
    else:  # DPI bilgisi yok (fotoğraf): genişliği A4 @ 300 DPI'a yaklaştır
        factor = A4_WIDTH_300DPI / w if w < A4_WIDTH_300DPI * 0.8 else 1.0
    # DPI'dan bağımsız üst sınır: büyütme hedef genişliği A4 @ 300 DPI'ı (2480 px) aşmasın;
    # zaten daha geniş görüntüler hiç büyütülmez.
    factor = min(MAX_UPSCALE, factor, A4_WIDTH_300DPI / w)
    if factor > 1.05:
        new_size = (int(round(w * factor)), int(round(h * factor)))
        gray = cv2.resize(gray, new_size, interpolation=cv2.INTER_CUBIC)

    binary = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 15)
    angle = estimate_skew(binary)
    if abs(angle) >= DESKEW_STEP:
        logger.debug("Eğiklik düzeltmesi: %.2f derece", angle)
        binary = _rotate(binary, angle)
        # döndürme ara tonlar üretir; görüntü yeniden ikili hale getirilir
        _, binary = cv2.threshold(binary, 127, 255, cv2.THRESH_BINARY)
    return binary


# --------------------------------------------------------------------------
# OCR
# --------------------------------------------------------------------------
def _data_to_text(data: dict) -> tuple[str, list[float]]:
    """pytesseract.image_to_data çıktısını satır düzenli metne ve kelime güvenlerine çevirir."""
    lines: list[str] = []
    confs: list[float] = []
    current_key: tuple | None = None
    words: list[str] = []
    for i, word in enumerate(data.get("text", [])):
        word = (word or "").strip()
        if not word:
            continue
        try:
            conf = float(data["conf"][i])
        except (TypeError, ValueError):
            conf = -1.0
        if conf >= 0:
            confs.append(conf)
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        if key != current_key:  # yeni satır (paragraf araları boş satır olmadan; birleştirmeyi cleaner yapar)
            if words:
                lines.append(" ".join(words))
            words, current_key = [], key
        words.append(word)
    if words:
        lines.append(" ".join(words))
    return "\n".join(lines), confs


def ocr_image_detail(img: ImageLike, dpi: float | None = None) -> OcrPageResult:
    """Görüntüyü ön işleyip OCR uygular; metin, ortalama güven ve kelime sayısını döndürür."""
    _require_ocr()
    import pytesseract

    processed = preprocess_image(img, dpi=dpi)
    data = pytesseract.image_to_data(
        processed, lang=config.OCR_LANG, config=config.OCR_TESSERACT_CONFIG, output_type=pytesseract.Output.DICT
    )
    text, confs = _data_to_text(data)
    avg = round(sum(confs) / len(confs), 1) if confs else 0.0
    return OcrPageResult(text=text, confidence=avg, n_words=len(confs))


def ocr_image(img: ImageLike, dpi: float | None = None) -> tuple[str, float]:
    """Görüntüden metin okur (lang="tur+eng", "--oem 3 --psm 6").

    Returns:
        (metin, ortalama kelime güveni 0–100)
    """
    res = ocr_image_detail(img, dpi=dpi)
    return res.text, res.confidence


def weighted_confidence(pages: list[OcrPageResult]) -> float | None:
    """Sayfa güvenlerinin kelime sayısıyla ağırlıklı ortalaması."""
    total = sum(p.n_words for p in pages)
    if total == 0:
        return 0.0 if pages else None
    return round(sum(p.confidence * p.n_words for p in pages) / total, 1)


def import_pymupdf():
    """PyMuPDF modülünü döndürür (yeni sürümlerde `pymupdf`, eskilerde `fitz`)."""
    try:
        import pymupdf as fitz
    except ImportError:  # PyMuPDF < 1.24.3
        import fitz
    return fitz


def render_pdf_pages(data: bytes, pages: list[int] | None = None, dpi: int = config.OCR_DPI):
    """PDF sayfalarını PyMuPDF ile PIL görüntülerine çevirir (0 tabanlı sayfa indeksleri)."""
    from PIL import Image

    fitz = import_pymupdf()

    with fitz.open(stream=data, filetype="pdf") as doc:
        indices = list(range(doc.page_count)) if pages is None else pages
        for i in indices:
            rect = doc[i].rect
            pixels = (rect.width / 72 * dpi) * (rect.height / 72 * dpi)
            if pixels > config.OCR_MAX_IMAGE_PIXELS:
                raise ValueError(
                    f"PDF sayfası {i + 1} çok büyük ({pixels / 1e6:.0f} milyon piksel); "
                    f"en fazla {config.OCR_MAX_IMAGE_PIXELS / 1e6:.0f} milyon piksel OCR ile okunabilir."
                )
            pix = doc[i].get_pixmap(dpi=dpi, colorspace=fitz.csGRAY, alpha=False)
            yield i, Image.frombytes("L", (pix.width, pix.height), pix.samples)


def ocr_pdf_detail(
    path_or_bytes: str | Path | bytes, pages: list[int] | None = None, dpi: int = config.OCR_DPI
) -> list[OcrPageResult]:
    """PDF'in istenen sayfalarını (0 tabanlı; None → tümü) OCR ile okur."""
    _require_ocr()
    data = path_or_bytes if isinstance(path_or_bytes, (bytes, bytearray)) else Path(path_or_bytes).read_bytes()
    results: list[OcrPageResult] = []
    for i, image in render_pdf_pages(bytes(data), pages, dpi):
        res = ocr_image_detail(image, dpi=dpi)
        logger.info("OCR sayfa %d: %d kelime, ortalama güven %.1f", i + 1, res.n_words, res.confidence)
        results.append(res)
    return results


def ocr_pdf(
    path_or_bytes: str | Path | bytes, pages: list[int] | None = None, dpi: int = config.OCR_DPI
) -> tuple[list[str], float | None]:
    """PDF'i sayfa sayfa OCR ile okur.

    Returns:
        (sayfa metinleri, kelime sayısıyla ağırlıklı ortalama güven 0–100)
    """
    results = ocr_pdf_detail(path_or_bytes, pages, dpi)
    return [r.text for r in results], weighted_confidence(results)


if __name__ == "__main__":
    import sys

    config.setup_logging()
    print("OCR hazır:", is_ocr_available(), "-", ocr_status_message())
    if len(sys.argv) > 1:
        target = Path(sys.argv[1])
        if target.suffix.lower() == ".pdf":
            texts, conf = ocr_pdf(target)
            print(f"Ortalama güven: {conf}")
            print("\n\n".join(texts)[:2000])
        else:
            from PIL import Image

            text, conf = ocr_image(Image.open(target))
            print(f"Ortalama güven: {conf}")
            print(text[:2000])
