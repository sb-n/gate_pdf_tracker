"""
About dialog -- read-only info (version, license, links, log file
location for bug reports). Deliberately not a "Settings" dialog: things
like DONATE_URL and UPDATE_REPO are maintainer decisions baked in at
build time, not end-user preferences. In particular, letting a user
redirect UPDATE_REPO at runtime would be a real security foot-gun --
point it at a malicious repo, trick them into clicking "Check for
Updates" -> "Open Download Page", and you've got a social-engineering
vector for installing malware. That one stays a source-level constant.
"""

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from core.logging_setup import LOG_PATH
from core.version import __version__


class AboutDialog(QDialog):
    def __init__(self, icon_path=None, repo_url: str = None, donate_url: str = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("About GATE PYQ Viewer")
        self.setMinimumWidth(360)

        layout = QVBoxLayout(self)

        if icon_path and icon_path.exists():
            icon_label = QLabel()
            pix = QPixmap(str(icon_path)).scaled(
                80, 80,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            icon_label.setPixmap(pix)
            icon_label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            layout.addWidget(icon_label)

        title = QLabel(f"GATE PYQ Viewer v{__version__}")
        title.setStyleSheet("font-weight: 700; font-size: 15px;")
        title.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(title)

        desc = QLabel("Track GATE exam prep progress through GATEOverflow-style PDF question compilations.")
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #666;")
        desc.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(desc)

        license_label = QLabel("Licensed under the MIT License.")
        license_label.setStyleSheet("color: #666; font-size: 11px;")
        license_label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(license_label)

        layout.addSpacing(8)

        if repo_url:
            repo_btn = QPushButton("View on GitHub")
            repo_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(repo_url)))
            layout.addWidget(repo_btn)

            issues_btn = QPushButton("Report a Bug")
            issues_btn.clicked.connect(
                lambda: QDesktopServices.openUrl(QUrl(repo_url.rstrip("/") + "/issues/new/choose"))
            )
            layout.addWidget(issues_btn)

        if donate_url:
            donate_btn = QPushButton("\u2665 Support the Developer")
            donate_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(donate_url)))
            layout.addWidget(donate_btn)

        layout.addSpacing(8)
        log_label = QLabel(f"Log file: {LOG_PATH}")
        log_label.setStyleSheet("color: #999; font-size: 10px;")
        log_label.setWordWrap(True)
        layout.addWidget(log_label)

        close_row = QHBoxLayout()
        close_row.addStretch()
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        close_row.addWidget(close_btn)
        layout.addLayout(close_row)
