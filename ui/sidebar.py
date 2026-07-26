"""
Collapsible Sidebar Navigation -- SRS 3.2.

Groups questions Subject -> Topic -> Question, with search + status
filters that auto-expand matching branches.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QLineEdit,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.models import STATUS_LABELS, Status
from core.sorting import question_sort_key, topic_sort_key
from core.storage import Storage


class Sidebar(QWidget):
    question_selected = Signal(str)  # question id

    def __init__(self, questions, storage: Storage, parent=None):
        super().__init__(parent)
        self.questions = questions
        self.storage = storage

        layout = QVBoxLayout(self)

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search question / topic / subject...")
        self.search.textChanged.connect(self.rebuild)
        layout.addWidget(self.search)

        self.status_filter = QComboBox()
        self.status_filter.addItem("All statuses", None)
        for s in Status:
            self.status_filter.addItem(STATUS_LABELS[s], s)
        self.status_filter.currentIndexChanged.connect(self.rebuild)
        layout.addWidget(self.status_filter)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.itemClicked.connect(self._on_item_clicked)
        layout.addWidget(self.tree)

        self.rebuild()

    def _on_item_clicked(self, item, _col):
        qid = item.data(0, Qt.ItemDataRole.UserRole)
        if qid:
            self.question_selected.emit(qid)

    def rebuild(self):
        query = self.search.text().strip().lower()
        status_filter = self.status_filter.currentData()
        filtering = bool(query) or status_filter is not None

        hierarchy = {}
        subject_order = {}
        for q in self.questions:
            state = self.storage.get_state(q.id)
            if status_filter is not None and state.status != status_filter:
                continue
            if query and (
                query not in q.qnum.lower()
                and query not in q.topic.lower()
                and query not in q.subject.lower()
            ):
                continue
            hierarchy.setdefault(q.subject, {}).setdefault(q.topic, []).append(q)
            subject_order[q.subject] = q.subject_index

        self.tree.clear()
        for subject in sorted(hierarchy.keys(), key=lambda s: subject_order.get(s, 0)):
            subj_item = QTreeWidgetItem([subject])
            self.tree.addTopLevelItem(subj_item)

            topics = hierarchy[subject]
            for topic in sorted(topics.keys(), key=topic_sort_key):
                topic_item = QTreeWidgetItem([topic])
                subj_item.addChild(topic_item)

                qs = sorted(topics[topic], key=lambda q: question_sort_key(q.qnum))
                for q in qs:
                    state = self.storage.get_state(q.id)
                    label = f"{q.qnum}   [{STATUS_LABELS[state.status]}]"
                    q_item = QTreeWidgetItem([label])
                    q_item.setData(0, Qt.ItemDataRole.UserRole, q.id)
                    topic_item.addChild(q_item)

            if filtering:
                subj_item.setExpanded(True)
                for i in range(subj_item.childCount()):
                    subj_item.child(i).setExpanded(True)
