"""Small graphical launcher for the Drumstick Python utilities."""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from .ui import resources_rc  # noqa: F401 - registers the Qt resource icons


# name, button label, description, opens in a terminal
UTILITIES = (
    ("dmidiplayer", "dmidiplayer", "PyQt6 MIDI player", False),
    ("drumgrid", "Drum Grid", "Graphical drum-pattern editor and player", False),
    ("guiplayer", "GUI Player", "Graphical SMF/KAR/RMI/WRK player", False),
    ("vpiano", "Virtual Piano", "Graphical MIDI virtual piano", False),
    ("dumpsmf", "Dump SMF", "Print the events of a Standard MIDI File", True),
    ("dumpwrk", "Dump WRK", "Print the events of a Cakewalk WRK file", True),
    ("dumprmi", "Dump RMID", "Print or extract a RIFF MIDI file", True),
    ("dumpmid", "Dump MIDI", "Monitor incoming MIDI events", True),
    ("playsmf", "Play SMF", "Play a Standard MIDI File to an ALSA port", True),
    ("metronome", "Metronome", "Command-line MIDI metronome", True),
    ("sysinfo", "System Info", "Show ALSA and MIDI driver information", True),
)


class UtilityLauncher(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Drumstick Python")
        self.setWindowIcon(QIcon(":/drumstick.png"))
        self.setMinimumWidth(640)
        self._processes: list[subprocess.Popen] = []

        layout = QVBoxLayout(self)
        heading = QLabel("<h2>Drumstick Python</h2>")
        layout.addWidget(heading)
        intro = QLabel(
            "Launch dmidiplayer or one of the Drumstick utilities. "
            "Command-line utilities open in a terminal; use the arguments field "
            "for a file, port or other options."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)

        graphical = [entry for entry in UTILITIES if not entry[3]]
        command_line = [entry for entry in UTILITIES if entry[3]]
        layout.addWidget(self._group("Applications and graphical utilities", graphical))
        layout.addWidget(self._group("Command-line utilities", command_line))

        arguments_row = QGridLayout()
        arguments_row.addWidget(QLabel("Arguments:"), 0, 0)
        self.arguments_edit = QLineEdit()
        self.arguments_edit.setPlaceholderText(
            "Optional: archivo.mid, -p 20:0 archivo.mid, -d dummy archivo.mid"
        )
        arguments_row.addWidget(self.arguments_edit, 0, 1)
        layout.addLayout(arguments_row)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _group(self, title: str, entries: tuple[tuple[str, str, str, bool], ...]) -> QGroupBox:
        group = QGroupBox(title)
        grid = QGridLayout(group)
        for row, (name, label, description, _terminal) in enumerate(entries):
            button = QPushButton(label)
            button.setMinimumWidth(180)
            button.setToolTip(description)
            button.clicked.connect(lambda _checked=False, utility=name: self.launch(utility))
            grid.addWidget(button, row, 0)
            description_label = QLabel(description)
            description_label.setWordWrap(True)
            description_label.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            grid.addWidget(description_label, row, 1)
        grid.setColumnStretch(1, 1)
        return group

    def _arguments(self) -> list[str]:
        text = self.arguments_edit.text().strip()
        if not text:
            return []
        try:
            return shlex.split(text)
        except ValueError as exc:
            QMessageBox.warning(self, "Drumstick Python", str(exc))
            return []

    @staticmethod
    def _command(name: str, arguments: list[str]) -> list[str]:
        module = "dmidiplayer_py" if name == "dmidiplayer" else f"drumstick_py.utils.{name}"
        return [sys.executable, "-m", module, *arguments]

    def _terminal_command(self, command: list[str]) -> list[str] | None:
        hold = shlex.join(command) + "; printf '\\nPulsa Enter para cerrar...'; read -r _"
        candidates = [
            ("x-terminal-emulator", ["x-terminal-emulator", "-e", "bash", "-c", hold]),
            ("gnome-terminal", ["gnome-terminal", "--", "bash", "-c", hold]),
            ("konsole", ["konsole", "-e", "bash", "-c", hold]),
            ("xfce4-terminal", ["xfce4-terminal", "-x", "bash", "-c", hold]),
            ("xterm", ["xterm", "-e", "bash", "-c", hold]),
        ]
        for executable, command_line in candidates:
            if shutil.which(executable):
                return command_line
        return None

    def launch(self, name: str) -> None:
        arguments = self._arguments()
        command = self._command(name, arguments)
        terminal = next((entry[3] for entry in UTILITIES if entry[0] == name), False)
        try:
            if terminal:
                terminal_command = self._terminal_command(command)
                if terminal_command is None:
                    QMessageBox.warning(
                        self,
                        "Drumstick Python",
                        "No terminal emulator was found. Run this utility from a terminal:\n\n"
                        + shlex.join(command),
                    )
                    return
                self._processes.append(
                    subprocess.Popen(terminal_command, env=os.environ.copy(), start_new_session=True)
                )
            else:
                self._processes.append(
                    subprocess.Popen(command, env=os.environ.copy(), start_new_session=True)
                )
        except OSError as exc:
            QMessageBox.warning(self, "Drumstick Python", str(exc))

    def closeEvent(self, event) -> None:
        # Detach from children instead of terminating the utilities the user
        # launched.  They are independent desktop applications.
        self._processes = [process for process in self._processes if process.poll() is None]
        super().closeEvent(event)


def main(argv: list[str] | None = None) -> int:
    app = QApplication.instance() or QApplication([sys.argv[0]])
    QApplication.setOrganizationName("drumstick.sourceforge.net")
    QApplication.setApplicationName("drumstick-python")
    window = UtilityLauncher()
    window.show()
    if argv:
        window.arguments_edit.setText(" ".join(argv))
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
