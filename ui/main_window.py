"""
Main application window -- wires together the library/home screen,
sidebar, PDF viewer, detail drawer, and review queue, plus the toolbar
actions for open / import / export (SRS 2.1, 4.3).

Layout notes:
- The Library screen (ui/library.py) is shown whenever no PDF's central
  splitter is active -- e.g. on startup, or after clicking "Library" in
  the toolbar. It's rebuilt fresh each time it's shown (cheap, and avoids
  any ambiguity about Qt's central-widget ownership/deletion semantics).
- The Review Queue panel (ui/review_queue.py) is created ONCE and kept
  alive for the lifetime of the app, so its scroll position and filters
  survive both re-scans (load_pdf rebuilding the splitter) and switching
  which volume is open. It's swapped into the splitter's left slot in
  place of the Sidebar when review mode is toggled on.
"""

from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QIcon, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressDialog,
    QSplitter,
    QStatusBar,
    QToolBar,
)

from core import export as export_mod
from core import settings as app_settings
from core.pdf_parser import get_page_count, make_doc_id, parse_pdf
from core.storage import Storage
from core.update_checker import UPDATE_REPO
from core.version import __version__

from .about_dialog import AboutDialog
from .dashboard import Dashboard
from .detail_drawer import DetailDrawer
from .library import Library
from .pdf_viewer import DEFAULT_ZOOM, PdfViewer
from .review_queue import ReviewQueue
from .sidebar import Sidebar
from .update_checker import UpdateCheckThread

APP_NAME = "GATE PYQ Viewer"
ICON_PATH = Path(__file__).parent.parent / "assets" / "icon.png"

# Replace with your real donation / support link (Buy Me a Coffee,
# GitHub Sponsors, PayPal.me, UPI, Ko-fi, etc). Leave as None to hide
# the toolbar button entirely.
DONATE_URL = None


