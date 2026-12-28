"""drumstick-sysinfo: show Drumstick Python and ALSA system information."""

from __future__ import annotations

import argparse
from typing import Sequence

from ..rt import BackendManager, alsa_audio_info, list_alsa_input_ports, list_alsa_output_ports


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="drumstick-sysinfo",
        description="Drumstick command line utility to show MIDI subsystem information",
    )
    parser.add_argument("-v", "--version", action="version", version="%(prog)s 2.11.0")
    parser.parse_args(argv)
    manager = BackendManager()
    print("Drumstick Python system information")
    print("Output drivers:", ", ".join(manager.output_drivers()))
    print("Input drivers:", ", ".join(manager.input_drivers()))
    audio = alsa_audio_info()
    print("ALSA audio available:", audio.available)
    if audio.cards:
        print("Cards:", ", ".join(audio.cards))
    if audio.pcms:
        print("PCMs:", ", ".join(audio.pcms))
    try:
        outputs = list_alsa_output_ports()
    except Exception as exc:
        outputs = []
        print("ALSA output ports: unavailable:", exc)
    else:
        print("ALSA output ports:", len(outputs))
        for connection in outputs:
            print("  ", connection.name)
    try:
        inputs = list_alsa_input_ports()
    except Exception as exc:
        inputs = []
        print("ALSA input ports: unavailable:", exc)
    else:
        print("ALSA input ports:", len(inputs))
        for connection in inputs:
            print("  ", connection.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
