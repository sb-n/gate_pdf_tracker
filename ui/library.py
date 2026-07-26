"""
Library / home screen.

Shown when no PDF is currently open. Lists previously-scanned PDFs (from
storage, keyed by file hash so re-scans are never needed) with a quick
progress summary, so re-opening a volume is one click instead of
re-browsing the filesystem every time. Also the entry point for opening a
brand new PDF.
"""

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from core.storage import Storage


class LibraryEntry(QFrame):
    open_clicked = Signal(str)   # filepath
    remove_clicked = Signal(str)  # doc_id

    def __init__(self, row, parent=None):
        super().__init__(parent)
        self.filepath = row["filepath"]
        self.doc_id = row["id"]
        self.missing = not Path(self.filepath).exists()

        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setStyleSheet(
            "LibraryEntry { border: 1px solid #ddd; border-radius: 6px; padding: 4px; }"
            "LibraryEntry:hover { border: 1px solid #999; }"
        )

        outer = QVBoxLayout(self)

        title_row = QHBoxLayout()
        title = QLabel(row["filename"])
        title.setStyleSheet("font-weight: 600; font-size: 13px;")
        title_row.addWidget(title)
        title_row.addStretch()
        if self.missing:
            missing_label = QLabel("File not found")
            missing_label.setStyleSheet("color: #c0392b; font-size: 11px;")
            title_row.addWidget(missing_label)
        outer.addLayout(title_row)

        total = row["question_count"] or 0
        attempted = row["attempted_count"] or 0
        done = row["done_count"] or 0
        pct = int(100 * attempted / total) if total else 0

        info = QLabel(f"{row['total_pages']} pages \u00b7 {total} questions \u00b7 "
                      f"{done} done / {attempted} attempted")
        info.setStyleSheet("color: #666; font-size: 11px;")
        outer.addWidget(info)

        if total:
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setValue(pct)
            bar.setFixedHeight(8)
            bar.setTextVisible(False)
            outer.addWidget(bar)

        button_row = QHBoxLayout()
        open_btn = QPushButton("Open" if not self.missing else "Locate\u2026")
        open_btn.clicked.connect(self._on_open)
        button_row.addWidget(open_btn)

        remove_btn = QPushButton("Remove")
        remove_btn.clicked.connect(lambda: self.remove_clicked.emit(self.doc_id))
        button_row.addWidget(remove_btn)
        button_row.addStretch()
        outer.addLayout(button_row)

    def _on_open(self):
        if self.missing:
            QMessageBox.information(
                self, "File not found",
                f"{self.filepath}\n\nThis file has moved or been deleted. "
                f"Use 'Open PDF' to browse for it again \u2014 your tracked "
                f"progress will still be there once it's found (matched by "
                f"file content, not path).",
            )
            return
        self.open_clicked.emit(self.filepath)


class Library(QWidget):
    open_requested = Signal(str)  # filepath
    open_new_requested = Signal()

    def __init__(self, storage: Storage, parent=None):
        super().__init__(parent)
        self.storage = storage

        outer = QVBoxLayout(self)
        outer.setContentsMargins(40, 40, 40, 40)

        heading = QLabel("GATE PDF Question Tracker")
        heading.setStyleSheet("font-size: 20px; font-weight: 700;")
        outer.addWidget(heading)

        subheading = QLabel("Open a new PDF, or continue a previous one below.")
        subheading.setStyleSheet("color: #666;")
        outer.addWidget(subheading)

        open_new_btn = QPushButton("Open PDF\u2026")
        open_new_btn.setFixedWidth(160)
        open_new_btn.clicked.connect(self.open_new_requested.emit)
        outer.addWidget(open_new_btn)

        outer.addSpacing(10)
        recent_label = QLabel("Recent")
        recent_label.setStyleSheet("font-weight: 600; color: #444;")
        outer.addWidget(recent_label)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll.setWidget(self.list_container)
        outer.addWidget(self.scroll)

        self.empty_label = QLabel("No PDFs opened yet.")
        self.empty_label.setStyleSheet("color: #999;")

        self.refresh()

    def refresh(self):
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        rows = self.storage.list_documents_with_progress()
        if not rows:
            self.list_layout.addWidget(self.empty_label)
            return

        for row in rows:
            entry = LibraryEntry(row)
            entry.open_clicked.connect(self.open_requested)
            entry.remove_clicked.connect(self._on_remove)
            entry.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
            self.list_layout.addWidget(entry)

    def _on_remove(self, doc_id):
        confirm = QMessageBox.question(
            self, "Remove from library",
            "This removes the file from your recent list and deletes all "
            "tracked progress for it (status, notes, bookmarks). The PDF "
            "itself is not touched. Continue?",
        )
        if confirm == QMessageBox.StandardButton.Yes:
            self.storage.remove_document(doc_id)
            self.refresh()
