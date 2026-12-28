"""drumstick-dumpmid: print MIDI events received from an ALSA source port."""

from __future__ import annotations

import argparse
import signal
import sys
from typing import Sequence

from PyQt6.QtCore import QCoreApplication, QTimer

from ..rt import AlsaSequencerInput, MidiOutputError


def _format_event(prefix: str, values: Sequence[object]) -> str:
    return f"{prefix:<18} " + " ".join(str(value) for value in values)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="drumstick-dumpmid",
        description="Drumstick command line utility for dumping incoming MIDI events",
    )
    parser.add_argument("-v", "--version", action="version", version="%(prog)s 2.11.0")
    parser.add_argument("-p", "--port", required=True, metavar="client:port", help="Source MIDI Port.")
    args = parser.parse_args(argv)

    app = QCoreApplication([parser.prog])
    try:
        input_port = AlsaSequencerInput("drumstick-dumpmid", parent=app)
    except MidiOutputError as exc:
        sys.stderr.write(f"ALSA input error: {exc}\n")
        return 1

    def print_event(line: str) -> None:
        sys.stdout.write(line + "\n")
        sys.stdout.flush()

    input_port.midiNoteOff.connect(lambda ch, note, vel: print_event(_format_event("Note Off", (f"ch={ch}", f"note={note}", f"vel={vel}"))))
    input_port.midiNoteOn.connect(lambda ch, note, vel: print_event(_format_event("Note On", (f"ch={ch}", f"note={note}", f"vel={vel}"))))
    input_port.midiKeyPressure.connect(lambda ch, note, value: print_event(_format_event("Key Pressure", (f"ch={ch}", f"note={note}", f"value={value}"))))
    input_port.midiController.connect(lambda ch, control, value: print_event(_format_event("Controller", (f"ch={ch}", f"control={control}", f"value={value}"))))
    input_port.midiProgram.connect(lambda ch, program: print_event(_format_event("Program", (f"ch={ch}", f"program={program}"))))
    input_port.midiChannelPressure.connect(lambda ch, value: print_event(_format_event("Channel Pressure", (f"ch={ch}", f"value={value}"))))
    input_port.midiPitchBend.connect(lambda ch, value: print_event(_format_event("Pitch Bend", (f"ch={ch}", f"value={value}"))))
    input_port.midiSysex.connect(lambda data: print_event(_format_event("SysEx", (bytes(data).hex(" "),))))
    input_port.midiSystemCommon.connect(lambda status: print_event(_format_event("System Common", (f"status=0x{status:02x}",))))
    input_port.midiSystemRealtime.connect(lambda status: print_event(_format_event("System Realtime", (f"status=0x{status:02x}",))))
    try:
        input_port.connect_to(args.port)
    except MidiOutputError as exc:
        sys.stderr.write(f"ALSA input error: {exc}\n")
        input_port.close()
        return 1

    def stop(*_args: object) -> None:
        app.quit()

    signal.signal(signal.SIGINT, stop)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, stop)
    # Periodic Python callbacks let SIGINT reach the interpreter while Qt owns
    # the event loop.
    keep_alive = QTimer()
    keep_alive.setInterval(200)
    keep_alive.timeout.connect(lambda: None)
    keep_alive.start()
    try:
        return app.exec()
    finally:
        input_port.close()


if __name__ == "__main__":
    raise SystemExit(main())