class MainWindow(QMainWindow):
    def __init__(self, storage: Storage = None):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} v{__version__}")
        if ICON_PATH.exists():
            self.setWindowIcon(QIcon(str(ICON_PATH)))
        self.resize(1440, 900)

        self.storage = storage or Storage()
        self.doc_id = None
        self.questions = []
        self.pdf_path = None
        self.left_panel_mode = "browse"  # "browse" | "review" | "dashboard"
        self._update_thread = None

        self.review_panel = ReviewQueue(self.storage)
        self.review_panel.question_picked.connect(self.jump_to_flagged)

        self.dashboard_panel = Dashboard(self.storage)
        self.dashboard_panel.question_picked.connect(self.jump_to_flagged)

        self._build_toolbar()
        self.setStatusBar(QStatusBar())

        self._show_library()
        self._maybe_auto_check_updates()

    def _build_toolbar(self):
        tb = QToolBar("Main")
        tb.setMovable(False)
        self.addToolBar(tb)

        tb.addAction("Library").triggered.connect(self._show_library)
        tb.addAction("Open PDF").triggered.connect(self.open_pdf)
        tb.addSeparator()
        tb.addAction("Export JSON Backup").triggered.connect(self.do_export_json)
        tb.addAction("Export CSV").triggered.connect(self.do_export_csv)
        tb.addAction("Import Backup").triggered.connect(self.do_import_json)

        tb.addSeparator()
        self.review_action = tb.addAction("Review Queue")
        self.review_action.setCheckable(True)
        self.review_action.setEnabled(False)
        self.review_action.toggled.connect(lambda checked: self._on_left_panel_toggle("review", checked))

        self.dashboard_action = tb.addAction("Dashboard")
        self.dashboard_action.setCheckable(True)
        self.dashboard_action.setEnabled(False)
        self.dashboard_action.toggled.connect(lambda checked: self._on_left_panel_toggle("dashboard", checked))

        tb.addSeparator()
        self.zoom_out_action = tb.addAction("\u2212")
        self.zoom_out_action.setShortcut(QKeySequence("Ctrl+-"))
        self.zoom_out_action.setToolTip("Zoom out (Ctrl+-, or Ctrl+scroll)")
        self.zoom_out_action.triggered.connect(lambda: self.viewer.zoom_out())

        self.zoom_label = QLabel("100%")
        self.zoom_label.setFixedWidth(46)
        self.zoom_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tb.addWidget(self.zoom_label)

        self.zoom_in_action = tb.addAction("+")
        self.zoom_in_action.setShortcut(QKeySequence("Ctrl+="))
        self.zoom_in_action.setToolTip("Zoom in (Ctrl++, or Ctrl+scroll)")
        self.zoom_in_action.triggered.connect(lambda: self.viewer.zoom_in())

        self.zoom_reset_action = tb.addAction("Reset")
        self.zoom_reset_action.setShortcut(QKeySequence("Ctrl+0"))
        self.zoom_reset_action.triggered.connect(lambda: self.viewer.zoom_reset())

        self.zoom_fit_action = tb.addAction("Fit Width")
        self.zoom_fit_action.setShortcut(QKeySequence("Ctrl+9"))
        self.zoom_fit_action.triggered.connect(lambda: self.viewer.zoom_fit_width())

        for action in (self.zoom_out_action, self.zoom_in_action,
                       self.zoom_reset_action, self.zoom_fit_action):
            action.setEnabled(False)

        if DONATE_URL:
            tb.addSeparator()
            donate_action = tb.addAction("\u2665 Support the Developer")
            donate_action.triggered.connect(
                lambda: QDesktopServices.openUrl(QUrl(DONATE_URL))
            )

        tb.addSeparator()
        tb.addAction("Check for Updates").triggered.connect(lambda: self._check_for_updates(manual=True))

        self.auto_update_action = tb.addAction("Auto-check on Startup")
        self.auto_update_action.setCheckable(True)
        self.auto_update_action.setChecked(app_settings.get("auto_check_updates"))
        self.auto_update_action.setToolTip(
            "When on, silently checks for a new version on startup (only "
            "shows a dialog if one is found). Off by default -- this app "
            "makes no network calls unless you ask it to."
        )
        self.auto_update_action.toggled.connect(
            lambda checked: app_settings.set("auto_check_updates", checked)
        )

        tb.addSeparator()
        tb.addAction("About").triggered.connect(self._show_about)

    def _show_about(self):
        repo_url = f"https://github.com/{UPDATE_REPO}" if UPDATE_REPO else None
        dialog = AboutDialog(icon_path=ICON_PATH, repo_url=repo_url, donate_url=DONATE_URL, parent=self)
        dialog.exec()

    # -- updates ----------------------------------------------------------
    def _maybe_auto_check_updates(self):
        if app_settings.get("auto_check_updates"):
            self._check_for_updates(manual=False)

    def _check_for_updates(self, manual: bool):
        if manual and not UPDATE_REPO:
            QMessageBox.information(
                self, "Check for Updates",
                "No update repository is configured yet.\n\n"
                "Set UPDATE_REPO in core/update_checker.py once this project "
                "has a GitHub repo publishing releases (see "
                ".github/workflows/release.yml for the matching automated "
                "build-and-publish workflow).",
            )
            return
        if not UPDATE_REPO:
            return  # auto-check with nothing configured: stay silent
        if self._update_thread is not None and self._update_thread.isRunning():
            return

        if manual:
            self.statusBar().showMessage("Checking for updates\u2026")

        self._update_thread = UpdateCheckThread()
        self._update_thread.result_ready.connect(
            lambda info: self._on_update_check_result(info, manual)
        )
        self._update_thread.start()

    def _on_update_check_result(self, info, manual: bool):
        if info is None:
            if manual:
                self.statusBar().showMessage("You're up to date.", 4000)
            return

        box = QMessageBox(self)
        box.setWindowTitle("Update available")
        box.setText(f"A new version is available: {info['tag']} (you have v{__version__}).")
        if info.get("notes"):
            box.setDetailedText(info["notes"])
        open_btn = box.addButton("Open Download Page", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Later", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is open_btn:
            QDesktopServices.openUrl(QUrl(info["url"]))

    # -- library / home screen --------------------------------------------
    def _show_library(self):
        # Detach the persistent review/dashboard panels before the old
        # central widget (which may currently hold one of them) gets
        # replaced, so they can't get torn down along with it.
        if hasattr(self, "splitter"):
            for panel in (self.review_panel, self.dashboard_panel):
                if panel.parent() is self.splitter:
                    panel.setParent(None)

        library = Library(self.storage)
        library.open_requested.connect(self._open_from_library)
        library.open_new_requested.connect(self.open_pdf)
        self.setCentralWidget(library)

    def _open_from_library(self, filepath: str):
        self.load_pdf(filepath)
        self.review_panel.set_current_doc(self.doc_id)
        self.dashboard_panel.set_current_doc(self.doc_id)

    # -- loading ----------------------------------------------------------
    def open_pdf(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open GATE PDF", "", "PDF Files (*.pdf)")
        if path:
            self.load_pdf(path)
            self.review_panel.set_current_doc(self.doc_id)
            self.dashboard_panel.set_current_doc(self.doc_id)

    def load_pdf(self, path: str):
        if not Path(path).exists():
            QMessageBox.warning(
                self, "File not found",
                f"Couldn't find:\n{path}\n\nIt may have been moved, renamed, "
                f"or deleted. Use 'Open PDF' to locate it again.",
            )
            return

        doc_id = make_doc_id(path)
        cached_doc = self.storage.get_document(doc_id)
        cached_questions = self.storage.get_questions_for_doc(doc_id) if cached_doc else []

        if cached_doc is not None and cached_questions:
            # SRS 2.2 item 1: already-scanned PDFs load instantly from storage.
            total_pages = cached_doc["total_pages"]
            questions = cached_questions
            self.storage.touch_document(doc_id)
        else:
            # No cache, or a previous scan found 0 questions (e.g. patterns
            # were just fixed) -- always re-scan rather than trust an empty
            # cached result.
            try:
                page_count_hint = get_page_count(path)
            except Exception:
                page_count_hint = 0

            progress = QProgressDialog(f"Scanning {Path(path).name}\u2026", "Cancel", 0, max(page_count_hint, 1), self)
            progress.setWindowTitle("Loading PDF")
            progress.setWindowModality(Qt.WindowModality.WindowModal)
            progress.setMinimumDuration(0)
            progress.setAutoClose(False)
            progress.setValue(0)

            def on_progress(done, total):
                progress.setMaximum(total)
                progress.setValue(done)
                progress.setLabelText(f"Scanning {Path(path).name}\u2026  page {done} / {total}")
                QApplication.processEvents()
                return not progress.wasCanceled()

            doc_id, total_pages, questions, meta = parse_pdf(path, progress_callback=on_progress)
            progress.close()

            if meta.get("cancelled"):
                self.statusBar().showMessage("PDF scan cancelled \u2014 nothing was saved.", 5000)
                return

            self.storage.upsert_document(
                doc_id, Path(path).name, path, total_pages,
                precalculated=meta.get("precalculated", False),
            )
            self.storage.bulk_insert_questions(questions)
            self.statusBar().showMessage(f"Loaded {len(questions)} questions from {Path(path).name}", 5000)

        self.doc_id = doc_id
        self.questions = questions
        self.pdf_path = path

        if not questions:
            QMessageBox.warning(
                self, "No questions detected",
                "No question headers matched with the current parsing patterns.\n\n"
                "Open core/patterns.py and adjust QUESTION_INDEX_PATTERN / "
                "TOPIC_INDEX_PATTERN / SUBJECT_INDEX_PATTERN to match this PDF's "
                "actual formatting, then reopen the file.",
            )

        self._build_main_layout()

    def _build_main_layout(self):
        self.splitter = QSplitter(Qt.Orientation.Horizontal)

        self.sidebar = Sidebar(self.questions, self.storage)
        self.sidebar.question_selected.connect(self.on_question_selected)

        self.viewer = PdfViewer(self.pdf_path, self.questions, self.storage)
        self.viewer.question_clicked.connect(self.on_question_selected)
        self.viewer.zoom_changed.connect(self._on_zoom_changed)

        self.drawer = DetailDrawer(self.storage)
        self.drawer.state_changed.connect(self.on_state_changed)

        self.splitter.addWidget(self.sidebar)
        self.splitter.addWidget(self.viewer)
        self.splitter.addWidget(self.drawer)
        self.splitter.setSizes([300, 780, 340])

        self.setCentralWidget(self.splitter)

        for action in (self.zoom_out_action, self.zoom_in_action,
                       self.zoom_reset_action, self.zoom_fit_action):
            action.setEnabled(True)
        self.review_action.setEnabled(True)
        self.dashboard_action.setEnabled(True)
        self._on_zoom_changed(self.viewer.zoom)

        self._apply_left_panel()

    def _apply_left_panel(self):
        """Show the sidebar, review queue, or dashboard in the splitter's
        left slot, per self.left_panel_mode. Widgets not currently shown
        are detached (not deleted) so their state survives."""
        if not hasattr(self, "splitter"):
            return
        target = {
            "browse": self.sidebar,
            "review": self.review_panel,
            "dashboard": self.dashboard_panel,
        }[self.left_panel_mode]
        current = self.splitter.widget(0)
        if current is target:
            return
        sizes = self.splitter.sizes()
        if current is not None:
            current.setParent(None)
        self.splitter.insertWidget(0, target)
        target.show()
        if sizes:
            self.splitter.setSizes(sizes)

    def _on_zoom_changed(self, zoom: float):
        self.zoom_label.setText(f"{round(zoom / DEFAULT_ZOOM * 100)}%")

    # -- review queue / dashboard -------------------------------------------
    def _on_left_panel_toggle(self, mode: str, checked: bool):
        other_action = self.dashboard_action if mode == "review" else self.review_action
        if checked:
            other_action.blockSignals(True)
            other_action.setChecked(False)
            other_action.blockSignals(False)
            self.left_panel_mode = mode
        elif self.left_panel_mode == mode:
            self.left_panel_mode = "browse"

        self._apply_left_panel()

        if self.left_panel_mode == "review":
            self.review_panel.set_current_doc(self.doc_id)
        elif self.left_panel_mode == "dashboard":
            self.dashboard_panel.set_current_doc(self.doc_id)

    def jump_to_flagged(self, filepath: str, doc_id: str, question_id: str):
        if doc_id != self.doc_id:
            self.load_pdf(filepath)
            # Keep the panels' notion of "current volume" in sync without
            # calling set_current_doc() (which would refresh() and lose
            # whatever mid-navigation position/filters are active).
            self.review_panel.current_doc_id = self.doc_id
            self.dashboard_panel.current_doc_id = self.doc_id
            self.statusBar().showMessage(f"Switched to {Path(filepath).name}", 4000)
        self.on_question_selected(question_id)

    # -- events -------------------------------------------------------------
    def on_question_selected(self, question_id: str):
        question = next((q for q in self.questions if q.id == question_id), None)
        if not question:
            return
        self.drawer.load_question(question)
        self.viewer.jump_to_question(question)

    def on_state_changed(self, question_id: str):
        self.viewer.refresh_question(question_id)
        self.sidebar.rebuild()
        self.review_panel.refresh()
        self.dashboard_panel.refresh()

    # -- portability ----------------------------------------------------------
    def do_export_json(self):
        if not self.doc_id:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export JSON Backup", "backup.json", "JSON (*.json)")
        if path:
            export_mod.export_json(self.storage, self.doc_id, path)
            QMessageBox.information(self, "Exported", f"Backup saved to {path}")

    def do_export_csv(self):
        if not self.doc_id:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export CSV", "progress.csv", "CSV (*.csv)")
        if path:
            export_mod.export_csv(self.storage, self.doc_id, path)
            QMessageBox.information(self, "Exported", f"CSV saved to {path}")

    def do_import_json(self):
        if not self.doc_id:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Import Backup", "", "JSON (*.json)")
        if path:
            export_mod.import_json(self.storage, self.doc_id, path)
            self.sidebar.rebuild()
            QMessageBox.information(self, "Imported", "Backup imported successfully.")
