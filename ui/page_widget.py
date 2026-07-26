"""
Renders a single PDF page onto a canvas (QLabel + QPixmap), with margin
badges overlaid at their question coordinates. Supports render/unrender
so the parent viewer can free off-screen pages from memory -- the
desktop equivalent of SRS 4.1 "Page Unloading".
"""

import fitz
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from core.models import Status

from .badge import Badge


class PageWidget(QWidget):
    question_clicked = Signal(str)

    def __init__(self, doc: fitz.Document, page_index: int, questions, zoom: float = 1.5, parent=None):
        super().__init__(parent)
        self.doc = doc
        self.page_index = page_index
        self.questions = questions  # list[Question] on this page
        self.zoom = zoom
        self.rendered = False
        self.badges = {}

        self.image_label = QLabel(self)
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.addWidget(self.image_label)

        page = self.doc[self.page_index]
        rect = page.rect
        self.page_size = (rect.width * self.zoom, rect.height * self.zoom)
        self.setMinimumSize(int(self.page_size[0]) + 40, int(self.page_size[1]) + 8)

        self._placeholder()

    def _placeholder(self):
        # Cheap placeholder: reserve the correct size via the label's own
        # geometry + a plain background color, with no backing QPixmap.
        # A real gray QPixmap here would cost several MB *per page* even
        # for pages never scrolled into view -- with 400+ pages (and
        # every page needing a fresh one on each zoom change) that adds
        # up to gigabytes for no visual benefit.
        w = max(1, int(self.page_size[0]))
        h = max(1, int(self.page_size[1]))
        self.image_label.setPixmap(QPixmap())  # clears any existing pixmap
        self.image_label.setFixedSize(w, h)
        self.image_label.setStyleSheet("background-color: #d3d3d3;")

    def render_page(self, states: dict):
        """Rasterize the page to canvas and lay out badges. Idempotent."""
        if self.rendered:
            self.refresh_badges(states)
            return

        page = self.doc[self.page_index]
        mat = fitz.Matrix(self.zoom, self.zoom)
        pix = page.get_pixmap(matrix=mat)
        img = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888)
        self.image_label.setStyleSheet("")
        self.image_label.setPixmap(QPixmap.fromImage(img.copy()))
        self.image_label.setFixedSize(pix.width, pix.height)

        for q in self.questions:
            state = states.get(q.id)
            status = state.status if state else Status.NONE
            badge = Badge(q.id, q.index_label, status, self.image_label)
            badge.move(4, max(0, int(q.y * self.zoom) - 13))
            badge.clicked_question.connect(self.question_clicked)
            badge.show()
            self.badges[q.id] = badge

        self.rendered = True

    def unrender_page(self):
        """Free the rasterized pixmap + badges (SRS 4.1 memory constraint)."""
        if not self.rendered:
            return
        for badge in self.badges.values():
            badge.deleteLater()
        self.badges.clear()
        self._placeholder()
        self.rendered = False

    def refresh_badges(self, states: dict):
        """Update badge colors in place without re-rendering the canvas."""
        for qid, badge in self.badges.items():
            state = states.get(qid)
            status = state.status if state else Status.NONE
            badge.set_status(status)

    def set_zoom(self, zoom: float):
        """Update target zoom; caller is responsible for re-rendering
        (via render_page) if this page is currently visible."""
        if abs(zoom - self.zoom) < 1e-6:
            return
        self.zoom = zoom
        page = self.doc[self.page_index]
        rect = page.rect
        self.page_size = (rect.width * self.zoom, rect.height * self.zoom)
        self.setMinimumSize(int(self.page_size[0]) + 40, int(self.page_size[1]) + 8)
        for badge in self.badges.values():
            badge.deleteLater()
        self.badges.clear()
        self.rendered = False
        self._placeholder()
