"""Resume file checking and text extraction. Pure functions: no Flask, no database.

Trust rules (every upload is hostile until proven otherwise):
  * the file TYPE is decided from the bytes, never from the filename or the client's Content-Type;
  * nothing is ever written to disk or unpacked to a path, so path traversal cannot happen;
  * DOCX is a ZIP of XML: we read ONE member, with a hard size cap (zip-bomb defence), and parse
    it with defusedxml, which refuses DTDs and entities (XXE / "billion laughs" defence);
  * PDFs are limited in page count, and encrypted PDFs are refused.
"""
import io
import logging
import re
import unicodedata
import zipfile

from defusedxml.ElementTree import fromstring as safe_fromstring
from pypdf import PdfReader

log = logging.getLogger(__name__)

MAX_PDF_PAGES = 10
MAX_ZIP_ENTRIES = 1000
MAX_DOCX_XML_BYTES = 5 * 1024 * 1024  # uncompressed size of word/document.xml
MAX_TEXT_CHARS = 50_000

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


class ExtractionError(ValueError):
    """The file cannot be used. The message is safe to show to the user."""


def detect_type(data: bytes) -> str | None:
    """Return "pdf", "docx" or None, judging only by the file's own bytes."""
    if data.startswith(b"%PDF-"):
        return "pdf"
    if data.startswith(b"PK\x03\x04"):
        return "docx"  # still a candidate: _extract_docx verifies the structure
    return None


def _extract_pdf(data: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(data), strict=False)
        if reader.is_encrypted:
            raise ExtractionError("Password-protected PDFs are not supported.")
        if len(reader.pages) > MAX_PDF_PAGES:
            raise ExtractionError(f"The PDF has more than {MAX_PDF_PAGES} pages.")
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    except ExtractionError:
        raise
    except Exception as exc:  # parsers raise many exception types on malformed input
        log.info("PDF rejected: %s", type(exc).__name__)  # type only: never the content
        raise ExtractionError("This PDF could not be read.") from None


def _extract_docx(data: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            infos = archive.infolist()
            names = {info.filename for info in infos}
            if len(infos) > MAX_ZIP_ENTRIES or not {"[Content_Types].xml", "word/document.xml"} <= names:
                raise ExtractionError("This is not a valid Word (.docx) document.")
            info = archive.getinfo("word/document.xml")
            if info.file_size > MAX_DOCX_XML_BYTES:
                raise ExtractionError("This document is too large to process.")
            with archive.open(info) as handle:
                xml = handle.read(MAX_DOCX_XML_BYTES + 1)  # reads at most the cap, even if the header lies
            if len(xml) > MAX_DOCX_XML_BYTES:
                raise ExtractionError("This document is too large to process.")
        root = safe_fromstring(xml, forbid_dtd=True)
    except ExtractionError:
        raise
    except Exception as exc:
        log.info("DOCX rejected: %s", type(exc).__name__)
        raise ExtractionError("This Word document could not be read.") from None

    paragraphs = []
    for paragraph in root.iter(_W + "p"):
        pieces = []
        for node in paragraph.iter():
            if node.tag == _W + "t":
                pieces.append(node.text or "")
            elif node.tag == _W + "tab":
                pieces.append("\t")
            elif node.tag in (_W + "br", _W + "cr"):
                pieces.append("\n")
        paragraphs.append("".join(pieces))
    return "\n".join(paragraphs)


def extract_text(data: bytes, kind: str) -> str:
    """Raw text of a PDF or DOCX. Raises ExtractionError for anything unusable."""
    return _extract_pdf(data) if kind == "pdf" else _extract_docx(data)


_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_INVISIBLE = re.compile("[\u200b-\u200f\u2060\ufeff]")


def normalize_text(raw: str, max_chars: int = MAX_TEXT_CHARS) -> tuple[str, bool]:
    """Clean extracted text for storage and later vectorising. Returns (text, was_truncated).

    Stop-word removal is NOT done here: the stored text stays readable, and the
    vectoriser (Phase 12) removes stop words itself.
    """
    text = unicodedata.normalize("NFKC", raw)  # ligatures (fi), full-width forms, nbsp -> plain
    text = _CONTROL.sub(" ", _INVISIBLE.sub("", text))
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" ?\n ?", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    text = text.encode("utf-8", errors="ignore").decode("utf-8")  # drop lone surrogates MySQL would reject
    truncated = len(text) > max_chars
    return (text[:max_chars].rstrip() if truncated else text), truncated