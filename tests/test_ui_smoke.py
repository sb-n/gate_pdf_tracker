"""
Integration-level tests that exercise the real Qt widgets (via the
offscreen platform plugin, set in conftest.py). Slower than the core/
unit tests, but this is the level where the trickiest bug in this
project actually lived -- the review panel losing its position across a
volume switch -- so it's worth the extra weight.
"""

from core.models import Status
from core.storage import Storage


def _fresh_window(qapp, tmp_path, monkeypatch):
    # Storage and settings both default to paths under the real home
    # directory -- inject/patch isolated locations so tests never touch
    # (or get polluted by) a real ~/.gate_pdf_tracker.
    monkeypatch.setattr("core.settings.SETTINGS_DIR", tmp_path)
    monkeypatch.setattr("core.settings.SETTINGS_PATH", tmp_path / "settings.json")

    from ui.main_window import MainWindow
    storage = Storage(db_path=tmp_path / "test.db")
    window = MainWindow(storage=storage)
    window.show()
    return window


def test_library_is_initial_screen(qapp, tmp_path, monkeypatch):
    window = _fresh_window(qapp, tmp_path, monkeypatch)
    assert type(window.centralWidget()).__name__ == "Library"


def test_open_pdf_populates_questions(qapp, tmp_path, monkeypatch, demo_sample_pdf):
    window = _fresh_window(qapp, tmp_path, monkeypatch)
    window._open_from_library(demo_sample_pdf)
    qapp.processEvents()
    assert len(window.questions) == 3


def test_reopening_same_pdf_hits_cache(qapp, tmp_path, monkeypatch, demo_sample_pdf):
    window = _fresh_window(qapp, tmp_path, monkeypatch)
    window._open_from_library(demo_sample_pdf)
    qapp.processEvents()
    first_doc_id = window.doc_id

    window._show_library()
    window._open_from_library(demo_sample_pdf)
    qapp.processEvents()
    assert window.doc_id == first_doc_id
    assert len(window.questions) == 3


def test_marking_status_persists(qapp, tmp_path, monkeypatch, demo_sample_pdf):
    window = _fresh_window(qapp, tmp_path, monkeypatch)
    window._open_from_library(demo_sample_pdf)
    qapp.processEvents()

    q = window.questions[0]
    window.on_question_selected(q.id)
    window.drawer._set_status(Status.DONE)
    assert window.storage.get_state(q.id).status == Status.DONE


def test_priority_level_persists(qapp, tmp_path, monkeypatch, demo_sample_pdf):
    window = _fresh_window(qapp, tmp_path, monkeypatch)
    window._open_from_library(demo_sample_pdf)
    qapp.processEvents()

    q = window.questions[0]
    window.on_question_selected(q.id)
    window.drawer.level_combo.setCurrentIndex(window.drawer._level_values.index(3))
    assert window.storage.get_state(q.id).priority_level == 3


def test_cross_volume_review_queue_switches_and_preserves_state(
    qapp, tmp_path, monkeypatch, demo_volume1_pdf, demo_sample_pdf, demo_volume3_pdf
):
    """The main design risk in the review queue: does it survive the
    volume switches it triggers, or does it get torn down/reset?"""
    window = _fresh_window(qapp, tmp_path, monkeypatch)

    for path in (demo_volume1_pdf, demo_sample_pdf, demo_volume3_pdf):
        window._open_from_library(path)
        qapp.processEvents()
        window.on_question_selected(window.questions[0].id)
        window.drawer._set_status(Status.WRONG)
        qapp.processEvents()

    window.review_action.setChecked(True)
    qapp.processEvents()
    window.review_panel.scope_all_checkbox.setChecked(True)
    qapp.processEvents()

    assert len(window.review_panel.queue_rows) == 3

    window.review_panel.current_index = 0
    window.review_panel._emit_current()
    qapp.processEvents()
    first_target = window.review_panel.queue_rows[0]
    assert window.pdf_path.endswith(first_target["doc_filename"])
    assert window.splitter.widget(0) is window.review_panel  # didn't get reset

    window.review_panel._go_next()
    qapp.processEvents()
    second_target = window.review_panel.queue_rows[window.review_panel.current_index]
    assert window.pdf_path.endswith(second_target["doc_filename"])
    assert window.splitter.widget(0) is window.review_panel


def test_dashboard_level_filter_includes_unattempted(
    qapp, tmp_path, monkeypatch, demo_volume1_pdf
):
    window = _fresh_window(qapp, tmp_path, monkeypatch)
    window._open_from_library(demo_volume1_pdf)
    qapp.processEvents()

    # tag one question with a level but leave status untouched
    q = window.questions[0]
    window.on_question_selected(q.id)
    window.drawer.level_combo.setCurrentIndex(window.drawer._level_values.index(2))
    qapp.processEvents()

    window.dashboard_action.setChecked(True)
    qapp.processEvents()
    for lvl, cb in window.dashboard_panel.level_checks.items():
        cb.setChecked(lvl == 2)
    qapp.processEvents()

    assert len(window.dashboard_panel.rows) == 1
    assert window.dashboard_panel.rows[0]["qnum"] == q.qnum
    assert window.dashboard_panel.rows[0]["state_status"] in (None, "none")


def test_review_and_dashboard_are_mutually_exclusive(
    qapp, tmp_path, monkeypatch, demo_sample_pdf
):
    window = _fresh_window(qapp, tmp_path, monkeypatch)
    window._open_from_library(demo_sample_pdf)
    qapp.processEvents()

    window.review_action.setChecked(True)
    qapp.processEvents()
    assert window.review_action.isChecked() is True

    window.dashboard_action.setChecked(True)
    qapp.processEvents()
    assert window.dashboard_action.isChecked() is True
    assert window.review_action.isChecked() is False
    assert window.splitter.widget(0) is window.dashboard_panel


def test_missing_file_shows_warning_not_crash(qapp, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    calls = []
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **kw: calls.append(a)))

    window = _fresh_window(qapp, tmp_path, monkeypatch)
    window.load_pdf("/nonexistent/path/fake.pdf")
    assert len(calls) == 1
    assert type(window.centralWidget()).__name__ == "Library"


def test_about_dialog_constructs_without_error(qapp, tmp_path, monkeypatch):
    window = _fresh_window(qapp, tmp_path, monkeypatch)
    from ui.about_dialog import AboutDialog
    dialog = AboutDialog(icon_path=window.ICON_PATH if hasattr(window, "ICON_PATH") else None)
    assert dialog.windowTitle() == "About GATE PYQ Viewer"
