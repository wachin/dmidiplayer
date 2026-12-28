"""drumstick-metronome: a small MIDI metronome."""

from __future__ import annotations

import argparse
import signal
import sys
from typing import Sequence

from PyQt6.QtCore import QCoreApplication, QTimer

from ..file import MidiEvent
from ..rt import AlsaSequencerOutput, MidiOutputError


class QtMetronome:
    def __init__(self, app: QCoreApplication, output: object, bpm: int) -> None:
        self.app = app
        self.output = output
        self.bpm = max(1, int(bpm))
        self.beat = 0
        self.timer = QTimer()
        self.timer.setInterval(max(10, round(60000 / self.bpm)))
        self.timer.timeout.connect(self._beat)

    def start(self) -> None:
        self.output.send_event(MidiEvent(tick=0, kind="program_change", channel=9, data=bytes([0])))
        self.output.send_event(MidiEvent(tick=0, kind="control_change", channel=9, data=bytes([7, 100])))
        self.output.send_event(MidiEvent(tick=0, kind="control_change", channel=9, data=bytes([10, 64])))
        self.timer.start()

    def _beat(self) -> None:
        note = 34 if self.beat % 4 == 0 else 33
        velocity = 100 if self.beat % 4 == 0 else 70
        self.output.send_event(MidiEvent(tick=0, kind="note_on", channel=9, data=bytes([note, velocity])))
        QTimer.singleShot(
            10,
            lambda note=note: self.output.send_event(
                MidiEvent(tick=0, kind="note_off", channel=9, data=bytes([note, 0]))
            ),
        )
        self.beat += 1

    def stop(self) -> None:
        self.timer.stop()
        self.output.send_event(MidiEvent(tick=0, kind="control_change", channel=9, data=bytes([123, 0])))
        self.app.quit()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="drumstick-metronome",
        description="Drumstick command line utility: simple MIDI metronome",
    )
    parser.add_argument("-v", "--version", action="version", version="%(prog)s 2.11.0")
    parser.add_argument("-p", "--port", required=True, metavar="client:port", help="Destination MIDI port.")
    parser.add_argument("-b", "--bpm", type=int, default=120, help="Tempo in beats per minute (default 120).")
    args = parser.parse_args(argv)
    if args.bpm <= 0:
        parser.error("BPM must be positive")

    app = QCoreApplication([parser.prog])
    try:
        output = AlsaSequencerOutput("drumstick-metronome", parent=app)
        output.connect_to(args.port)
    except MidiOutputError as exc:
        sys.stderr.write(f"ALSA output error: {exc}\n")
        return 1
    metronome = QtMetronome(app, output, args.bpm)
    signal.signal(signal.SIGINT, lambda *_a: metronome.stop())
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, lambda *_a: metronome.stop())
    try:
        metronome.start()
        return app.exec()
    finally:
        metronome.timer.stop()
        output.close()


if __name__ == "__main__":
    raise SystemExit(main())
