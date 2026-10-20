"""HTTP layer for the student's resume. Always about the CALLER; never an id in the URL."""
import io

from flask import Blueprint, jsonify, request, send_file

from app.auth.decorators import get_current_user, roles_required
from app.auth.models import UserRole
from app.common.database import get_db
from app.common.errors import ValidationError
from app.resumes import service
from app.resumes.schemas import resume_to_dict
from app.students import service as students_service

bp = Blueprint("resumes", __name__, url_prefix="/api/students/me/resume")
student_required = roles_required(UserRole.STUDENT)


def _current_student():
    return students_service.get_student(get_db(), get_current_user())


@bp.get("")
@student_required
def get_resume():
    return jsonify(resume=resume_to_dict(service.get_resume(get_db(), _current_student())))


@bp.put("")
@student_required
def upload_resume():
    uploads = request.files.getlist("file")
    if len(uploads) != 1:
        raise ValidationError("Send exactly one file in the multipart/form-data field named 'file'.")
    upload = uploads[0]
    # Read at most one byte past the limit: enough to detect "too big" without loading more.
    data = upload.stream.read(service.MAX_RESUME_BYTES + 1)
    resume = service.save_resume(get_db(), _current_student(), upload.filename, data)
    return jsonify(resume=resume_to_dict(resume))


@bp.get("/file")
@student_required
def download_resume():
    resume = service.get_resume_file(get_db(), _current_student())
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


@bp.delete("")
@student_required
def delete_resume():
    service.delete_resume(get_db(), _current_student())
    return "", 204