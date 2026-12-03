---
name: khopca-ui-docs
description: Polish the Khớp Ca Jinja2/CSS/vanilla JS interface and write concise Vietnamese technical guides (in-app quick start, one-page A4 PDF). Use for any frontend or user-facing documentation change in this repository.
---

# Khớp Ca: UI polish and Vietnamese guides

## Scope

- Editable: `khopca/templates/`, `khopca/static/`, `docs/`, `scripts/`, `submission/`, `README.md`.
- Frozen: `khopca/*.py`, model revision and weights, matching thresholds, SQLite schema,
  `data/`, `evaluation/`, `tests/`, requirements files, `Dockerfile`.
- LF line endings only. Source ZIP checksums depend on them.

## Before editing

- Read `tests/test_browser.py` and `tests/test_app.py`. Every id, class, data attribute,
  accessible name and visible string they rely on stays unchanged. New copy must not create
  a second match for an existing strict Playwright locator.
- Check `khopca/app.py` for security headers (CSP) before adding inline script or style.

## Visual rules

- Extend the tokens already in `main.css`. No new fonts, CDN assets, libraries or build step.
- Put emphasis in one place: the state of each suggestion. Keep everything else quiet.
- States differ by text and shape or icon, never by colour alone. Contrast at least 4.5:1.
- Motion only in response to a user action; respect `prefers-reduced-motion`.
- Usable at 360 px width with visible keyboard focus.
- Skip template chrome: all-caps eyebrow labels, gradient washes, identical shadowed cards.

## Vietnamese copy

- Plain, short, active, sentence case. Quote button labels exactly as the UI shows them.
- Describe only what the app really does. Read the code before claiming behaviour.
- A match is recorded only when the seller confirms it. AI output is a suggestion.
- Errors say what happened and what to do next.

## One-page A4 guide

- Check the contest rules PDFs in the repository root for guide requirements first.
- Render HTML to PDF with the Playwright and Edge already available. No new downloads.
- Exactly one A4 page, body text at least 9.5 pt, margins at least 12 mm.
- Include: purpose, live URL, three steps with exact labels, how to read each state,
  accepted file format, data limits, team name.
- Verify page count and inspect a rendered image before reporting.

## Verification

- Full `pytest`, including browser tests against a local server with a temporary `KHOPCA_DB`.
- No CR bytes in edited files; `git diff --stat` shows only editable paths.
- Never commit, push or deploy unless the user asks.
