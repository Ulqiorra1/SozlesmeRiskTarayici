# src/workflow/reader.py
"""PDF / DOCX / TXT ve fotoğraf (JPG, JPEG, PNG) dosyalarını okuyan modül.

`read_document` → (metin, sayfa_aralıkları) döndürür (geriye dönük uyumlu).
`read_document_ex` → OCR bilgisini de taşıyan `ReadResult` döndürür.

Sayfa aralıkları, birleştirilmiş metin içindeki her sayfanın (başlangıç, bitiş)
karakter konumlarıdır. Sayfa bilgisi olmayan biçimlerde (DOCX, TXT) tek bir
aralık döner; birden fazla fotoğrafta her fotoğraf bir sayfadır.

OCR: PDF'te bir sayfadan 30 karakterden az metin çıkarsa sayfa "taranmış"
sayılır ve yalnızca o sayfaya OCR uygulanır (karışık PDF'ler için sayfa bazlı
karar). Fotoğraflar doğrudan OCR ile okunur.
"""
from __future__ import annotations

import io
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, BinaryIO, Sequence, Union

import config

logger = logging.getLogger(__name__)

PathOrBytes = Union[str, Path, bytes, BinaryIO]
# Birden fazla dosya (ör. çok sayfalı sözleşmenin fotoğrafları): (ad, bayt) çiftleri,
# dosya yolları veya Streamlit UploadedFile nesneleri
MultiSource = Sequence[Union[tuple[str, bytes], str, Path, Any]]
PAGE_SEPARATOR = "\n\n"


class DocumentReadError(Exception):
    """Belge okunamadığında fırlatılan özel istisna."""


@dataclass
class ReadResult:
    """Okuma sonucu: metin, sayfa aralıkları ve OCR bilgisi."""

    text: str
    page_spans: list[tuple[int, int]]
    used_ocr: bool = False
    ocr_confidence: float | None = None   # 0–100, OCR kullanılmadıysa None
    ocr_pages: list[int] = field(default_factory=list)  # OCR uygulanan sayfalar (1 tabanlı)
    ocr_text: str = ""                    # OCR ile okunan ham metin (temizlik öncesi)
    warnings: list[str] = field(default_factory=list)

    def as_tuple(self) -> tuple[str, list[tuple[int, int]]]:
        return self.text, self.page_spans


def _to_bytes(source: PathOrBytes) -> bytes:
    """Yol, bytes veya dosya benzeri nesneden ham baytları alır."""
    if isinstance(source, (bytes, bytearray)):
        return bytes(source)
    if isinstance(source, (str, Path)):
        path = Path(source)
        if not path.exists():
            raise DocumentReadError(f"Dosya bulunamadı: {path}")
        return path.read_bytes()
    if hasattr(source, "getvalue"):  # Streamlit UploadedFile / BytesIO
        return source.getvalue()
    if hasattr(source, "read"):
        return source.read()
    raise DocumentReadError("Desteklenmeyen girdi türü.")


def _join_pages(pages: list[str]) -> tuple[str, list[tuple[int, int]]]:
    """Sayfa metinlerini birleştirir ve sayfa aralıklarını hesaplar."""
    spans: list[tuple[int, int]] = []
    parts: list[str] = []
    pos = 0
    for i, page in enumerate(pages):
        if i > 0:
            parts.append(PAGE_SEPARATOR)
            pos += len(PAGE_SEPARATOR)
        parts.append(page)
        spans.append((pos, pos + len(page)))
        pos += len(page)
    return "".join(parts), spans


def _extract_pdf_text(data: bytes) -> list[str]:
    """PDF'in metin katmanını önce pdfplumber, olmazsa PyPDF2 ile sayfa sayfa okur."""
    pages: list[str] = []
    try:
        import pdfplumber

        with pdfplumber.open(io.BytesIO(data)) as pdf:
            pages = [(page.extract_text() or "") for page in pdf.pages]
    except Exception as exc:  # noqa: BLE001
        logger.warning("pdfplumber başarısız oldu (%s); PyPDF2 deneniyor.", exc)
        pages = []

    if not any(p.strip() for p in pages):
        try:
            from PyPDF2 import PdfReader

            reader = PdfReader(io.BytesIO(data))
            fallback = [(page.extract_text() or "") for page in reader.pages]
            if fallback:
                pages = fallback
        except Exception as exc:  # noqa: BLE001
            logger.warning("PyPDF2 de başarısız oldu: %s", exc)
    return pages


