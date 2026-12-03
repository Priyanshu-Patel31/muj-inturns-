# MUJ INTURNS

A course-integrated internship platform for Manipal University Jaipur students (PBL-3 project, DSE).
Students declare skills, university courses and a resume; companies post roles; the platform scores
each student against each role, explains the gap, and lets the student apply with a frozen snapshot of
their match.

> **Status: working prototype.** Not validated with real users. No pilot has taken place, no company or
> course-platform partnership exists, and the sample data is labelled DEMO DATA. See `docs/LIMITATIONS.md`.

Team: Priyanshu Patel, Aryan Pandey, Abhinendra Singh.

## What it does

- **Students:** register, build a profile (skills, university courses with grades, resume PDF/DOCX), see roles
  ranked by match with a tier, read a gap plan ("learn Java next: +X points"), apply, withdraw, track status.
- **Companies:** register, post roles with core/secondary skills, see applicants (no email addresses), set
  application status, download an applicant's resume (each download is logged).
- **Matching:** weighted cosine similarity over skills (core skills weigh 2, secondary 1). Tier 1 is 90 or more,
  Tier 2 is 70 to 89. Ranking among roles also uses resume text, courses and projects, but never changes the tier.

## Architecture

```
Browser -> nginx :8088 -+-> /api/*  -> Flask (waitress, 1 process, 8 threads) -> MySQL 8.4
                        +-> /*      -> Next.js (standalone server)
```

One origin for the browser, so no CORS. MySQL has no published port. Secrets come from environment
variables only. Resumes are stored in MySQL, so the database volume holds them. Details and reasons: `docs/viva.md`.

| Part | Technology |
|---|---|
| Backend | Python 3.11+, Flask, SQLAlchemy 2.0, Alembic, PyJWT, argon2, pydantic, scikit-learn, pypdf |
| Database | MySQL 8.4 (tests use a real MySQL through Testcontainers, never SQLite) |
| Frontend | Next.js 16, React 19, Tailwind v4 |
| Delivery | Docker Compose, nginx (unprivileged image) |

## Run the whole stack (Docker)

Needs Docker Desktop running.

```
Copy-Item .env.prod.example .env.prod      # then edit: every CHANGE value
docker compose --env-file .env.prod -f docker-compose.prod.yml up --build -d
docker compose --env-file .env.prod -f docker-compose.prod.yml ps
```

Open http://localhost:8088 (change the left port number in the nginx `ports:` line if 8088 is taken).
Set `SEED_DEMO=1` in `.env.prod` to load DEMO DATA. Stop with `down` (never `down -v`: it deletes the database).

## Run for development

```
docker compose up -d                       # MySQL only, on 127.0.0.1:3307 (see docker-compose.yml)
cd backend
python -m venv .venv ; .\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
alembic upgrade head
python scripts/seed_skills.py
python run.py                              # http://127.0.0.1:5000

cd ..\frontend
npm install
npm run dev                                # http://localhost:3000 (proxies /api to Flask)
```

`.env` (git-ignored) needs `APP_ENV=development`, `DB_*`, and a `JWT_SECRET` of 32+ random characters.

## Tests

```
cd backend ; pytest                        # 231 tests passed on the last run; needs Docker for Testcontainers
cd frontend ; npx playwright test          # 12 browser tests; needs Flask and the frontend running
$env:E2E_BASE_URL="http://localhost:8088"; npx playwright test   # same tests against the Docker stack
```

## Documentation

| File | Content |
|---|---|
| `docs/LIMITATIONS.md` | what is not done, not verified, or weak, stated plainly |
| `docs/TRACEABILITY.md` | each claim in the report mapped to code, a test, and its status |
| `docs/REPORT_CORRECTIONS.md` | places where the written report does not match what was built |
| `docs/viva.md` | design decisions and likely examiner questions with answers |
| `docs/API.md`, `docs/SCHEMA.md` | generated from the code: `cd backend ; python -m scripts.export_docs ..\docs` |

## Security summary

Argon2 password hashes; JWT with enforced expiry; every authorization check on the server (the UI route guard is
convenience only); uniform error shape with no stack traces; login throttling (5 failures per address and email
per 15 minutes); CSP and security headers; uploads limited to 4 MB, type-checked, parsed defensively; resumes
reachable only through an application and logged; containers run as non-root with dropped capabilities.
