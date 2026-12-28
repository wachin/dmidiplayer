from __future__ import annotations

import unittest
from pathlib import Path

from drumstick_py import read_smf


class WrkParityTest(unittest.TestCase):
    def test_cpp_filetest2_wrk_fixture(self) -> None:
        fixture = Path(__file__).parent / "fixtures" / "filetest2.wrk"
        midi = read_smf(fixture)
        self.assertEqual(midi.format, 1)
        self.assertEqual(midi.division, 192)
        self.assertEqual(len(midi.tracks), 1)
        self.assertEqual(midi.info.get("wrk_version"), "2.0")
        self.assertEqual(midi.tempo_changes[0].microseconds_per_quarter, 500_000)
        self.assertTrue(
            any(signature.numerator == 4 and signature.denominator == 4 for signature in midi.time_signatures)
        )
        self.assertTrue(all(signature.tick == 0 for signature in midi.time_signatures))
        self.assertTrue(any(signature.sharps_flats == 0 for signature in midi.key_signatures))
        self.assertTrue(all(signature.tick == 0 for signature in midi.key_signatures))
        notes = [event for event in midi.events if event.kind == "note_on"]
        self.assertEqual(len(notes), 5)
        self.assertEqual(notes[-1].data[0], 37)
        note_offs = [event for event in midi.events if event.kind == "note_off"]
        self.assertEqual(len(note_offs), 5)
        self.assertTrue(all(event.data[1] == 127 for event in note_offs))


if __name__ == "__main__":
    unittest.main()