def _pdf_page_count(data: bytes) -> int:
    """Metin katmanı okunamayan PDF'ler için sayfa sayısını PyMuPDF ile bulur."""
    try:
        from src.workflow.ocr import import_pymupdf

        fitz = import_pymupdf()
        with fitz.open(stream=data, filetype="pdf") as doc:
            return doc.page_count
    except Exception as exc:  # noqa: BLE001
        logger.warning("PDF sayfa sayısı okunamadı: %s", exc)
        return 0


def _read_pdf(data: bytes) -> ReadResult:
    """PDF'i okur; metni olmayan ("taranmış") sayfalara yalnızca onlara OCR uygular."""
    from src.workflow import ocr

    pages = _extract_pdf_text(data)
    if not pages:
        pages = [""] * _pdf_page_count(data)
    if not pages:
        raise DocumentReadError("PDF açılamadı veya hiç sayfa içermiyor.")

    scanned = [i for i, p in enumerate(pages) if len(p.strip()) < config.OCR_MIN_PAGE_CHARS]
    all_scanned = len(scanned) == len(pages)
    result = ReadResult(text="", page_spans=[])
    if scanned and ocr.is_ocr_available():
        _check_ocr_page_limit(len(scanned))
    if scanned:
        if not ocr.is_ocr_available():
            if all_scanned:
                raise DocumentReadError(ocr.OCR_MISSING_MESSAGE)
            # Karışık PDF: metinli sayfalarla devam edilir, kullanıcı uyarılır
            if any(not pages[i].strip() for i in scanned):
                result.warnings.append(
                    f"⚠️ {len(scanned)} sayfa taranmış görünüyor ancak Tesseract OCR kurulu olmadığı için "
                    "okunamadı; bu sayfalardaki maddeler taramaya dahil değil."
                )
        else:
            try:
                ocr_results = ocr.ocr_pdf_detail(data, scanned)
            except ocr.OcrUnavailableError as exc:
                raise DocumentReadError(str(exc)) from exc
            except Exception as exc:  # noqa: BLE001
                raise DocumentReadError(f"OCR sırasında hata oluştu: {exc}") from exc
            used: list[ocr.OcrPageResult] = []
            for idx, res in zip(scanned, ocr_results):
                # Kısa ama gerçekten metin olan sayfalar (ör. yalnızca "Sayfa 3") OCR ile daha iyi
                # okunmadıysa olduğu gibi bırakılır
                if len(res.text.strip()) > len(pages[idx].strip()):
                    pages[idx] = res.text
                    result.ocr_pages.append(idx + 1)
                    used.append(res)
            if result.ocr_pages:
                result.used_ocr = True
                result.ocr_confidence = ocr.weighted_confidence(used)
                result.ocr_text = "\n\n".join(
                    f"--- Sayfa {n} ---\n{pages[n - 1]}" for n in result.ocr_pages
                )

    if not any(p.strip() for p in pages):
        raise DocumentReadError(
            "PDF'ten metin çıkarılamadı. Sayfalar boş olabilir veya görüntü okunamayacak kadar net değil."
        )
    result.text, result.page_spans = _join_pages(pages)
    return result


def _iter_docx_blocks(document) -> list[str]:
    """DOCX gövdesindeki paragraf ve tabloları belge sırasıyla döndürür."""
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    blocks: list[str] = []
    body = document.element.body
    for child in body.iterchildren():
        tag = child.tag.split("}")[-1]
        if tag == "p":
            blocks.append(Paragraph(child, document).text)
        elif tag == "tbl":
            table = Table(child, document)
            for row in table.rows:
                cells: list[str] = []
                for cell in row.cells:
                    text = cell.text.strip()
                    if text and (not cells or cells[-1] != text):
                        cells.append(text)
                if cells:
                    blocks.append(" | ".join(cells))
    return blocks


def _read_docx(data: bytes) -> tuple[str, list[tuple[int, int]]]:
    """DOCX dosyasını paragraflar ve tablolarla birlikte okur."""
    try:
        import docx

        document = docx.Document(io.BytesIO(data))
    except Exception as exc:  # noqa: BLE001
        raise DocumentReadError(f"Word (DOCX) dosyası açılamadı: {exc}") from exc
    text = "\n".join(_iter_docx_blocks(document))
    if not text.strip():
        raise DocumentReadError("Word dosyasında okunabilir metin bulunamadı.")
    return text, [(0, len(text))]


