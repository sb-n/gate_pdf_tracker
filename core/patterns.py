"""
Regex patterns for the actual GATEOverflow-exported PDF format (as seen in
filter1_volume2.pdf, a wkhtmltopdf export). Each Subject / Topic / Question
in the source document is rendered as a small "margin index" number in the
left column, sitting on the exact same text row (same y-coordinate) as its
title/header text in the main column to its right:

    "2"        | "Compiler Design (242)"                          <- subject
    "1.46"     | "Uniform Hashing (1)"                             <- topic
    "1.46.1"   | "Uniform Hashing: GATE CSE 2022 | Question: 6"    <- question

These are extracted as two separate text lines that happen to share a
y-coordinate (same row, different columns) -- see core/pdf_parser.py for
the row-pairing logic that uses these patterns.

At the end of each subject there's also a multi-page "Answer Keys" grid: a
literal "Answer Keys" heading followed by repeating (question-index, value)
pairs laid out in a 5-column table, e.g. "1.3.21" then "D" immediately
after it on the same row.

If you're pointing this at a different GATEOverflow volume and extraction
looks off, these are the patterns to adjust.
"""

import re

# Bare margin index numbers (no other text on the line)
SUBJECT_INDEX_PATTERN = re.compile(r"^\d+$")
TOPIC_INDEX_PATTERN = re.compile(r"^\d+\.\d+$")
QUESTION_INDEX_PATTERN = re.compile(r"^\d+\.\d+\.\d+$")

# "Compiler Design (242)"  /  "Uniform Hashing (1)"  -> (name, count)
TITLE_WITH_COUNT_PATTERN = re.compile(r"^(.+?)\s*\((\d+)\)$")

# Literal section heading that starts the per-subject answer-key grid
ANSWER_KEYS_HEADING = "Answer Keys"

# Two index/title (or index/value) lines are only paired if they sit on
# the same visual row (within this many PDF points of vertical tolerance).
ROW_Y_TOLERANCE = 2.5
