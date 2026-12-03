# Corrections the written report needs

The report is the source of truth for scope, but these statements do not match what was built or cannot be supported.
Fix them in the document before submission; an examiner who checks the code will find them.

| # | Where | Problem | Suggested fix |
|---|---|---|---|
| 1 | 4.3.2 | Formula shown is Matched/Required (coverage), but the text says cosine similarity with core and secondary weights. | Describe the primary score as weighted cosine similarity (core 2, secondary 1) and mention coverage Matched/Required as the simpler measure the report started with. Give the real formula. |
| 2 | Table 3.1, 4.3.1 | "Pre-verified via university course codes". Students declare their own course codes and grades. | "Skills mapped from university course codes declared by the student". Note that registrar verification is future work. |
| 3 | 3.1, 4.3 | "Oracle/MySQL" and "PL/SQL matching logic". The project uses MySQL only, and the matching logic is Python. PL/SQL is Oracle's language. | Say MySQL, and "matching logic implemented in Python". |
| 4 | Table 4.1 | Table names are written in CamelCase (`Students`, `CourseMapping`, `MatchResults`). The real tables are `students`, `course_mappings`, `match_results`, and so on, and several tables are not listed (`users`, `applications`, `resumes`, `student_courses`, `student_skills`, `projects`, `certifications`, `learning_resources`, `skill_aliases`). | Update Table 4.1 from `docs/SCHEMA.md`. Say `match_results` caches computed scores and `applications` stores the frozen snapshot. |
| 5 | 3.2, 4.2, 4.3.2 | "Two-way" recommendation and "top-N list for companies". Company side lists applicants; no candidate search. | State the company side as applicant ranking, or call talent search future work. |
| 6 | 4.7 | Candidates "filtered out" below a threshold. Not implemented; companies see all applicants. | "Ranked", not filtered. |
| 7 | 3.1, 5.2 | Pilot with 50 students and 5 companies described as planned and "to validate the matching engine's accuracy". Not done. | Keep it as planned future work. Do not report any accuracy or user result. |
| 8 | 4.4, 3.2 | "Cutting manual screening time", "high-fidelity matching shortlists". Unmeasured. | Present as expected outcomes, not findings. |
| 9 | 4.6.2 | Status table says Frontend "Upcoming", API "in progress". | Update: backend, frontend, resume module, security and Docker packaging built. |
| 10 | 4.2, 5.2 | Revenue streams and Coursera/Udemy partnerships. None exist. | Label as business-model proposal, not implemented. |
| 11 | References [3] | An intrusion-detection GAN paper; unrelated to this project. | Remove or replace with a relevant source (e.g. cosine similarity, TF-IDF). |
| 12 | Title page, certificates | Check author names, order, and course code on the title page and in reference [1] against official records. | Verify against the course handout. |
| 13 | 5.1 | "has successfully implemented ... provides verified, honest recommendations". "Verified" is overstated (see 2). | "Provides transparent, explainable recommendations from declared data." |
