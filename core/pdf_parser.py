"""
PDF parsing / question extraction -- SRS 3.1.

Real GATEOverflow exports (see core/patterns.py for the documented format)
embed a "margin index" number for every Subject / Topic / Question, sitting
on the same text row as its title, plus a multi-page "Answer Keys" grid at
the end of each subject. This module walks each page's text in reading
order (sorted by y, then x) as a flat sequence of "row items" and runs a
small state machine over it:

  - normal mode: pairs a bare index number with the title/header text
    immediately to its right on the same row, building the Subject ->
    Topic -> Question hierarchy.
  - answer_grid mode (entered on the literal "Answer Keys" heading): pairs
    up (question-index, value) cells from the grid until a row breaks the
    pattern, then falls back to normal mode.

A `load_precalculated()` hook is kept for a future fast-path (SRS 2.2 item
1): if a precalculated.json coordinate map is ever generated for known
volumes, dropping it into core/precalculated.json makes parse_pdf() skip
the scan entirely.
"""

import hashlib
import json
import logging
from pathlib import Path
from typing import Dict, List, Tuple

import fitz  # PyMuPDF

from . import patterns as P
from .models import Question

PRECALC_PATH = Path(__file__).parent / "precalculated.json"


def make_doc_id(path: str) -> str:
    """Hash the file so re-opening the same PDF reuses its stored state."""
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def load_precalculated() -> Dict[str, dict]:
    """Optional fast-path map: {doc_id: {...}}. Empty until populated."""
    if PRECALC_PATH.exists():
        try:
            return json.loads(PRECALC_PATH.read_text())
        except (json.JSONDecodeError, OSError) as e:
            logging.getLogger("gate_pyq_viewer").warning(
                "Couldn't read core/precalculated.json (%s); falling back to a live scan", e
            )
            return {}
    return {}


def parse_pdf(path: str, progress_callback=None) -> Tuple[str, int, List[Question], dict]:
    """
    Return (doc_id, total_pages, questions, meta).

    progress_callback, if given, is called as progress_callback(pages_done,
    total_pages) after every page during a live scan (not on the
    precalculated fast-path, which is already instant). Returning False
    from it aborts the scan early (meta['cancelled'] will be True).
    """
    doc_id = make_doc_id(path)
    precalc = load_precalculated()

    if doc_id in precalc:
        return _load_from_precalculated(doc_id, path, precalc[doc_id])

    return _scan_pdf(doc_id, path, progress_callback)


def get_page_count(path: str) -> int:
    """Quick page-count peek, used to size a progress dialog before scanning."""
    doc = fitz.open(path)
    n = doc.page_count
    doc.close()
    return n


def _load_from_precalculated(doc_id, path, entry) -> Tuple[str, int, List[Question], dict]:
    questions = [
        Question(
            id=f"{doc_id}:{q['qnum']}", doc_id=doc_id, subject=q["subject"],
            topic=q["topic"], qnum=q["qnum"], page=q["page"], x=q.get("x", 0.0),
            y=q["y"], answer=q.get("answer"), index_label=q["qnum"].split(".")[-1],
            subject_index=q.get("subject_index", 0), source=q.get("source"),
            url=q.get("url"),
        )
        for q in entry["questions"]
    ]
    return doc_id, entry["total_pages"], questions, {"precalculated": True}


def _page_rows(page) -> List[Tuple[float, float, str]]:
    """Every non-empty text line on a page as (y, x, text), reading order."""
    text_dict = page.get_text("dict")
    rows = []
    for block in text_dict.get("blocks", []):
        for line in block.get("lines", []):
            text = "".join(span["text"] for span in line["spans"]).strip()
            if text:
                bbox = line["bbox"]
                rows.append((bbox[1], bbox[0], text))
    rows.sort(key=lambda r: (round(r[0], 1), r[1]))
    return rows


def _page_uri_links(page) -> List[Tuple[float, float, str]]:
    """URI link annotations on a page as (y0, x0, uri)."""
    links = []
    for link in page.get_links():
        if link.get("kind") == 2 and link.get("uri"):
            rect = link["from"]
            links.append((rect.y0, rect.x0, link["uri"]))
    return links


