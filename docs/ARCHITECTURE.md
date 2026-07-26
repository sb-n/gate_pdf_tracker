# Architecture notes

Deeper technical detail that doesn't belong in the top-level README --
useful if you're extending the parser, debugging a scan, or just
curious how the pieces fit together.

## How question detection works

`core/pdf_parser.py` does a **live text-layer scan** of whatever PDF you
open -- no GATEOverflow-specific data is hardcoded into the parser logic
itself. This was reverse-engineered from a real 403-page, 1,263-question
GATEOverflow volume, exported via wkhtmltopdf.

That export renders a small "margin index" number for every
Subject / Topic / Question, sitting on the *exact same text row* (same
y-coordinate) as its title in the main column to its right:

```
"2"        | "Compiler Design (242)"                          <- subject
"1.46"     | "Uniform Hashing (1)"                             <- topic
"1.46.1"   | "Uniform Hashing: GATE CSE 2022 | Question: 6"    <- question
```

`core/pdf_parser.py` walks each page's text in reading order (sorted by
y, then x) and pairs a bare index number with whatever's immediately to
its right *on the same row* -- the row-alignment check (`ROW_Y_TOLERANCE`
in `core/patterns.py`) is what keeps this from getting confused by the
table-of-contents pages, which have similarly-shaped numbers but on
different rows (title and page-number are two columns of the *same* TOC
row, not an index-and-title pair).

Each subject also ends with a multi-page **"Answer Keys"** grid: the
literal heading followed by repeating (question-index, value) cells in a
5-column table. The parser switches into a small "answer grid" mode on
that heading and pairs up cells until a row breaks the pattern.

**Link extraction**: the question header text is itself wrapped in a
hyperlink to its GATEOverflow page in the source PDF. `core/pdf_parser.py`
reads `page.get_links()` and matches a link to a question by checking the
link's bounding rect starts at (almost) exactly the header text's origin
-- same mechanism that distinguishes it from the unrelated tag-links and
QR-code links elsewhere on the page.

**If you're pointing this at a differently-formatted PDF and extraction
looks off**, `core/patterns.py` is the one file to tune -- the regexes
for index-number shapes and the row-tolerance constant are isolated there
specifically so you don't have to touch the state machine in
`pdf_parser.py` itself.

### Validation

Extraction was checked against the source PDF's own table of contents:
all 1,263 questions extracted exactly matched the declared subject totals
(358+242+238+1+131+293), every one got an answer matched from the grid
(including odd value formats like `A;C`, `256 : 256`, `N/A`), zero
duplicate IDs, and every one got a matched GATEOverflow URL.

## The PDF viewer's memory story

Early versions of the zoom feature had a serious bug worth documenting
so it doesn't get reintroduced: `PageWidget` originally created a
full-resolution gray placeholder `QPixmap` for *every* page up front --
including the ~400 pages never scrolled into view -- and regenerated all
of them (at the new, larger size) on every zoom change. On a 400+ page
document that meant roughly 1.7GB just from constructing the viewer, and
climbing by another few hundred MB per zoom step until the OS killed the
process.

The fix: off-screen page placeholders use a plain stylesheet background
color (`self.image_label.setStyleSheet(...)`) instead of an actual
rendered bitmap. Only pages within one screen-height of the viewport
(`ui/pdf_viewer.py::_update_visible_pages`) get a real rasterized
`QPixmap`, and it's freed (`unrender_page()`) once scrolled back out.
Verified this keeps memory flat (low hundreds of MB, not climbing) across
sustained zooming and scrolling through the full 403-page test document,
and across 25+ random question jumps mixed with zoom changes.

## Database migrations

`core/storage.py` uses SQLite's native `PRAGMA user_version` to track
schema version, with a small ordered chain of `if version < N:` blocks in
`Storage._migrate()`. Each step is idempotent (`_add_column_if_missing`
checks before altering), so it's always safe to run the full chain
against a brand-new database too -- there's no separate "fresh install"
code path to keep in sync with the migration chain.

To add a schema change: bump `CURRENT_SCHEMA_VERSION`, add a new
`if version < N:` block, and add the corresponding columns to the
`CREATE TABLE` statements at the top of the file too (so fresh databases
get the full schema immediately without needing every historical
migration step).

## Cross-volume review queue / dashboard

The Review Queue and Dashboard panels are each a single, long-lived
widget instance (created once in `MainWindow.__init__`, never recreated)
that gets detached and re-parented into the central splitter's left slot
rather than rebuilt. This matters because switching which PDF is open
(`MainWindow.load_pdf`) tears down and rebuilds the sidebar/viewer/drawer
splitter from scratch (`_build_main_layout`) -- if the queue/dashboard
panels were part of that splitter's normal child tree, they'd lose their
scroll position, filters, and navigation state every time a cross-volume
jump switched files underneath them.

`MainWindow._apply_left_panel()` handles the detach/reattach; the panels
themselves are scope-aware (`set_current_doc`) but don't get a full
`refresh()` call during a same-session cross-volume jump
(`jump_to_flagged`) specifically to avoid resetting queue position
mid-navigation -- only `current_doc_id` is updated silently.

This is covered by `tests/test_ui_smoke.py::test_cross_volume_review_queue_switches_and_preserves_state`,
which opens three volumes, tags one question in each, and steps through
the cross-volume queue asserting both the correct file switch *and* that
the panel widget identity doesn't change.

## Update checking

Pull-based only (`core/update_checker.py`): a single anonymous HTTPS GET
to `https://api.github.com/repos/{owner}/{repo}/releases/latest`. No
telemetry, no user data, nothing sent beyond a standard request. Runs off
the UI thread via `ui/update_checker.py::UpdateCheckThread` so a slow or
absent connection never freezes the app.

`UPDATE_REPO` (in `core/update_checker.py`) and `DONATE_URL` (in
`ui/main_window.py`) are deliberately **not** exposed as user-editable
settings, even though a Settings dialog might seem like the natural fix
for "stop hardcoding these." `DONATE_URL` is a maintainer decision, not
an end-user preference. `UPDATE_REPO` is worse to expose: if a user could
redirect it at runtime, that's a social-engineering vector for tricking
someone into pointing their own update checks at a malicious repo and
then "updating" into malware. Both stay source-level constants; see
`ui/about_dialog.py` for the read-only equivalent (links, version, log
location) that *is* appropriate to surface in the UI.
