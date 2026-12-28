from __future__ import annotations

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication

from drumstick_py import DummyMidiInput, DummyMidiOutput
from drumstick_py.utils.drumgrid import DrumGridWindow
from drumstick_py.utils.vpiano import PreferencesDialog, VPianoWindow


class FakeBackend:
    def output_drivers(self) -> list[str]:
        return ["dummy"]

    def input_drivers(self) -> list[str]:
        return ["dummy"]

    def create_output(self, driver: str = "dummy", connection: str | None = None) -> DummyMidiOutput:
        del driver, connection
        return DummyMidiOutput()

    def create_input(self, driver: str = "dummy", connection: str | None = None) -> DummyMidiInput:
        del driver, connection
        return DummyMidiInput()

    def connections(self, driver: str = "dummy") -> list[object]:
        del driver
        return []

    def input_connections(self, driver: str = "dummy") -> list[object]:
        del driver
        return []


class DrumstickGuiUtilityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_drumgrid_model_and_playback(self) -> None:
        window = DrumGridWindow(FakeBackend())
        self.assertEqual(window.model.rowCount(), 5)
        self.assertEqual(window.model.columnCount(), 16)
        self.assertEqual(window.model.pattern_key(0), "46")
        window.play()
        self.assertIsNotNone(window.output)
        self.assertTrue(window.output.events)
        self.assertIn("note_on", [event.kind for event in window.output.events])
        window.stop()
        window.close()

    def test_vpiano_keyboard_sends_midi_and_preferences(self) -> None:
        window = VPianoWindow(FakeBackend())
        window.keyboard.notePressed.emit(60, 100)
        window.keyboard.noteReleased.emit(60)
        self.assertEqual([event.kind for event in window.output.events], ["note_on", "note_off"])
        self.assertEqual(window.output.events[0].data, bytes([60, 100]))
        dialog = PreferencesDialog(window.keyboard)
        dialog.channel.setValue(3)
        dialog.velocity.setValue(80)
        dialog.transpose.setValue(2)
        dialog.apply(window.keyboard)
        self.assertEqual(window.keyboard.get_channel(), 3)
        self.assertEqual(window.keyboard.get_velocity(), 80)
        self.assertEqual(window.keyboard.get_transpose(), 2)
        window.close()

    def test_vpiano_can_apply_dummy_connections(self) -> None:
        window = VPianoWindow(FakeBackend())
        window.apply_connections("dummy", None, "dummy", None)
        self.assertIsInstance(window.input, DummyMidiInput)
        self.assertIsInstance(window.output, DummyMidiOutput)
        window.close()


if __name__ == "__main__":
    unittest.main()
