# Resume API Documentation

## Authentication

All endpoints require a valid student access token in the `Authorization` header.

```http
Authorization: Bearer <student_access_token>
```

## API Endpoints

| Method | Path | Who | Result |
|---|---|---|---|
| PUT | `/api/students/me/resume` | Student | Upload a resume using the multipart form field `file`. Replaces any existing resume. |
| GET | `/api/students/me/resume` | Student | Retrieve resume metadata and a text preview of up to 300 characters. |
| GET | `/api/students/me/resume/file` | Student | Download the original resume file as an attachment. |
| DELETE | `/api/students/me/resume` | Student | Remove the student's resume; returns `204 No Content`. |

## Upload Requirements

- The upload request must use `multipart/form-data`.
- The file field must be named `file`.
- Uploading a new resume replaces the existing resume.
- Only the authenticated student may manage their own resume.

## Security and Validation

- Requests must include a valid student access token.
- The API should validate file type and size before accepting an upload.
- Resume contents and metadata must not be exposed to other students.
- The preview contains no more than 300 characters.

## Implementation Note

This document describes the intended API contract. Confirm the actual route handlers, upload validation, storage behavior, and response schemas before treating every behavior as verified.
