# Company API Documentation

Both routes require a valid company access token in the `Authorization` header.

```http
Authorization: Bearer <company_access_token>
```

## Company Profile

| Method | Path | Expected result |
|---|---|---|
| GET | `/api/company/me` | Retrieve the authenticated company's profile, including `profile_completion` |
| PATCH | `/api/company/me` | Partially update the authenticated company's profile; returns `200 OK` |

## Authorization

- Only authenticated users with the company role may access these routes.
- Companies may view and update only their own profiles.
- Requests with missing or invalid tokens must be rejected.
- Student tokens must not grant access to company-only routes.

## Validation

Profile updates should accept only supported company fields and reject unknown fields. The response should reflect the saved profile data.
