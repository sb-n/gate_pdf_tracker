"""
Dashboard.

Unlike the Review Queue (which only surfaces questions already tagged
Wrong/Stuck/Revise/Hard), the Dashboard filters the *entire* question
bank by Subject, Topic, and Priority Level (independent of whether a
question has been attempted at all) -- so "show me every Level 3
question in Graph Theory" works even if none of them have a status yet.
Status can optionally be layered on top as an extra filter.

Same cross-volume jump mechanism as the Review Queue: this widget only
emits *what* was picked; MainWindow decides whether switching the open
PDF is needed.
"""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.models import PRIORITY_COLORS, PRIORITY_LABELS, PRIORITY_LEVELS, STATUS_LABELS, Status
from core.storage import Storage

ALL_SUBJECTS = "All subjects"
ALL_TOPICS = "All topics"


class Dashboard(QWidget):
    question_picked = Signal(str, str, str)  # (filepath, doc_id, question_id)

    def __init__(self, storage: Storage, parent=None):
        super().__init__(parent)
        self.storage = storage
        self.current_doc_id = None
        self.rows = []

        layout = QVBoxLayout(self)

        heading = QLabel("Dashboard")
        heading.setStyleSheet("font-weight: 700; font-size: 14px;")
        layout.addWidget(heading)

        self.scope_all_checkbox = QCheckBox("All volumes")
        self.scope_all_checkbox.stateChanged.connect(self._on_scope_changed)
        layout.addWidget(self.scope_all_checkbox)

        layout.addWidget(QLabel("Subject"))
        self.subject_combo = QComboBox()
        self.subject_combo.currentIndexChanged.connect(self._on_subject_changed)
        layout.addWidget(self.subject_combo)

        layout.addWidget(QLabel("Topic"))
        self.topic_combo = QComboBox()
        self.topic_combo.currentIndexChanged.connect(self.refresh)
        layout.addWidget(self.topic_combo)

        level_box = QGroupBox("Priority Level")
        level_layout = QHBoxLayout(level_box)
        self.level_checks = {}
        for lvl in [None] + PRIORITY_LEVELS:
            cb = QCheckBox(PRIORITY_LABELS[lvl])
            cb.setChecked(True)
            cb.setStyleSheet(f"QCheckBox {{ color: {PRIORITY_COLORS[lvl]}; font-weight: 600; }}")
            cb.stateChanged.connect(self.refresh)
            level_layout.addWidget(cb)
            self.level_checks[lvl] = cb
        layout.addWidget(level_box)

        status_row = QHBoxLayout()
        status_row.addWidget(QLabel("Status:"))
        self.status_combo = QComboBox()
        self.status_combo.addItem("Any status", None)
        for s in Status:
            self.status_combo.addItem(STATUS_LABELS[s], s.value)
        self.status_combo.currentIndexChanged.connect(self.refresh)
        status_row.addWidget(self.status_combo)
        layout.addLayout(status_row)

        self.count_label = QLabel("")
        self.count_label.setStyleSheet("color: #666; font-size: 11px;")
        layout.addWidget(self.count_label)

        self.result_list = QListWidget()
        self.result_list.itemClicked.connect(self._on_item_clicked)
        layout.addWidget(self.result_list)

    def set_current_doc(self, doc_id):
        self.current_doc_id = doc_id
        multi = len(self.storage.list_documents()) > 1
        self.scope_all_checkbox.setEnabled(multi)
        if not multi:
            self.scope_all_checkbox.setChecked(False)
        self._reload_subjects()

    def _scope_doc_id(self):
        return None if self.scope_all_checkbox.isChecked() else self.current_doc_id

    def _on_scope_changed(self):
        self._reload_subjects()

    def _reload_subjects(self):
        scope_doc_id = self._scope_doc_id()
        self.subject_combo.blockSignals(True)
        self.subject_combo.clear()
        self.subject_combo.addItem(ALL_SUBJECTS, None)
        for r in self.storage.list_subjects(doc_id=scope_doc_id):
            self.subject_combo.addItem(r["subject"], r["subject"])
        self.subject_combo.blockSignals(False)
        self._reload_topics()

    def _on_subject_changed(self):
        self._reload_topics()

    def _reload_topics(self):
        scope_doc_id = self._scope_doc_id()
        subject = self.subject_combo.currentData()
        self.topic_combo.blockSignals(True)
        self.topic_combo.clear()
        self.topic_combo.addItem(ALL_TOPICS, None)
        for t in self.storage.list_topics(doc_id=scope_doc_id, subject=subject):
            self.topic_combo.addItem(t, t)
        self.topic_combo.blockSignals(False)
        self.refresh()

    def refresh(self):
        scope_doc_id = self._scope_doc_id()
        subject = self.subject_combo.currentData()
        topic = self.topic_combo.currentData()
        levels = [lvl for lvl, cb in self.level_checks.items() if cb.isChecked()]
        status_value = self.status_combo.currentData()
        statuses = [status_value] if status_value else None
        multi_scope = scope_doc_id is None

        # If every level box is checked, that's equivalent to "no level
        # filter" -- pass None so newly-added questions with any level
        # (including future ones) aren't silently excluded by a stale list.
        level_filter = levels if len(levels) < len(self.level_checks) else None

        if level_filter == [] :
            self.rows = []
        else:
            self.rows = self.storage.get_questions_filtered(
                doc_id=scope_doc_id, subject=subject, topic=topic,
                levels=level_filter, statuses=statuses,
            )

        self.count_label.setText(f"{len(self.rows)} question{'s' if len(self.rows) != 1 else ''}")

        self.result_list.clear()
        for r in self.rows:
            status = Status(r["state_status"] or "none")
            level = r["priority_level"]
            label = f"{r['qnum']}  \u2014  {r['subject']} \u203a {r['topic']}  " \
                    f"[{PRIORITY_LABELS[level]}] [{STATUS_LABELS[status]}]"
            if multi_scope:
                label = f"[{r['doc_filename']}] {label}"
            item = QListWidgetItem(label)
            self.result_list.addItem(item)

    def _on_item_clicked(self, item):
        index = self.result_list.row(item)
        if 0 <= index < len(self.rows):
            r = self.rows[index]
            self.question_picked.emit(r["doc_filepath"], r["doc_id"], r["id"])
