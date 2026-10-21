# Applications API

## 7. API Summary

The Applications API allows students to apply for internships, track their applications, and withdraw applications. Companies can review applicants, update application statuses, and download applicant resumes.

| Method | Path | Who | Result |
|---|---|---|---|
| POST | `/api/students/me/applications` | Student | Apply using `{role_id, note?}`. Returns HTTP 201 and saves a frozen match snapshot. |
| GET | `/api/students/me/applications?page&per_page` | Student | List own applications, newest first. |
| POST | `/api/students/me/applications/<id>/withdraw` | Student | Withdraw an application with status `applied` or `shortlisted`. |
| GET | `/api/company/roles/<role_id>/applications?status&page&per_page` | Company | List applicants for a company-owned role, best match first. |
| GET | `/api/company/applications/<id>` | Company | Retrieve details of one applicant. |
| PATCH | `/api/company/applications/<id>` | Company | Update status using `{status: "shortlisted"}`, `{status: "accepted"}`, or `{status: "rejected"}`. |
| GET | `/api/company/applications/<id>/resume` | Company | Download an applicant's resume. |

### Frozen Match Snapshot

When a student submits an application, the system saves a snapshot of the match information at that time.

The snapshot preserves the application-time match information even if the student's skills, role requirements, or matching configuration change later.

### Application Status Flow

- `applied`: Initial application status.
- `shortlisted`: Company shortlists the applicant.
- `accepted`: Company accepts the applicant.
- `rejected`: Company rejects the applicant.
- `withdrawn`: Student withdraws an eligible application.

Students may withdraw applications in the `applied` or `shortlisted` state.

Company endpoints are restricted to applications associated with roles owned by the authenticated company.
