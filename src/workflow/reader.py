# src/workflow/reader.py
"""PDF / DOCX / TXT dosyalarını okuyan modül.

Dönen değer: (metin, sayfa_aralıkları). Sayfa aralıkları, birleştirilmiş metin
içindeki her sayfanın (başlangıç, bitiş) karakter konumlarıdır. Sayfa bilgisi
olmayan biçimlerde (DOCX, TXT) tek bir aralık döner.
"""
from __future__ import annotations

import io
import logging
from pathlib import Path
from typing import BinaryIO, Union

logger = logging.getLogger(__name__)

PathOrBytes = Union[str, Path, bytes, BinaryIO]
PAGE_SEPARATOR = "\n\n"


class DocumentReadError(Exception):
    """Belge okunamadığında fırlatılan özel istisna."""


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


def _read_pdf(data: bytes) -> tuple[str, list[tuple[int, int]]]:
    """PDF'i önce pdfplumber, olmazsa PyPDF2 ile okur."""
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
            pages = [(page.extract_text() or "") for page in reader.pages]
        except Exception as exc:  # noqa: BLE001
            logger.warning("PyPDF2 de başarısız oldu: %s", exc)
            pages = []

    if not any(p.strip() for p in pages):
        raise DocumentReadError(
            "PDF'ten metin çıkarılamadı. Taranmış (görüntü) PDF olabilir, "
            "OCR bu prototipte desteklenmiyor."
        )
    return _join_pages(pages)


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
    for encoding in ("utf-8-sig", "cp1254", "latin-1"):
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:  # pragma: no cover - latin-1 her zaman çözer
        raise DocumentReadError("Metin dosyasının karakter kodlaması çözülemedi.")
    if not text.strip():
        raise DocumentReadError("Metin dosyası boş.")
    return text, [(0, len(text))]


def read_document(
    path_or_bytes: PathOrBytes, file_name: str | None = None
) -> tuple[str, list[tuple[int, int]]]:
    """Belgeyi okuyup (metin, sayfa_aralıkları) döndürür.

    Args:
        path_or_bytes: Dosya yolu, bayt dizisi veya dosya benzeri nesne.
        file_name: Uzantıyı belirlemek için dosya adı (bytes verildiğinde zorunlu).
    """
    if file_name is None:
        if isinstance(path_or_bytes, (str, Path)):
            file_name = str(path_or_bytes)
        else:
            file_name = getattr(path_or_bytes, "name", "")
    ext = Path(file_name or "").suffix.lower()
    if ext not in (".pdf", ".docx", ".txt"):
        raise DocumentReadError(
            f"Desteklenmeyen dosya türü: '{ext or 'bilinmiyor'}'. "
            "Lütfen PDF, Word (DOCX) veya TXT dosyası yükleyin."
        )
    data = _to_bytes(path_or_bytes)
    if not data:
        raise DocumentReadError("Dosya boş.")
    logger.info("Belge okunuyor: %s (%d bayt)", file_name, len(data))
    if ext == ".pdf":
        return _read_pdf(data)
    if ext == ".docx":
        return _read_docx(data)
    return _read_txt(data)


if __name__ == "__main__":
    import sys

    text, spans = read_document(sys.argv[1])
    print(f"{len(spans)} sayfa, {len(text)} karakter")
    print(text[:1000])
