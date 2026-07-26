"""
Sort-key helpers implementing SRS 3.2:

  - Topics sorted numerically by their second-to-last segment
    (e.g. Topic "1.3" before "1.4").
  - Questions sorted numerically by their last segment
    (e.g. Question "1.3.4" before "1.3.21").
"""


def topic_sort_key(topic_str: str):
    """topic_str looks like '1.3 Graph Theory' -> sort by (1, 3)."""
    num_part = topic_str.split(" ")[0]
    parts = num_part.split(".")
    try:
        return tuple(int(p) for p in parts)
    except ValueError:
        return (9999,)


def question_sort_key(qnum: str):
    """qnum looks like '1.3.21' -> sort by (1, 3, 21) so 21 > 4 numerically."""
    parts = qnum.split(".")
    try:
        return tuple(int(p) for p in parts)
    except ValueError:
        return (9999,)
