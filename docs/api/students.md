# Student API Documentation

All routes require a valid student access token in the `Authorization` header.

```http
Authorization: Bearer <student_access_token>
```

## Profile

| Method | Path | Expected result |
|---|---|---|
| GET | `/api/students/me` | Student profile with `profile_completion` |
| PATCH | `/api/students/me` | Partially update the profile; `200 OK` |

## Certifications

| Method | Path | Expected result |
|---|---|---|
| GET | `/api/students/me/certifications` | List the student's certifications |
| POST | `/api/students/me/certifications` | Create a certification; `201 Created` |
| PUT | `/api/students/me/certifications/{id}` | Replace a certification |
| DELETE | `/api/students/me/certifications/{id}` | Delete a certification; `204 No Content` |

Certifications are self-reported and are not verified by the platform.

## Projects

| Method | Path | Expected result |
|---|---|---|
| GET | `/api/students/me/projects` | List the student's projects |
| POST | `/api/students/me/projects` | Create a project; `201 Created` |
| PUT | `/api/students/me/projects/{id}` | Replace a project |
| DELETE | `/api/students/me/projects/{id}` | Delete a project; `204 No Content` |

## Authorization and validation

- Students may access and modify only their own profile, certifications, and projects.
- CGPA must be within the permitted range of `0` to `10`.
- Academic year must be within the permitted range of `1` to `6`.
- Actual response fields, validation errors, and status codes should match the implemented API.
