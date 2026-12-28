"""drumstick-playsmf: play Standard MIDI Files through an ALSA port."""

from __future__ import annotations

import argparse
import signal
import sys
from typing import Sequence

from PyQt6.QtCore import QCoreApplication, QElapsedTimer, QTimer

from ..file import MidiFile, read_smf
from ..rt import AlsaSequencerOutput, MidiOutputError


class SmfTimerPlayer:
    """Small Qt event-loop player for CLI use."""

    def __init__(self, app: QCoreApplication, output: object, files: list[str]) -> None:
        self.app = app
        self.output = output
        self.files = files
        self.index = 0
        self.midi: MidiFile | None = None
        self.events: list[object] = []
        self.event_index = 0
        self.clock = QElapsedTimer()
        self.timer = QTimer()
        self.timer.setInterval(5)
        self.timer.timeout.connect(self._tick)

    def start(self) -> bool:
        self.timer.start()
        return self._load_next()

    def _load_next(self) -> bool:
        if self.index >= len(self.files):
            self.stop()
            return False
        file_name = self.files[self.index]
        self.index += 1
        self.midi = read_smf(file_name)
        self.events = [
            event
            for event in self.midi.events
            if event.kind in {
                "note_on", "note_off", "key_pressure", "control_change",
                "program_change", "channel_pressure", "pitch_bend", "sysex",
            }
        ]
        self.event_index = 0
        self.clock.restart()
        if not self.events:
            return self._load_next()
        return True

    def _tick(self) -> None:
        if self.midi is None:
            return
        elapsed = self.clock.elapsed() / 1000.0
        while self.event_index < len(self.events):
            event = self.events[self.event_index]
            when = self.midi.tick_to_microseconds(event.tick) / 1_000_000.0
            if when > elapsed:
                break
            self.output.send_event(event)
            self.event_index += 1
        if self.event_index >= len(self.events):
            if not self._load_next():
                return

    def stop(self) -> None:
        self.timer.stop()
        all_notes_off = getattr(self.output, "all_notes_off", None)
        if callable(all_notes_off):
            all_notes_off()
        self.app.quit()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="drumstick-playsmf",
        description="Drumstick command line utility to play Standard MIDI Files",
    )
    parser.add_argument("-v", "--version", action="version", version="%(prog)s 2.11.0")
    parser.add_argument("-p", "--port", required=True, metavar="client:port", help="Destination MIDI port.")
    parser.add_argument("files", nargs="+", metavar="file", help="Input SMF file(s).")
    args = parser.parse_args(argv)

    app = QCoreApplication([parser.prog])
    try:
        output = AlsaSequencerOutput("drumstick-playsmf", parent=app)
        output.connect_to(args.port)
    except MidiOutputError as exc:
        sys.stderr.write(f"ALSA output error: {exc}\n")
        return 1

    player = SmfTimerPlayer(app, output, list(args.files))
    signal.signal(signal.SIGINT, lambda *_a: player.stop())
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, lambda *_a: player.stop())
    try:
        if not player.start():
            return 0
        return app.exec()
    except Exception as exc:
        sys.stderr.write(f"Playback error: {exc}\n")
        return 1
    finally:
        player.timer.stop()
        output.close()


if __name__ == "__main__":
    raise SystemExit(main())
