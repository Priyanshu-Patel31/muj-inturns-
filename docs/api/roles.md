# Roles API Documentation

## Authentication

All endpoints require a valid access token. Requests must include:

```http
Authorization: Bearer <access_token>
```

## API Endpoints

| Method | Path | Who | Result |
|---|---|---|---|
| GET | `/api/skills` | Any logged-in user | Retrieve the skill dictionary |
| GET | `/api/company/roles` | Company | Retrieve the company's own roles with pagination |
| POST | `/api/company/roles` | Company | Create a role; `201 Created` |
| GET | `/api/company/roles/{id}` | Company | Retrieve one of the company's own roles |
| PUT | `/api/company/roles/{id}` | Company | Replace one of the company's own roles |
| DELETE | `/api/company/roles/{id}` | Company | Delete one of the company's own roles; `204 No Content` |
| GET | `/api/roles` | Student | Retrieve active roles with pagination |
| GET | `/api/roles/{id}` | Student | Retrieve one active role |

## Authorization Rules

- All endpoints require authentication.
- Only company accounts can create and manage roles through `/api/company/roles`.
- A company can manage only roles belonging to that company.
- Student accounts can browse active roles but cannot manage company roles.
- The skill dictionary is available to any authenticated user.
- Public role-listing endpoints should return active roles only, with pagination.

## Notes

- `{id}` represents the role's database identifier.
- The exact pagination parameters and response format depend on the implemented API.
- Role descriptions may be used as text input for the platform's TF-IDF skill-matching functionality.
