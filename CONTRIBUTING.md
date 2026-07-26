# Contributing to GATE PYQ Viewer

Thanks for considering a contribution. This is a small desktop app, so
the process is intentionally lightweight.

## Setting up a dev environment

```bash
git clone https://github.com/<your-github-username>/gate-pyq-viewer.git
cd gate-pyq-viewer
pip install -r requirements.txt
pip install -r requirements-dev.txt
python main.py
```

## Running the tests

```bash
pytest
```

CI runs the same suite on every push and PR (`.github/workflows/ci.yml`)
against Linux, Windows, and macOS. A PR that fails CI won't be merged
until it's green.

## Project structure

See the "Project layout" section in `README.md` for what lives where.
Roughly: `core/` is UI-independent logic (parsing, storage, sorting,
export) and should stay importable/testable without Qt; `ui/` is the
PySide6 layer that wires `core/` up to widgets.

## Code style

- `ruff format` / `ruff check` (config in `pyproject.toml`) -- run
  `ruff check .` before opening a PR.
- Keep `core/` free of PySide6 imports where possible; Qt-specific
  wrapping (like `ui/update_checker.py`'s QThread) belongs in `ui/`.
- Docstrings on non-obvious functions are appreciated, especially
  anything encoding a real-world quirk (see `core/pdf_parser.py` and
  `core/patterns.py` for the tone to match).

## Reporting bugs / requesting features

Use the issue templates -- they ask for the specific details that make
a PDF-parsing bug actually reproducible (which GATEOverflow volume,
which question, etc). If you can attach a redacted page or two of the
PDF that's failing to parse, that's the single most useful thing you
can include.

## Pull requests

- Keep PRs focused -- one fix/feature per PR is easier to review than a
  bundle of unrelated changes.
- Add or update a test if you're touching `core/` logic.
- Update `CHANGELOG.md` under "Unreleased" for anything user-visible.

## A note on PDF parsing changes

`core/patterns.py` and `core/pdf_parser.py` were reverse-engineered from
one specific GATEOverflow export format. If you're adapting this for a
different PDF source, please don't hardcode assumptions into
`pdf_parser.py` itself -- add new patterns/config instead, so the
existing format keeps working for everyone else. If the two formats are
different enough that this gets awkward, that's a sign that a
pluggable-parser architecture (see open issues) is a bigger project
worth discussing first.
