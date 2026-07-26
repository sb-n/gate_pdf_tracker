# Changelog

All notable changes to this project are documented here.
Format loosely follows [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

## [1.1.0]

### Added
- Priority Levels (1/2/3, independent of attempt status) with a
  Dashboard panel to filter the whole question bank by Subject / Topic /
  Level / Status, across one or all opened volumes.
- Review Queue: a steppable queue of every Wrong/Stuck/Revise/Hard
  question, with a "Weakest Topics" ranking and cross-volume support
  (auto-switches the open PDF when you jump to a question in a
  different volume).
- Library / home screen: every scanned PDF is remembered (by file
  content hash, not path) with one-click reopen and a progress bar.
- Zoom: toolbar buttons, keyboard shortcuts, Ctrl+scroll wheel,
  fit-to-width.
- Real-time scan progress dialog (page N / total) with cancel support,
  replacing the earlier plain busy-cursor.
- Per-question source citation and a clickable link to the question's
  GATEOverflow page (extracted from the PDF's own embedded hyperlinks).
- JSON/CSV export and import of tracked progress, including priority
  level and answer/URL metadata.
- Rebranded as GATE PYQ Viewer with a proper app icon across all three
  platforms.
- Manual + opt-in-automatic update checking against a GitHub repo's
  Releases API.
- `.github/workflows/release.yml`: automated Windows/macOS/Linux builds
  published to GitHub Releases on version tags.
- One-click launchers: `run.sh` and an installable `.desktop` shortcut
  for Linux; `build.sh`/`build.bat` for manual PyInstaller builds.

### Fixed
- A serious memory leak in the PDF viewer: every page (including
  off-screen ones) was allocating a full-resolution placeholder bitmap,
  which on a 400+ page document meant gigabytes of memory churn per
  zoom change. Off-screen placeholders now use a plain stylesheet color
  instead of a rendered bitmap.
- A caching bug where a PDF that previously scanned to 0 questions
  (e.g. before parser patterns were tuned) would keep returning that
  stale empty result on reopen instead of re-scanning.

## [1.0.0]

### Added
- Initial release: PDF parsing (subject/topic/question detection via
  margin-index-number pairing, plus a multi-page answer-key grid parser)
  validated against a real 403-page, 1,263-question GATEOverflow volume.
- Virtualized PDF viewer with margin status badges.
- Collapsible Subject/Topic/Question sidebar with search and status
  filtering.
- Detail panel: status, mistake categories, attempt counter, notes,
  spoiler-hidden answer key.
- SQLite-backed local tracking, keyed by file content hash.
