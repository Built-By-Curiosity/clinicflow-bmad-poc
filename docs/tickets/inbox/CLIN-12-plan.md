---
title: "CLIN-12: Give the staff screens a clear, consistent look"
type: change
ticket: 'CLIN-12'
created: '2026-12-30'
status: built
baseline_revision: '6edc462'
route: full
route_source: auto
risk: low
review: quick
review_source: pinned
lenses_ran: [quick]
review_loop_iteration: 0
context: [docs/architecture.md, docs/prd.md]
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The screens use the browser's default look, so the current page, the main action and refusals are hard to
spot, and the app looks unfinished next to the plain version.

**Approach:** One hand-written stylesheet for all six screens, plus the class names and wrappers it needs.

## Boundaries & Constraints

**Always:** calm blue on white and light grey; system font; contrast of at least 4.5:1; visible focus; no sideways page
scroll at 1280 px and 768 px.

**Never:** changes to behaviour, wording, menu items, API, database or generated types; a CSS or component library;
phone layout; code copied from the plain version.

## What changes on the screens

| Part | Look |
|----|----------|
| Top bar | App name, menu with the current page underlined, then name, role and Log out |
| Page | Light grey, with the content in centred white panels |
| Forms and buttons | Labels above the fields; blue main buttons, quieter other buttons |
| Free times | One block per doctor, times in an even grid |
| Tables | Lines and header row; cancelled rows muted |
| Messages | Success, warning and refusal differ in colour and in their sign |

</frozen-after-approval>

## Tasks & Acceptance

The acceptance criteria are those of [CLIN-12](CLIN-12.md).

- [x] `docs/` -- PRD, architecture and initiative note, before the code
- [x] `apps/web/src/styles.css` and the pages
- [x] `apps/web/e2e/` -- a new test for the marked menu item and sideways scroll; the existing tests stay as they are
- [x] Screenshots of every screen at both widths, for the gate

## Implementation Notes

- The code is written in the main session and reviewed by one independent subagent.
- CLIN-12 has no epic, so this plan sits next to its ticket.

## Plan Change Log

- 2026-12-30 — The owner asked for a consistent look across both versions. The BMAD palette, page width, menu and button
  styles now match the plain version: brighter blue, and red for cancelling and disabling. Only values were matched; the
  stylesheet and markup are written for this version, and the plain version is not changed.

## Review Triage Log

Pass 1 (quick): 0 high, 2 medium, 4 low. All fixed.

| # | Finding | Verdict | Route | Evidence / action |
|---|---------|---------|-------|-------------------|
| 1 | The sideways-scroll test missed filled tables, the register and booking forms, and long names | medium | patch | Test added with a 200-character name and a 500-character reason; both forms are checked too |
| 2 | The warning style was not tested | medium | patch | The duplicate-patient warning is now part of the message test |
| 3 | The underline of the current menu item was not tested | low | patch | Its colour is asserted |
| 4 | "Weekly hours saved." touched the buttons | low | patch | Space added |
| 5 | Long text squeezed the other table columns | low | patch | Lengths stay on one line; names have a minimum width |
| 6 | The API status was outside every page landmark | low | patch | It is in a `footer` |

## Verification

- `npm run lint`, `npm run typecheck`, `npm run build` -- expected: clean
- `npm test` and `npm run e2e` -- expected: all pass
- `git diff --stat bmad/main -- apps/api packages/api-types` -- expected: empty
