"""API tests for resume upload, download and deletion, against real MySQL."""
import io
import zipfile

from pypdf import PdfWriter
from sqlalchemy import text

URL = "/api/students/me/resume"
PDF_TYPE = "application/pdf"
DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
RESUME_TEXT = "Python and SQL developer with Flask project experience"


def upload(api, headers, data, filename="resume.pdf"):
    return api.put(
        URL,
        data={"file": (io.BytesIO(data), filename)},
        content_type="multipart/form-data",
        headers=headers,
    )


def stored_count(engine) -> int:
    with engine.connect() as conn:
        return conn.execute(text("SELECT COUNT(*) FROM resumes")).scalar()


def test_upload_pdf_stores_the_file_and_its_text(api, make_account, make_pdf, engine):
    headers = make_account("student@example.com")
    data = make_pdf([RESUME_TEXT])

    resp = upload(api, headers, data)
    resume = resp.get_json()["resume"]
    assert resp.status_code == 200
    assert resume["filename"] == "resume.pdf"
    assert resume["content_type"] == PDF_TYPE
    assert resume["size_bytes"] == len(data)
    assert resume["text_chars"] == len(RESUME_TEXT)
    assert resume["text_preview"].startswith("Python and SQL developer")
    assert resume["text_truncated"] is False
    assert api.get(URL, headers=headers).get_json()["resume"] == resume
    assert stored_count(engine) == 1


def test_a_second_upload_replaces_the_first(api, make_account, make_pdf, make_docx, engine):
    headers = make_account("student@example.com")
    assert upload(api, headers, make_pdf([RESUME_TEXT])).status_code == 200

    second = upload(api, headers, make_docx(["Java developer with Spring Boot experience"]), "cv.docx")
    resume = second.get_json()["resume"]
    assert second.status_code == 200
    assert (resume["filename"], resume["content_type"]) == ("cv.docx", DOCX_TYPE)
    assert resume["text_preview"].startswith("Java developer")
    assert stored_count(engine) == 1  # replaced, not added


def test_download_returns_the_original_bytes_with_safe_headers(api, make_account, make_pdf):
    headers = make_account("student@example.com")
    data = make_pdf([RESUME_TEXT])
    upload(api, headers, data)

    resp = api.get(f"{URL}/file", headers=headers)
    assert resp.status_code == 200
    assert resp.data == data
    assert resp.mimetype == PDF_TYPE
    assert resp.headers["Content-Disposition"].startswith("attachment")
    assert "no-store" in resp.headers["Cache-Control"]
    assert resp.headers["X-Content-Type-Options"] == "nosniff"


def test_filename_is_sanitised_and_the_type_comes_from_the_content(api, make_account, make_pdf):
    headers = make_account("student@example.com")
    data = make_pdf([RESUME_TEXT])
    cases = [
        ("../../\u00e9vil name.PDF", "evil_name.pdf"),  # traversal and accents removed
        ("photo.png", "photo.pdf"),  # claims to be an image, is a PDF: the bytes win
        ("a" * 300 + ".pdf", "a" * 80 + ".pdf"),  # length capped
    ]
    for raw, expected in cases:
        resp = upload(api, headers, data, filename=raw)
        assert resp.status_code == 200, raw
        assert resp.get_json()["resume"]["filename"] == expected


