# Limitations register

Honest list of what this project does not do or has not proven. Each item says what to do about it.

## Not validated (do not present as results)

| Item | Status |
|---|---|
| Match accuracy | **NOT YET VALIDATED.** The score is a defined formula, not a measured predictor of hiring outcomes. No ground truth exists. |
| Ranking weights (0.70 skills / 0.10 text / 0.10 courses / 0.10 projects, text saturation 40) | **NOT YET VALIDATED.** Chosen by reasoning, not fitted to data. |
| Tier thresholds 90 / 70 | Taken from the report; not tuned or tested on real outcomes. |
| Pilot (50 students, 5 companies) | **Has not happened.** Do not claim it. |
| User testing | **None.** Automated tests only. |
| Reduced recruiter workload | **Not measured.** |
| Course partnerships, revenue model | **None exist.** Learning links are generic or DEMO DATA, shown with a notice. |

## Trust and data

- **Courses are self-declared.** A student states course codes and grades. The course-to-skill map is defined by us, but no
  registrar checks the claim, so "pre-verified" overstates it. Say "mapped from university course codes".
- **Companies are unverified.** Anyone can register as a company. A real deployment needs verification (domain email, manual approval).
- **Skills are declared or matched in the resume text.** No OCR: scanned PDFs yield no text. Keyword matching, not understanding.
- **Seed list is small** (16 skills at last count, e.g. no Docker). Roles can only use known skills.

## Security and operations

- **Rate limits are in memory, per process.** Correct only with one backend process (which the compose file uses). More workers
  would multiply limits. Fix: Redis.
- **Behind Docker Desktop on Windows**, every visitor may appear as one gateway address, so per-address limits are shared.
- **No HTTPS in the compose stack.** Plain HTTP on localhost only. A deployment needs TLS in front and HSTS.
- **CSP allows `unsafe-inline` scripts** (Next.js inline bootstrap). A per-request nonce would remove it.
- **Token in `sessionStorage`.** Readable by script if XSS ever occurred. The CSP reduces that risk; httpOnly cookies plus CSRF protection would be the stronger design.
- **Resume parsing has no time limit.** A crafted PDF could keep a worker thread busy. Fix: parse in a subprocess with a timeout.
- **Client IP appears in logs.** Personal data under India's DPDP Act 2023; a deployment needs a retention rule. (Not legal advice.)
- **No email verification, password reset, or account deletion flow.**
- **Single database server**, no backups configured. `db_data` is a Docker volume only, and it also holds every uploaded resume (stored as a BLOB in the `resumes` table), so a lost volume loses the resumes too.
- **Duplicate `Cache-Control` / `X-Content-Type-Options` headers** on `/api` (nginx and Flask both set them). Harmless.

## Product scope

- Company side lists applicants only. There is **no talent search** or recommendation of students to companies, although the report says "two-way".
- Matching uses skills only for the tier; resume text affects ranking, never filtering.
- English resumes only, PDF (up to 10 pages) and DOCX only, 4 MB maximum.
- No notifications, chat, interview scheduling, or admin panel.