def _find_link(links: List[Tuple[float, float, str]], y: float, x: float,
                y_tol: float = P.ROW_Y_TOLERANCE, x_tol: float = 6.0):
    """The question header itself is wrapped in a link to its GATEOverflow
    page -- its rect starts at (almost) exactly the header text's origin,
    which is what distinguishes it from tag/QR links sitting on other rows."""
    for ly, lx, uri in links:
        if abs(ly - y) <= y_tol and abs(lx - x) <= x_tol:
            return uri
    return None


def _same_row(y1: float, y2: float) -> bool:
    return abs(y1 - y2) <= P.ROW_Y_TOLERANCE


def _scan_pdf(doc_id, path, progress_callback=None) -> Tuple[str, int, List[Question], dict]:
    doc = fitz.open(path)
    total_pages = doc.page_count

    questions: List[Question] = []
    answers: Dict[str, str] = {}

    current_subject = "General"
    current_subject_index = 0
    current_topic = "Untitled"
    in_answer_grid = False
    seen_ids = set()
    cancelled = False

    for page_index in range(total_pages):
        page = doc[page_index]
        rows = _page_rows(page)
        page_links = _page_uri_links(page)
        i = 0
        n = len(rows)

        while i < n:
            y, x, text = rows[i]

            if text == P.ANSWER_KEYS_HEADING:
                in_answer_grid = True
                i += 1
                continue

            if in_answer_grid:
                m = P.QUESTION_INDEX_PATTERN.match(text)
                if m and i + 1 < n and _same_row(y, rows[i + 1][0]) and rows[i + 1][1] > x:
                    qnum = text
                    value = rows[i + 1][2]
                    answers[qnum] = value
                    i += 2
                    continue
                else:
                    # Row doesn't fit the grid pattern -> grid section ended;
                    # fall through and reprocess this line in normal mode.
                    in_answer_grid = False
                    continue

            # -- normal mode: try Subject, then Topic, then Question -------
            if P.SUBJECT_INDEX_PATTERN.match(text) and i + 1 < n and _same_row(y, rows[i + 1][0]) and rows[i + 1][1] > x:
                tm = P.TITLE_WITH_COUNT_PATTERN.match(rows[i + 1][2])
                if tm:
                    current_subject = tm.group(1).strip()
                    try:
                        current_subject_index = int(text)
                    except ValueError:
                        current_subject_index = 0
                    i += 2
                    continue

            if P.TOPIC_INDEX_PATTERN.match(text) and i + 1 < n and _same_row(y, rows[i + 1][0]) and rows[i + 1][1] > x:
                tm = P.TITLE_WITH_COUNT_PATTERN.match(rows[i + 1][2])
                if tm:
                    current_topic = f"{text} {tm.group(1).strip()}"
                    i += 2
                    continue

            if P.QUESTION_INDEX_PATTERN.match(text) and i + 1 < n and _same_row(y, rows[i + 1][0]) and rows[i + 1][1] > x:
                qnum = text
                source_y, source_x, source_line = rows[i + 1]
                qid = f"{doc_id}:{qnum}"
                if qid not in seen_ids:
                    seen_ids.add(qid)
                    questions.append(Question(
                        id=qid, doc_id=doc_id, subject=current_subject,
                        topic=current_topic, qnum=qnum, page=page_index,
                        x=x, y=y, index_label=qnum.split(".")[-1],
                        subject_index=current_subject_index, source=source_line,
                        url=_find_link(page_links, source_y, source_x),
                    ))
                i += 2
                continue

            i += 1

        if progress_callback is not None:
            if progress_callback(page_index + 1, total_pages) is False:
                cancelled = True
                break

    for q in questions:
        if q.qnum in answers:
            q.answer = answers[q.qnum]

    doc.close()
    return doc_id, total_pages, questions, {"precalculated": False, "cancelled": cancelled}
