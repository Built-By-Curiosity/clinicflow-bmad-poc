---
key: CLIN-12
type: change
title: Give the staff screens a clear, consistent look
status: Done
reporter: Clinic operations (mock)
priority: Medium
labels: [web, styling, demo]
source: drafted by agent at the owner's request on 2026-12-30
---

# CLIN-12: Give the staff screens a clear, consistent look

## Background

The BMAD version was built with plain functional screens, because the owner skipped UX design for the PoC
(2026-12-29). Everything works, but the pages use the browser's default look: the menu is a bulleted list, tables have no
lines, and errors look like normal text. Next to the plain version in the demo, this distracts from what the
app does.

This ticket changes that decision for appearance only.

## Goal

Staff can see at a glance where they are, what they can press, and whether something worked or was refused. The app looks
finished in the demo.

## In scope

1. One stylesheet for all screens: login, Appointments, Book appointment, My day, Availability, Staff accounts.
2. A top bar with the app name, the menu with the current page marked, the user's name and role, and Log out.
3. Consistent forms, buttons, tables, spacing and headings.
4. Success messages, refusals and warnings that differ from normal text and from each other.
5. Free times as an even grid per doctor; daily counts as a compact row; cancelled appointments visibly muted.

## Out of scope

- Any change to what the app does: no new screens, fields, buttons, texts or rules
- API, database, generated types
- A component or CSS library, web fonts, icons, a logo, dark mode
- Copying code from the plain version

## Acceptance criteria

1. WHEN any of the screens in scope opens, the web app shall show it with the shared stylesheet.
2. The menu shall mark the current page in a way that does not depend on colour alone.
3. WHEN an action succeeds, is refused or needs a decision, the message shall stand out from normal text, and a refusal shall
   differ from a success in more than colour.
4. Text shall have a contrast of at least 4.5:1 against its background, and every control shall show a visible focus.
5. WHEN the window is 1280 px or 768 px wide, no page shall scroll sideways; a wide table may scroll inside its own area.
6. All existing Playwright tests shall pass without changes to their steps or expectations.
7. No file under `apps/api` or `packages/api-types` shall change.

## How to check

- Lint, type checks, build and all tests pass.
- Screenshots of every screen at 1280 px and 768 px, shown to the owner at the gate.
- The owner walks through `docs/demo.md` once.

## Assumptions (confirmed by the owner, 2026-12-30)

- A1. A calm blue on white and light grey, with the system font. The clinic has no brand colours.
- A2. Phones are not a target: staff use desktops, perhaps a tablet.
- A3. Class names and wrapper elements may be added to the pages, as long as labels, roles and texts stay the same.

## Effect on the comparison

The work gets its own row in `docs/metrics.md` (Track = BMAD), so its cost stays visible. The answer to "Why does BMAD
look so plain?" in `docs/demo.md` has to be updated afterwards.

## Activity

- 2026-12-30 — Drafted by the agent at the owner's request. Waiting for approval; no plan or code yet.
- 2026-12-30 — Ticket, assumptions and build plan approved by human (APPROVED). In Progress on `feature/CLIN-12-styling`.
- 2026-12-30 — Owner, during the build: both versions should look consistent. The BMAD look now follows the plain
  version's colours, menu and buttons (rework cycle 1).
- 2026-12-30 — Built. Independent review: 6 findings, all fixed. 307 pytest + 23 Playwright passing (the 20 existing
  ones unchanged, 3 new). Lowest text contrast 4.63:1. Waiting for the owner's approval of the pull request.
- 2026-12-30 — PR approved by human and opened: #17 (https://github.com/Built-By-Curiosity/clinicflow-bmad-poc/pull/17). In Review.
- 2026-12-30 — CLIN-12 → Done: PR #17 merged into `bmad/main` by the human. `docs/demo.md` updated to match.
