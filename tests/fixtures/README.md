# Test fixtures

Fictional pages used only by the tests. "Larkfield Supply" and the people named
here do not exist.

- `brain/` is a small knowledge tree in the repo layout: one wiki page, two
  departments, one decision, plus files that ingest must skip (a README, a
  guide, a `_template` folder, and pages with unfilled placeholders).
- `changed/` holds a second version of one page. It changes who approves
  invoices, so the temporal test can check that the old fact stops being current.
