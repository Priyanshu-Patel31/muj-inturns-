"""Unit tests for resume file checking and text extraction. No database, no Flask."""
import io
import zipfile

import pytest
from pypdf import PdfWriter

from app.resumes.extraction import (
    MAX_DOCX_XML_BYTES,
    MAX_PDF_PAGES,
    ExtractionError,
    detect_type,
    extract_text,
    normalize_text,
)


def test_file_type_comes_from_the_bytes(make_pdf, make_docx):
    assert detect_type(make_pdf(["hello"])) == "pdf"
    assert detect_type(make_docx(["hello"])) == "docx"
    assert detect_type(b"\x89PNG\r\n\x1a\n....") is None
    assert detect_type(b"plain text pretending to be a resume.pdf") is None
    assert detect_type(b"") is None


def test_pdf_text_is_extracted(make_pdf):
    text = extract_text(make_pdf(["Python and SQL (backend) developer"]), "pdf")
    assert "Python and SQL (backend) developer" in text


def test_pdf_page_limit(make_pdf):
    assert extract_text(make_pdf(["page"] * MAX_PDF_PAGES), "pdf")  # exactly the limit is fine
    with pytest.raises(ExtractionError, match="more than"):
        extract_text(make_pdf(["page"] * (MAX_PDF_PAGES + 1)), "pdf")


def test_pdf_without_text_yields_empty_text(make_pdf):
    assert extract_text(make_pdf([""]), "pdf").strip() == ""  # a scanned resume looks like this


def test_corrupt_pdf_is_rejected_with_a_safe_message():
    with pytest.raises(ExtractionError, match="could not be read"):
        extract_text(b"%PDF-1.4\nthis is not a pdf", "pdf")


def test_encrypted_pdf_is_rejected():
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.encrypt("secret")
    buffer = io.BytesIO()
    writer.write(buffer)
    with pytest.raises(ExtractionError, match="Password"):
        extract_text(buffer.getvalue(), "pdf")


def test_docx_text_is_extracted_and_xml_is_unescaped(make_docx):
    text = extract_text(make_docx(["Java Developer", "Flask & SQL"]), "docx")
    assert text == "Java Developer\nFlask & SQL"


def test_docx_zip_bomb_is_rejected_cheaply(make_docx):
    huge = b'<?xml version="1.0"?><a>' + b"0" * (MAX_DOCX_XML_BYTES + 1024) + b"</a>"
    bomb = make_docx([], document_xml=huge)
    assert len(bomb) < 100_000  # tiny on the wire, enormous once unpacked
    with pytest.raises(ExtractionError, match="too large"):
        extract_text(bomb, "docx")


def test_docx_with_entities_or_a_doctype_is_rejected(make_docx):
    attack = b'<?xml version="1.0"?><!DOCTYPE d [<!ENTITY x "boom">]><d>&x;</d>'
    with pytest.raises(ExtractionError, match="could not be read"):
        extract_text(make_docx([], document_xml=attack), "docx")


def test_zip_that_is_not_a_docx_is_rejected():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("notes.txt", "hello")
    with pytest.raises(ExtractionError, match="not a valid"):
        extract_text(buffer.getvalue(), "docx")
    with pytest.raises(ExtractionError, match="could not be read"):
        extract_text(b"PK\x03\x04 not really a zip", "docx")


def test_normalize_cleans_text():
    raw = "\ufb01ne\u00a0 text\x00\r\n\r\n\r\n\r\nnext\u200b  line  "
    text, truncated = normalize_text(raw)
    assert text == "fine text\n\nnext line"  # ligature expanded, junk removed, blank lines collapsed
    assert truncated is False


def test_normalize_truncates_and_drops_unencodable_characters():
    text, truncated = normalize_text("a" * 100, max_chars=10)
    assert (len(text), truncated) == (10, True)
    assert normalize_text("ok\ud800bad")[0] == "okbad"  # a lone surrogate would break MySQL