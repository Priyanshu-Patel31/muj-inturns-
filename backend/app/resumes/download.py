"""One way to hand a resume file to a browser, shared by the student and the company routes."""
import io

from flask import send_file

from app.resumes.models import Resume


def file_response(resume: Resume):
    response = send_file(
        io.BytesIO(resume.content),
        mimetype=resume.content_type,
        as_attachment=True,  # the browser saves it; it is never rendered inside our origin
        download_name=resume.original_filename,
        max_age=0,
        etag=False,
    )
    response.headers["Cache-Control"] = "no-store"  # personal data: no shared or browser caches
    return response