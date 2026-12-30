# BMAD vs PLAIN — delivery metrics

One row per story / ticket. Track = BMAD or PLAIN. Rework cycle = each time the human
asks for changes or re-prompts a fix.

| Jira | Type | Track | Start | PR merged | Rework cycles | AC met 1st try (Y/N) | Defects after merge | Docs produced | Human review mins | Notes |
| ---- | ---- | ----- | ----- | --------- | ------------- | -------------------- | ------------------- | ------------- | ----------------- | ----- |
| CLIN-2 | Story | BMAD | 2026-12-29 | 2026-12-29 | 0 | TBD (pending human review) | — | CLIN-2 build plan (new); architecture.md, README.md, .env.example, CLIN-1 Activity (updated) | — (to fill after review) | Built from the shared baseline, not from plain-track code. 3 clarifying questions + 1 plan approval before coding; not counted as rework. 30 pytest + 7 Playwright passing locally. |
| CLIN-3 | Story | BMAD | 2026-12-29 | 2026-12-29 | 0 | TBD (pending human review) | — | CLIN-3 build plan (new); architecture.md, CLIN-1 Activity (updated) | — (to fill after review) | 2 clarifying questions + 1 plan approval before coding; not counted as rework. 62 pytest + 8 Playwright passing locally. |
| CLIN-4 | Story | BMAD | 2026-12-29 | 2026-12-29 | 0 | TBD (pending human review) | — | CLIN-4 build plan (new); architecture.md, README.md, .env.example, CLIN-1 Activity (updated) | — (to fill after review) | 2 clarifying questions + 1 plan approval before coding; not counted as rework. 104 pytest + 9 Playwright passing locally. Found and fixed a baseline log leak. |
| CLIN-5 | Story | BMAD | 2026-12-30 | 2026-12-30 | 0 | TBD (pending human review) | — | CLIN-5 build plan (new); prd.md, architecture.md, CLIN-1 Activity (updated) | — (to fill after review) | 2 clarifying questions + 1 plan approval before coding; not counted as rework. 141 pytest + 12 Playwright passing locally. |
| CLIN-6 | Story | BMAD | 2026-12-30 | — (not merged yet) | 1 | TBD (pending human review) | — | CLIN-6 build plan (new); prd.md, architecture.md, CLIN-1 Activity (updated) | — (to fill after review) | 1 clarifying question + 1 plan approval before coding; not counted as rework. 196 pytest + 15 Playwright passing locally. The rework cycle is the 1900 birth date limit, a question from the review that the owner answered at the PR gate. |
