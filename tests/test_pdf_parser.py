from core.pdf_parser import make_doc_id, parse_pdf


def test_parse_demo_sample_finds_all_questions(demo_sample_pdf):
    doc_id, total_pages, questions, meta = parse_pdf(demo_sample_pdf)
    assert {q.qnum for q in questions} == {"1.1.1", "1.1.2", "1.2.1"}
    assert meta["precalculated"] is False


def test_parse_demo_sample_answers_matched(demo_sample_pdf):
    _, _, questions, _ = parse_pdf(demo_sample_pdf)
    by_qnum = {q.qnum: q for q in questions}
    assert by_qnum["1.1.1"].answer == "B"
    assert by_qnum["1.1.2"].answer == "A"
    assert by_qnum["1.2.1"].answer == "D"


def test_parse_demo_sample_urls_matched(demo_sample_pdf):
    _, _, questions, _ = parse_pdf(demo_sample_pdf)
    assert all(q.url for q in questions)


def test_parse_demo_sample_hierarchy(demo_sample_pdf):
    _, _, questions, _ = parse_pdf(demo_sample_pdf)
    by_qnum = {q.qnum: q for q in questions}
    assert by_qnum["1.1.1"].subject == "Discrete Mathematics"
    assert by_qnum["1.1.1"].topic == "1.1 Set Theory"
    assert by_qnum["1.2.1"].topic == "1.2 Graph Theory"


def test_no_duplicate_question_ids(demo_sample_pdf):
    _, _, questions, _ = parse_pdf(demo_sample_pdf)
    ids = [q.id for q in questions]
    assert len(ids) == len(set(ids))


def test_doc_id_stable_for_same_file(demo_sample_pdf):
    assert make_doc_id(demo_sample_pdf) == make_doc_id(demo_sample_pdf)


def test_doc_id_differs_for_different_files(demo_sample_pdf, demo_volume1_pdf):
    assert make_doc_id(demo_sample_pdf) != make_doc_id(demo_volume1_pdf)


def test_parse_second_demo_volume_independently(demo_volume1_pdf):
    _, _, questions, _ = parse_pdf(demo_volume1_pdf)
    assert {q.qnum for q in questions} == {"1.1.1", "1.1.2", "1.2.1"}
    assert questions[0].subject == "Digital Logic"
