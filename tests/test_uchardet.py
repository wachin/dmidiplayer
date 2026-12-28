from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import drumstick_py.uchardet as uchardet_module
from drumstick_py import (
    CharsetDetector,
    detect_charset,
    detect_text_encoding,
    normalize_encoding,
    uchardet_available,
)
from drumstick_py.file import read_smf
from dmidiplayer_py.sequence import Sequence

def varlen(value: int) -> bytes:
    buffer = value & 0x7F
    value >>= 7
    while value:
        buffer <<= 8
        buffer |= (value & 0x7F) | 0x80
        value >>= 7
    out = bytearray()
    while True:
        out.append(buffer & 0xFF)
        if buffer & 0x80:
            buffer >>= 8
        else:
            return bytes(out)


def chunk(name: bytes, payload: bytes) -> bytes:
    return name + len(payload).to_bytes(4, "big") + payload


def write_cp1252_text_midi(path: Path) -> None:
    header = chunk(b"MThd", b"\x00\x00\x00\x01\x01\xe0")
    track = b"".join(
        [
            varlen(0),
            b"\xff\x01\x0aPrecio \x8010",
            varlen(0),
            b"\xff\x2f\x00",
        ]
    )
    path.write_bytes(header + chunk(b"MTrk", track))


class UCharDetDetectionTest(unittest.TestCase):
    def test_normalize_uchardet_names(self) -> None:
        self.assertEqual(normalize_encoding("WINDOWS-1252"), "cp1252")
        self.assertEqual(normalize_encoding("UTF-8"), "utf-8")
        self.assertEqual(normalize_encoding("ASCII"), "ascii")
        self.assertEqual(normalize_encoding("UHC"), "cp949")
        self.assertEqual(normalize_encoding("x-mac-cyrillic"), "mac-cyrillic")
        self.assertIsNone(normalize_encoding(""))
        self.assertIsNone(normalize_encoding("not-a-codec"))

    @unittest.skipUnless(uchardet_available(), "uchardet is not installed")
    def test_detects_common_midi_text_encodings(self) -> None:
        self.assertEqual(detect_charset(b"Precio \x8010"), "WINDOWS-1252")
        self.assertEqual(detect_text_encoding(b"Precio \x8010"), "cp1252")
        self.assertEqual(detect_text_encoding(b"Ol\xe1"), "cp1250")
        self.assertEqual(detect_text_encoding(b"plain ascii"), "ascii")

    @unittest.skipUnless(uchardet_available(), "uchardet is not installed")
    def test_incremental_detector_matches_batch_detection(self) -> None:
        detector = CharsetDetector()
        detector.feed(b"Precio ")
        detector.feed(b"\x8010")
        self.assertEqual(detector.encoding(), "cp1252")
        detector.reset()
        self.assertIsNone(detector.result())

    @unittest.skipUnless(uchardet_available(), "uchardet is not installed")
    def test_parser_stores_uchardet_charset_and_encoding(self) -> None:
        midi = _cp1252_midi()
        self.assertEqual(midi.detected_charset, "WINDOWS-1252")
        self.assertEqual(midi.detected_encoding, "cp1252")
        self.assertEqual(midi.text_events[0].text, "Precio €10")

    def test_without_uchardet_parser_keeps_heuristic_fallback(self) -> None:
        with (
            patch.object(uchardet_module, "_LIBRARY", None),
            patch.object(uchardet_module, "_COMMAND_CHECKED", True),
            patch.object(uchardet_module, "_COMMAND_PATH", None),
        ):
            midi = _cp1252_midi()
        self.assertIsNone(midi.detected_charset)
        self.assertIsNone(midi.detected_encoding)
        self.assertEqual(midi.text_events[0].text, "Precio €10")

    @unittest.skipUnless(uchardet_available(), "uchardet is not installed")
    def test_sequence_auto_mode_uses_detected_encoding_and_manual_override_wins(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "cp1252.mid")
            write_cp1252_text_midi(path)
            sequence = Sequence()
            sequence.load_file(path)
            self.assertEqual(sequence.current_charset(), "WINDOWS-1252")
            self.assertEqual(sequence.detected_encoding(), "cp1252")
            self.assertEqual(sequence.effective_text_encoding(), "cp1252")
            self.assertEqual(sequence.text_events()[0].text, "Precio €10")

            sequence.set_text_encoding("latin-1")
            self.assertEqual(sequence.text_events()[0].text, "Precio \x8010")

            sequence.set_text_encoding(None)
            self.assertEqual(sequence.text_events()[0].text, "Precio €10")


def _cp1252_midi():
    with tempfile.TemporaryDirectory() as tmpdir:
        path = Path(tmpdir, "cp1252.mid")
        write_cp1252_text_midi(path)
        return read_smf(path)


if __name__ == "__main__":
    unittest.main()
