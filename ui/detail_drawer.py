"""
Detailed Question Panel -- SRS 2.2 item 6 / 3.4.

Status toggles, mistake classifiers, attempt counter, auto-saving notes,
and a spoiler-hidden official answer key with a Show Answer toggle.
"""

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.models import (
    MISTAKE_CATEGORIES,
    PRIORITY_LABELS,
    PRIORITY_LEVELS,
    STATUS_COLORS,
    STATUS_LABELS,
    Status,
)
from core.storage import Storage


class DetailDrawer(QWidget):
    state_changed = Signal(str)  # question id

    def __init__(self, storage: Storage, parent=None):
        super().__init__(parent)
        self.storage = storage
        self.question = None
        self.state = None
        self._answer_revealed = False

        layout = QVBoxLayout(self)

        self.title = QLabel("Select a question")
        self.title.setStyleSheet("font-weight: 600; font-size: 15px;")
        layout.addWidget(self.title)

        self.subject_label = QLabel("")
        self.subject_label.setWordWrap(True)
        layout.addWidget(self.subject_label)

        self.source_label = QLabel("")
        self.source_label.setWordWrap(True)
        self.source_label.setStyleSheet("color: #666; font-size: 11px;")
        layout.addWidget(self.source_label)

        self.url_label = QLabel("")
        self.url_label.setWordWrap(True)
        self.url_label.setOpenExternalLinks(True)
        self.url_label.setStyleSheet("font-size: 11px;")
        layout.addWidget(self.url_label)

        status_box = QGroupBox("Status")
        status_layout = QHBoxLayout(status_box)
        self.status_buttons = {}
        for s in Status:
            if s == Status.NONE:
                continue
            btn = QPushButton(STATUS_LABELS[s])
            btn.setCheckable(True)
            btn.setStyleSheet(
                f"QPushButton:checked {{ background-color: {STATUS_COLORS[s]}; "
                f"color: white; font-weight: 600; }}"
            )
            btn.clicked.connect(lambda _checked, s=s: self._set_status(s))
            status_layout.addWidget(btn)
            self.status_buttons[s] = btn
        layout.addWidget(status_box)

        level_row = QHBoxLayout()
        level_row.addWidget(QLabel("Priority Level:"))
        self.level_combo = QComboBox()
        self._level_values = [None] + PRIORITY_LEVELS
        for lvl in self._level_values:
            self.level_combo.addItem(PRIORITY_LABELS[lvl], lvl)
        self.level_combo.currentIndexChanged.connect(self._set_level)
        level_row.addWidget(self.level_combo)
        level_row.addStretch()
        layout.addLayout(level_row)

        attempts_row = QHBoxLayout()
        attempts_row.addWidget(QLabel("Attempts:"))
        self.attempts_spin = QSpinBox()
        self.attempts_spin.setRange(0, 99)
        self.attempts_spin.valueChanged.connect(self._set_attempts)
        attempts_row.addWidget(self.attempts_spin)
        attempts_row.addStretch()
        layout.addLayout(attempts_row)

        self.bookmark_check = QCheckBox("Bookmark for revision")
        self.bookmark_check.stateChanged.connect(self._set_bookmark)
        layout.addWidget(self.bookmark_check)

        mistake_box = QGroupBox("Mistake Category")
        mistake_layout = QVBoxLayout(mistake_box)
        self.mistake_checks = {}
        for cat in MISTAKE_CATEGORIES:
            cb = QCheckBox(cat)
            cb.stateChanged.connect(self._save_mistakes)
            mistake_layout.addWidget(cb)
            self.mistake_checks[cat] = cb
        layout.addWidget(mistake_box)

        answer_box = QGroupBox("Answer Key")
        answer_layout = QVBoxLayout(answer_box)
        self.answer_label = QLabel("\u2022\u2022\u2022\u2022\u2022")
        self.answer_label.setStyleSheet("font-size: 16px; font-weight: 600;")
        answer_layout.addWidget(self.answer_label)
        self.reveal_btn = QPushButton("Show Answer")
        self.reveal_btn.clicked.connect(self._toggle_answer)
        answer_layout.addWidget(self.reveal_btn)
        layout.addWidget(answer_box)

        layout.addWidget(QLabel("Notes"))
        self.notes_edit = QTextEdit()
        self.notes_edit.textChanged.connect(self._debounced_save_notes)
        layout.addWidget(self.notes_edit)

        self.notes_timer = QTimer(self)
        self.notes_timer.setSingleShot(True)
        self.notes_timer.setInterval(500)
        self.notes_timer.timeout.connect(self._save_notes)

        layout.addStretch()
        self.setEnabled(False)

    # -- loading --------------------------------------------------------
    def load_question(self, question):
        self.question = question
        self.state = self.storage.get_state(question.id)
        self.setEnabled(True)

        self.title.setText(f"Question {question.qnum}")
        self.subject_label.setText(f"{question.subject}  \u203a  {question.topic}")
        self.source_label.setText(question.source or "")
        if question.url:
            self.url_label.setText(f'<a href="{question.url}">Open on GATEOverflow \u2197</a>')
        else:
            self.url_label.setText("")

        for s, btn in self.status_buttons.items():
            btn.blockSignals(True)
            btn.setChecked(self.state.status == s)
            btn.blockSignals(False)

        self.level_combo.blockSignals(True)
        self.level_combo.setCurrentIndex(self._level_values.index(self.state.priority_level))
        self.level_combo.blockSignals(False)

        self.attempts_spin.blockSignals(True)
        self.attempts_spin.setValue(self.state.attempts)
        self.attempts_spin.blockSignals(False)

        self.bookmark_check.blockSignals(True)
        self.bookmark_check.setChecked(self.state.bookmarked)
        self.bookmark_check.blockSignals(False)

        for cat, cb in self.mistake_checks.items():
            cb.blockSignals(True)
            cb.setChecked(cat in self.state.mistake_categories)
            cb.blockSignals(False)

        self._answer_revealed = False
        self.answer_label.setText("\u2022\u2022\u2022\u2022\u2022")
        self.reveal_btn.setText("Show Answer")

        self.notes_edit.blockSignals(True)
        self.notes_edit.setPlainText(self.state.notes)
        self.notes_edit.blockSignals(False)

    # -- handlers ---------------------------------------------------------
    def _set_status(self, status: Status):
        if not self.question:
            return
        new_status = Status.NONE if self.state.status == status else status
        self.state.status = new_status
        for s, btn in self.status_buttons.items():
            btn.blockSignals(True)
            btn.setChecked(s == new_status)
            btn.blockSignals(False)
        self.storage.save_state(self.state)
        self.state_changed.emit(self.question.id)

    def _set_attempts(self, value):
        if not self.question:
            return
        self.state.attempts = value
        self.storage.save_state(self.state)

    def _set_level(self, index: int):
        if not self.question:
            return
        self.state.priority_level = self._level_values[index]
        self.storage.save_state(self.state)
        self.state_changed.emit(self.question.id)

    def _set_bookmark(self, checked_state):
        if not self.question:
            return
        self.state.bookmarked = bool(checked_state)
        self.storage.save_state(self.state)

    def _save_mistakes(self):
        if not self.question:
            return
        self.state.mistake_categories = [c for c, cb in self.mistake_checks.items() if cb.isChecked()]
        self.storage.save_state(self.state)

    def _toggle_answer(self):
        if not self.question:
            return
        self._answer_revealed = not self._answer_revealed
        if self._answer_revealed:
            self.answer_label.setText(self.question.answer or "Not available")
            self.reveal_btn.setText("Hide Answer")
        else:
            self.answer_label.setText("\u2022\u2022\u2022\u2022\u2022")
            self.reveal_btn.setText("Show Answer")

    def _debounced_save_notes(self):
        self.notes_timer.start()

    def _save_notes(self):
        if not self.question:
            return
        self.state.notes = self.notes_edit.toPlainText()
        self.storage.save_state(self.state)
