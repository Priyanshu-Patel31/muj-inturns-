"""Response shape for a resume. The file bytes are never included; the download route serves them."""
from app.resumes.models import Resume

PREVIEW_CHARS = 300


def resume_to_dict(resume: Resume) -> dict:
    return {
        "filename": resume.original_filename,
        "content_type": resume.content_type,
        "size_bytes": resume.size_bytes,
        "uploaded_at": resume.uploaded_at.isoformat(),
        "text_chars": len(resume.extracted_text),
        "text_truncated": resume.text_truncated,
        "text_preview": resume.extracted_text[:PREVIEW_CHARS],  # clients must escape it as text
    }