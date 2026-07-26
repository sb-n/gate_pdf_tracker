"""
Runs the (network) update check off the UI thread so a slow or failed
connection never freezes the app -- it's a plain blocking HTTP call under
the hood (core/update_checker.py), just kept off the main thread.
"""

from PySide6.QtCore import QThread, Signal

from core.update_checker import fetch_latest_release, is_newer
from core.version import __version__


class UpdateCheckThread(QThread):
    # emits the release-info dict if a newer version is available, else None
    result_ready = Signal(object)

    def __init__(self, repo=None, parent=None):
        super().__init__(parent)
        self.repo = repo

    def run(self):
        info = fetch_latest_release(self.repo)
        if info and is_newer(info["tag"], __version__):
            self.result_ready.emit(info)
        else:
            self.result_ready.emit(None)
