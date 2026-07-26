from core.models import Question, QuestionState, Status


def _seed_two_docs(storage):
    storage.upsert_document("docA", "volA.pdf", "/tmp/volA.pdf", 10)
    storage.upsert_document("docB", "volB.pdf", "/tmp/volB.pdf", 20)
    storage.bulk_insert_questions([
        Question(id="docA:1.1.1", doc_id="docA", subject="Algorithms",
                  subject_index=1, topic="1.1 Sorting", qnum="1.1.1", page=0, y=0),
        Question(id="docA:1.1.2", doc_id="docA", subject="Algorithms",
                  subject_index=1, topic="1.1 Sorting", qnum="1.1.2", page=0, y=0),
        Question(id="docA:1.2.1", doc_id="docA", subject="Algorithms",
                  subject_index=1, topic="1.2 Graphs", qnum="1.2.1", page=0, y=0),
        Question(id="docB:2.1.1", doc_id="docB", subject="DS",
                  subject_index=2, topic="2.1 Trees", qnum="2.1.1", page=0, y=0),
    ])


def test_upsert_and_get_document(temp_storage):
    temp_storage.upsert_document("d1", "f.pdf", "/tmp/f.pdf", 10)
    doc = temp_storage.get_document("d1")
    assert doc["filename"] == "f.pdf"
    assert doc["total_pages"] == 10


def test_state_round_trip(temp_storage):
    temp_storage.upsert_document("d1", "f.pdf", "/tmp/f.pdf", 1)
    temp_storage.bulk_insert_questions(
        [Question(id="d1:1.1.1", doc_id="d1", subject="S", topic="T", qnum="1.1.1", page=0, y=0)]
    )
    temp_storage.save_state(QuestionState(question_id="d1:1.1.1", status=Status.WRONG,
                                            attempts=2, priority_level=3))
    reloaded = temp_storage.get_state("d1:1.1.1")
    assert reloaded.status == Status.WRONG
    assert reloaded.attempts == 2
    assert reloaded.priority_level == 3


def test_get_state_default_for_unknown_question(temp_storage):
    state = temp_storage.get_state("nonexistent")
    assert state.status == Status.NONE
    assert state.priority_level is None


def test_flagged_questions_across_docs(temp_storage):
    _seed_two_docs(temp_storage)
    temp_storage.save_state(QuestionState(question_id="docA:1.1.1", status=Status.WRONG))
    temp_storage.save_state(QuestionState(question_id="docB:2.1.1", status=Status.STUCK))

    all_flagged = temp_storage.get_flagged_questions(["wrong", "stuck", "revise", "hard"])
    assert {r["qnum"] for r in all_flagged} == {"1.1.1", "2.1.1"}

    scoped = temp_storage.get_flagged_questions(["wrong", "stuck", "revise", "hard"], doc_id="docA")
    assert {r["qnum"] for r in scoped} == {"1.1.1"}


def test_topic_stats(temp_storage):
    _seed_two_docs(temp_storage)
    temp_storage.save_state(QuestionState(question_id="docA:1.1.1", status=Status.WRONG))
    temp_storage.save_state(QuestionState(question_id="docA:1.1.2", status=Status.DONE))

    stats = {(r["subject"], r["topic"]): r for r in temp_storage.get_topic_stats(doc_id="docA")}
    assert stats[("Algorithms", "1.1 Sorting")]["wrong"] == 1
    assert stats[("Algorithms", "1.1 Sorting")]["done"] == 1
    assert stats[("Algorithms", "1.2 Graphs")]["total"] == 1


def test_dashboard_filter_by_level_includes_never_attempted(temp_storage):
    _seed_two_docs(temp_storage)
    temp_storage.save_state(QuestionState(question_id="docA:1.1.1", priority_level=3, status=Status.WRONG))
    # docA:1.2.1 gets a level but is never otherwise touched
    temp_storage.save_state(QuestionState(question_id="docA:1.2.1", priority_level=3))
    # docB:2.1.1 has no state row at all

    level3 = temp_storage.get_questions_filtered(levels=[3])
    assert {r["qnum"] for r in level3} == {"1.1.1", "1.2.1"}

    not_set = temp_storage.get_questions_filtered(levels=[None])
    assert {r["qnum"] for r in not_set} == {"1.1.2", "2.1.1"}


def test_dashboard_filter_combines_subject_level_status(temp_storage):
    _seed_two_docs(temp_storage)
    temp_storage.save_state(QuestionState(question_id="docA:1.1.1", priority_level=3, status=Status.WRONG))
    temp_storage.save_state(QuestionState(question_id="docA:1.2.1", priority_level=3, status=Status.DONE))

    result = temp_storage.get_questions_filtered(subject="Algorithms", levels=[3], statuses=["wrong"])
    assert {r["qnum"] for r in result} == {"1.1.1"}


def test_dashboard_results_naturally_sorted(temp_storage):
    _seed_two_docs(temp_storage)
    result = temp_storage.get_questions_filtered(doc_id="docA")
    assert [r["qnum"] for r in result] == ["1.1.1", "1.1.2", "1.2.1"]


def test_list_subjects_and_topics(temp_storage):
    _seed_two_docs(temp_storage)
    subjects = [r["subject"] for r in temp_storage.list_subjects()]
    assert subjects == ["Algorithms", "DS"]  # ordered by subject_index
    topics = temp_storage.list_topics(subject="Algorithms")
    assert topics == ["1.1 Sorting", "1.2 Graphs"]


def test_list_documents_with_progress(temp_storage):
    _seed_two_docs(temp_storage)
    temp_storage.save_state(QuestionState(question_id="docA:1.1.1", status=Status.DONE))
    rows = {r["id"]: r for r in temp_storage.list_documents_with_progress()}
    assert rows["docA"]["question_count"] == 3
    assert rows["docA"]["done_count"] == 1
    assert rows["docB"]["question_count"] == 1


def test_remove_document_cleans_up_everything(temp_storage):
    _seed_two_docs(temp_storage)
    temp_storage.save_state(QuestionState(question_id="docA:1.1.1", status=Status.WRONG))
    temp_storage.remove_document("docA")
    assert temp_storage.get_document("docA") is None
    assert temp_storage.get_questions_for_doc("docA") == []
    # docB untouched
    assert temp_storage.get_document("docB") is not None


def test_touch_document_updates_last_opened(temp_storage):
    temp_storage.upsert_document("d1", "f.pdf", "/tmp/f.pdf", 1)
    before = temp_storage.get_document("d1")["last_opened_at"]
    temp_storage.touch_document("d1")
    after = temp_storage.get_document("d1")["last_opened_at"]
    assert after >= before
