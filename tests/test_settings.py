from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from dmidiplayer_py.settings import AppSettings


class AppSettingsTest(unittest.TestCase):
    def test_last_folder_is_saved_in_app_data_settings_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base_dir = Path(tmpdir, "appdata")
            folder = Path(tmpdir, "music")
            fallback = Path(tmpdir)
            folder.mkdir()

            settings = AppSettings(base_dir)
            settings.set_last_folder(folder)
            restored = AppSettings(base_dir)

            self.assertEqual(restored.last_folder(fallback), folder)
            self.assertTrue((base_dir / "settings.ini").exists())

    def test_missing_last_folder_falls_back(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base_dir = Path(tmpdir, "appdata")
            fallback = Path(tmpdir)

            settings = AppSettings(base_dir)

            self.assertEqual(settings.last_folder(fallback), fallback)

    def test_recent_files_are_saved_most_recent_first(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base_dir = Path(tmpdir, "appdata")
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            first.write_text("")
            second.write_text("")

            settings = AppSettings(base_dir)
            settings.add_recent_file(first)
            settings.add_recent_file(second)
            settings.add_recent_file(first)
            restored = AppSettings(base_dir)

            self.assertEqual(restored.recent_files(), [first, second])

    def test_recent_files_keep_last_ten_entries(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base_dir = Path(tmpdir, "appdata")
            files = []
            for index in range(12):
                path = Path(tmpdir, f"song-{index}.mid")
                path.write_text("")
                files.append(path)

            settings = AppSettings(base_dir)
            for path in files:
                settings.add_recent_file(path)
            restored = AppSettings(base_dir)

            self.assertEqual(restored.recent_files(), list(reversed(files[-10:])))

    def test_clear_recent_files_removes_saved_entries(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base_dir = Path(tmpdir, "appdata")
            path = Path(tmpdir, "song.mid")
            path.write_text("")

            settings = AppSettings(base_dir)
            settings.add_recent_file(path)
            settings.clear_recent_files()
            restored = AppSettings(base_dir)

            self.assertEqual(restored.recent_files(), [])

    def test_window_geometry_is_saved(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base_dir = Path(tmpdir, "appdata")

            settings = AppSettings(base_dir)
            settings.set_window_geometry(10, 20, 900, 520)
            restored = AppSettings(base_dir)

            self.assertEqual(restored.window_geometry(), (10, 20, 900, 520))

    def test_invalid_window_geometry_is_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base_dir = Path(tmpdir, "appdata")

            settings = AppSettings(base_dir)
            settings.set_window_geometry(10, 20, 0, 520)
            restored = AppSettings(base_dir)

            self.assertIsNone(restored.window_geometry())

    def test_explicit_settings_path_is_used(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            settings_path = Path(tmpdir, "portable", "dmidiplayer-py.conf")

            settings = AppSettings(settings_path=settings_path)
            settings.set_window_geometry(10, 20, 900, 520)

            self.assertEqual(settings.path, settings_path)
            self.assertTrue(settings_path.exists())
            restored = AppSettings(settings_path=settings_path)
            self.assertEqual(restored.window_geometry(), (10, 20, 900, 520))

    def test_main_splitter_sizes_are_saved(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base_dir = Path(tmpdir, "appdata")

            settings = AppSettings(base_dir)
            settings.set_main_splitter_sizes([430, 535])
            restored = AppSettings(base_dir)

            self.assertEqual(restored.main_splitter_sizes(), [430, 535])

    def test_invalid_main_splitter_sizes_are_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base_dir = Path(tmpdir, "appdata")

            settings = AppSettings(base_dir)
            settings.set_main_splitter_sizes([430])
            restored = AppSettings(base_dir)

            self.assertEqual(restored.main_splitter_sizes(), [])

    def test_dialog_geometry_is_saved(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base_dir = Path(tmpdir, "appdata")

            settings = AppSettings(base_dir)
            settings.set_dialog_geometry("channels", 30, 40, 720, 360)
            restored = AppSettings(base_dir)

            self.assertEqual(restored.dialog_geometry("channels"), (30, 40, 720, 360))

    def test_invalid_dialog_geometry_is_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base_dir = Path(tmpdir, "appdata")

            settings = AppSettings(base_dir)
            settings.set_dialog_geometry("channels", 30, 40, 0, 360)
            restored = AppSettings(base_dir)

            self.assertIsNone(restored.dialog_geometry("channels"))

    def test_percussion_channel_defaults_to_general_midi_channel_10(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            settings = AppSettings(Path(tmpdir, "appdata"))

            self.assertEqual(settings.percussion_channel(), 10)

    def test_percussion_channel_is_saved_and_clamped(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base_dir = Path(tmpdir, "appdata")

            settings = AppSettings(base_dir)
            settings.set_percussion_channel(2)
            self.assertEqual(AppSettings(base_dir).percussion_channel(), 2)

            settings.set_percussion_channel(30)
            self.assertEqual(AppSettings(base_dir).percussion_channel(), 16)

            settings.set_percussion_channel(0)
            self.assertEqual(AppSettings(base_dir).percussion_channel(), 1)

    def test_playlist_path_is_saved(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base_dir = Path(tmpdir, "appdata")
            playlist = Path(tmpdir, "setlist.lst")
            playlist.write_text("")

            settings = AppSettings(base_dir)
            settings.set_playlist_path(playlist)

            self.assertEqual(AppSettings(base_dir).playlist_path(), playlist)

    def test_empty_playlist_path_clears_saved_value(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base_dir = Path(tmpdir, "appdata")
            playlist = Path(tmpdir, "setlist.lst")
            playlist.write_text("")

            settings = AppSettings(base_dir)
            settings.set_playlist_path(playlist)
            settings.set_playlist_path("")

            self.assertIsNone(AppSettings(base_dir).playlist_path())

    def test_midi_destination_is_saved(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base_dir = Path(tmpdir, "appdata")

            settings = AppSettings(base_dir)
            settings.set_midi_destination("128:0 QSynth: MIDI")
            restored = AppSettings(base_dir)

            self.assertEqual(restored.midi_destination(), "128:0 QSynth: MIDI")

    def test_empty_midi_destination_clears_saved_value(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base_dir = Path(tmpdir, "appdata")

            settings = AppSettings(base_dir)
            settings.set_midi_destination("128:0 QSynth: MIDI")
            settings.set_midi_destination("")
            restored = AppSettings(base_dir)

            self.assertEqual(restored.midi_destination(), "")

    def test_playback_preferences_are_saved(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base_dir = Path(tmpdir, "appdata")

            settings = AppSettings(base_dir)
            self.assertTrue(settings.auto_play_on_load())
            self.assertTrue(settings.playlist_auto_advance())
            self.assertTrue(settings.auto_song_settings())
            self.assertEqual(settings.qt_style(), "system")
            self.assertFalse(settings.force_dark_mode())
            self.assertFalse(settings.use_internal_icon_theme())
            self.assertEqual(settings.toolbar_button_style(), "follow_style")
            self.assertEqual(settings.toolbar_actions(), list(AppSettings.DEFAULT_TOOLBAR_ACTIONS))

            settings.set_auto_play_on_load(True)
            settings.set_playlist_auto_advance(False)
            settings.set_auto_song_settings(True)
            settings.set_force_dark_mode(True)
            settings.set_use_internal_icon_theme(True)
            settings.set_toolbar_button_style("text_under")
            settings.set_toolbar_actions(["play_action", "stop_action", "open_action"])
            settings.set_qt_style("Fusion")
            restored = AppSettings(base_dir)

            self.assertTrue(restored.auto_play_on_load())
            self.assertFalse(restored.playlist_auto_advance())
            self.assertTrue(restored.auto_song_settings())
            self.assertTrue(restored.force_dark_mode())
            self.assertTrue(restored.use_internal_icon_theme())
            self.assertEqual(restored.toolbar_button_style(), "text_under")
            self.assertEqual(restored.toolbar_actions(), ["play_action", "stop_action", "open_action"])
            self.assertEqual(restored.qt_style(), "Fusion")

    def test_general_preferences_are_saved_and_clamped(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base_dir = Path(tmpdir, "appdata")

            settings = AppSettings(base_dir)
            self.assertEqual(settings.solo_volume_reduction(), 50)
            self.assertFalse(settings.midi_reset_before_playback())

            settings.set_solo_volume_reduction(80)
            settings.set_midi_reset_before_playback(True)
            restored = AppSettings(base_dir)

            self.assertEqual(restored.solo_volume_reduction(), 80)
            self.assertTrue(restored.midi_reset_before_playback())

            settings.set_solo_volume_reduction(120)
            self.assertEqual(AppSettings(base_dir).solo_volume_reduction(), 100)

            settings.set_solo_volume_reduction(-10)
            self.assertEqual(AppSettings(base_dir).solo_volume_reduction(), 0)

    def test_pianola_preferences_are_saved_and_validated(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base_dir = Path(tmpdir, "appdata")

            settings = AppSettings(base_dir)
            self.assertEqual(settings.pianola_color_mode(), "blue")
            self.assertEqual(settings.pianola_single_color(), "#1d4ed8")
            self.assertTrue(settings.pianola_velocity_tinting())
            self.assertEqual(settings.pianola_note_label_mode(), "never")
            self.assertEqual(settings.pianola_octave_designation(), "scientific")
            self.assertEqual(settings.pianola_note_font_family(), "Sans Serif")
            self.assertEqual(settings.pianola_note_font_size(), 8)

            settings.set_pianola_color_mode("channel")
            settings.set_pianola_single_color("#16a34a")
            settings.set_pianola_velocity_tinting(False)
            settings.set_pianola_note_label_mode("always")
            settings.set_pianola_octave_designation("yamaha")
            settings.set_pianola_note_font_family("Monospace")
            settings.set_pianola_note_font_size(11)
            restored = AppSettings(base_dir)

            self.assertEqual(restored.pianola_color_mode(), "channel")
            self.assertEqual(restored.pianola_single_color(), "#16a34a")
            self.assertFalse(restored.pianola_velocity_tinting())
            self.assertEqual(restored.pianola_note_label_mode(), "always")
            self.assertEqual(restored.pianola_octave_designation(), "yamaha")
            self.assertEqual(restored.pianola_note_font_family(), "Monospace")
            self.assertEqual(restored.pianola_note_font_size(), 11)

            settings.set_pianola_color_mode("bogus")
            settings.set_pianola_note_label_mode("bogus")
            settings.set_pianola_octave_designation("bogus")
            settings.set_pianola_note_font_size(40)

            restored = AppSettings(base_dir)
            self.assertEqual(restored.pianola_color_mode(), "blue")
            self.assertEqual(restored.pianola_note_label_mode(), "never")
            self.assertEqual(restored.pianola_octave_designation(), "scientific")
            self.assertEqual(restored.pianola_note_font_size(), 24)

    def test_lyrics_preferences_are_saved_and_clamped(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base_dir = Path(tmpdir, "appdata")

            settings = AppSettings(base_dir)
            self.assertEqual(settings.lyrics_font_family(), "Sans Serif")
            self.assertEqual(settings.lyrics_font_size(), 36)
            self.assertEqual(settings.lyrics_future_color(), "#2563eb")
            self.assertEqual(settings.lyrics_past_color(), "#6b7280")

            settings.set_lyrics_font_family("Monospace")
            settings.set_lyrics_font_size(18)
            settings.set_lyrics_future_color("#16a34a")
            settings.set_lyrics_past_color("#9ca3af")
            restored = AppSettings(base_dir)

            self.assertEqual(restored.lyrics_font_family(), "Monospace")
            self.assertEqual(restored.lyrics_font_size(), 18)
            self.assertEqual(restored.lyrics_future_color(), "#16a34a")
            self.assertEqual(restored.lyrics_past_color(), "#9ca3af")

            settings.set_lyrics_font_size(80)
            self.assertEqual(AppSettings(base_dir).lyrics_font_size(), 48)

            settings.set_lyrics_font_size(1)
            self.assertEqual(AppSettings(base_dir).lyrics_font_size(), 6)

    def test_unwritable_app_data_falls_back_to_temp(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            blocking_file = Path(tmpdir, "not-a-directory")
            blocking_file.write_text("")

            settings = AppSettings(blocking_file)

            self.assertNotEqual(settings.base_dir, blocking_file)
            self.assertTrue(settings.path.exists() or settings.base_dir.exists())


if __name__ == "__main__":
    unittest.main()
