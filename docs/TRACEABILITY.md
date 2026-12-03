# Traceability: report claim -> implementation

Status: **Built** (code and automated tests), **Partial**, **Not built**, **Not validated** (built but unmeasured).
Exact tables and routes are in `docs/SCHEMA.md` and `docs/API.md` (generated). Module names below are folders under `backend/app/`.

| Report reference | Claim | Where | Status |
|---|---|---|---|
| 3.3 Database schema | 3NF MySQL with students, companies, skills, course mapping, roles | `models.py` files per module, `migrations/` | Built. 22 tables; the six in Table 4.1 exist as `students`, `companies`, `skills`, `course_mappings`, `roles`, `match_results`. See `SCHEMA.md` |
| 3.3 / 4.3.2 Matching engine | Python, cosine similarity (scikit-learn), core vs secondary | `matching/engine.py` | Built (core weight 2, secondary 1). Accuracy **not validated** |
| 4.2 Table 4.2 Tiers | Tier 1 90 or more, Tier 2 70 to 89, Tier 3 below | `matching/engine.py`, `config.py` | Built. Thresholds not validated |
| 4.2 Skill-gap detection | Steps to close the gap, redirect to courses | `matching`, `learning` modules; `/api/students/me/matches/<id>/gap` | Built. Resource links are demo or generic |
| 4.2 Pre-verified talent pool | Skills verified via course codes | `students` courses, `skills` | **Partial.** Mapping exists; claim itself is self-declared, not verified |
| 3.2 Two-way recommendation | Roles for students and candidates for companies | student matches; company applicants list | **Partial.** Student side only; company sees applicants, no search |
| 4.3.1 Verification layer | Skills mapped to course codes | `students` courses, `skills` | Built (see above) |
| 4.7 Resume upload and text extraction | PDF/DOCX text | `resumes/extraction.py` | Built. No OCR |
| 4.7 Skill extraction from resume | Find skills, projects, certifications | `resumes/skill_finder.py`, suggestions endpoint | Built, keyword based |
| 4.7 TF-IDF + cosine vs job description | Textual similarity | `resumes/text_match.py`, `resumes/similarity.py`, `matching/ranking.py` | Built as a 10 percent ranking term. Not validated |
| 4.7 Filter below threshold, rank candidates | Recruiter sees ranked, filtered resumes | `applications`, company applicants view | **Partial.** Company sees all applicants with status control; nothing is filtered out |
| 4.7.2 Combined weighted score | Resume plus verified skills | `matching/ranking.py` (0.70/0.10/0.10/0.10) | Built, weights not validated |
| 4.6 Flask REST API | Student and company portals | all route modules, `docs/API.md` | Built |
| 4.6 SQLAlchemy ORM | Connect Python and MySQL | `extensions.py`, models | Built |
| 4.4 Student and company dashboards | Working web platform | `frontend/src/app` (internships, resume, recruiter) | Built |
| 4.4 Skill tracker | Progress visualization, gaps | gap plan on internships page | Built, simple |
| 3.1 Pilot, 50 students, 5 companies | Validate tiered upskilling | none | **Not done** |
| 4.4 Cutting screening time | Pre-vetted shortlists | none | **Not measured** |
| 4.2 / 5.2 Course partnerships, affiliate revenue, B2B fees | Revenue model | none | **Not built** |
| 5.2 Patent research | Skill-to-course mapping | none | Not done |
| 5.2 Scalability beyond MUJ | Other colleges | architecture only | Not built |

## Engineering evidence (not in the report, worth citing)

| Evidence | Where |
|---|---|
| 231 backend tests on a real MySQL (Testcontainers) | `backend/tests/` |
| 12 browser tests: access control, full student-company journey, security headers, lockout | `frontend/e2e/` |
| Authorization, status state machine, ownership checks | `applications/status.py`, tests |
| Dependency audits clean at last run (`npm audit`, `pip-audit`) | rerun before submission |
