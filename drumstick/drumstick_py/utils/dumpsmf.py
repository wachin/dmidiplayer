"""drumstick-dumpsmf: decode and print Standard MIDI files."""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from .common import dump_midi, load_or_report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="drumstick-dumpsmf",
        description="Drumstick command line utility for decoding SMF (Standard MIDI) files",
    )
    parser.add_argument("-v", "--version", action="version", version="%(prog)s 2.11.0")
    parser.add_argument("files", nargs="+", metavar="file", help="Input SMF file name.")
    args = parser.parse_args(argv)
    errors = 0
    for file_name in args.files:
        midi = load_or_report(file_name)
        if midi is None:
            errors += 1
            continue
        dump_midi(midi)
    return errors


if __name__ == "__main__":
    raise SystemExit(main())
