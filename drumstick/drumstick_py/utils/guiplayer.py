"""Drumstick GUI Player using the existing PyQt6 player window."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from PyQt6.QtWidgets import QApplication, QMessageBox

from ..file import MidiFileError
from ..rt import AlsaSequencerOutput, BackendManager, MidiOutputError


class GuiPlayerBackend:
    """Backend adapter that connects the player to ALSA when -p is used."""

    def __init__(self, port: str | None = None) -> None:
        self.port = port
        self.manager = BackendManager()

    def create_output(self, driver: str = "dummy", connection: str | None = None) -> object:
        del connection
        if self.port:
            output = AlsaSequencerOutput("drumstick-guiplayer")
            output.connect_to(self.port)
            return output
        last_error: Exception | None = None
        for candidate in self.manager.output_drivers():
            try:
                output = self.manager.create_output(candidate)
                if output is not None:
                    return output
            except MidiOutputError as exc:
                last_error = exc
        try:
            return self.manager.create_output("dummy")
        except MidiOutputError as exc:
            if last_error is not None:
                raise last_error
            raise exc


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="drumstick-guiplayer",
        description="ALSA Sequencer based MIDI file player",
    )
    parser.add_argument("-p", "--port", metavar="client:port", help="MIDI Out Connection.")
    parser.add_argument("file", nargs="?", help="Input SMF/KAR/RMI/WRK file name.")
    args = parser.parse_args(argv)
    try:
        from dmidiplayer_py.guiplayer_ui import GuiPlayerUiWindow
    except ImportError as exc:
        sys.stderr.write(f"guiplayer requires the dmidiplayer package: {exc}\n")
        return 1
    QApplication.setOrganizationName("drumstick.sourceforge.net")
    QApplication.setApplicationName("drumstick-guiplayer")
    app = QApplication([parser.prog])
    try:
        window = GuiPlayerUiWindow(backend=GuiPlayerBackend(args.port))
    except MidiOutputError as exc:
        QMessageBox.critical(None, "MIDI output", str(exc))
        return 1
    if args.file:
        path = Path(args.file)
        if not path.exists():
            sys.stderr.write(f"File not found: {args.file}\n")
        else:
            try:
                window.load_file(str(path))
            except MidiFileError as exc:
                QMessageBox.critical(window, "Failed to load MIDI file", str(exc))
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
