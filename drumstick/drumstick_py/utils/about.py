"""About dialogs generated from the original Drumstick utility .ui files."""

from __future__ import annotations

from PyQt6.QtCore import QT_VERSION_STR
from PyQt6.QtWidgets import QApplication, QDialog


class AboutDialog(QDialog):
    def __init__(self, ui_class, parent=None) -> None:
        super().__init__(parent)
        self.ui = ui_class()
        self.ui.setupUi(self)
        text = self.ui.AboutTextView.toHtml()
        text = text.replace("%VERSION%", "2.11.0")
        text = text.replace("%QT_VERSION%", QT_VERSION_STR)
        self.ui.AboutTextView.setHtml(text)
        about_qt = getattr(self.ui, "aboutQt", None)
        if about_qt is not None:
            about_qt.clicked.connect(QApplication.aboutQt)
