from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from drumstick_py import MidiEvent, MidiFile, MidiTrack, read_smf, write_smf


class SmfWriterTest(unittest.TestCase):
    def test_round_trip_preserves_examples(self) -> None:
        examples = Path(__file__).resolve().parents[1] / "dmidiplayer" / "examples"
        for name in ("test.mid", "mozart_diesirae.mid"):
            original = read_smf(examples / name)
            with tempfile.TemporaryDirectory() as tmpdir:
                output = Path(tmpdir) / name
                self.assertEqual(original.write(output), output)
                restored = read_smf(output)
                self.assertEqual(restored.format, original.format)
                self.assertEqual(restored.division, original.division)
                self.assertEqual(len(restored.tracks), len(original.tracks))
                self.assertEqual(len(restored.events), len(original.events))
                self.assertEqual(restored.length_ticks, original.length_ticks)
                self.assertEqual(restored.length_microseconds, original.length_microseconds)
                self.assertEqual(
                    [track.name for track in restored.tracks],
                    [track.name for track in original.tracks],
                )
                self.assertEqual(
                    [(event.tick, event.kind, event.channel, event.data, event.meta_type) for event in restored.events],
                    [(event.tick, event.kind, event.channel, event.data, event.meta_type) for event in original.events],
                )

    def test_writer_adds_track_name_and_end_of_track(self) -> None:
        midi = MidiFile(
            path=Path("manual.mid"),
            format=1,
            division=480,
            tracks=[
                MidiTrack(
                    name="Voice",
                    instrument_name="Flute",
                    events=[
                        MidiEvent(tick=0, kind="note_on", channel=0, data=bytes([60, 100])),
                        MidiEvent(tick=480, kind="note_off", channel=0, data=bytes([60, 0])),
                    ],
                )
            ],
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            output = Path(tmpdir) / "manual.mid"
            write_smf(midi, output)
            restored = read_smf(output)
            self.assertEqual(restored.tracks[0].name, "Voice")
            self.assertEqual(restored.tracks[0].instrument_name, "Flute")
            self.assertEqual(restored.length_ticks, 480)
            self.assertEqual(restored.tracks[0].events[-1].meta_type, 0x2F)
            self.assertEqual(restored.tracks[0].events[-1].tick, 480)

    def test_writer_preserves_sysex_payload(self) -> None:
        midi = MidiFile(
            path=Path("sysex.mid"),
            format=0,
            division=96,
            tracks=[
                MidiTrack(
                    events=[
                        MidiEvent(tick=10, kind="sysex", data=bytes([0x7E, 0x7F, 0x09, 0x01, 0xF7])),
                        MidiEvent(tick=20, kind="note_on", channel=3, data=bytes([72, 127])),
                    ]
                )
            ],
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            output = Path(tmpdir) / "sysex.mid"
            write_smf(midi, output)
            restored = read_smf(output)
            sysex = [event for event in restored.events if event.kind == "sysex"]
            self.assertEqual(len(sysex), 1)
            self.assertEqual(sysex[0].tick, 10)
            self.assertEqual(sysex[0].data, bytes([0x7E, 0x7F, 0x09, 0x01, 0xF7]))


if __name__ == "__main__":
    unittest.main()
