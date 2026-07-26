"""
Margin overlay badge -- SRS 3.3.

A small state-colored circular button that floats in the PDF's left
margin at the question's y-coordinate. Clicking it opens the detail
drawer; the badge's own color updates immediately on status change
without redrawing the PDF page (handled by set_status()).
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QPushButton

from core.models import STATUS_COLORS, Status


class Badge(QPushButton):
    clicked_question = Signal(str)

    def __init__(self, question_id: str, label: str, status: Status, parent=None):
        super().__init__(label, parent)
        self.question_id = question_id
        self.setFixedSize(26, 26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.set_status(status)
        self.clicked.connect(lambda: self.clicked_question.emit(self.question_id))

    def set_status(self, status: Status):
        color = STATUS_COLORS[status]
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {color};
                color: white;
                border-radius: 13px;
                border: 1px solid rgba(0,0,0,60);
                font-size: 10px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                border: 2px solid #222222;
            }}
        """)
