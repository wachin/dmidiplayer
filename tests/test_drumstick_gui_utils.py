from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication

from drumstick_py import DummyMidiInput, DummyMidiOutput, MidiConnection
import drumstick_py.utils.drumgrid as drumgrid_module
from drumstick_py.utils.drumgrid import DrumGridWindow
from drumstick_py.utils.vpiano import ConnectionsDialog, PreferencesDialog, VPianoWindow
from drumstick_py.utils.vpianosettings import VPianoSettings
from drumstick_py.utils.guiplayer import GuiPlayerWindow
from drumstick_py.utils.launcher import UTILITIES, UtilityLauncher
from drumstick_py import SettingsFactory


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

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        SettingsFactory.set_file_name(str(Path(self._tmp.name) / "settings.ini"))
        VPianoSettings.instance().reset_defaults()

    def tearDown(self) -> None:
        SettingsFactory.set_file_name("")
        self._tmp.cleanup()

    def test_drumgrid_model_and_playback(self) -> None:
        window = DrumGridWindow(FakeBackend())
        self.assertEqual(window.model.rowCount(), 5)
        self.assertEqual(window.model.columnCount(), 16)
        self.assertEqual(window.model.pattern_key(0), "46")
        self.assertTrue(window.ui.actionConnect.text())
        self.assertTrue(window.ui.actionAbout_Qt.text())
        window.play()
        self.assertIsNotNone(window.output)
        self.assertTrue(window.output.events)
        self.assertIn("note_on", [event.kind for event in window.output.events])
        window.stop()
        window.close()

    def test_drumgrid_note_duration_and_fluid_synth_autoconnection(self) -> None:
        class AutoBackend(FakeBackend):
            def connections(self, driver: str = "dummy") -> list[object]:
                del driver
                return [
                    MidiConnection(
                        driver="alsa",
                        name="128:0 FLUID Synth (999): Synth input port (999:0)",
                        client=128,
                        port=0,
                        client_name="FLUID Synth (999)",
                        port_name="Synth input port (999:0)",
                    )
                ]

        class FakeAlsaOutput:
            def __init__(self, name: str, parent=None) -> None:
                self.name = name
                self.connected: list[str] = []
                self.closed = False

            def connect_to(self, connection: str) -> None:
                self.connected.append(connection)

            def close(self) -> None:
                self.closed = True

            def connected_connections(self) -> list[object]:
                return [object()] if self.connected else []

        window = DrumGridWindow(AutoBackend())
        window.tempo_slider.setValue(120)
        self.assertEqual(window.note_duration_ms(), 42)
        window.tempo_slider.setValue(60)
        self.assertEqual(window.note_duration_ms(), 83)
        with patch.object(drumgrid_module, "AlsaSequencerOutput", FakeAlsaOutput):
            self.assertTrue(window._auto_connect_fluid_synth())
        self.assertIn("FLUID Synth", window._connection_name)
        self.assertEqual(window.output.connected, [window._connection_name])
        window.close()

    def test_vpiano_keyboard_sends_midi_and_preferences(self) -> None:
        window = VPianoWindow(FakeBackend())
        window.keyboard.notePressed.emit(60, 100)
        window.keyboard.noteReleased.emit(60)
        self.assertEqual([event.kind for event in window.output.events], ["note_on", "note_off"])
        self.assertEqual(window.output.events[0].data, bytes([60, 100]))
        dialog = PreferencesDialog(window, window.settings)
        self.assertTrue(hasattr(dialog.ui, "spinInChan"))
        self.assertTrue(hasattr(dialog.ui, "comboNotes"))
        dialog.ui.spinInChan.setValue(4)
        dialog.ui.spinOutChan.setValue(3)
        dialog.ui.spinVelocity.setValue(80)
        dialog.ui.spinBaseOctave.setValue(2)
        dialog.ui.spinNumKeys.setValue(61)
        dialog.ui.comboNotes.setCurrentIndex(1)
        dialog.apply()
        window.apply_settings_to_keyboard()
        self.assertEqual(window.keyboard.get_channel(), 3)
        self.assertEqual(window.keyboard.get_velocity(), 80)
        self.assertEqual(window.keyboard.base_octave(), 2)
        self.assertEqual(window.keyboard.num_keys(), 61)
        self.assertEqual(window.keyboard.start_key(), 1)
        window.close()

    def test_utility_launcher_lists_all_utilities(self) -> None:
        window = UtilityLauncher()
        labels = {entry[0]: entry[1] for entry in UTILITIES}
        self.assertEqual(labels["dmidiplayer"], "dmidiplayer")
        self.assertEqual(labels["vpiano"], "Virtual Piano")
        self.assertIn("dumpsmf", labels)
        window.arguments_edit.setText("-p 20:0 file.mid")
        self.assertEqual(window._arguments(), ["-p", "20:0", "file.mid"])
        window.close()

    def test_guiplayer_uses_original_ui_and_loads_midi(self) -> None:
        window = GuiPlayerWindow(backend=FakeBackend())
        self.assertTrue(window.ui.actionOpen.isEnabled())
        self.assertFalse(window.ui.actionPlay.isEnabled())
        self.assertTrue(window.open_file(str(Path(__file__).resolve().parents[1] / "dmidiplayer" / "examples" / "test.mid")))
        self.assertEqual(window.ui.lblName.text(), "test.mid")
        self.assertTrue(window.ui.actionPlay.isEnabled())
        self.assertEqual(window.ui.lblTime.text(), "00:00:00")
        self.assertTrue(hasattr(window.ui, "actionMIDISetup"))
        self.assertTrue(hasattr(window.ui, "actionShowToolbar"))
        self.assertTrue(hasattr(window.ui, "actionShowStatusbar"))
        window.close()

    def test_vpiano_connections_dialog_has_all_controls(self) -> None:
        window = VPianoWindow(FakeBackend())
        dialog = ConnectionsDialog(window.manager, window.settings, window)
        self.assertTrue(hasattr(dialog.ui, "m_inputBackends"))
        self.assertTrue(hasattr(dialog.ui, "m_inputPorts"))
        self.assertTrue(hasattr(dialog.ui, "m_thru"))
        self.assertTrue(hasattr(dialog.ui, "m_outputBackends"))
        self.assertTrue(hasattr(dialog.ui, "m_outputPorts"))
        self.assertTrue(hasattr(dialog.ui, "m_advanced"))
        window.close()

    def test_vpiano_can_apply_dummy_connections(self) -> None:
        window = VPianoWindow(FakeBackend())
        window.apply_connections("dummy", None, "dummy", None)
        self.assertIsInstance(window.input, DummyMidiInput)
        self.assertIsInstance(window.output, DummyMidiOutput)
        window.close()


if __name__ == "__main__":
    unittest.main()
