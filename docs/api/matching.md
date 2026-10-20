# Matching API Documentation

## Authentication

Both endpoints require a valid student access token in the `Authorization` header.

```http
Authorization: Bearer <student_access_token>
```

## API Endpoints

| Method | Path | Who | Result |
|---|---|---|---|
| GET | `/api/students/me/matches?page&per_page&tier&eligible_only` | Student | Retrieve active roles ranked best-first, including score, tier, breakdown, and eligibility |
| GET | `/api/students/me/matches/{role_id}` | Student | Retrieve the match details for one role. Returns `404 Not Found` if the role is closed or missing |

## Query Parameters

| Parameter | Purpose |
|---|---|
| `page` | Select the results page |
| `per_page` | Set the number of results per page |
| `tier` | Filter matches by recommendation tier |
| `eligible_only` | Filter to roles for which the student meets eligibility requirements |

## Match Results

Each match may include:

- **Score:** The calculated match score between the student and the role.
- **Tier:** The recommendation category based on the score.
- **Breakdown:** Details explaining the matching result.
- **Eligibility:** Whether the student meets the role's eligibility requirements.

## Recommendation Tiers

- **90–100%:** Direct recommendation.
- **70–89%:** Targeted upskilling recommendation.
- **Below 70%:** Foundation learning roadmap.

These tiers describe the project's recommendation rules. They do not guarantee an interview, shortlist, or job offer.

## Authorization and Availability

- Only authenticated students may access these endpoints.
- The list endpoint returns active roles ranked from best match to lowest match.
- The individual match endpoint returns `404 Not Found` when the role is closed or missing.

## Implementation Note

The documented behavior is the intended API contract. Verify the actual route handlers, score calculation, pagination, filters, and response schemas before treating the endpoints as tested.