def _read_txt(data: bytes) -> tuple[str, list[tuple[int, int]]]:
    """Düz metni UTF-8, olmazsa cp1254 ile çözer."""
    for encoding in ("utf-8-sig", "cp1254"):
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = data.decode("latin-1")  # latin-1 her baytı çözer; son çare
    if not text.strip():
        raise DocumentReadError("Metin dosyası boş.")
    return text, [(0, len(text))]


_NATURAL_SPLIT = re.compile(r"(\d+)")


def _natural_key(name: str) -> list:
    """Dosya adı sıralaması: "sayfa2" < "sayfa10" olacak şekilde sayıları sayı olarak karşılaştırır."""
    return [int(t) if t.isdigit() else t.lower() for t in _NATURAL_SPLIT.split(name)]


def _check_ocr_page_limit(n_pages: int) -> None:
    """OCR uygulanacak sayfa sayısı sınırı aşıyorsa açık bir hata verir (OCR başlamadan)."""
    if n_pages > config.OCR_MAX_PAGES:
        raise DocumentReadError(
            f"Bu belgede OCR gerektiren {n_pages} sayfa var; en fazla {config.OCR_MAX_PAGES} sayfa OCR ile "
            "okunabilir. Belgeyi bölerek veya metin katmanı olan (dijital) bir sürümünü yükleyerek deneyin."
        )


def open_image_safely(data: bytes, name: str = "görüntü"):
    """Görüntüyü piksel sınırıyla açar; sıkıştırma bombası ve bozuk dosyalar DocumentReadError olur.

    PIL `MAX_IMAGE_PIXELS` sınırının 1–2 katı arasında yalnızca uyarı verir; burada o uyarı da hata sayılır.
    """
    import warnings

    from PIL import Image, UnidentifiedImageError

    too_big = (
        f"Görüntü çok büyük ({name}): en fazla {config.OCR_MAX_IMAGE_PIXELS:,} piksel kabul edilir. "
        "Fotoğrafı küçültüp tekrar deneyin."
    ).replace(",", ".")
    previous = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = config.OCR_MAX_IMAGE_PIXELS
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            image = Image.open(io.BytesIO(data))
            image.load()
        return image
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise DocumentReadError(too_big) from exc
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise DocumentReadError(f"Görüntü açılamadı ({name}): {exc}") from exc
    finally:
        Image.MAX_IMAGE_PIXELS = previous


def _read_images(items: list[tuple[str, bytes]]) -> ReadResult:
    """Bir veya daha fazla fotoğrafı dosya adı sırasıyla OCR ile okur; her fotoğraf bir sayfadır."""
    from src.workflow import ocr

    if not ocr.is_ocr_available():
        raise DocumentReadError(ocr.OCR_MISSING_MESSAGE)
    _check_ocr_page_limit(len(items))
    items = sorted(items, key=lambda it: _natural_key(Path(it[0]).name))
    pages: list[str] = []
    results: list[ocr.OcrPageResult] = []
    for name, data in items:
        image = open_image_safely(data, name)
        try:
            res = ocr.ocr_image_detail(image)
        except Exception as exc:  # noqa: BLE001
            raise DocumentReadError(f"OCR sırasında hata oluştu ({name}): {exc}") from exc
        logger.info("OCR %s: %d kelime, ortalama güven %.1f", name, res.n_words, res.confidence)
        pages.append(res.text)
        results.append(res)
    if not any(p.strip() for p in pages):
        raise DocumentReadError(
            "Fotoğraf(lar)da okunabilir metin bulunamadı. Daha net bir fotoğraf veya tarama yüklemeyi deneyin."
        )
    text, spans = _join_pages(pages)
    return ReadResult(
        text=text,
        page_spans=spans,
        used_ocr=True,
        ocr_confidence=ocr.weighted_confidence(results),
        ocr_pages=list(range(1, len(pages) + 1)),
        ocr_text="\n\n".join(
            f"--- Sayfa {i} ({Path(name).name}) ---\n{page}"
            for i, ((name, _), page) in enumerate(zip(items, pages), start=1)
        ),
    )


def _source_name(source: Any, file_name: str | None = None) -> str:
    if file_name:
        return file_name
    if isinstance(source, (str, Path)):
        return str(source)
    return getattr(source, "name", "") or ""


