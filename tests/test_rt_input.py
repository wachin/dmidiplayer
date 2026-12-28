from __future__ import annotations

import os
import unittest

from PyQt6.QtGui import QGuiApplication

from drumstick_py import (
    AlsaSequencerInput,
    BackendManager,
    DummyMidiInput,
    DummyMidiOutput,
    MidiParser,
    NetworkMidiInput,
    NetworkMidiOutput,
)
from drumstick_py.rt import (
    _SndSeqEvent,
    SND_SEQ_EVENT_NOTEON,
    SND_SEQ_EVENT_PITCHBEND,
    AlsaSequencerInput,
    event_to_midi_bytes,
)


def app() -> QGuiApplication:
    return QGuiApplication.instance() or QGuiApplication([])


class MidiParserTest(unittest.TestCase):
    def test_running_status_and_sysex(self) -> None:
        parser = MidiParser()
        events = parser.parse(bytes([0x90, 60, 100, 64, 90, 0x80, 60, 0]))
        self.assertEqual(
            [(event.kind, event.channel, event.data) for event in events],
            [
                ("note_on", 0, bytes([60, 100])),
                ("note_on", 0, bytes([64, 90])),
                ("note_off", 0, bytes([60, 0])),
            ],
        )
        parser.reset()
        events = parser.parse(bytes([0xF0, 0x7E, 0x7F, 0xF7, 0xF8, 0x91, 60, 100]))
        self.assertEqual(
            [(event.kind, event.data) for event in events],
            [
                ("sysex", bytes([0xF0, 0x7E, 0x7F, 0xF7])),
                ("system_realtime", bytes([0xF8])),
                ("note_on", bytes([60, 100])),
            ],
        )

    def test_partial_chunks(self) -> None:
        parser = MidiParser()
        self.assertEqual(parser.parse(bytes([0x90, 60])), [])
        events = parser.parse(bytes([100]))
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].data, bytes([60, 100]))

    def test_program_and_pitch_bend(self) -> None:
        parser = MidiParser()
        events = parser.parse(bytes([0xC7, 12, 0xE7, 0x00, 0x40]))
        self.assertEqual(events[0].kind, "program_change")
        self.assertEqual((events[0].channel, events[0].data), (7, bytes([12])))
        self.assertEqual(events[1].kind, "pitch_bend")
        self.assertEqual(events[1].data, bytes([0x00, 0x40]))
        self.assertEqual(event_to_midi_bytes(events[1]), bytes([0xE7, 0x00, 0x40]))


class AlsaEventConversionTest(unittest.TestCase):
    def test_note_and_pitch_bend_conversion(self) -> None:
        note_event = _SndSeqEvent()
        note_event.type = SND_SEQ_EVENT_NOTEON
        note_event.data.note.channel = 2
        note_event.data.note.note = 60
        note_event.data.note.velocity = 100
        converted = AlsaSequencerInput._convert_event(note_event)
        self.assertEqual((converted.kind, converted.channel, converted.data), ("note_on", 2, bytes([60, 100])))

        bend_event = _SndSeqEvent()
        bend_event.type = SND_SEQ_EVENT_PITCHBEND
        bend_event.data.control.channel = 1
        bend_event.data.control.value = 0
        bend = AlsaSequencerInput._convert_event(bend_event)
        self.assertEqual((bend.kind, bend.channel, bend.data), ("pitch_bend", 1, bytes([0, 64])))


class MidiInputTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._app = app()

    def test_dummy_input_signals_and_thru(self) -> None:
        received: list[tuple[int, int, int]] = []
        input_port = DummyMidiInput()
        output = DummyMidiOutput()
        input_port.midiNoteOn.connect(lambda channel, note, velocity: received.append((channel, note, velocity)))
        input_port.set_midi_thru_device(output)
        input_port.enable_midi_thru(True)
        input_port.open()
        events = input_port.parse_raw(bytes([0x92, 64, 100]))
        self.assertEqual(len(events), 1)
        self.assertEqual(received, [(2, 64, 100)])
        self.assertTrue(input_port.is_midi_thru_enabled())
        self.assertEqual([event.kind for event in output.events], ["note_on"])
        input_port.close()

    def test_output_compatibility_methods(self) -> None:
        output = DummyMidiOutput()
        output.send_note_on(1, 60, 100)
        output.send_controller(1, 7, 80)
        output.send_pitch_bend(1, -8192)
        self.assertEqual([event.kind for event in output.events], ["note_on", "control_change", "pitch_bend"])
        self.assertEqual(output.events[0].data, bytes([60, 100]))
        self.assertEqual(output.events[2].data, bytes([0x00, 0x00]))

    def test_network_connections_are_available(self) -> None:
        input_port = NetworkMidiInput()
        self.assertEqual(len(input_port.connections()), 20)
        output_port = NetworkMidiOutput()
        self.assertEqual(len(output_port.connections()), 20)
        self.assertEqual(input_port.MULTICAST_PORT, 21928)

    @unittest.skipUnless(os.path.exists("/dev/snd/seq"), "ALSA sequencer is not available")
    def test_alsa_input_opens_and_lists_ports(self) -> None:
        input_port = AlsaSequencerInput("test input")
        try:
            self.assertIsInstance(input_port.connections(), list)
        finally:
            input_port.close()

    def test_backend_manager_exposes_input_and_network(self) -> None:
        manager = BackendManager()
        self.assertIn("dummy", manager.input_drivers())
        self.assertIn("network", manager.input_drivers())
        self.assertEqual(len(manager.input_connections("network")), 20)
        input_port = manager.create_input("dummy")
        self.assertIsInstance(input_port, DummyMidiInput)


if __name__ == "__main__":
    unittest.main()
