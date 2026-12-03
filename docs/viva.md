# Viva notes

## One-minute summary

Students and companies register. A student declares skills and university courses and uploads a resume. The system
turns each role and each student into skill vectors and scores them with weighted cosine similarity (core skills
count double). The score gives a tier; a gap plan names which skill adds the most. Applying stores a frozen snapshot, so later
changes to a role never rewrite history. Companies see applicants and move them through a fixed status machine.
Everything is server-enforced; the UI only hides things for convenience.

## Decisions and reasons

| Decision | Reason | Alternative and why not |
|---|---|---|
| Flask app factory, modules per feature (route, service, repository, schemas) | Each layer testable; routes stay thin | One big file: untestable |
| MySQL with Alembic migrations | Matches the report; schema history is code | Create tables on start: no history |
| Tests on real MySQL via Testcontainers | SQLite behaves differently (constraints, collation) | SQLite: green tests, broken production |
| Argon2 password hashes | Memory-hard; current best practice | Plain SHA-256: fast to brute-force |
| JWT with required expiry; server re-checks role on every request | Stateless API; role never trusted from the client | Trusting a role claim in the UI |
| Matching: weighted cosine plus coverage | Cosine ignores list length; core skills weigh 2 | Pure coverage: ignores weighting |
| Ranking separate from the score | Resume text can reorder roles but never change a tier | One mixed number: tiers become unexplainable |
| Application stores a snapshot | A role edit must not rewrite what the student was told | Recompute live: history changes silently |
| Status state machine | Only allowed transitions; prevents jumping rejected to hired | Free-text status |
| Company sees no email; resume only via application, and logged | Data minimisation, accountability | Open resume browsing |
| Same-origin proxy, no CORS | Smaller attack surface | Wide-open CORS |
| nginx front door, one backend process | Single entry; rate limiter counts correctly in one process | Many workers with in-memory counters: limits multiply (needs Redis) |
| Waitress, not gunicorn | Pure Python, one process with threads, runs on Windows | Gunicorn is the common choice; its multi-worker mode needs Redis for limits |
| Resume stored in the database (BLOB) with its SHA-256 | One place to back up; no file path to trust; hash shows whether the resume changed since applying | Files on disk: path bugs, separate backups |
| Non-root containers, no published DB port, secrets in env only | Limit damage and exposure | Root, published 3306, baked-in `.env` |

## Likely questions

1. **Why cosine similarity?** It compares direction, not size, so a student with many skills is not penalised against a short role. Core weights express importance.
2. **Is the score accurate?** Not validated. It is a transparent formula with no ground truth yet; validating it needs real hiring outcomes (the planned pilot).
3. **Why do tiers use skills only?** So the tier is explainable. Resume text, courses and projects only order roles.
4. **How do you stop a student editing a role?** Every route checks role and ownership on the server; tests cover cross-account access.
5. **Where are passwords stored?** Argon2 hashes only; the plain password is never stored or logged.
6. **What stops brute force?** 5 failures per address and email per 15 minutes; 60 login requests per address per 5 minutes; registration capped. In memory, single process: say so.
7. **What if two workers run?** Limits multiply per worker. Use Redis. That is why the Docker stack runs one process.
8. **What is XSS and what did you do?** Injected script. React escapes output, links are limited to http/https, CSP restricts script sources. Weakness: `unsafe-inline`; nonce is future work.
9. **Where is the JWT kept?** sessionStorage. Trade-off against XSS; httpOnly cookie with CSRF protection is the stronger design.
10. **How is a resume upload made safe?** 4 MB cap (nginx and Flask), type and size checks, PDF page limit, defusedxml for DOCX, no filename trusted, parse errors log only the exception type. No time limit on parsing yet.
11. **Why can a company not see emails?** Data minimisation; contact happens through the platform later.
12. **Is the pilot done?** No. It is planned; no accuracy or user results exist.
13. **Is "pre-verified" true?** No. Courses are self-declared; the mapping is ours. See `docs/REPORT_CORRECTIONS.md`.
14. **Why Docker?** Same stack everywhere; the compose file shows isolation: database on a private network, only nginx exposed.
15. **How do you migrate the database?** Alembic `upgrade head` in a one-shot container before the backend starts.
16. **What would you do next?** Registrar-verified courses, company verification, Redis limits, HTTPS, nonce CSP, parse timeout, real validation study.
17. **Data protection?** Logs hold IPs; resumes are personal data. India's DPDP Act 2023 is relevant; a deployment needs consent, retention and deletion. Not legal advice.
18. **How did you test?** 231 backend tests on real MySQL, 12 browser tests, dependency audits. Say "automated", never "user tested".

## Demo script (5 minutes)

1. `docker compose ... ps`: all healthy, DB has no published port.
2. Register a company, post a role (Python core, SQL secondary).
3. Register a student, add Python only, view the match and tier, open the gap plan.
4. Add SQL and a course, see the score rise; apply; show the snapshot.
5. Company view: applicant without email, change status, download resume.
6. Wrong password 6 times: 429 appears.
7. Show `docs/LIMITATIONS.md` and say what is not validated.
