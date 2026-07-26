import json

from core import export as export_mod
from core.models import Question, QuestionState, Status


def _seed(storage):
    storage.upsert_document("d1", "f.pdf", "/tmp/f.pdf", 1)
    storage.bulk_insert_questions([
        Question(id="d1:1.1.1", doc_id="d1", subject="S", topic="T", qnum="1.1.1",
                  page=0, y=0, answer="B", url="https://example.com/1"),
        Question(id="d1:1.1.2", doc_id="d1", subject="S", topic="T", qnum="1.1.2",
                  page=0, y=0, answer="A", url="https://example.com/2"),
    ])
    storage.save_state(QuestionState(
        question_id="d1:1.1.1", status=Status.WRONG, priority_level=2,
        attempts=3, notes="tricky one", mistake_categories=["Silly Mistake"],
    ))


def test_export_json_contents(temp_storage, tmp_path):
    _seed(temp_storage)
    out = tmp_path / "backup.json"
    export_mod.export_json(temp_storage, "d1", str(out))

    data = json.loads(out.read_text())
    by_qnum = {q["qnum"]: q for q in data["questions"]}
    assert by_qnum["1.1.1"]["status"] == "wrong"
    assert by_qnum["1.1.1"]["priority_level"] == 2
    assert by_qnum["1.1.1"]["notes"] == "tricky one"
    assert by_qnum["1.1.1"]["url"] == "https://example.com/1"
    assert by_qnum["1.1.2"]["status"] == "none"


def test_export_csv_has_header_and_rows(temp_storage, tmp_path):
    _seed(temp_storage)
    out = tmp_path / "progress.csv"
    export_mod.export_csv(temp_storage, "d1", str(out))

    lines = out.read_text().splitlines()
    assert lines[0].startswith("Subject,Topic,Question,Status,Priority Level")
    assert len(lines) == 3  # header + 2 questions


def test_import_json_restores_state(temp_storage, tmp_path):
    _seed(temp_storage)
    out = tmp_path / "backup.json"
    export_mod.export_json(temp_storage, "d1", str(out))

    # fresh storage, same questions, no state yet
    from core.storage import Storage
    fresh = Storage(db_path=tmp_path / "fresh.db")
    fresh.upsert_document("d1", "f.pdf", "/tmp/f.pdf", 1)
    fresh.bulk_insert_questions([
        Question(id="d1:1.1.1", doc_id="d1", subject="S", topic="T", qnum="1.1.1", page=0, y=0),
        Question(id="d1:1.1.2", doc_id="d1", subject="S", topic="T", qnum="1.1.2", page=0, y=0),
    ])

    export_mod.import_json(fresh, "d1", str(out))
    restored = fresh.get_state("d1:1.1.1")
    assert restored.status == Status.WRONG
    assert restored.priority_level == 2
    assert restored.attempts == 3
    assert restored.mistake_categories == ["Silly Mistake"]
    fresh.close()


def test_import_json_skips_unmatched_qnums(temp_storage, tmp_path):
    """Importing a backup from a differently-scanned copy of the doc
    shouldn't crash on questions that no longer exist."""
    _seed(temp_storage)
    out = tmp_path / "backup.json"
    export_mod.export_json(temp_storage, "d1", str(out))

    from core.storage import Storage
    fresh = Storage(db_path=tmp_path / "fresh2.db")
    fresh.upsert_document("d1", "f.pdf", "/tmp/f.pdf", 1)
    fresh.bulk_insert_questions([
        Question(id="d1:1.1.1", doc_id="d1", subject="S", topic="T", qnum="1.1.1", page=0, y=0),
        # 1.1.2 intentionally missing
    ])
    export_mod.import_json(fresh, "d1", str(out))  # should not raise
    assert fresh.get_state("d1:1.1.1").status == Status.WRONG
    fresh.close()
