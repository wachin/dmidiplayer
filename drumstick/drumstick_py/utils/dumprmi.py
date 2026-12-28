"""drumstick-dumprmi: decode RIFF MIDI files and optionally extract SMF data."""

from __future__ import annotations

import argparse
import struct
from pathlib import Path
import sys
from typing import Sequence

from .common import dump_midi, load_or_report


def _riff_chunks(data: bytes):
    if len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"RMID":
        return
    offset = 12
    while offset + 8 <= len(data):
        chunk_id = data[offset:offset + 4]
        length = struct.unpack_from("<I", data, offset + 4)[0]
        payload_start = offset + 8
        payload_end = payload_start + length
        if payload_end > len(data):
            break
        yield chunk_id, data[payload_start:payload_end]
        offset = payload_end + (length & 1)


def extract_rmid(file_name: str) -> list[Path]:
    path = Path(file_name)
    data = path.read_bytes()
    outputs: list[Path] = []
    for chunk_id, payload in _riff_chunks(data):
        if chunk_id == b"data":
            output = Path.cwd() / (path.stem + ".mid")
            output.write_bytes(payload)
            outputs.append(output)
        elif chunk_id == b"LIST" and payload[:4] == b"INFO":
            continue
    return outputs


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="drumstick-dumprmi",
        description="Drumstick command line utility for decoding RMI (RIFF MIDI) files",
    )
    parser.add_argument("-v", "--version", action="version", version="%(prog)s 2.11.0")
    parser.add_argument("-e", "--extract", action="store_true", help="Extract the embedded standard MIDI file.")
    parser.add_argument("files", nargs="+", metavar="file", help="Input RMI file name.")
    args = parser.parse_args(argv)
    errors = 0
    for file_name in args.files:
        if args.extract:
            try:
                for output in extract_rmid(file_name):
                    sys.stdout.write(f"Extracted: {output}\n")
            except OSError as exc:
                sys.stderr.write(f"Error extracting {file_name}: {exc}\n")
                errors += 1
            continue
        midi = load_or_report(file_name)
        if midi is None:
            errors += 1
            continue
        dump_midi(midi)
    return errors


if __name__ == "__main__":
    raise SystemExit(main())
