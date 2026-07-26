<p align="center">
  <img src="assets/icon.png" width="120" alt="GATE PYQ Viewer logo">
</p>

<h1 align="center">GATE PYQ Viewer</h1>

<p align="center">
  Track GATE exam prep progress through GATEOverflow-style PDF question compilations.
</p>

<p align="center">
  <a href="https://github.com/&lt;your-github-username&gt;/gate-pyq-viewer/actions/workflows/ci.yml"><img src="https://github.com/&lt;your-github-username&gt;/gate-pyq-viewer/actions/workflows/ci.yml/badge.svg" alt="CI status"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="MIT License"></a>
  <img src="https://img.shields.io/badge/python-3.9%2B-blue" alt="Python 3.9+">
</p>

---

A desktop app (Windows / macOS / Linux) for working through large
GATEOverflow-exported PDF question banks: per-question status tracking,
priority levels, a review queue, a filterable dashboard, and progress
that persists locally across sessions and volumes -- no account, no
cloud, no network calls unless you explicitly ask for one.

## Screenshots

| Library | Question view |
|---|---|
| ![Library screen](docs/screenshots/library.png) | ![Main view with badges and drawer](docs/screenshots/main_view.png) |

| Review Queue | Dashboard |
|---|---|
| ![Review Queue](docs/screenshots/review_queue.png) | ![Dashboard](docs/screenshots/dashboard.png) |

## Features

- **Per-question tracking**: status (Done/Wrong/Revise/Stuck/Hard),
  mistake category, attempt counter, notes, spoiler-hidden answer key,
  and a direct link back to the question's GATEOverflow page.
- **Priority Levels** (1/2/3, independent of status -- a question can be
  "Level 3" whether or not you've attempted it) plus a **Dashboard** to
  filter the whole question bank by Subject / Topic / Level / Status.
- **Review Queue**: every Wrong/Stuck/Revise/Hard question as a
  steppable queue, with a "Weakest Topics" ranking, across one or *all*
  volumes you've opened at once (auto-switches files as you navigate).
- **Library**: every PDF you scan is remembered (by file content hash,
  not path) with one-click reopen and a progress bar -- no re-browsing
  the filesystem every session.
- Virtualized, zoomable PDF viewer with colored margin badges matching
  each question's status.
- JSON/CSV export and import of your tracked progress.
- Fully local: SQLite on disk, zero network calls unless you click
  "Check for Updates" yourself.

## Installation

**Option A: download a build** -- grab the latest release for your OS
from the [Releases page](https://github.com/<your-github-username>/gate-pyq-viewer/releases).

**Option B: run from source**

```bash
git clone https://github.com/<your-github-username>/gate-pyq-viewer.git
cd gate-pyq-viewer
pip install -r requirements.txt
python main.py
```

**Option C: one-click launcher (Linux)**

```bash
./install_linux_shortcut.sh   # adds an app-menu entry + desktop icon, once
```

Try it immediately with the bundled demo PDFs (`demo_sample.pdf`,
`demo_volume1.pdf`, `demo_volume3.pdf`) before pointing it at a real
GATEOverflow volume -- open all three from the Library screen to see the
cross-volume Review Queue and Dashboard in action.

## Usage

1. **Open PDF** and pick a GATEOverflow-exported volume (or a demo PDF).
2. Click a question in the sidebar, or a colored badge in the margin, to
   open the detail panel: set status, priority level, notes, and reveal
   the answer when you're ready.
3. **Review Queue** to work through everything you've flagged;
   **Dashboard** to filter by subject/topic/level regardless of status.
4. **Export JSON Backup** / **Export CSV** any time to back up or share
   your progress.

## Configuration

If you open a PDF from a different export/format and no questions show
up, `core/patterns.py` is the one file to tune -- see
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#how-question-detection-works)
for how detection works and what to adjust.

Maintainer-only constants (not exposed in the UI on purpose -- see
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#update-checking) for why):
`DONATE_URL` in `ui/main_window.py`, `UPDATE_REPO` in
`core/update_checker.py`.

## Development

```bash
pip install -r requirements-dev.txt
pytest                # run the test suite
ruff check .           # lint
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for the full guide, and
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for how the trickier parts
(cross-volume state, PDF memory management, DB migrations) actually work.

### Building a standalone executable

```bash
./build.sh      # Linux / macOS
build.bat        # Windows
```

PyInstaller can't cross-compile -- run the script *on* whichever OS you
want an executable for, or push a version tag to trigger
`.github/workflows/release.yml`, which builds all three platforms on
GitHub's own runners and publishes them to a GitHub Release automatically.

## Project layout

```
core/
  models.py        Question / QuestionState dataclasses, Status enum, Priority Levels
  patterns.py       <- tune these regexes for your actual PDFs
  sorting.py        Numeric topic/question sort keys
  pdf_parser.py      Scans a PDF's text layer to build Subject -> Topic -> Question
  storage.py         SQLite persistence + versioned migrations
  export.py          JSON backup + CSV export/import
  version.py         Single source of truth for the app version
  settings.py        Small local JSON prefs (auto-update-check opt-in)
  update_checker.py  Pure-logic GitHub Releases API check (no Qt dependency)
  logging_setup.py   Rotating file logger under ~/.gate_pdf_tracker/logs/
ui/
  main_window.py     Toolbar, layout, open/export wiring, cross-volume jump logic
  library.py          Home screen: recent PDFs with progress, one-click reopen
  review_queue.py      Flagged-question queue + weakest-topics ranking
  dashboard.py          Filter all questions by Subject/Topic/Priority Level/Status
  sidebar.py            Collapsible Subject/Topic/Question tree with search + filter
  pdf_viewer.py           Virtualized, zoomable scroll area over per-page canvases
  page_widget.py           Renders one page + its margin badges; render/unrender
  badge.py                  Colored circular badge widget
  detail_drawer.py          Status/level toggles, mistakes, attempts, notes, answer, link
  about_dialog.py            Version/license/links, read-only
  update_checker.py         QThread wrapper so update checks never block the UI
tests/               pytest suite (core/ logic + Qt integration smoke tests)
assets/              App icons (png/ico/icns) generated from the source logo
docs/                Deeper technical notes (see ARCHITECTURE.md)
.github/workflows/   CI (tests + lint) and release (3-platform builds) automation
```

## Known limitations

- The parser was built and validated against one specific GATEOverflow
  export pipeline (wkhtmltopdf-based). Structurally different exports
  will need `core/patterns.py` tuning -- see Configuration above.
- No automated silent self-update (the app notifies + opens the release
  page in your browser rather than downloading and replacing itself --
  a deliberate tradeoff for reliability and to avoid platform-specific
  code-signing/Gatekeeper complications).

## License

MIT -- see [LICENSE](LICENSE). Note this covers the application code
only; it says nothing about the copyright status of any PDF you open
with it. See the note at the bottom of the LICENSE file.

---

See [CHANGELOG.md](CHANGELOG.md) for version history and
[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) for community guidelines.
