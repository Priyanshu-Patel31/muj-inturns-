# Skills and Courses API

All endpoints require a valid access token. Include the token in the `Authorization` header.

```http
Authorization: Bearer <access_token>
```

## API Endpoints

| Method | Path | Who | Result |
|---|---|---|---|
| GET | `/api/skills` | Any logged-in user | Retrieve the skill dictionary, including aliases |
| GET | `/api/courses` | Any logged-in user | Retrieve the course catalogue with topics and skills. Demo data must be clearly flagged |
| GET | `/api/students/me/skills` | Student | Retrieve declared skills and their sources |
| PUT | `/api/students/me/skills` | Student | Replace the student's declared skill set |
| GET | `/api/students/me/courses` | Student | Retrieve completed courses |
| PUT | `/api/students/me/courses` | Student | Replace the student's completed course set |
| PUT | `/api/students/me/projects/{id}/skills` | Student | Replace the skills associated with the student's project |
| PUT | `/api/students/me/certifications/{id}/skills` | Student | Replace the skills associated with the student's certification |

## Authorization Rules

- All endpoints require authentication.
- The skill dictionary and course catalogue are available to any logged-in user.
- Student-specific endpoints require a student account.
- Students may manage only their own declared skills, completed courses, projects, and certifications.
- The `{id}` path parameter identifies the relevant project or certification.

## Data Notes

- Skill aliases help map different names for the same skill to a consistent dictionary entry.
- Course topics and associated skills support course-linked skill recommendations.
- Course catalogue entries marked as demo data are illustrative and must not be presented as verified university catalogue information.
- Replacing a set means the submitted collection becomes the new set, rather than merely adding items to the existing collection.

## Implementation Note

The documented paths and behavior describe the intended API contract. Verify that the implemented routes, request schemas, response formats, and ownership checks match this documentation.
