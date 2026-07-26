"""
Virtualized PDF viewer -- SRS 2.2 item 3 / 4.1.

Instead of an IntersectionObserver (the browser API named in the SRS),
this desktop port debounces the scrollbar's valueChanged signal and only
rasterizes PageWidgets whose vertical span falls within the viewport
(plus a one-screen buffer above/below). Pages that scroll far out of
view are unrendered to keep memory low on 400+ page documents.

Also supports zooming (buttons, Ctrl+scroll wheel, keyboard shortcuts via
MainWindow, fit-to-width) -- see set_zoom() / zoom_in() / zoom_out() /
zoom_fit_width().
"""

import fitz
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QScrollArea, QVBoxLayout, QWidget

from core.storage import Storage

from .page_widget import PageWidget

DEFAULT_ZOOM = 1.5
MIN_ZOOM = 0.4
MAX_ZOOM = 4.0
ZOOM_STEP = 0.15


class PdfViewer(QScrollArea):
    question_clicked = Signal(str)
    zoom_changed = Signal(float)  # new zoom factor, e.g. 1.5

    def __init__(self, doc_path: str, questions, storage: Storage, parent=None):
        super().__init__(parent)
        self.doc = fitz.open(doc_path)
        self.storage = storage
        self.zoom = DEFAULT_ZOOM
        self.setWidgetResizable(True)

        container = QWidget()
        self.layout = QVBoxLayout(container)
        self.layout.setSpacing(8)

        by_page = {}
        for q in questions:
            by_page.setdefault(q.page, []).append(q)

        self.pages = []
        for i in range(self.doc.page_count):
            pw = PageWidget(self.doc, i, by_page.get(i, []), zoom=self.zoom)
            pw.question_clicked.connect(self.question_clicked)
            self.layout.addWidget(pw)
            self.pages.append(pw)

        self.setWidget(container)

        self.verticalScrollBar().valueChanged.connect(self._on_scroll)
        self.debounce = QTimer(self)
        self.debounce.setSingleShot(True)
        self.debounce.setInterval(120)  # SRS 4.1 page-update debouncing
        self.debounce.timeout.connect(self._update_visible_pages)
        QTimer.singleShot(0, self._update_visible_pages)

    def _states_for_page(self, page_widget: PageWidget):
        return {q.id: self.storage.get_state(q.id) for q in page_widget.questions}

    def _on_scroll(self, _value):
        self.debounce.start()

    def _update_visible_pages(self):
        viewport_top = self.verticalScrollBar().value()
        viewport_bottom = viewport_top + self.viewport().height()
        buffer = self.viewport().height()  # one screen of buffer either side

        for pw in self.pages:
            top = pw.y()
            bottom = top + pw.height()
            visible = bottom >= viewport_top - buffer and top <= viewport_bottom + buffer
            if visible:
                pw.render_page(self._states_for_page(pw))
            else:
                pw.unrender_page()

    def refresh_question(self, question_id: str):
        """Update a badge's color in place after a status change."""
        for pw in self.pages:
            if question_id in pw.badges:
                pw.refresh_badges(self._states_for_page(pw))

    def jump_to_question(self, question):
        for pw in self.pages:
            if pw.page_index == question.page:
                if not pw.rendered:
                    pw.render_page(self._states_for_page(pw))
                self.ensureWidgetVisible(pw)
                return

    # -- zoom -----------------------------------------------------------
    def _current_top_page_fraction(self):
        """Which page is at the top of the viewport, and how far into it,
        so zoom changes can restore roughly the same scroll position."""
        viewport_top = self.verticalScrollBar().value()
        for pw in self.pages:
            top = pw.y()
            bottom = top + pw.height()
            if bottom > viewport_top:
                fraction = (viewport_top - top) / max(1, pw.height())
                return pw.page_index, fraction
        return 0, 0.0

    def _scroll_to_page_fraction(self, page_index, fraction):
        for pw in self.pages:
            if pw.page_index == page_index:
                self.verticalScrollBar().setValue(int(pw.y() + fraction * pw.height()))
                return

    def set_zoom(self, new_zoom: float):
        new_zoom = round(max(MIN_ZOOM, min(MAX_ZOOM, new_zoom)), 4)
        if abs(new_zoom - self.zoom) < 1e-6:
            return

        anchor_page, fraction = self._current_top_page_fraction()

        self.zoom = new_zoom
        for pw in self.pages:
            pw.set_zoom(new_zoom)
        self._update_visible_pages()
        self._scroll_to_page_fraction(anchor_page, fraction)

        self.zoom_changed.emit(self.zoom)

    def zoom_in(self):
        self.set_zoom(self.zoom + ZOOM_STEP)

    def zoom_out(self):
        self.set_zoom(self.zoom - ZOOM_STEP)

    def zoom_reset(self):
        self.set_zoom(DEFAULT_ZOOM)

    def zoom_fit_width(self):
        if not self.pages:
            return
        native_width = self.doc[0].rect.width
        available = self.viewport().width() - 48  # leave room for margin badges
        if native_width > 0 and available > 0:
            self.set_zoom(available / native_width)

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if event.angleDelta().y() > 0:
                self.zoom_in()
            else:
                self.zoom_out()
            event.accept()
        else:
            super().wheelEvent(event)
