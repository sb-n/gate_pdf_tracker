"""
Review Queue.

Pulls together every question currently tagged Wrong / Stuck / Revise /
Hard so they can be worked through as a queue instead of hunting for them
one topic at a time in the sidebar. Includes a "Weakest Topics" ranking
(by flagged-question count) to help decide what to focus on.

Can scope to just the currently open volume, or across every volume ever
opened (the underlying SQLite storage is already shared across all
documents -- see core/storage.py::get_flagged_questions /
get_topic_stats). Jumping to a question that lives in a different volume
than the one currently open is handled by MainWindow (this widget only
emits *what* was picked; switching files is MainWindow's job since it
owns the PDF viewer).
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.models import STATUS_COLORS, STATUS_LABELS, Status
from core.storage import Storage

FLAGGED_STATUSES = [Status.WRONG, Status.STUCK, Status.REVISE, Status.HARD]


class ReviewQueue(QWidget):
    # (filepath, doc_id, question_id) -- MainWindow decides whether a
    # volume switch is needed before jumping to question_id.
    question_picked = Signal(str, str, str)

    def __init__(self, storage: Storage, parent=None):
        super().__init__(parent)
        self.storage = storage
        self.current_doc_id = None
        self.topic_filter = None  # (doc_id, topic) or None
        self.queue_rows = []
        self.current_index = -1

        layout = QVBoxLayout(self)

        heading = QLabel("Review Queue")
        heading.setStyleSheet("font-weight: 700; font-size: 14px;")
        layout.addWidget(heading)

        self.scope_all_checkbox = QCheckBox("All volumes")
        self.scope_all_checkbox.stateChanged.connect(self.refresh)
        layout.addWidget(self.scope_all_checkbox)

        status_row = QHBoxLayout()
        self.status_checks = {}
        for s in FLAGGED_STATUSES:
            cb = QCheckBox(STATUS_LABELS[s])
            cb.setChecked(True)
            cb.setStyleSheet(f"QCheckBox {{ color: {STATUS_COLORS[s]}; font-weight: 600; }}")
            cb.stateChanged.connect(self.refresh)
            status_row.addWidget(cb)
            self.status_checks[s] = cb
        layout.addLayout(status_row)

        layout.addWidget(QLabel("Weakest topics"))
        self.weak_list = QListWidget()
        self.weak_list.setMaximumHeight(140)
        self.weak_list.itemClicked.connect(self._on_weak_topic_clicked)
        layout.addWidget(self.weak_list)

        self.topic_filter_label = QLabel("")
        self.topic_filter_label.setStyleSheet("color: #666; font-size: 11px;")
        layout.addWidget(self.topic_filter_label)
        self.clear_filter_btn = QPushButton("Clear topic filter")
        self.clear_filter_btn.clicked.connect(self._clear_topic_filter)
        self.clear_filter_btn.setVisible(False)
        layout.addWidget(self.clear_filter_btn)

        layout.addWidget(QLabel("Queue"))
        self.queue_list = QListWidget()
        self.queue_list.itemClicked.connect(self._on_queue_item_clicked)
        layout.addWidget(self.queue_list)

        nav_row = QHBoxLayout()
        self.prev_btn = QPushButton("\u2190 Prev")
        self.prev_btn.clicked.connect(self._go_prev)
        nav_row.addWidget(self.prev_btn)
        self.position_label = QLabel("0 / 0")
        self.position_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        nav_row.addWidget(self.position_label)
        self.next_btn = QPushButton("Next \u2192")
        self.next_btn.clicked.connect(self._go_next)
        nav_row.addWidget(self.next_btn)
        layout.addLayout(nav_row)

    def set_current_doc(self, doc_id):
        self.current_doc_id = doc_id
        multi = len(self.storage.list_documents()) > 1
        self.scope_all_checkbox.setEnabled(multi)
        if not multi:
            self.scope_all_checkbox.setChecked(False)
        self.refresh()

    def _selected_statuses(self):
        return [s.value for s, cb in self.status_checks.items() if cb.isChecked()]

    def _scope_doc_id(self):
        return None if self.scope_all_checkbox.isChecked() else self.current_doc_id

    def refresh(self):
        statuses = self._selected_statuses()
        scope_doc_id = self._scope_doc_id()

        # -- weakest topics --------------------------------------------
        self.weak_list.clear()
        topic_stats = self.storage.get_topic_stats(doc_id=scope_doc_id)
        ranked = sorted(
            topic_stats,
            key=lambda r: (r["wrong"] or 0) + (r["stuck"] or 0) + (r["revise"] or 0) + (r["hard"] or 0),
            reverse=True,
        )
        multi_scope = scope_doc_id is None
        for r in ranked[:8]:
            flagged = (r["wrong"] or 0) + (r["stuck"] or 0) + (r["revise"] or 0) + (r["hard"] or 0)
            if flagged == 0:
                continue
            label = f"{r['topic']}  \u2014  {flagged} flagged / {r['total']} total"
            if multi_scope:
                label = f"[{r['doc_filename']}] {label}"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, (r["doc_id"], r["topic"]))
            self.weak_list.addItem(item)

        if not statuses:
            self.queue_rows = []
        else:
            rows = self.storage.get_flagged_questions(statuses, doc_id=scope_doc_id)
            if self.topic_filter:
                filter_doc, filter_topic = self.topic_filter
                rows = [r for r in rows if r["doc_id"] == filter_doc and r["topic"] == filter_topic]
            self.queue_rows = rows

        if self.topic_filter:
            self.topic_filter_label.setText(f"Filtered to: {self.topic_filter[1]}")
            self.clear_filter_btn.setVisible(True)
        else:
            self.topic_filter_label.setText("")
            self.clear_filter_btn.setVisible(False)

        self.queue_list.clear()
        for r in self.queue_rows:
            status = Status(r["state_status"])
            label = f"{r['qnum']}  \u2014  {STATUS_LABELS[status]}"
            if multi_scope:
                label = f"[{r['doc_filename']}] {label}"
            item = QListWidgetItem(label)
            item.setForeground(Qt.GlobalColor.black)
            self.queue_list.addItem(item)

        self.current_index = 0 if self.queue_rows else -1
        self._update_position_label()

    def _update_position_label(self):
        total = len(self.queue_rows)
        pos = self.current_index + 1 if self.current_index >= 0 else 0
        self.position_label.setText(f"{pos} / {total}")
        self.prev_btn.setEnabled(total > 0 and self.current_index > 0)
        self.next_btn.setEnabled(total > 0 and self.current_index < total - 1)

    def _emit_current(self):
        if 0 <= self.current_index < len(self.queue_rows):
            r = self.queue_rows[self.current_index]
            self.queue_list.setCurrentRow(self.current_index)
            self.question_picked.emit(r["doc_filepath"], r["doc_id"], r["id"])
        self._update_position_label()

    def _on_queue_item_clicked(self, item):
        self.current_index = self.queue_list.row(item)
        self._emit_current()

    def _go_next(self):
        if self.current_index < len(self.queue_rows) - 1:
            self.current_index += 1
            self._emit_current()

    def _go_prev(self):
        if self.current_index > 0:
            self.current_index -= 1
            self._emit_current()

    def _on_weak_topic_clicked(self, item):
        self.topic_filter = item.data(Qt.ItemDataRole.UserRole)
        self.refresh()

    def _clear_topic_filter(self):
        self.topic_filter = None
        self.refresh()