def test_unusable_files_are_rejected_and_nothing_is_stored(api, make_account, make_pdf, make_docx, engine):
    headers = make_account("student@example.com")

    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.encrypt("secret")
    encrypted = io.BytesIO()
    writer.write(encrypted)

    plain_zip = io.BytesIO()
    with zipfile.ZipFile(plain_zip, "w") as archive:
        archive.writestr("notes.txt", "hello")

    bomb_xml = b'<?xml version="1.0"?><a>' + b"0" * (6 * 1024 * 1024) + b"</a>"
    entity_xml = b'<?xml version="1.0"?><!DOCTYPE d [<!ENTITY x "boom">]><d>&x;</d>'
    bad_files = {
        "empty file": b"",
        "random bytes": bytes(range(256)) * 4,
        "png image": b"\x89PNG\r\n\x1a\n" + b"0" * 100,
        "text pretending to be a pdf": b"just some words, not a pdf at all",
        "corrupt pdf": b"%PDF-1.4\nthis is not a pdf",
        "encrypted pdf": encrypted.getvalue(),
        "too many pages": make_pdf(["page"] * 11),
        "scanned pdf without text": make_pdf([""]),
        "zip bomb docx": make_docx([], document_xml=bomb_xml),
        "docx with entities": make_docx([], document_xml=entity_xml),
        "zip that is not a docx": plain_zip.getvalue(),
        "docx with almost no text": make_docx(["Hi"]),
    }
    for label, data in bad_files.items():
        resp = upload(api, headers, data)
        assert resp.status_code == 422, label
        assert "error" in resp.get_json(), label
    assert stored_count(engine) == 0


def test_the_request_must_contain_exactly_one_file(api, make_account, make_pdf):
    headers = make_account("student@example.com")
    data = make_pdf([RESUME_TEXT])

    assert api.put(URL, json={"file": "x"}, headers=headers).status_code == 422
    not_a_file = {"file": "just text, not a file"}
    assert api.put(URL, data=not_a_file, content_type="multipart/form-data", headers=headers).status_code == 422
    two_files = {"file": [(io.BytesIO(data), "a.pdf"), (io.BytesIO(data), "b.pdf")]}
    assert api.put(URL, data=two_files, content_type="multipart/form-data", headers=headers).status_code == 422


def test_size_limits(api, make_account, engine):
    headers = make_account("student@example.com")

    just_over_our_limit = b"%PDF-" + b"0" * (4 * 1024 * 1024)
    resp = upload(api, headers, just_over_our_limit)
    assert resp.status_code == 422
    assert "4 MB" in resp.get_json()["error"]["message"]

    over_the_request_cap = b"%PDF-" + b"0" * (5 * 1024 * 1024)
    resp = upload(api, headers, over_the_request_cap)
    assert resp.status_code == 413
    assert "error" in resp.get_json()
    assert stored_count(engine) == 0


def test_resumes_are_private_to_their_owner(api, make_account, make_pdf):
    owner = make_account("a@example.com")
    other = make_account("b@example.com")
    company = make_account("hr@acme.example", kind="company")
    data = make_pdf([RESUME_TEXT])
    upload(api, owner, data)

    for path in (URL, f"{URL}/file"):
        assert api.get(path, headers=other).status_code == 404  # sees only their own (none)
        assert api.get(path, headers=company).status_code == 403
    assert api.delete(URL, headers=other).status_code == 404
    assert api.delete(URL, headers=company).status_code == 403
    assert upload(api, company, data).status_code == 403
    assert api.get(URL, headers=owner).status_code == 200


def test_delete_removes_the_resume(api, make_account, make_pdf, engine):
    headers = make_account("student@example.com")
    upload(api, headers, make_pdf([RESUME_TEXT]))

    assert api.delete(URL, headers=headers).status_code == 204
    assert api.get(URL, headers=headers).status_code == 404
    assert api.get(f"{URL}/file", headers=headers).status_code == 404
    assert api.delete(URL, headers=headers).status_code == 404
    assert stored_count(engine) == 0
    assert upload(api, headers, make_pdf([RESUME_TEXT])).status_code == 200  # can upload again


def test_deleting_the_account_deletes_the_resume(api, make_account, make_pdf, engine):
    headers = make_account("student@example.com")
    upload(api, headers, make_pdf([RESUME_TEXT]))
    assert stored_count(engine) == 1
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM users"))
    assert stored_count(engine) == 0  # ON DELETE CASCADE


def test_very_long_text_is_truncated_and_flagged(api, make_account, make_docx):
    headers = make_account("student@example.com")
    long_resume = make_docx(["word " * 20] * 700)  # about 70,000 characters

    resume = upload(api, headers, long_resume, "long.docx").get_json()["resume"]
    assert resume["text_truncated"] is True
    assert resume["text_chars"] <= 50_000