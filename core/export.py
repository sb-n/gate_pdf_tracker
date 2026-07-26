"""
Data portability -- SRS 4.3: JSON backup and flat CSV spreadsheet export.
"""

import csv
import json
from pathlib import Path

from .models import QuestionState, Status
from .storage import Storage


def export_json(storage: Storage, doc_id: str, out_path: str):
    questions = storage.get_questions_for_doc(doc_id)
    data = []
    for q in questions:
        state = storage.get_state(q.id)
        data.append({
            "qnum": q.qnum,
            "subject": q.subject,
            "topic": q.topic,
            "page": q.page,
            "status": state.status.value,
            "priority_level": state.priority_level,
            "mistake_categories": state.mistake_categories,
            "attempts": state.attempts,
            "notes": state.notes,
            "bookmarked": state.bookmarked,
            "answer": q.answer,
            "url": q.url,
        })
    Path(out_path).write_text(json.dumps({"doc_id": doc_id, "questions": data}, indent=2))


def export_csv(storage: Storage, doc_id: str, out_path: str):
    questions = storage.get_questions_for_doc(doc_id)
    with open(out_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "Subject", "Topic", "Question", "Status", "Priority Level", "Attempts",
            "Mistake Categories", "Bookmarked", "Notes", "Answer", "URL",
        ])
        for q in questions:
            state = storage.get_state(q.id)
            writer.writerow([
                q.subject, q.topic, q.qnum, state.status.value,
                state.priority_level if state.priority_level is not None else "",
                state.attempts,
                "; ".join(state.mistake_categories),
                "Yes" if state.bookmarked else "No",
                state.notes, q.answer or "", q.url or "",
            ])


def import_json(storage: Storage, doc_id: str, in_path: str):
    data = json.loads(Path(in_path).read_text())
    questions = storage.get_questions_for_doc(doc_id)
    by_qnum = {q.qnum: q for q in questions}

    for item in data.get("questions", []):
        match = by_qnum.get(item["qnum"])
        if not match:
            continue
        state = QuestionState(
            question_id=match.id,
            status=Status(item.get("status", "none")),
            mistake_categories=item.get("mistake_categories", []),
            attempts=item.get("attempts", 0),
            notes=item.get("notes", ""),
            bookmarked=item.get("bookmarked", False),
            priority_level=item.get("priority_level"),
        )
        storage.save_state(state)
