from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from PyQt6.QtCore import QSettings
from PyQt6.QtWidgets import QApplication

from drumstick_py import (
    FluidSettingsDialog,
    PAL_CHANNELS,
    PAL_SCALE,
    PianoKeybd,
    PianoPalette,
    SettingsFactory,
    SonivoxSettingsDialog,
)
from drumstick_py.configurationdialogs import (
    change_sound_font,
    input_driver_is_configurable,
    library_version,
    output_driver_is_configurable,
)


class DrumstickWidgetsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.settings_path = Path(self._tmp.name) / "drumstick.ini"
        SettingsFactory.set_file_name(str(self.settings_path))

    def tearDown(self) -> None:
        SettingsFactory.set_file_name("")
        self._tmp.cleanup()

    def test_pianopalette_policy_sizes_and_colors(self) -> None:
        palette = PianoPalette(PAL_CHANNELS)
        self.assertEqual(palette.num_colors(), 16)
        self.assertTrue(palette.is_highlight())
        self.assertFalse(palette.is_background())
        self.assertFalse(palette.is_foreground())
        self.assertEqual(palette.color_name(15), "16")
        self.assertTrue(palette.color(0).isValid())
        scale = PianoPalette(PAL_SCALE)
        self.assertEqual(scale.num_colors(), 12)
        self.assertTrue(scale.is_background())
        self.assertEqual(scale.color_name(0), "C")

    def test_pianopalette_save_and_load(self) -> None:
        palette = PianoPalette(PAL_CHANNELS)
        palette.set_color(2, "Blue", "#123456")
        palette.save_colors()
        loaded = PianoPalette(PAL_CHANNELS)
        loaded.load_colors()
        self.assertEqual(loaded.color(2).name(), "#123456")
        self.assertNotEqual(loaded, PianoPalette(PAL_CHANNELS))

    def test_piano_keyboard_compatibility_api(self) -> None:
        keyboard = PianoKeybd()
        self.assertEqual(keyboard.num_keys(), 88)
        self.assertEqual(keyboard.base_octave(), 1)
        self.assertEqual(keyboard.start_key(), 9)
        self.assertEqual(keyboard.note_label(60), "C4")
        keyboard.set_label_octave(-1)
        self.assertEqual(keyboard.note_label(60), "C")
        keyboard.set_show_labels(3)
        self.assertEqual(len(keyboard.visible_note_labels()), 88)
        keyboard.set_transpose(2)
        received: list[tuple[int, int]] = []
        keyboard.notePressed.connect(lambda note, velocity: received.append((note, velocity)))
        keyboard.set_velocity(90)
        keyboard.handle_key_pressed(90)  # Z key
        self.assertEqual(received, [(26, 90)])

    def test_settings_factory_uses_ini_file(self) -> None:
        self.assertEqual(SettingsFactory.file_name(), str(self.settings_path))
        self.assertEqual(SettingsFactory.format(), QSettings.Format.IniFormat)
        settings = SettingsFactory().getQSettings()
        settings.setValue("Test/value", 42)
        settings.sync()
        self.assertTrue(self.settings_path.exists())

    def test_fluid_dialog_round_trip(self) -> None:
        dialog = FluidSettingsDialog()
        dialog.gain.setValue(2.5)
        dialog.polyphony.setValue(512)
        dialog.soundFont.setText("/tmp/test.sf2")
        dialog.writeSettings()
        restored = FluidSettingsDialog()
        self.assertEqual(restored.gain.value(), 2.5)
        self.assertEqual(restored.polyphony.value(), 512)
        self.assertEqual(restored.soundFont.text(), "/tmp/test.sf2")

    def test_sonivox_dialog_round_trip(self) -> None:
        dialog = SonivoxSettingsDialog()
        dialog.spnTime.setValue(80)
        dialog.dial_Reverb.setValue(1234)
        dialog.writeSettings()
        restored = SonivoxSettingsDialog()
        self.assertEqual(restored.spnTime.value(), 80)
        self.assertEqual(restored.dial_Reverb.value(), 1234)

    def test_configuration_helpers(self) -> None:
        self.assertTrue(input_driver_is_configurable("Network"))
        self.assertTrue(output_driver_is_configurable("FluidSynth"))
        self.assertTrue(output_driver_is_configurable("SonivoxEAS"))
        self.assertFalse(input_driver_is_configurable("ALSA"))
        self.assertTrue(library_version())
        change_sound_font("FluidSynth", "/tmp/sound.sf2")
        settings = SettingsFactory().get_qsettings()
        self.assertEqual(settings.value("FluidSynth/InstrumentsDefinition"), "/tmp/sound.sf2")


if __name__ == "__main__":
    unittest.main()
