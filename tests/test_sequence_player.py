from __future__ import annotations

import os
import struct
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication

from drumstick_py import MidiEvent
from dmidiplayer_py.player import SequencePlayer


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
    return name + struct.pack(">I", len(payload)) + payload


def write_simple_midi(path: Path) -> None:
    header = chunk(b"MThd", struct.pack(">HHH", 0, 1, 480))
    track = b"".join(
        [
            varlen(0),
            b"\xff\x51\x03\x07\xa1\x20",
            varlen(0),
            bytes([0x90, 60, 100]),
            varlen(480),
            bytes([0x80, 60, 0]),
            varlen(0),
            b"\xff\x2f\x00",
        ]
    )
    path.write_bytes(header + chunk(b"MTrk", track))


class OutputStub:
    def __init__(self) -> None:
        self.all_notes_off_count = 0
        self.events: list[object] = []

    def send_event(self, event: object) -> None:
        self.events.append(event)

    def all_notes_off(self) -> None:
        self.all_notes_off_count += 1


class LegacyXgOutputStub(OutputStub):
    def legacy_xg_bank_workaround_required(self) -> bool:
        return True


class SequencePlayerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_seek_updates_position_and_next_event(self) -> None:
        output = OutputStub()
        player = SequencePlayer(output)

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "simple.mid")
            write_simple_midi(path)
            player.load_file(str(path))

        player.seek(240)

        self.assertEqual(player._position, 240)
        self.assertEqual(player._position_us, 250_000)
        self.assertEqual(player._index, 2)
        self.assertGreaterEqual(output.all_notes_off_count, 1)

    def test_scheduler_diagnostics_count_late_events(self) -> None:
        output = OutputStub()
        player = SequencePlayer(output)

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "simple.mid")
            write_simple_midi(path)
            player.load_file(str(path))

        player._elapsed_microseconds = lambda: 250_000
        player._tick()

        self.assertEqual(
            player.scheduler_diagnostics(),
            {
                "late_event_count": 2,
                "max_late_event_us": 250_000,
                "total_late_event_us": 500_000,
            },
        )

    def test_scheduler_diagnostics_reset_on_load_and_clear(self) -> None:
        output = OutputStub()
        player = SequencePlayer(output)

        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            write_simple_midi(first)
            write_simple_midi(second)
            player.load_file(str(first))
            player._elapsed_microseconds = lambda: 250_000
            player._tick()

            self.assertGreater(player.scheduler_diagnostics()["late_event_count"], 0)

            player.load_file(str(second))
            self.assertEqual(
                player.scheduler_diagnostics(),
                {
                    "late_event_count": 0,
                    "max_late_event_us": 0,
                    "total_late_event_us": 0,
                },
            )

            player._elapsed_microseconds = lambda: 250_000
            player._tick()
            self.assertGreater(player.scheduler_diagnostics()["late_event_count"], 0)

            player.clear()
            self.assertEqual(
                player.scheduler_diagnostics(),
                {
                    "late_event_count": 0,
                    "max_late_event_us": 0,
                    "total_late_event_us": 0,
                },
            )

    def test_pause_turns_off_current_notes(self) -> None:
        output = OutputStub()
        player = SequencePlayer(output)
        player._playing = True
        player._active_notes = {0: {60}}

        player.pause()

        self.assertFalse(player._playing)
        self.assertEqual(output.events[0].kind, "note_off")
        self.assertEqual(output.events[0].channel, 0)
        self.assertEqual(output.events[0].data, bytes([60, 0]))
        self.assertEqual(output.all_notes_off_count, 1)

    def test_clear_resets_loaded_sequence(self) -> None:
        output = OutputStub()
        player = SequencePlayer(output)

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "simple.mid")
            write_simple_midi(path)
            player.load_file(str(path))

        player.clear()

        self.assertIsNone(player.sequence.midi)
        self.assertEqual(player._events, [])
        self.assertEqual(player._position, 0)

    def test_load_file_resets_per_channel_mix_state(self) -> None:
        output = OutputStub()
        player = SequencePlayer(output)

        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            write_simple_midi(first)
            write_simple_midi(second)
            player.load_file(str(first))

            player.set_channel_muted(0, True)
            player.set_channel_solo(1, True)
            player.set_channel_volume_percent(2, 50)
            player.set_channel_program(3, 12)
            player.set_channel_locked(4, True)

            player.load_file(str(second))

        self.assertEqual(player.muted_channels(), set())
        self.assertEqual(player.solo_channels(), set())
        self.assertEqual(player.channel_volume_percent(2), 100)
        self.assertIsNone(player.channel_program(3))
        self.assertEqual(player.locked_channels(), set())

    def test_sent_note_events_are_tracked_as_active_notes(self) -> None:
        output = OutputStub()
        player = SequencePlayer(output)

        player._track_active_note_event(MidiEvent(tick=0, kind="note_on", channel=2, data=bytes([64, 90])))
        self.assertEqual(player._active_notes, {2: {64}})

        player._track_active_note_event(MidiEvent(tick=10, kind="note_off", channel=2, data=bytes([64, 0])))
        self.assertEqual(player._active_notes, {})

    def test_legacy_xg_file_uses_gs_rhythm_translation(self) -> None:
        song = Path(__file__).resolve().parents[1] / "MIDI-Karaoke" / "En_Tu_Luz-Grupo_Luz_y_Salvacion.mid"
        if not song.exists():
            self.skipTest("En_Tu_Luz-Grupo_Luz_y_Salvacion.mid not available")
        output = LegacyXgOutputStub()
        player = SequencePlayer(output)
        player.set_percussion_channel(10)
        player.load_file(str(song))
        player._prepare_playback()

        sysex = [event.data for event in output.events if event.kind == "sysex"]
        self.assertIn(bytes.fromhex("f04110421240007f0041f7"), sysex)
        self.assertTrue(
            any(data.hex().startswith("f041104212401915") for data in sysex),
            "channel 9 must be declared as a GS rhythm part",
        )
        self.assertTrue(
            any(data.hex().startswith("f041104212401015") for data in sysex),
            "channel 10 must be declared as a GS rhythm part",
        )

        mode_resets = [
            event
            for event in player._events
            if event.kind == "sysex" and player._is_mode_reset_sysex(event)
        ]
        self.assertTrue(mode_resets)
        self.assertTrue(all(player._playable_event(event) is None for event in mode_resets))

    def test_pitch_shift_transposes_note_events(self) -> None:
        player = SequencePlayer(OutputStub())
        player.set_pitch_shift(2)

        event = MidiEvent(tick=0, kind="note_on", channel=0, data=bytes([60, 100]))
        shifted = player._playable_event(event)

        self.assertIsNotNone(shifted)
        self.assertEqual(shifted.data, bytes([62, 100]))

    def test_pitch_shift_change_turns_off_current_notes(self) -> None:
        output = OutputStub()
        player = SequencePlayer(output)
        player._active_notes = {0: {60}}

        player.set_pitch_shift(-2)

        self.assertEqual(output.events[0].kind, "note_off")
        self.assertEqual(output.all_notes_off_count, 1)

    def test_pitch_shift_same_value_does_not_repeat_all_notes_off(self) -> None:
        output = OutputStub()
        player = SequencePlayer(output)

        player.set_pitch_shift(-2)
        player.set_pitch_shift(-2)

        self.assertEqual(output.all_notes_off_count, 1)

    def test_pitch_shift_skips_percussion_channel(self) -> None:
        player = SequencePlayer(OutputStub())
        player.set_pitch_shift(2)

        event = MidiEvent(tick=0, kind="note_on", channel=9, data=bytes([60, 100]))
        shifted = player._playable_event(event)

        self.assertIs(shifted, event)

    def test_percussion_channel_can_be_changed(self) -> None:
        output = OutputStub()
        player = SequencePlayer(output)
        player.set_pitch_shift(2)
        player._active_notes = {0: {60}}
        player.set_percussion_channel(1)

        percussion_event = MidiEvent(tick=0, kind="note_on", channel=0, data=bytes([60, 100]))
        melodic_event = MidiEvent(tick=0, kind="note_on", channel=9, data=bytes([60, 100]))

        self.assertEqual(player.percussion_channel, 1)
        self.assertIs(player._playable_event(percussion_event), percussion_event)
        self.assertEqual(player._playable_event(melodic_event).data, bytes([62, 100]))
        self.assertEqual(output.events[0].kind, "note_off")
        self.assertGreaterEqual(output.all_notes_off_count, 1)

    def test_seek_sends_note_off_for_tracked_notes_before_all_notes_off(self) -> None:
        output = OutputStub()
        player = SequencePlayer(output)
        player._events = [MidiEvent(tick=0, kind="note_on", channel=0, data=bytes([60, 100]))]
        player._event_times_us = [0]
        player._active_notes = {0: {60}, 1: {65}}

        player.seek(0)

        self.assertEqual(
            [(event.kind, event.channel, event.data) for event in output.events],
            [("note_off", 0, bytes([60, 0])), ("note_off", 1, bytes([65, 0]))],
        )
        self.assertEqual(output.all_notes_off_count, 1)
        self.assertEqual(player._active_notes, {})

    def test_stop_sends_note_off_for_tracked_notes_before_all_notes_off(self) -> None:
        output = OutputStub()
        player = SequencePlayer(output)
        player._active_notes = {0: {60}}

        player.stop()

        self.assertEqual(output.events[0].kind, "note_off")
        self.assertEqual(output.events[0].data, bytes([60, 0]))
        self.assertEqual(output.all_notes_off_count, 1)
        self.assertEqual(player._active_notes, {})

    def test_percussion_channel_is_clamped(self) -> None:
        player = SequencePlayer(OutputStub())

        player.set_percussion_channel(20)
        self.assertEqual(player.percussion_channel, 16)

        player.set_percussion_channel(0)
        self.assertEqual(player.percussion_channel, 1)

    def test_pitch_shift_drops_notes_outside_midi_range(self) -> None:
        player = SequencePlayer(OutputStub())
        player.set_pitch_shift(12)

        event = MidiEvent(tick=0, kind="note_on", channel=0, data=bytes([120, 100]))

        self.assertIsNone(player._playable_event(event))

    def test_tempo_and_pitch_controls_are_clamped(self) -> None:
        player = SequencePlayer(OutputStub())

        player.set_tempo_percent(250)
        player.set_pitch_shift(-20)

        self.assertEqual(player.tempo_percent, 200)
        self.assertEqual(player.pitch_shift, -12)

    def test_volume_control_change_is_scaled(self) -> None:
        player = SequencePlayer(OutputStub())
        player.set_volume_percent(150)

        event = MidiEvent(tick=0, kind="control_change", channel=0, data=bytes([7, 80]))
        scaled = player._playable_event(event)

        self.assertEqual(player.volume_percent, 150)
        self.assertEqual(scaled.data, bytes([7, 120]))

    def test_volume_control_change_is_clamped_to_midi_range(self) -> None:
        player = SequencePlayer(OutputStub())
        player.set_volume_percent(200)

        event = MidiEvent(tick=0, kind="control_change", channel=0, data=bytes([7, 100]))
        scaled = player._playable_event(event)

        self.assertEqual(scaled.data, bytes([7, 127]))

    def test_set_volume_sends_cc7_to_all_channels(self) -> None:
        output = OutputStub()
        player = SequencePlayer(output)

        player.set_volume_percent(80)

        self.assertEqual(len(output.events), 16)
        self.assertEqual(output.events[0].data, bytes([7, 80]))

    def test_muted_channel_converts_note_on_to_silence(self) -> None:
        player = SequencePlayer(OutputStub())
        player.set_channel_muted(0, True)

        event = MidiEvent(tick=0, kind="note_on", channel=0, data=bytes([60, 100]))
        muted = player._playable_event(event)

        self.assertIsNotNone(muted)
        self.assertEqual(muted.data, bytes([60, 0]))

    def test_solo_reduces_non_solo_note_velocity(self) -> None:
        player = SequencePlayer(OutputStub())
        player.set_solo_volume_reduction(25)
        player.set_channel_solo(1, True)

        event = MidiEvent(tick=0, kind="note_on", channel=0, data=bytes([60, 100]))
        reduced = player._playable_event(event)

        self.assertIsNotNone(reduced)
        self.assertEqual(reduced.data, bytes([60, 25]))

    def test_solo_keeps_solo_channel_note_velocity(self) -> None:
        player = SequencePlayer(OutputStub())
        player.set_solo_volume_reduction(25)
        player.set_channel_solo(1, True)

        event = MidiEvent(tick=0, kind="note_on", channel=1, data=bytes([60, 100]))

        self.assertEqual(player._playable_event(event).data, bytes([60, 100]))

    def test_channel_volume_scales_cc7_before_global_volume(self) -> None:
        player = SequencePlayer(OutputStub())
        player.set_channel_volume_percent(0, 50)
        player.set_volume_percent(150)

        event = MidiEvent(tick=0, kind="control_change", channel=0, data=bytes([7, 80]))
        scaled = player._playable_event(event)

        self.assertEqual(scaled.data, bytes([7, 60]))

    def test_set_channel_volume_sends_immediate_cc7_for_channel(self) -> None:
        output = OutputStub()
        player = SequencePlayer(output)
        player.set_volume_percent(150)
        output.events.clear()

        player.set_channel_volume_percent(2, 50)

        self.assertEqual(len(output.events), 1)
        self.assertEqual(output.events[0].channel, 2)
        self.assertEqual(output.events[0].data, bytes([7, 75]))

    def test_channel_program_override_does_not_rewrite_score_program_change(self) -> None:
        # C++ parity: selecting a patch sends it immediately and remembers it
        # as the last program, but the score keeps control of its own program
        # changes until the user enables the channel lock.
        player = SequencePlayer(OutputStub())
        player.set_channel_program(0, 40)

        event = MidiEvent(tick=0, kind="program_change", channel=0, data=bytes([10]))
        patched = player._playable_event(event)

        self.assertIs(patched, event)
        self.assertEqual(player.channel_program(0), 40)

    def test_set_channel_program_sends_immediate_program_change(self) -> None:
        output = OutputStub()
        player = SequencePlayer(output)

        player.set_channel_program(3, 55)

        self.assertEqual(len(output.events), 1)
        self.assertEqual(output.events[0].kind, "program_change")
        self.assertEqual(output.events[0].channel, 3)
        self.assertEqual(output.events[0].data, bytes([55]))

    def test_locked_channel_uses_locked_program_without_override(self) -> None:
        # C++ parity: a locked channel receives the program captured when the
        # lock was enabled, never the score's program change.
        player = SequencePlayer(OutputStub())
        player._last_programs[0] = 7
        player.set_channel_locked(0, True)

        event = MidiEvent(tick=0, kind="program_change", channel=0, data=bytes([10]))
        patched = player._playable_event(event)

        self.assertIsNotNone(patched)
        self.assertEqual(patched.data, bytes([7]))

    def test_locked_channel_rewrites_program_change_with_override(self) -> None:
        player = SequencePlayer(OutputStub())
        player.set_channel_program(0, 40)
        player.set_channel_locked(0, True)

        event = MidiEvent(tick=0, kind="program_change", channel=0, data=bytes([10]))
        patched = player._playable_event(event)

        self.assertIsNotNone(patched)
        self.assertEqual(patched.data, bytes([40]))

    def test_tick_respects_channel_mute_volume_program_and_lock(self) -> None:
        output = OutputStub()
        player = SequencePlayer(output)
        player._events = [
            MidiEvent(tick=0, kind="note_on", channel=0, data=bytes([60, 100])),
            MidiEvent(tick=10, kind="control_change", channel=1, data=bytes([7, 80])),
            MidiEvent(tick=20, kind="program_change", channel=2, data=bytes([10])),
            MidiEvent(tick=30, kind="program_change", channel=3, data=bytes([10])),
        ]
        player._event_times_us = [0, 10, 20, 30]
        player.set_channel_muted(0, True)
        player.set_channel_volume_percent(1, 50)
        player.set_channel_program(2, 40)
        output.events.clear()  # drop the immediate program change side effect
        player.set_channel_locked(3, True)
        player._elapsed_microseconds = lambda: 100

        player._tick()

        self.assertEqual(
            [(event.kind, event.channel, event.data) for event in output.events],
            [
                ("note_on", 0, bytes([60, 0])),
                ("control_change", 1, bytes([7, 40])),
                ("program_change", 2, bytes([10])),
                ("program_change", 3, bytes([0])),
            ],
        )

    def test_play_sends_midi_reset_sysex_when_enabled(self) -> None:
        output = OutputStub()
        player = SequencePlayer(output)
        player.set_send_reset_before_playback(True)

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "simple.mid")
            write_simple_midi(path)
            player.load_file(str(path))

        player.play()

        sysex_events = [event for event in output.events if getattr(event, "kind", "") == "sysex"]
        self.assertEqual(len(sysex_events), 1)
        self.assertEqual(sysex_events[0].data, bytes.fromhex("7e 7f 09 01 f7"))

    def test_play_does_not_send_reset_sysex_when_disabled(self) -> None:
        output = OutputStub()
        player = SequencePlayer(output)

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "simple.mid")
            write_simple_midi(path)
            player.load_file(str(path))

        player.play()

        self.assertNotEqual(output.events[0].kind, "sysex")

    def test_resume_does_not_send_reset_sysex(self) -> None:
        output = OutputStub()
        player = SequencePlayer(output)
        player.set_send_reset_before_playback(True)

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "simple.mid")
            write_simple_midi(path)
            player.load_file(str(path))

        player.play()
        sysex_count = sum(1 for event in output.events if getattr(event, "kind", "") == "sysex")

        player.pause()
        player.play()

        resumed_sysex_count = sum(1 for event in output.events if getattr(event, "kind", "") == "sysex")
        self.assertEqual(resumed_sysex_count, sysex_count)

    def test_loop_rewinds_to_start_tick_when_end_is_reached(self) -> None:
        output = OutputStub()
        player = SequencePlayer(output)

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "simple.mid")
            write_simple_midi(path)
            player.load_file(str(path))

        player.set_loop_range(0, 240)
        player.set_loop_enabled(True)
        player._playing = True
        player._position_us = 300_000
        player._base_position_us = 300_000

        player._tick()

        self.assertTrue(player.loop_enabled)
        self.assertEqual(player._position, 0)
        self.assertEqual(player._index, 0)
        self.assertGreaterEqual(output.all_notes_off_count, 1)

    def test_loop_rewinds_without_emitting_finished(self) -> None:
        output = OutputStub()
        player = SequencePlayer(output)
        finished_count = 0

        def on_finished() -> None:
            nonlocal finished_count
            finished_count += 1

        player.finished.connect(on_finished)

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "simple.mid")
            write_simple_midi(path)
            player.load_file(str(path))

        player.set_loop_range(0, 240)
        player.set_loop_enabled(True)
        player._playing = True
        player._position_us = 300_000
        player._base_position_us = 300_000

        player._tick()

        self.assertEqual(finished_count, 0)
        self.assertTrue(player._playing)
        self.assertEqual(player._position, 0)
        self.assertEqual(player._index, 0)


if __name__ == "__main__":
    unittest.main()