def _normalize_multi(sources: MultiSource) -> list[tuple[str, bytes]]:
    """Çoklu girdiyi (ad, bayt) çiftlerine çevirir."""
    if isinstance(sources, tuple) and len(sources) == 2 and isinstance(sources[1], (bytes, bytearray)):
        sources = [sources]  # tek (ad, bayt) çifti
    items: list[tuple[str, bytes]] = []
    for src in sources:
        if isinstance(src, tuple) and len(src) == 2:
            name, data = src
            items.append((str(name), _to_bytes(data)))
        else:
            items.append((_source_name(src), _to_bytes(src)))
    return items


def is_multi_source(source: Any) -> bool:
    """Girdi birden fazla dosya listesi mi? (Tek bir (ad, bayt) çifti de liste gibi ele alınır.)"""
    return isinstance(source, (list, tuple))


def multi_source_names(sources: MultiSource) -> list[str]:
    """Çoklu girdideki dosya adlarını okuma sırasıyla (doğal sıralama) döndürür."""
    if isinstance(sources, tuple) and len(sources) == 2 and isinstance(sources[1], (bytes, bytearray)):
        sources = [sources]
    names = [Path(str(s[0]) if isinstance(s, tuple) else _source_name(s)).name for s in sources]
    return sorted(names, key=_natural_key)


def _check_extension(ext: str) -> None:
    if ext not in config.SUPPORTED_EXTENSIONS:
        raise DocumentReadError(
            f"Desteklenmeyen dosya türü: '{ext or 'bilinmiyor'}'. "
            "Lütfen PDF, Word (DOCX), TXT veya fotoğraf (JPG, JPEG, PNG) dosyası yükleyin."
        )


def read_document_ex(
    path_or_bytes: PathOrBytes | MultiSource, file_name: str | None = None
) -> ReadResult:
    """Belgeyi okur ve OCR bilgisini de içeren `ReadResult` döndürür.

    Args:
        path_or_bytes: Dosya yolu, bayt dizisi, dosya benzeri nesne veya birden fazla
            fotoğraf için bunların listesi ((ad, bayt) çiftleri de olabilir).
        file_name: Uzantıyı belirlemek için dosya adı (tek bayt girdisinde zorunlu).
    """
    if is_multi_source(path_or_bytes):
        items = _normalize_multi(path_or_bytes)
        if not items:
            raise DocumentReadError("Dosya seçilmedi.")
        if len(items) == 1:
            return read_document_ex(items[0][1], items[0][0])
        exts = {Path(name).suffix.lower() for name, _ in items}
        for ext in exts:
            _check_extension(ext)
        if not exts <= set(config.IMAGE_EXTENSIONS):
            raise DocumentReadError(
                "Birden fazla dosya yalnızca fotoğraflar (JPG, JPEG, PNG) için desteklenir. "
                "PDF, DOCX veya TXT dosyalarını tek tek tarayın."
            )
        if any(not data for _, data in items):
            raise DocumentReadError("Yüklenen dosyalardan biri boş.")
        logger.info("%d fotoğraf okunuyor (dosya adı sırasıyla).", len(items))
        return _read_images(items)

    file_name = _source_name(path_or_bytes, file_name)
    ext = Path(file_name or "").suffix.lower()
    _check_extension(ext)
    data = _to_bytes(path_or_bytes)
    if not data:
        raise DocumentReadError("Dosya boş.")
    logger.info("Belge okunuyor: %s (%d bayt)", file_name, len(data))
    if ext == ".pdf":
        return _read_pdf(data)
    if ext in config.IMAGE_EXTENSIONS:
        return _read_images([(Path(file_name).name, data)])
    text, spans = _read_docx(data) if ext == ".docx" else _read_txt(data)
    return ReadResult(text=text, page_spans=spans)


def read_document(
    path_or_bytes: PathOrBytes | MultiSource, file_name: str | None = None
) -> tuple[str, list[tuple[int, int]]]:
    """Belgeyi okuyup (metin, sayfa_aralıkları) döndürür (OCR bilgisi için `read_document_ex`).

    Args:
        path_or_bytes: Dosya yolu, bayt dizisi veya dosya benzeri nesne.
        file_name: Uzantıyı belirlemek için dosya adı (bytes verildiğinde zorunlu).
    """
    return read_document_ex(path_or_bytes, file_name).as_tuple()


if __name__ == "__main__":
    import sys

    res = read_document_ex(sys.argv[1:] if len(sys.argv) > 2 else sys.argv[1])
    print(f"{len(res.page_spans)} sayfa, {len(res.text)} karakter, OCR: {res.used_ocr} "
          f"(güven: {res.ocr_confidence}, sayfalar: {res.ocr_pages})")
    print(res.text[:1000])
