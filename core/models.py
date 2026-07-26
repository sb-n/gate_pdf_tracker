"""
Core data models for the GATE PDF Question Tracker.

Mirrors the entities described in the original SRS (section 2.2 / 3.4):
question status, mistake classification, and the Question / QuestionState
records that used to live in IndexedDB in the browser extension.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional


class Status(Enum):
    NONE = "none"
    DONE = "done"
    WRONG = "wrong"
    REVISE = "revise"
    STUCK = "stuck"
    HARD = "hard"


# Colors chosen to match the emoji legend in SRS 2.2 item 6
# (🟢 Done, 🔴 Wrong, 🟡 Revise, 🟠 Stuck, 🟣 Hard)
STATUS_COLORS = {
    Status.NONE: "#9e9e9e",
    Status.DONE: "#2ecc71",
    Status.WRONG: "#e74c3c",
    Status.REVISE: "#f1c40f",
    Status.STUCK: "#e67e22",
    Status.HARD: "#9b59b6",
}

STATUS_LABELS = {
    Status.NONE: "Not Attempted",
    Status.DONE: "Done",
    Status.WRONG: "Wrong",
    Status.REVISE: "Revise",
    Status.STUCK: "Stuck",
    Status.HARD: "Hard",
}

MISTAKE_CATEGORIES = [
    "Conceptual Gap",
    "Silly Mistake",
    "Time Pressure",
    "Misread Question",
    "Calculation Error",
    "Formula Forgotten",
    "Guessed",
]

# A user-defined priority/importance tag, independent of attempt Status --
# a question can be "Level 3" whether or not it's ever been attempted.
# Deliberately unlabeled beyond "Level N" since what 1/2/3 means is up to
# the person using it (difficulty, priority, exam-frequency, whatever).
PRIORITY_LEVELS = [1, 2, 3]

PRIORITY_LABELS = {
    None: "Not set",
    1: "Level 1",
    2: "Level 2",
    3: "Level 3",
}

PRIORITY_COLORS = {
    None: "#bbbbbb",
    1: "#5dade2",
    2: "#3498db",
    3: "#1b4f72",
}


@dataclass
class Question:
    """A single question located inside a PDF, with its coordinates."""
    id: str                    # f"{doc_id}:{qnum}" -- unique key
    doc_id: str
    subject: str
    topic: str
    qnum: str                  # e.g. "1.3.21"
    page: int                  # 0-indexed page number
    y: float                   # y coordinate (PDF points, top-left origin)
    x: float = 0.0
    answer: Optional[str] = None
    index_label: str = ""      # last dotted segment, e.g. "21"
    subject_index: int = 0     # original numeric subject order, e.g. 2 for "Compiler Design"
    source: Optional[str] = None  # e.g. "Uniform Hashing: GATE CSE 2022 | Question: 6"
    url: Optional[str] = None     # the question's GATEOverflow page, if linked in the PDF


@dataclass
class QuestionState:
    """Mutable tracking state for a question (the 'attempt log')."""
    question_id: str
    status: Status = Status.NONE
    mistake_categories: List[str] = field(default_factory=list)
    attempts: int = 0
    notes: str = ""
    bookmarked: bool = False
    priority_level: Optional[int] = None  # 1, 2, 3, or None ("not set")
