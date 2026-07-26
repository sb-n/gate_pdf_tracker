import os
import sys
from pathlib import Path

import pytest

# Must be set before any PySide6 import happens (including transitively,
# e.g. via ui/ modules imported by tests).
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

DEMO_SAMPLE = PROJECT_ROOT / "demo_sample.pdf"
DEMO_VOLUME1 = PROJECT_ROOT / "demo_volume1.pdf"
DEMO_VOLUME3 = PROJECT_ROOT / "demo_volume3.pdf"


@pytest.fixture
def demo_sample_pdf():
    return str(DEMO_SAMPLE)


@pytest.fixture
def demo_volume1_pdf():
    return str(DEMO_VOLUME1)


@pytest.fixture
def demo_volume3_pdf():
    return str(DEMO_VOLUME3)


@pytest.fixture
def temp_storage(tmp_path):
    from core.storage import Storage
    storage = Storage(db_path=tmp_path / "test.db")
    yield storage
    storage.close()


@pytest.fixture(scope="session")
def qapp():
    """Shared QApplication instance -- Qt only allows one per process."""
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    yield app
