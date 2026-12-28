from __future__ import annotations

import os
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from unittest.mock import MagicMock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtGui import QFont, QPalette
from PyQt6.QtGui import QKeyEvent, QTextCursor
from PyQt6.QtWidgets import QApplication
from PyQt6.QtWidgets import QCheckBox
from PyQt6.QtWidgets import QComboBox
from PyQt6.QtWidgets import QDialog
from PyQt6.QtWidgets import QLabel
from PyQt6.QtWidgets import QLineEdit
from PyQt6.QtWidgets import QProgressBar
from PyQt6.QtWidgets import QPushButton
from PyQt6.QtWidgets import QSlider
from PyQt6.QtWidgets import QToolButton
from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import QModelIndex, Qt
from PyQt6.QtWidgets import QAbstractItemView

from drumstick_py import MidiConnection, MidiEvent, PianoKeyboard, uchardet_available
from dmidiplayer_py.app import (
    MainWindow,
    PreferencesDialog,
    ToolbarCustomizationDialog,
    main,
    available_qt_styles,
    portable_settings_path,
)
from tests.test_sequence_player import OutputStub, chunk, varlen, write_simple_midi

LYRICS_DIR = Path(__file__).resolve().parents[1] / "MIDI-Karaoke" / "with-lyrics"


def find_karaoke(*needles: str) -> Path | None:
    if not LYRICS_DIR.is_dir():
        return None
    for candidate in sorted(LYRICS_DIR.glob("*.mid")):
        folded = candidate.stem.casefold()
        if all(needle.casefold() in folded for needle in needles):
            return candidate
    return None


AL_LYRICS = find_karaoke("estar", "ante", "ti")
ABRE_LYRICS = find_karaoke("abre", "mis", "ojos")


def smf_data(midi_format: int, division: int, tracks: list[bytes]) -> bytes:
    header = chunk(b"MThd", struct.pack(">HHH", midi_format, len(tracks), division))
    return header + b"".join(chunk(b"MTrk", track) for track in tracks)


class FakeBackendManager:
    def __init__(self, parent: object | None = None) -> None:
        self.output = OutputStub()
        self.output.name = "Dummy output"

    def create_output(self, driver: str = "dummy", connection: str | None = None) -> OutputStub:
        return self.output


class FakeSettings:
    DEFAULT_PERCUSSION_CHANNEL = 10
    DEFAULT_AUTO_PLAY_ON_LOAD = True
    DEFAULT_PLAYLIST_AUTO_ADVANCE = True
    DEFAULT_AUTO_SONG_SETTINGS = True
    DEFAULT_QT_STYLE = "system"
    DEFAULT_FORCE_DARK_MODE = False
    DEFAULT_USE_INTERNAL_ICON_THEME = False
    DEFAULT_TOOLBAR_BUTTON_STYLE = "follow_style"
    DEFAULT_TOOLBAR_ACTIONS = (
        "open_action",
        "previous_action",
        "play_action",
        "pause_action",
        "stop_action",
        "next_action",
    )
    DEFAULT_SOLO_VOLUME_REDUCTION = 50
    DEFAULT_MIDI_RESET_BEFORE_PLAYBACK = False
    DEFAULT_LYRICS_FONT_FAMILY = "Sans Serif"
    DEFAULT_LYRICS_FONT_SIZE = 36
    DEFAULT_LYRICS_FUTURE_COLOR = "#2563eb"
    DEFAULT_LYRICS_PAST_COLOR = "#6b7280"
    DEFAULT_PIANOLA_COLOR_MODE = "blue"
    DEFAULT_PIANOLA_SINGLE_COLOR = "#1d4ed8"
    DEFAULT_PIANOLA_VELOCITY_TINTING = True
    DEFAULT_PIANOLA_NOTE_LABEL_MODE = "never"
    DEFAULT_PIANOLA_NOTE_FONT_FAMILY = "Sans Serif"
    DEFAULT_PIANOLA_NOTE_FONT_SIZE = 8
    DEFAULT_PIANOLA_OCTAVE_DESIGNATION = "scientific"
    midi_destination_value = ""
    midi_driver_value = "alsa"
    percussion_channel_value = 10
    auto_play_on_load_value = False
    playlist_auto_advance_value = True
    auto_song_settings_value = False
    qt_style_value = "system"
    force_dark_mode_value = False
    use_internal_icon_theme_value = False
    toolbar_button_style_value = "follow_style"
    toolbar_actions_value = list(DEFAULT_TOOLBAR_ACTIONS)
    solo_volume_reduction_value = 50
    midi_reset_before_playback_value = False
    lyrics_font_family_value = "Sans Serif"
    lyrics_font_size_value = 36
    lyrics_future_color_value = "#2563eb"
    lyrics_past_color_value = "#6b7280"
    pianola_color_mode_value = "blue"
    pianola_single_color_value = "#1d4ed8"
    pianola_velocity_tinting_value = True
    pianola_note_label_mode_value = "never"
    pianola_note_font_family_value = "Sans Serif"
    pianola_note_font_size_value = 8
    pianola_octave_designation_value = "scientific"
    playlist_path_value: Path | None = None
    window_geometry_value: tuple[int, int, int, int] | None = None
    main_splitter_sizes_value: list[int] = []
    dialog_geometry_values: dict[str, tuple[int, int, int, int]] = {}

    def __init__(self) -> None:
        self.folder: Path | None = None
        self.saved_midi_destination = ""
        self.recent: list[Path] = []
        self.saved_window_geometry: tuple[int, int, int, int] | None = None
        self.saved_main_splitter_sizes: list[int] = []
        self.saved_dialog_geometry: dict[str, tuple[int, int, int, int]] = {}

    def last_folder(self, fallback: Path) -> Path:
        return self.folder or fallback

    def set_last_folder(self, folder: str | Path) -> None:
        self.folder = Path(folder)

    def midi_destination(self) -> str:
        return self.midi_destination_value

    def set_midi_destination(self, destination: str) -> None:
        self.saved_midi_destination = destination
        type(self).midi_destination_value = destination

    def midi_driver(self) -> str:
        return self.midi_driver_value

    def set_midi_driver(self, driver: str) -> None:
        type(self).midi_driver_value = driver or "alsa"

    def recent_files(self) -> list[Path]:
        return list(self.recent)

    def add_recent_file(self, file_name: str | Path) -> None:
        path = Path(file_name)
        self.recent = [item for item in self.recent if item != path]
        self.recent.insert(0, path)

    def clear_recent_files(self) -> None:
        self.recent.clear()

    def window_geometry(self) -> tuple[int, int, int, int] | None:
        return type(self).window_geometry_value

    def set_window_geometry(self, x: int, y: int, width: int, height: int) -> None:
        self.saved_window_geometry = (x, y, width, height)
        type(self).window_geometry_value = self.saved_window_geometry

    def main_splitter_sizes(self) -> list[int]:
        return list(type(self).main_splitter_sizes_value)

    def set_main_splitter_sizes(self, sizes: list[int]) -> None:
        self.saved_main_splitter_sizes = list(sizes)
        type(self).main_splitter_sizes_value = list(sizes)

    def dialog_geometry(self, name: str) -> tuple[int, int, int, int] | None:
        return type(self).dialog_geometry_values.get(name)

    def set_dialog_geometry(self, name: str, x: int, y: int, width: int, height: int) -> None:
        geometry = (x, y, width, height)
        self.saved_dialog_geometry[name] = geometry
        type(self).dialog_geometry_values[name] = geometry

    def percussion_channel(self) -> int:
        return type(self).percussion_channel_value

    def set_percussion_channel(self, channel: int) -> None:
        type(self).percussion_channel_value = channel

    def auto_play_on_load(self) -> bool:
        return type(self).auto_play_on_load_value

    def set_auto_play_on_load(self, enabled: bool) -> None:
        type(self).auto_play_on_load_value = enabled

    def playlist_auto_advance(self) -> bool:
        return type(self).playlist_auto_advance_value

    def set_playlist_auto_advance(self, enabled: bool) -> None:
        type(self).playlist_auto_advance_value = enabled

    def auto_song_settings(self) -> bool:
        return type(self).auto_song_settings_value

    def set_auto_song_settings(self, enabled: bool) -> None:
        type(self).auto_song_settings_value = enabled

    def qt_style(self) -> str:
        return type(self).qt_style_value

    def set_qt_style(self, style_name: str) -> None:
        type(self).qt_style_value = style_name

    def force_dark_mode(self) -> bool:
        return type(self).force_dark_mode_value

    def set_force_dark_mode(self, enabled: bool) -> None:
        type(self).force_dark_mode_value = enabled

    def use_internal_icon_theme(self) -> bool:
        return type(self).use_internal_icon_theme_value

    def set_use_internal_icon_theme(self, enabled: bool) -> None:
        type(self).use_internal_icon_theme_value = enabled

    def toolbar_button_style(self) -> str:
        return type(self).toolbar_button_style_value

    def set_toolbar_button_style(self, style_name: str) -> None:
        type(self).toolbar_button_style_value = style_name

    def toolbar_actions(self) -> list[str]:
        return list(type(self).toolbar_actions_value)

    def set_toolbar_actions(self, action_ids: list[str]) -> None:
        type(self).toolbar_actions_value = list(action_ids)

    def solo_volume_reduction(self) -> int:
        return type(self).solo_volume_reduction_value

    def set_solo_volume_reduction(self, value: int) -> None:
        type(self).solo_volume_reduction_value = value

    def midi_reset_before_playback(self) -> bool:
        return type(self).midi_reset_before_playback_value

    def set_midi_reset_before_playback(self, enabled: bool) -> None:
        type(self).midi_reset_before_playback_value = enabled

    def lyrics_font_family(self) -> str:
        return type(self).lyrics_font_family_value

    def set_lyrics_font_family(self, family: str) -> None:
        type(self).lyrics_font_family_value = family

    def lyrics_font_size(self) -> int:
        return type(self).lyrics_font_size_value

    def set_lyrics_font_size(self, size: int) -> None:
        type(self).lyrics_font_size_value = size

    def lyrics_future_color(self) -> str:
        return type(self).lyrics_future_color_value

    def set_lyrics_future_color(self, color: str) -> None:
        type(self).lyrics_future_color_value = color

    def lyrics_past_color(self) -> str:
        return type(self).lyrics_past_color_value

    def set_lyrics_past_color(self, color: str) -> None:
        type(self).lyrics_past_color_value = color

    def pianola_color_mode(self) -> str:
        return type(self).pianola_color_mode_value

    def set_pianola_color_mode(self, mode: str) -> None:
        type(self).pianola_color_mode_value = mode

    def pianola_single_color(self) -> str:
        return type(self).pianola_single_color_value

    def set_pianola_single_color(self, color: str) -> None:
        type(self).pianola_single_color_value = color

    def pianola_velocity_tinting(self) -> bool:
        return type(self).pianola_velocity_tinting_value

    def set_pianola_velocity_tinting(self, enabled: bool) -> None:
        type(self).pianola_velocity_tinting_value = enabled

    def pianola_note_label_mode(self) -> str:
        return type(self).pianola_note_label_mode_value

    def set_pianola_note_label_mode(self, mode: str) -> None:
        type(self).pianola_note_label_mode_value = mode

    def pianola_note_font_family(self) -> str:
        return type(self).pianola_note_font_family_value

    def set_pianola_note_font_family(self, family: str) -> None:
        type(self).pianola_note_font_family_value = family

    def pianola_note_font_size(self) -> int:
        return type(self).pianola_note_font_size_value

    def set_pianola_note_font_size(self, size: int) -> None:
        type(self).pianola_note_font_size_value = size

    def pianola_octave_designation(self) -> str:
        return type(self).pianola_octave_designation_value

    def set_pianola_octave_designation(self, mode: str) -> None:
        type(self).pianola_octave_designation_value = mode

    def playlist_path(self) -> Path | None:
        return type(self).playlist_path_value

    def set_playlist_path(self, playlist_path: str | Path) -> None:
        type(self).playlist_path_value = Path(playlist_path) if playlist_path else None


class FakeAlsaOutput(OutputStub):
    def __init__(self) -> None:
        super().__init__()
        self.name = "Fake ALSA"
        self.close_count = 0
        self.connected: list[MidiConnection] = []
        self.available_connections = [
            MidiConnection(driver="alsa", name="128:0 QSynth: MIDI", client=128, port=0),
            MidiConnection(driver="alsa", name="129:0 Hardware Synth: MIDI", client=129, port=0),
        ]

    def connections(self) -> list[MidiConnection]:
        return self.available_connections

    def connect_to(self, connection: MidiConnection) -> None:
        if isinstance(connection, str):
            matches = [candidate for candidate in self.available_connections if candidate.matches(connection)]
            if matches:
                connection = matches[0]
        if connection not in self.connected:
            self.connected.append(connection)

    def connected_connections(self) -> list[MidiConnection]:
        return list(self.connected)

    def disconnect_all(self) -> None:
        self.connected.clear()

    def close(self) -> None:
        self.close_count += 1


class FakeAlsaBackendManager:
    output = FakeAlsaOutput()
    last_driver: str | None = None
    last_connection: str | None = None

    def __init__(self, parent: object | None = None) -> None:
        type(self).output = FakeAlsaOutput()

    def create_output(self, driver: str = "dummy", connection: str | None = None) -> FakeAlsaOutput:
        type(self).last_driver = driver
        type(self).last_connection = connection
        if connection:
            self.output.connect_to(connection)
        return self.output

    def connections(self, driver: str = "alsa") -> list[MidiConnection]:
        return self.output.connections() if driver == "alsa" else []


def write_two_bar_midi(path: Path) -> None:
    header = chunk(b"MThd", b"\x00\x00\x00\x01\x01\xe0")
    track = b"".join(
        [
            varlen(0),
            b"\xff\x58\x04\x04\x02\x18\x08",
            varlen(0),
            bytes([0x90, 60, 100]),
            varlen(1920),
            bytes([0x80, 60, 0]),
            varlen(1920),
            b"\xff\x2f\x00",
        ]
    )
    path.write_bytes(header + chunk(b"MTrk", track))


def write_multichannel_midi(path: Path) -> None:
    header = chunk(b"MThd", b"\x00\x00\x00\x01\x01\xe0")
    track = b"".join(
        [
            varlen(0),
            b"\xff\x51\x03\x07\xa1\x20",
            varlen(0),
            bytes([0xC0, 10]),
            varlen(0),
            bytes([0xC1, 20]),
            varlen(0),
            bytes([0x90, 60, 100]),
            varlen(0),
            bytes([0x91, 64, 80]),
            varlen(480),
            bytes([0x80, 60, 0]),
            varlen(0),
            bytes([0x81, 64, 0]),
            varlen(0),
            b"\xff\x2f\x00",
        ]
    )
    path.write_bytes(header + chunk(b"MTrk", track))


def write_text_midi(path: Path) -> None:
    header = chunk(b"MThd", b"\x00\x00\x00\x01\x01\xe0")
    track = b"".join(
        [
            varlen(0),
            b"\xff\x01\x05Hello",
            varlen(0),
            b"\xff\x05\x06Sing!\n",
            varlen(0),
            b"\xff\x06\x05Verse",
            varlen(0),
            b"\xff\x07\x03Cue",
            varlen(0),
            b"\xff\x2f\x00",
        ]
    )
    path.write_bytes(header + chunk(b"MTrk", track))


def write_multitrack_text_midi(path: Path) -> None:
    header = chunk(b"MThd", b"\x00\x00\x00\x01\x01\xe0").replace(b"\x00\x01", b"\x00\x02", 1)
    track_one = b"".join(
        [
            varlen(0),
            b"\xff\x01\x05Intro",
            varlen(0),
            b"\xff\x06\x05Start",
            varlen(0),
            b"\xff\x2f\x00",
        ]
    )
    track_two = b"".join(
        [
            varlen(0),
            b"\xff\x05\x05Line1",
            varlen(120),
            b"\xff\x05\x05Line2",
            varlen(120),
            b"\xff\x07\x04Solo",
            varlen(0),
            b"\xff\x2f\x00",
        ]
    )
    path.write_bytes(header + chunk(b"MTrk", track_one) + chunk(b"MTrk", track_two))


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


def write_wrk_stub(path: Path) -> None:
    path.write_bytes(b"CAKEWALK\x00\x01\x02" + bytes([10]) + struct.pack("<I", 2) + struct.pack("<H", 120) + b"\xff")


def write_timed_lyrics_midi(path: Path) -> None:
    header = chunk(b"MThd", b"\x00\x00\x00\x01\x01\xe0")
    track = b"".join(
        [
            varlen(0),
            b"\xff\x05\x05Line1",
            varlen(120),
            b"\xff\x05\x05Line2",
            varlen(120),
            b"\xff\x05\x05Line3",
            varlen(0),
            b"\xff\x2f\x00",
        ]
    )
    path.write_bytes(header + chunk(b"MTrk", track))


def write_many_track_midi(path: Path, total_tracks: int, midi_track_indexes: list[int]) -> None:
    header = chunk(b"MThd", struct.pack(">HHH", 1, total_tracks, 480))
    tracks: list[bytes] = []
    for track_index in range(total_tracks):
        track_name = f"Part {track_index + 1}".encode("ascii")
        if track_index in midi_track_indexes:
            channel = track_index % 16
            payload = b"".join(
                [
                    varlen(0),
                    b"\xff\x03" + varlen(len(track_name)) + track_name,
                    varlen(0),
                    bytes([0x90 | channel, 60 + (track_index % 12), 100]),
                    varlen(120),
                    bytes([0x80 | channel, 60 + (track_index % 12), 0]),
                    varlen(0),
                    b"\xff\x2f\x00",
                ]
            )
        else:
            payload = b"".join([varlen(0), b"\xff\x03" + varlen(len(track_name)) + track_name, varlen(0), b"\xff\x2f\x00"])
        tracks.append(chunk(b"MTrk", payload))
    path.write_bytes(header + b"".join(tracks))


def write_track_range_midi(path: Path) -> None:
    header = chunk(b"MThd", struct.pack(">HHH", 1, 2, 480))
    track_one = b"".join(
        [
            varlen(0),
            b"\xff\x03\x06Piano1",
            varlen(0),
            bytes([0x90, 48, 100]),
            varlen(120),
            bytes([0x80, 48, 0]),
            varlen(0),
            bytes([0x90, 60, 100]),
            varlen(120),
            bytes([0x80, 60, 0]),
            varlen(0),
            b"\xff\x2f\x00",
        ]
    )
    track_two = b"".join(
        [
            varlen(0),
            b"\xff\x03\x06Piano2",
            varlen(0),
            bytes([0x91, 72, 100]),
            varlen(120),
            bytes([0x81, 72, 0]),
            varlen(0),
            bytes([0x91, 84, 100]),
            varlen(120),
            bytes([0x81, 84, 0]),
            varlen(0),
            b"\xff\x2f\x00",
        ]
    )
    path.write_bytes(header + chunk(b"MTrk", track_one) + chunk(b"MTrk", track_two))


def write_named_instrument_midi(path: Path) -> None:
    header = chunk(b"MThd", struct.pack(">HHH", 1, 2, 480))
    track_one = b"".join(
        [
            varlen(0),
            b"\xff\x03\x05Piano",
            varlen(0),
            b"\xff\x04\x0bGrand Piano",
            varlen(0),
            bytes([0x90, 60, 100]),
            varlen(120),
            bytes([0x80, 60, 0]),
            varlen(0),
            b"\xff\x2f\x00",
        ]
    )
    track_two = b"".join(
        [
            varlen(0),
            b"\xff\x04\x06Violin",
            varlen(0),
            bytes([0x91, 67, 100]),
            varlen(120),
            bytes([0x81, 67, 0]),
            varlen(0),
            b"\xff\x2f\x00",
        ]
    )
    path.write_bytes(header + chunk(b"MTrk", track_one) + chunk(b"MTrk", track_two))


def write_cp1252_named_instrument_midi(path: Path) -> None:
    header = chunk(b"MThd", struct.pack(">HHH", 0, 1, 480))
    track = b"".join(
        [
            varlen(0),
            b"\xff\x03\x07Piano \x80",
            varlen(0),
            bytes([0x90, 60, 100]),
            varlen(120),
            bytes([0x80, 60, 0]),
            varlen(0),
            b"\xff\x2f\x00",
        ]
    )
    path.write_bytes(header + chunk(b"MTrk", track))


def write_program_only_label_midi(path: Path) -> None:
    header = chunk(b"MThd", struct.pack(">HHH", 1, 2, 480))
    track_one = b"".join(
        [
            varlen(0),
            bytes([0xC0, 40]),
            varlen(0),
            bytes([0x90, 60, 100]),
            varlen(120),
            bytes([0x80, 60, 0]),
            varlen(0),
            b"\xff\x2f\x00",
        ]
    )
    track_two = b"".join(
        [
            varlen(0),
            bytes([0x99, 35, 100]),
            varlen(120),
            bytes([0x89, 35, 0]),
            varlen(0),
            b"\xff\x2f\x00",
        ]
    )
    path.write_bytes(header + chunk(b"MTrk", track_one) + chunk(b"MTrk", track_two))


def write_bank_select_label_midi(path: Path) -> None:
    header = chunk(b"MThd", struct.pack(">HHH", 0, 1, 480))
    track = b"".join(
        [
            varlen(0),
            bytes([0xB0, 0, 16]),
            varlen(0),
            bytes([0xB0, 32, 3]),
            varlen(0),
            bytes([0xC0, 40]),
            varlen(0),
            bytes([0x90, 60, 100]),
            varlen(120),
            bytes([0x80, 60, 0]),
            varlen(0),
            b"\xff\x2f\x00",
        ]
    )
    path.write_bytes(header + chunk(b"MTrk", track))


def riff_chunk(name: bytes, payload: bytes) -> bytes:
    padding = b"\x00" if len(payload) % 2 else b""
    return name + struct.pack("<I", len(payload)) + payload + padding


def rmid_data(smf_payload: bytes, extra_chunks: list[bytes] | None = None) -> bytes:
    chunks = [riff_chunk(b"data", smf_payload)]
    if extra_chunks is not None:
        chunks.extend(extra_chunks)
    payload = b"RMID" + b"".join(chunks)
    return b"RIFF" + struct.pack("<I", len(payload)) + payload


def write_rmid_info_midi(path: Path) -> None:
    smf_payload = smf_data(
        0,
        480,
        [
            b"".join(
                [
                    varlen(0),
                    b"\xff\x03\x04RIFF",
                    varlen(0),
                    b"\xff\x2f\x00",
                ]
            )
        ],
    )
    info_payload = b"".join(
        [
            riff_chunk(b"IART", b"OpenAI Band\x00"),
            riff_chunk(b"ISFT", b"dmidiplayer\x00"),
        ]
    )
    path.write_bytes(rmid_data(smf_payload, [riff_chunk(b"LIST", b"INFO" + info_payload)]))


def write_rmid_info_title_midi(path: Path) -> None:
    smf_payload = smf_data(
        0,
        480,
        [
            b"".join(
                [
                    varlen(0),
                    bytes([0x90, 60, 100]),
                    varlen(120),
                    bytes([0x80, 60, 0]),
                    varlen(0),
                    b"\xff\x2f\x00",
                ]
            )
        ],
    )
    info_payload = b"".join(
        [
            riff_chunk(b"INAM", b"Info Title\x00"),
            riff_chunk(b"IART", b"OpenAI Band\x00"),
        ]
    )
    path.write_bytes(rmid_data(smf_payload, [riff_chunk(b"LIST", b"INFO" + info_payload)]))


def write_rmid_cp1252_info_midi(path: Path) -> None:
    smf_payload = smf_data(
        0,
        480,
        [
            b"".join(
                [
                    varlen(0),
                    bytes([0x90, 60, 100]),
                    varlen(120),
                    bytes([0x80, 60, 0]),
                    varlen(0),
                    b"\xff\x2f\x00",
                ]
            )
        ],
    )
    info_payload = b"".join(
        [
            riff_chunk(b"IART", b"Precio \x8010\x00"),
            riff_chunk(b"ISFT", b"dmidiplayer\x00"),
        ]
    )
    path.write_bytes(rmid_data(smf_payload, [riff_chunk(b"LIST", b"INFO" + info_payload)]))


def write_titled_midi(path: Path, title: str) -> None:
    header = chunk(b"MThd", struct.pack(">HHH", 0, 1, 480))
    title_bytes = title.encode("utf-8")
    track = b"".join(
        [
            varlen(0),
            b"\xff\x03",
            varlen(len(title_bytes)),
            title_bytes,
            varlen(0),
            bytes([0x90, 60, 100]),
            varlen(120),
            bytes([0x80, 60, 0]),
            varlen(0),
            b"\xff\x2f\x00",
        ]
    )
    path.write_bytes(header + chunk(b"MTrk", track))


class AppPlaylistTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self) -> None:
        FakeSettings.midi_destination_value = ""
        FakeSettings.percussion_channel_value = 10
        FakeSettings.auto_play_on_load_value = False
        FakeSettings.playlist_auto_advance_value = True
        FakeSettings.auto_song_settings_value = False
        FakeSettings.qt_style_value = "system"
        FakeSettings.force_dark_mode_value = False
        FakeSettings.use_internal_icon_theme_value = False
        FakeSettings.toolbar_button_style_value = "follow_style"
        FakeSettings.toolbar_actions_value = list(FakeSettings.DEFAULT_TOOLBAR_ACTIONS)
        FakeSettings.solo_volume_reduction_value = 50
        FakeSettings.midi_reset_before_playback_value = False
        FakeSettings.lyrics_font_family_value = "Sans Serif"
        FakeSettings.lyrics_font_size_value = 36
        FakeSettings.lyrics_future_color_value = "#2563eb"
        FakeSettings.lyrics_past_color_value = "#6b7280"
        FakeSettings.pianola_color_mode_value = "blue"
        FakeSettings.pianola_single_color_value = "#1d4ed8"
        FakeSettings.pianola_velocity_tinting_value = True
        FakeSettings.pianola_note_label_mode_value = "never"
        FakeSettings.pianola_note_font_family_value = "Sans Serif"
        FakeSettings.pianola_note_font_size_value = 8
        FakeSettings.pianola_octave_designation_value = "scientific"
        FakeSettings.playlist_path_value = None
        FakeSettings.window_geometry_value = None
        FakeSettings.main_splitter_sizes_value = []
        FakeSettings.dialog_geometry_values = {}
        FakeAlsaBackendManager.last_driver = None
        FakeAlsaBackendManager.last_connection = None

    def test_main_window_can_start_offscreen_without_alsa(self) -> None:
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])
            window.show()
            self.app.processEvents()

            self.assertTrue(window.isVisible())
            self.assertEqual(window.title_label.text(), "No file loaded")
            self.assertFalse(window.play_action.isEnabled())
            self.assertFalse(window.pause_action.isEnabled())
            self.assertTrue(window.stop_action.isEnabled())
            self.assertEqual(window.event_label.text(), "MIDI output: Dummy output")

    def test_player_controls_are_visible_by_default(self) -> None:
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])
            window.show()
            self.app.processEvents()

            self.assertFalse(window.rhythm_action.isChecked())
            self.assertTrue(window.rhythm_view.isHidden())
            self.assertTrue(window.file_summary_row.isHidden())
            self.assertTrue(window.time_label.isHidden())
            self.assertTrue(window.event_label.isHidden())
            self.assertFalse(window.title_label.isVisible())
            self.assertFalse(window.loop_check.isHidden())
            self.assertFalse(window.master_volume_slider.isHidden())
            self.assertFalse(window.now_playing_label.isHidden())
            self.assertFalse(window.advanced_playback_panel.isHidden())
            self.assertFalse(window.pitch_control.isHidden())
            self.assertFalse(window.percussion_channel_control.isHidden())
            self.assertFalse(window.tempo_control.isHidden())
            self.assertFalse(window.jump_bar.isHidden())
            self.assertFalse(window.loop_start.isHidden())
            self.assertFalse(window.loop_end.isHidden())
            self.assertFalse(hasattr(window, "more_controls_button"))

    def test_long_dynamic_labels_do_not_expand_the_window(self) -> None:
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])
            window.show()
            window.resize(900, 520)
            self.app.processEvents()
            before = (window.width(), window.height())

            window.now_playing_label.setText("A very long song title " * 1000)
            window.title_label.setText("Technical details " * 1000)
            window.event_label.setText("sysex " + "ab " * 5000)
            window.time_label.setText("00:00 / 99:99 - 999 BPM - Bar 999/999")
            self.app.processEvents()

            self.assertEqual((window.width(), window.height()), before)
            self.assertLess(window.minimumSizeHint().width(), 1000)

    def test_oversized_saved_window_is_clamped_to_the_screen(self) -> None:
        FakeSettings.window_geometry_value = (0, 0, 20000, 20000)
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])
            screen = QApplication.primaryScreen()
            assert screen is not None
            available = screen.availableGeometry()
            self.assertLessEqual(window.width(), available.width())
            self.assertLessEqual(window.height(), available.height())

    def test_player_controls_are_left_of_playlist_and_widths_persist(self) -> None:
        FakeSettings.main_splitter_sizes_value = [430, 535]
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])
            window.show()
            window.resize(990, 600)
            self.app.processEvents()

            self.assertIs(window.main_splitter.widget(0), window.player_panel)
            self.assertIs(window.main_splitter.widget(1), window.playlist_panel)
            sizes = window.main_splitter.sizes()
            self.assertGreater(sizes[0], 0)
            self.assertGreater(sizes[1], 0)

            window.main_splitter.setSizes([390, 600])
            self.app.processEvents()
            expected = window.main_splitter.sizes()
            window.close()
            self.assertEqual(FakeSettings.main_splitter_sizes_value, expected)

    def test_reset_window_size_restores_a_screen_safe_size(self) -> None:
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])
            window.resize(1600, 1000)
            self.app.processEvents()

            window.reset_window_size_action.trigger()
            self.app.processEvents()

            screen = QApplication.primaryScreen()
            assert screen is not None
            available = screen.availableGeometry()
            self.assertLessEqual(window.width(), available.width())
            self.assertLessEqual(window.height(), available.height())
            self.assertLessEqual(window.width(), 900)
            self.assertLessEqual(window.height(), 520)

    def test_portable_settings_path_defaults_to_launcher_directory(self) -> None:
        path = portable_settings_path(None, "/opt/dmidiplayer/dmidiplayer-py")

        self.assertEqual(path, Path("/opt/dmidiplayer/dmidiplayer-py.conf"))

    def test_portable_settings_path_uses_relative_filename_beside_launcher(self) -> None:
        path = portable_settings_path("portable.ini", "/opt/dmidiplayer/dmidiplayer-py")

        self.assertEqual(path, Path("/opt/dmidiplayer/portable.ini"))

    def test_next_and_previous_select_playlist_items(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            write_simple_midi(first)
            write_simple_midi(second)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([])
                window.add_file(str(first))
                window.add_file(str(second))
                window.load_file(str(first))

                window.next_file()
                self.assertEqual(window.playlist.currentRow(), 1)

                window.previous_file()
                self.assertEqual(window.playlist.currentRow(), 0)

    def test_time_label_updates_from_loaded_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "simple.mid")
            write_simple_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])

                self.assertEqual(window.time_label.text(), "00:00 / 00:00 - 120 BPM - Bar 1/1")
                window._update_position(480, 480)
                self.assertEqual(window.time_label.text(), "00:00 / 00:00 - 120 BPM - Bar 1/1")

    def test_transport_summary_panel_updates_with_controls(self) -> None:
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])

            self.assertEqual(window.transport_time_label.text(), "00:00")
            self.assertEqual(window.transport_summary_label.text(), "120 BPM")
            self.assertEqual(window.transport_volume_label.text(), "100%")
            self.assertEqual(window.transport_pitch_label.text(), "0")
            self.assertEqual(window.position_summary_label.text(), "1:1")
            self.assertEqual(window.master_volume_slider.value(), 100)
            self.assertFalse(window.findChild(QWidget, "playback_indicator_ready").property("active"))
            self.assertFalse(window.findChild(QWidget, "playback_indicator_playing").property("active"))
            self.assertFalse(window.findChild(QWidget, "playback_indicator_paused").property("active"))
            self.assertFalse(window.findChild(QWidget, "playback_indicator_stopped").property("active"))

            window.tempo_control.setValue(150)
            window.volume_control.setValue(80)
            window.pitch_control.setValue(-3)

            self.assertEqual(window.transport_summary_label.text(), "180 BPM")
            self.assertEqual(window.transport_volume_label.text(), "80%")
            self.assertEqual(window.transport_pitch_label.text(), "-3")
            self.assertEqual(window.master_volume_slider.value(), 80)

            window.master_volume_slider.setValue(55)
            self.assertEqual(window.volume_control.value(), 55)
            self.assertEqual(window.transport_volume_label.text(), "55%")

    def test_toolbar_and_loop_control_reuse_main_actions(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            write_simple_midi(first)
            write_simple_midi(second)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([])
                window.add_file(str(first))
                window.add_file(str(second))
                window.load_file(str(first))

                self.assertIn(window.next_action, window.playback_toolbar.actions())
                self.assertIn(window.previous_action, window.playback_toolbar.actions())

                window.next_action.trigger()
                self.assertEqual(window.playlist.currentRow(), 1)

                window.previous_action.trigger()
                self.assertEqual(window.playlist.currentRow(), 0)

                window.loop_check.setChecked(True)
                self.assertTrue(window.player.loop_enabled)

                window.loop_check.setChecked(False)
                self.assertFalse(window.player.loop_enabled)

    def test_rhythm_view_updates_with_bar_and_beat(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "simple.mid")
            write_simple_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])

                self.assertEqual(window.rhythm_view.summary_label.text(), "Rhythm: 4/4 - Bar 1 Beat 1 - 120 BPM")
                self.assertEqual(window.rhythm_view.beat_labels[0].text(), "1:X")
                self.assertEqual(window.rhythm_view.beat_labels[1].text(), "2:-")
                self.assertEqual(window.position_summary_label.text(), "1:1")

                window._update_position(480, 480)

                self.assertEqual(window.rhythm_view.summary_label.text(), "Rhythm: 4/4 - Bar 1 Beat 2 - 120 BPM")
                self.assertEqual(window.rhythm_view.beat_labels[0].text(), "1:-")
                self.assertEqual(window.rhythm_view.beat_labels[1].text(), "2:X")
                self.assertEqual(window.position_summary_label.text(), "1:2")

    def test_loop_controls_use_bar_numbers(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "two-bars.mid")
            write_two_bar_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])

                self.assertEqual(window.loop_start.minimum(), 1)
                self.assertEqual(window.loop_start.maximum(), 2)
                self.assertEqual(window.loop_end.value(), 2)
                self.assertEqual(window.jump_bar.maximum(), 2)

                window.loop_start.setValue(2)
                window.loop_end.setValue(2)

                self.assertEqual(window.player._loop_start_tick, 1920)
                self.assertEqual(window.player._loop_end_tick, 3840)

    def test_bar_navigation_seeks_to_neighboring_bar(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "two-bars.mid")
            write_two_bar_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])

                window.next_bar()
                self.assertEqual(window.player._position, 1920)

                window.previous_bar()
                self.assertEqual(window.player._position, 0)

    def test_jump_to_bar_seeks_to_requested_bar(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "two-bars.mid")
            write_two_bar_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])

                window.jump_bar.setValue(2)
                window.jump_to_bar()

                self.assertEqual(window.player._position, 1920)

    def test_open_paths_adds_supported_files_and_loads_first(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.kar")
            ignored = Path(tmpdir, "notes.txt")
            write_simple_midi(first)
            write_simple_midi(second)
            ignored.write_text("not midi")

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([])
                opened = window.open_paths([ignored, first, second], remember_folder=True)

                self.assertEqual(opened, [first, second])
                self.assertEqual(window.playlist.count(), 2)
                self.assertEqual(window.playlist.currentRow(), 0)
                self.assertIn("first", window.title_label.text())
                self.assertEqual(window.settings.folder, first.parent)

    def test_playlist_items_show_song_title_and_store_real_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            titled = Path(tmpdir, "anthem.mid")
            write_titled_midi(titled, "Grand Finale")

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(titled)])

                self.assertEqual(window.playlist.item(0).text(), "Grand Finale - anthem.mid")
                self.assertEqual(window.playlist.item(0).data(Qt.ItemDataRole.UserRole), str(titled))
                self.assertEqual(window.playlist.item(0).toolTip(), str(titled))

    def test_title_label_shows_song_title_and_filename_when_they_differ(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            titled = Path(tmpdir, "anthem.mid")
            write_titled_midi(titled, "Grand Finale")

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(titled)])

                self.assertIn("Grand Finale - anthem.mid", window.title_label.text())

    def test_open_paths_does_not_duplicate_existing_playlist_entries(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            write_simple_midi(first)
            write_simple_midi(second)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(first), str(second)])
                opened = window.open_paths([first, second], remember_folder=True)

                self.assertEqual(opened, [first, second])
                self.assertEqual(window.playlist.count(), 2)
                self.assertEqual(window.playlist.item(0).data(Qt.ItemDataRole.UserRole), str(first))
                self.assertEqual(window.playlist.item(1).data(Qt.ItemDataRole.UserRole), str(second))
                self.assertEqual(window.playlist.currentRow(), 0)

    def test_open_paths_ignores_unsupported_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            ignored = Path(tmpdir, "notes.txt")
            ignored.write_text("not midi")

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([])

                self.assertEqual(window.open_paths([ignored], remember_folder=True), [])
                self.assertEqual(window.playlist.count(), 0)
                self.assertIsNone(window.settings.folder)

    def test_open_paths_loads_wrk_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            wrk = Path(tmpdir, "song.wrk")
            write_wrk_stub(wrk)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
                patch("PyQt6.QtWidgets.QMessageBox.critical") as critical,
            ):
                window = MainWindow([])
                opened = window.open_paths([wrk], remember_folder=True)

                self.assertEqual(opened, [wrk])
                self.assertEqual(window.playlist.count(), 1)
                self.assertEqual(window.playlist.item(0).data(Qt.ItemDataRole.UserRole), str(wrk))
                self.assertFalse(window.statusBar().currentMessage().startswith("Error loading file:"))
                critical.assert_not_called()

    def test_open_paths_loads_playlist_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            playlist_path = Path(tmpdir, "setlist.lst")
            write_simple_midi(first)
            write_simple_midi(second)
            playlist_path.write_text(f"{first}\n{second}\n", encoding="utf-8")

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([])
                opened = window.open_paths([playlist_path], remember_folder=True)

                self.assertEqual(opened, [playlist_path])
                self.assertEqual(window.playlist.count(), 2)
                self.assertEqual(window.playlist.currentRow(), 0)
                self.assertEqual(window.windowTitle(), "first.mid [1/2] - setlist.lst - dmidiplayer PyQt6")
                self.assertEqual(window.settings.folder, playlist_path.parent)

    def test_open_example_playlist_action_loads_bundled_playlist(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            playlist_path = Path(tmpdir, "examples.lst")
            write_simple_midi(first)
            write_simple_midi(second)
            playlist_path.write_text("first.mid\nsecond.mid\n", encoding="utf-8")

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([])
                with patch.object(window, "_example_playlist_path", return_value=playlist_path):
                    window.open_examples_action.trigger()

                self.assertEqual(window.playlist.count(), 2)
                self.assertEqual(window.playlist.currentRow(), 0)
                self.assertEqual(window.windowTitle(), "first.mid [1/2] - examples.lst - dmidiplayer PyQt6")

    def test_open_paths_loads_playlist_then_appends_explicit_midi_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            third = Path(tmpdir, "third.mid")
            playlist_path = Path(tmpdir, "setlist.lst")
            write_simple_midi(first)
            write_simple_midi(second)
            write_simple_midi(third)
            playlist_path.write_text(f"{first}\n{second}\n", encoding="utf-8")

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([])
                opened = window.open_paths([playlist_path, third], remember_folder=True)

                self.assertEqual(opened, [playlist_path, third])
                self.assertEqual(window.playlist.count(), 3)
                self.assertEqual(window.playlist.item(2).data(Qt.ItemDataRole.UserRole), str(third))
                self.assertEqual(window.windowTitle(), "first.mid [1/3] - *setlist.lst - dmidiplayer PyQt6")

    def test_startup_argument_can_be_playlist_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            playlist_path = Path(tmpdir, "setlist.lst")
            write_simple_midi(first)
            write_simple_midi(second)
            playlist_path.write_text(f"{first}\n{second}\n", encoding="utf-8")

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(playlist_path)])

                self.assertEqual(window.playlist.count(), 2)
                self.assertEqual(window.playlist.currentRow(), 0)
                self.assertEqual(window.windowTitle(), "first.mid [1/2] - setlist.lst - dmidiplayer PyQt6")

    def test_add_file_reuses_existing_playlist_row_instead_of_duplicating(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            write_simple_midi(first)
            write_simple_midi(second)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(first), str(second)])

                added = window.add_file(str(first))

                self.assertFalse(added)
                self.assertEqual(window.playlist.count(), 2)
                self.assertEqual(window.playlist.currentRow(), 0)

    def test_view_window_actions_use_custom_icons(self) -> None:
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])
            actions = [window.channels_action, window.pianola_action, window.lyrics_action]
            for action in actions:
                self.assertFalse(action.icon().isNull(), action.text())
            self.assertEqual(len({action.icon().cacheKey() for action in actions}), 3)
            window.close()

    def test_menu_bar_contains_primary_menus_and_actions(self) -> None:
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])
            menus = [action.text() for action in window.menuBar().actions()]

            self.assertEqual(menus, ["File", "Playback", "View", "Tools", "Help"])
            self.assertIsNotNone(window.findChild(type(window.open_action), "open_action"))
            self.assertIsNotNone(window.findChild(type(window.open_playlist_action), "open_playlist_action"))
            self.assertIsNotNone(window.findChild(type(window.open_examples_action), "open_examples_action"))
            self.assertIsNotNone(window.findChild(type(window.playlist_dialog_action), "playlist_dialog_action"))
            self.assertIsNotNone(window.findChild(type(window.window_main_action), "window_main_action"))
            self.assertIsNotNone(window.findChild(type(window.window_playlist_action), "window_playlist_action"))
            self.assertIsNotNone(window.findChild(type(window.window_channels_action), "window_channels_action"))
            self.assertIsNotNone(window.findChild(type(window.window_pianola_action), "window_pianola_action"))
            self.assertIsNotNone(window.findChild(type(window.window_lyrics_action), "window_lyrics_action"))
            self.assertIsNotNone(window.findChild(type(window.save_playlist_action), "save_playlist_action"))
            self.assertIsNotNone(window.findChild(type(window.save_playlist_as_action), "save_playlist_as_action"))
            self.assertIsNotNone(window.findChild(type(window.play_action), "play_action"))
            self.assertIsNotNone(window.findChild(type(window.statusbar_action), "toggle_statusbar_action"))
            self.assertIsNotNone(window.findChild(type(window.channels_action), "channels_action"))
            self.assertIsNotNone(window.findChild(type(window.pianola_action), "pianola_action"))
            self.assertIsNotNone(window.findChild(type(window.lyrics_action), "lyrics_action"))
            self.assertIsNone(window.findChild(type(window.statusbar_action), "toggle_keyboard_action"))
            self.assertIsNone(window.findChild(PianoKeyboard))
            view_menu = next(
                action.menu()
                for action in window.menuBar().actions()
                if action.text() == "View"
            )
            view_actions = [action.text() for action in view_menu.actions()]
            self.assertNotIn("Keyboard", view_actions)
            self.assertIn("Piano Player", view_actions)
            self.assertIsNotNone(window.findChild(type(window.rhythm_action), "toggle_rhythm_action"))
            self.assertIsNotNone(window.findChild(type(window.next_bar_action), "next_bar_action"))
            self.assertIsNotNone(window.findChild(type(window.jump_bar_action), "jump_bar_action"))
            self.assertIsNotNone(window.findChild(type(window.reset_pitch_action), "reset_pitch_action"))
            self.assertIsNotNone(window.findChild(type(window.reset_tempo_action), "reset_tempo_action"))
            self.assertIsNotNone(window.findChild(type(window.reset_volume_action), "reset_volume_action"))
            self.assertIsNotNone(window.findChild(type(window.repeat_playlist_action), "repeat_playlist_action"))
            self.assertIsNotNone(window.findChild(type(window.shuffle_playlist_action), "shuffle_playlist_action"))
            self.assertIsNotNone(window.findChild(type(window.auto_play_on_load_action), "auto_play_on_load_action"))
            self.assertIsNotNone(
                window.findChild(type(window.auto_advance_playlist_action), "auto_advance_playlist_action")
            )
            self.assertIsNotNone(window.findChild(type(window.preferences_action), "preferences_action"))
            self.assertIsNotNone(window.findChild(type(window.refresh_midi_action), "refresh_midi_action"))
            self.assertIsNotNone(window.findChild(type(window.connect_midi_action), "connect_midi_action"))
            self.assertIsNotNone(window.findChild(type(window.disconnect_midi_action), "disconnect_midi_action"))
            self.assertIsNotNone(window.findChild(type(window.move_up_action), "move_up_action"))
            self.assertIsNotNone(window.findChild(type(window.move_down_action), "move_down_action"))
            self.assertIsNotNone(window.findChild(type(window.sort_playlist_action), "sort_playlist_action"))
            self.assertIsNotNone(window.findChild(type(window.remove_selected_action), "remove_selected_action"))
            self.assertIsNotNone(window.findChild(type(window.clear_playlist_action), "clear_playlist_action"))
            self.assertIsNotNone(window.findChild(type(window.help_contents_action), "help_contents_action"))
            self.assertIsNotNone(window.findChild(type(window.user_guide_action), "user_guide_action"))
            self.assertIsNotNone(window.findChild(type(window.about_action), "about_action"))

    def test_successful_load_adds_recent_file_menu_entry(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "recent.mid")
            write_titled_midi(path, "Menu Song")

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([])
                window.load_file(str(path))

                self.assertEqual(window.settings.recent_files(), [path])
                self.assertEqual(window.recent_files_menu.actions()[0].text(), "Menu Song - recent.mid")
                self.assertEqual(window.recent_files_menu.actions()[0].data(), str(path))
                self.assertEqual(window.recent_files_menu.actions()[0].toolTip(), str(path))
                self.assertTrue(window.clear_recent_action.isEnabled())

    def test_clear_recent_files_action_updates_menu(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "recent.mid")
            write_simple_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([])
                window.load_file(str(path))
                window.clear_recent_action.trigger()

                self.assertEqual(window.settings.recent_files(), [])
                self.assertEqual(window.recent_files_menu.actions()[0].text(), "No recent files")
                self.assertFalse(window.clear_recent_action.isEnabled())

    def test_recent_file_action_loads_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "recent.mid")
            write_simple_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([])
                window.settings.add_recent_file(path)
                window._refresh_recent_files_menu()
                window.recent_files_menu.actions()[0].trigger()

                self.assertIn("recent", window.title_label.text())

    def test_view_menu_toggles_status_bar(self) -> None:
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])

            window.statusbar_action.setChecked(False)
            self.assertTrue(window.statusBar().isHidden())
            window.statusbar_action.setChecked(True)
            self.assertFalse(window.statusBar().isHidden())

    def test_main_window_has_no_virtual_keyboard(self) -> None:
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])

            self.assertIsNone(window.findChild(PianoKeyboard))
            self.assertFalse(hasattr(window, "keyboard"))
            self.assertFalse(hasattr(window, "keyboard_action"))
            self.assertFalse(hasattr(window, "keyboard_channel_combo"))

    def test_channels_action_opens_dialog(self) -> None:
        shown: list[str] = []

        def fake_show(dialog: object) -> None:
            shown.append(getattr(dialog, "windowTitle")())

        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            patch("dmidiplayer_py.app.ChannelsDialog.show", fake_show),
            patch("dmidiplayer_py.app.ChannelsDialog.raise_", lambda dialog: None),
            patch("dmidiplayer_py.app.ChannelsDialog.activateWindow", lambda dialog: None),
        ):
            window = MainWindow([])
            window.channels_action.trigger()

        self.assertEqual(shown, ["MIDI Channels"])

    def test_dialog_geometry_is_saved_when_channels_dialog_is_hidden(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "multi.mid")
            write_multichannel_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_channels_dialog()
                dialog.resize(820, 360)
                dialog.move(45, 55)

                window._set_dialog_visibility("channels_dialog", window._create_channels_dialog, False)

                self.assertEqual(FakeSettings.dialog_geometry_values.get("channels"), (45, 55, 820, 360))

    def test_dialog_geometry_is_restored_when_channels_dialog_is_created(self) -> None:
        FakeSettings.dialog_geometry_values = {"channels": (32, 48, 710, 340)}
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "multi.mid")
            write_multichannel_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_channels_dialog()

                self.assertEqual((dialog.x(), dialog.y(), dialog.width(), dialog.height()), (0, 48, 820, 360))

    def test_view_auxiliary_windows_have_minimize_and_maximize_buttons(self) -> None:
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])
            dialogs = [
                window._ensure_channels_dialog(),
                window._ensure_pianola_dialog(),
                window._ensure_lyrics_dialog(),
            ]
            for dialog in dialogs:
                flags = dialog.windowFlags()
                self.assertEqual(
                    int(flags) & int(Qt.WindowType.WindowType_Mask),
                    int(Qt.WindowType.Window),
                )
                self.assertTrue(flags & Qt.WindowType.WindowMinimizeButtonHint)
                self.assertTrue(flags & Qt.WindowType.WindowMaximizeButtonHint)
                self.assertTrue(flags & Qt.WindowType.WindowCloseButtonHint)
            window.close()

    def test_lyrics_action_opens_dialog(self) -> None:
        shown: list[str] = []

        def fake_show(dialog: object) -> None:
            shown.append(getattr(dialog, "windowTitle")())

        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            patch("dmidiplayer_py.app.LyricsDialog.show", fake_show),
            patch("dmidiplayer_py.app.LyricsDialog.raise_", lambda dialog: None),
            patch("dmidiplayer_py.app.LyricsDialog.activateWindow", lambda dialog: None),
        ):
            window = MainWindow([])
            window.lyrics_action.trigger()

            self.assertEqual(shown, ["Lyrics and Texts"])

    def test_lyrics_dialog_exposes_menu_button_actions(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "text.mid")
            write_text_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_lyrics_dialog()

                self.assertEqual(dialog.windowTitle(), "Lyrics and Texts")
                self.assertIsNotNone(dialog.findChild(QToolButton, "lyrics_menu_button"))
                action_texts = [action.text() for action in dialog.menu_button.menu().actions()]
                self.assertEqual(
                    action_texts,
                    ["Copy to Clipboard", "Save to File...", "Print...", "Fullscreen", "Font..."],
                )

    def test_pianola_action_opens_dialog(self) -> None:
        shown: list[str] = []

        def fake_show(dialog: object) -> None:
            shown.append(getattr(dialog, "windowTitle")())

        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            patch("dmidiplayer_py.app.PianolaDialog.show", fake_show),
            patch("dmidiplayer_py.app.PianolaDialog.raise_", lambda dialog: None),
            patch("dmidiplayer_py.app.PianolaDialog.activateWindow", lambda dialog: None),
        ):
            window = MainWindow([])
            window.pianola_action.trigger()

            self.assertEqual(shown, ["Piano Player"])

    def test_view_menu_toggles_rhythm_panel(self) -> None:
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])

            window.rhythm_action.setChecked(False)
            self.assertTrue(window.rhythm_view.isHidden())
            window.rhythm_action.setChecked(True)
            self.assertFalse(window.rhythm_view.isHidden())

    def test_channels_dialog_lists_used_channels_with_editable_labels(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "multi.mid")
            write_multichannel_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_channels_dialog()

                self.assertEqual(dialog.table.rowCount(), 2)
                self.assertEqual(dialog.table.item(0, 0).text(), "1")
                self.assertEqual(dialog.table.item(1, 0).text(), "2")
                self.assertEqual(dialog.windowTitle(), "MIDI Channels")
                self.assertIsInstance(dialog.findChild(QToolButton, "channels_tools_button"), QToolButton)
                self.assertIsInstance(dialog.table.cellWidget(0, 1), QLineEdit)
                self.assertEqual(dialog.table.cellWidget(0, 1).text(), "Music Box")
                self.assertIsInstance(dialog.table.cellWidget(0, 2), QCheckBox)
                self.assertIsInstance(dialog.table.cellWidget(0, 3), QCheckBox)
                self.assertIsInstance(dialog.table.cellWidget(0, 4), QWidget)
                self.assertIsInstance(dialog.table.cellWidget(0, 5), QWidget)
                self.assertIsInstance(dialog.table.cellWidget(0, 6), QCheckBox)
                self.assertIsInstance(dialog.table.cellWidget(0, 7), QComboBox)
                level_widget = dialog.table.cellWidget(0, 4)
                volume_widget = dialog.table.cellWidget(0, 5)
                self.assertIsInstance(volume_widget.findChild(QSlider), QSlider)
                self.assertIsInstance(level_widget.findChild(QProgressBar), QProgressBar)
                self.assertEqual(dialog.table.cellWidget(0, 7).currentIndex(), 10)
                self.assertEqual(dialog.table.cellWidget(1, 7).currentIndex(), 20)
                self.assertIn("Music Box", dialog.table.cellWidget(0, 7).currentText())
                self.assertEqual(
                    [action.text() for action in dialog.tools_button.menu().actions() if not action.isSeparator()],
                    ["Mute All", "Unmute All", "Clear Solos", "Reset Volumes", "Unlock Programs"],
                )

    def test_channels_dialog_volume_controls_are_visible_and_labeled(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "multi.mid")
            write_multichannel_midi(path)
            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_channels_dialog()

                headers = [
                    dialog.table.horizontalHeaderItem(column).text()
                    for column in range(dialog.table.columnCount())
                ]
                self.assertIn("Activity", headers)
                self.assertIn("Volume", headers)
                self.assertIsInstance(dialog.findChild(QLabel, "channels_hint_label"), QLabel)
                volume_widget = dialog.table.cellWidget(0, 5)
                slider = volume_widget.findChild(QSlider)
                value = volume_widget.findChild(QLabel, "channel_volume_value_1")
                self.assertEqual(value.text(), "100%")
                self.assertIn("QSlider::handle:horizontal", slider.styleSheet())
                self.assertIn("QSlider::groove:horizontal", slider.styleSheet())
                self.assertTrue(slider.toolTip())
                window.close()

    def test_pianola_dialog_shows_only_channels_with_midi(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "tracks.mid")
            write_many_track_midi(path, total_tracks=4, midi_track_indexes=[1, 3])

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_pianola_dialog()
                tab = dialog.tabs.widget(0)
                labels = [label.text() for label in tab.findChildren(QLabel) if label.objectName().startswith("pianola_channel_label_")]

                # 4 tracks, but only channels 1 and 3 have MIDI data
                self.assertEqual(dialog.tabs.count(), 1)
                self.assertEqual(labels, ["Channel 2 - Part 2", "Channel 4 - Part 4"])

    def test_pianola_dialog_splits_channels_into_tabs_of_eight(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "many-tracks.mid")
            write_many_track_midi(path, total_tracks=17, midi_track_indexes=list(range(17)))

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_pianola_dialog()

                # 17 tracks but only 16 unique MIDI channels (0-15)
                self.assertEqual(dialog.tabs.count(), 2)
                self.assertEqual(dialog.tabs.tabText(0), "Channels 1-8")
                self.assertEqual(dialog.tabs.tabText(1), "Channels 9-16")
                self.assertEqual(dialog.tabs.currentIndex(), 0)

    def test_pianola_dialog_tracks_follow_played_channel_activity(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "tracks.mid")
            write_many_track_midi(path, total_tracks=3, midi_track_indexes=[0, 1])

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_pianola_dialog()
                keyboard = dialog.findChild(PianoKeyboard, "pianola_channel_keyboard_1")

                window._event_played(MidiEvent(tick=0, kind="note_on", channel=0, data=bytes([60, 100])))
                self.assertIn(60, keyboard._active)
                self.assertEqual(keyboard._active_velocities[60], 100)

                window._event_played(MidiEvent(tick=120, kind="note_off", channel=0, data=bytes([60, 0])))
                self.assertNotIn(60, keyboard._active)
                self.assertNotIn(60, keyboard._active_velocities)

    def test_pianola_dialog_keyboards_use_global_song_range(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "ranges.mid")
            write_track_range_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_pianola_dialog()
                keyboard_one = dialog.findChild(PianoKeyboard, "pianola_channel_keyboard_1")
                keyboard_two = dialog.findChild(PianoKeyboard, "pianola_channel_keyboard_2")

                # C++ parity: tightened key range from the song-wide lowest/highest
                # notes (48..84 -> whole octaves 48..96), same for every track row.
                self.assertEqual((keyboard_one._min_note, keyboard_one._max_note), (48, 96))
                self.assertEqual((keyboard_two._min_note, keyboard_two._max_note), (48, 96))

    def test_pianola_dialog_can_switch_to_fixed_88_keys(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "ranges.mid")
            write_track_range_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_pianola_dialog()
                keyboard_one = dialog.findChild(PianoKeyboard, "pianola_channel_keyboard_1")
                keyboard_two = dialog.findChild(PianoKeyboard, "pianola_channel_keyboard_2")
                range_mode_combo = dialog.findChild(QComboBox, "pianola_range_mode_combo")

                range_mode_combo.setCurrentIndex(range_mode_combo.findData("fixed"))

                self.assertEqual((keyboard_one._min_note, keyboard_one._max_note), (21, 108))
                self.assertEqual((keyboard_two._min_note, keyboard_two._max_note), (21, 108))
                self.assertEqual(window.statusBar().currentMessage(), "Piano Player range: Fixed 88 keys")

    def test_pianola_dialog_can_change_note_label_modes(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "ranges.mid")
            write_track_range_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_pianola_dialog()
                keyboard_one = dialog.findChild(PianoKeyboard, "pianola_channel_keyboard_1")
                note_labels_combo = dialog.findChild(QComboBox, "pianola_note_labels_combo")

                note_labels_combo.setCurrentIndex(note_labels_combo.findData("minimal"))
                self.assertEqual(keyboard_one._note_label_mode, "minimal")
                self.assertEqual(
                    keyboard_one.visible_note_labels(),
                    {48: "C3", 60: "C4", 72: "C5", 84: "C6", 96: "C7"},
                )
                self.assertEqual(window.statusBar().currentMessage(), "Piano Player labels: Minimal")

                note_labels_combo.setCurrentIndex(note_labels_combo.findData("always"))
                self.assertEqual(keyboard_one._note_label_mode, "always")
                self.assertIn(58, keyboard_one.visible_note_labels())
                self.assertEqual(window.statusBar().currentMessage(), "Piano Player labels: Always")

    def test_pianola_dialog_can_change_octave_designation(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "ranges.mid")
            write_track_range_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_pianola_dialog()
                keyboard_one = dialog.findChild(PianoKeyboard, "pianola_channel_keyboard_1")
                note_labels_combo = dialog.findChild(QComboBox, "pianola_note_labels_combo")
                octave_combo = dialog.findChild(QComboBox, "pianola_octave_designation_combo")

                note_labels_combo.setCurrentIndex(note_labels_combo.findData("minimal"))
                self.assertEqual(
                    keyboard_one.visible_note_labels(),
                    {48: "C3", 60: "C4", 72: "C5", 84: "C6", 96: "C7"},
                )

                octave_combo.setCurrentIndex(octave_combo.findData("yamaha"))

                self.assertEqual(
                    keyboard_one.visible_note_labels(),
                    {48: "C2", 60: "C3", 72: "C4", 84: "C5", 96: "C6"},
                )
                self.assertEqual(window.statusBar().currentMessage(), "Piano Player octaves: Yamaha")

    def test_pianola_dialog_can_use_channel_based_colors(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "tracks.mid")
            write_many_track_midi(path, total_tracks=3, midi_track_indexes=[0, 1])

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_pianola_dialog()
                keyboard_one = dialog.findChild(PianoKeyboard, "pianola_channel_keyboard_1")
                keyboard_two = dialog.findChild(PianoKeyboard, "pianola_channel_keyboard_2")
                color_mode_combo = dialog.findChild(QComboBox, "pianola_color_mode_combo")

                default_color = keyboard_one._white_high_color.name()

                color_mode_combo.setCurrentIndex(color_mode_combo.findData("channel"))

                self.assertNotEqual(keyboard_one._white_high_color.name(), default_color)
                self.assertNotEqual(keyboard_two._white_high_color.name(), default_color)
                self.assertNotEqual(keyboard_one._white_high_color.name(), keyboard_two._white_high_color.name())
                self.assertEqual(window.statusBar().currentMessage(), "Piano Player colors: By channel")

    def test_pianola_dialog_can_disable_velocity_tinting(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "tracks.mid")
            write_many_track_midi(path, total_tracks=2, midi_track_indexes=[0])

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_pianola_dialog()
                keyboard_one = dialog.findChild(PianoKeyboard, "pianola_channel_keyboard_1")

                keyboard_one.note_on(60, 20)
                soft = keyboard_one.active_note_color(60).name()
                keyboard_one.note_on(61, 120)
                loud = keyboard_one.active_note_color(61).name()
                self.assertNotEqual(soft, loud)

                dialog.set_display_preferences("blue", "#1d4ed8", False, "never", "Sans Serif", 8, "scientific")

                self.assertFalse(keyboard_one._velocity_tinting_enabled)
                self.assertEqual(keyboard_one.active_note_color(60).name(), keyboard_one.active_note_color(61).name())

    def test_pianola_manual_notes_send_midi_events_on_track_channel(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "tracks.mid")
            write_many_track_midi(path, total_tracks=3, midi_track_indexes=[1])

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_pianola_dialog()
                keyboard = dialog.findChild(PianoKeyboard, "pianola_channel_keyboard_2")

                keyboard.notePressed.emit(61, 88)
                keyboard.noteReleased.emit(61)

                self.assertEqual(window.output.events[-2].kind, "note_on")
                self.assertEqual(window.output.events[-2].channel, 1)
                self.assertEqual(window.output.events[-2].data, bytes([61, 88]))
                self.assertEqual(window.output.events[-1].kind, "note_off")
                self.assertEqual(window.output.events[-1].channel, 1)

    def test_pianola_dialog_can_hide_individual_track_keyboard(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "tracks.mid")
            write_many_track_midi(path, total_tracks=3, midi_track_indexes=[0, 1])

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_pianola_dialog()
                checkbox = dialog.findChild(QCheckBox, "pianola_channel_visible_1")
                keyboard = dialog.findChild(PianoKeyboard, "pianola_channel_keyboard_1")

                checkbox.setChecked(False)

                self.assertTrue(keyboard.parentWidget().isHidden())
                self.assertEqual(window.statusBar().currentMessage(), "Channel 1 hidden in Piano Player")

                checkbox.setChecked(True)

                self.assertFalse(keyboard.parentWidget().isHidden())
                self.assertEqual(window.statusBar().currentMessage(), "Channel 1 shown in Piano Player")

    def test_pianola_dialog_show_all_and_hide_all_buttons_toggle_track_keyboards(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "tracks.mid")
            write_many_track_midi(path, total_tracks=4, midi_track_indexes=[0, 1, 2])

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_pianola_dialog()
                show_all_button = dialog.findChild(QPushButton, "pianola_show_all_button")
                hide_all_button = dialog.findChild(QPushButton, "pianola_hide_all_button")
                keyboard_one = dialog.findChild(PianoKeyboard, "pianola_channel_keyboard_1")
                keyboard_two = dialog.findChild(PianoKeyboard, "pianola_channel_keyboard_2")

                hide_all_button.click()

                self.assertTrue(keyboard_one.parentWidget().isHidden())
                self.assertTrue(keyboard_two.parentWidget().isHidden())
                self.assertEqual(window.statusBar().currentMessage(), "Piano Player tracks hidden")

                show_all_button.click()

                self.assertFalse(keyboard_one.parentWidget().isHidden())
                self.assertFalse(keyboard_two.parentWidget().isHidden())
                self.assertEqual(window.statusBar().currentMessage(), "Piano Player tracks shown")

    def test_pianola_dialog_fullscreen_button_toggles_window_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "tracks.mid")
            write_many_track_midi(path, total_tracks=3, midi_track_indexes=[0, 1])

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_pianola_dialog()
                dialog.show()

                dialog.fullscreen_button.click()

                self.assertTrue(dialog.isFullScreen())
                self.assertEqual(dialog.fullscreen_button.text(), "Window")

                dialog.fullscreen_button.click()

                self.assertFalse(dialog.isFullScreen())
                self.assertEqual(dialog.fullscreen_button.text(), "Fullscreen")

    def test_pianola_dialog_escape_exits_fullscreen(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "tracks.mid")
            write_many_track_midi(path, total_tracks=3, midi_track_indexes=[0, 1])

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_pianola_dialog()
                dialog.show()
                dialog.fullscreen_button.setChecked(True)

                dialog.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier))

                self.assertFalse(dialog.isFullScreen())
                self.assertFalse(dialog.fullscreen_button.isChecked())

    def test_stop_clears_pianola_track_activity(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "tracks.mid")
            write_many_track_midi(path, total_tracks=3, midi_track_indexes=[0, 1])

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_pianola_dialog()
                keyboard = dialog.findChild(PianoKeyboard, "pianola_channel_keyboard_1")

                window._event_played(MidiEvent(tick=0, kind="note_on", channel=0, data=bytes([60, 100])))
                self.assertIn(60, keyboard._active)

                window.stop()
                window._playback_stopped()

                self.assertNotIn(60, keyboard._active)

    def test_channels_dialog_level_updates_from_played_events(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "multi.mid")
            write_multichannel_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_channels_dialog()

                window._event_played(type("Evt", (), {"kind": "note_on", "channel": 1, "data": bytes([64, 80])})())
                level = dialog.table.cellWidget(1, 4).findChild(QProgressBar)
                self.assertEqual(level.value(), 80)

                window._event_played(type("Evt", (), {"kind": "note_off", "channel": 1, "data": bytes([64, 0])})())
                self.assertEqual(level.value(), 0)

    def test_channels_dialog_mute_checkbox_updates_player(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "multi.mid")
            write_multichannel_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_channels_dialog()
                mute_checkbox = dialog.table.cellWidget(0, 2)

                mute_checkbox.setChecked(True)

                self.assertIn(0, window.player.muted_channels())
                self.assertEqual(window.statusBar().currentMessage(), "Channel 1 muted")

    def test_channels_dialog_solo_checkbox_updates_player(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "multi.mid")
            write_multichannel_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_channels_dialog()
                solo_checkbox = dialog.table.cellWidget(1, 3)

                solo_checkbox.setChecked(True)

                self.assertIn(1, window.player.solo_channels())
                self.assertEqual(window.statusBar().currentMessage(), "Channel 2 solo")

    def test_channels_dialog_program_spinbox_updates_player(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "multi.mid")
            write_multichannel_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_channels_dialog()
                program_combo = dialog.table.cellWidget(0, 7)

                program_combo.setCurrentIndex(33)

                self.assertEqual(window.player.channel_program(0), 33)
                self.assertEqual(window.statusBar().currentMessage(), "Channel 1 program 33")

    def test_channels_dialog_lock_checkbox_updates_player(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "multi.mid")
            write_multichannel_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_channels_dialog()
                lock_checkbox = dialog.table.cellWidget(0, 6)

                lock_checkbox.setChecked(True)

                self.assertIn(0, window.player.locked_channels())
                self.assertEqual(window.statusBar().currentMessage(), "Channel 1 locked")

    def test_channels_dialog_volume_slider_updates_player(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "multi.mid")
            write_multichannel_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_channels_dialog()
                volume_widget = dialog.table.cellWidget(0, 5)
                volume_slider = volume_widget.findChild(QSlider)

                volume_slider.setValue(60)
                self.assertIn("60%", volume_widget.findChild(QLabel, "channel_volume_value_1").text())

                self.assertEqual(window.player.channel_volume_percent(0), 60)
                self.assertEqual(window.statusBar().currentMessage(), "Channel 1 volume 60%")

    def test_channels_dialog_tools_menu_can_reset_all_channel_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "multi.mid")
            write_multichannel_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_channels_dialog()

                window.player.set_channel_muted(0, True)
                window.player.set_channel_muted(1, True)
                window.player.set_channel_solo(1, True)
                window.player.set_channel_volume_percent(0, 60)
                window.player.set_channel_volume_percent(1, 45)
                window.player.set_channel_locked(0, True)
                window.player.set_channel_locked(1, True)
                window._refresh_channels_dialog()

                dialog.unmute_all_action.trigger()
                self.assertEqual(window.player.muted_channels(), set())
                self.assertEqual(window.statusBar().currentMessage(), "All channels unmuted")

                dialog.clear_solos_action.trigger()
                self.assertEqual(window.player.solo_channels(), set())
                self.assertEqual(window.statusBar().currentMessage(), "Channel solos cleared")

                dialog.reset_volumes_action.trigger()
                self.assertEqual(window.player.channel_volume_percent(0), 100)
                self.assertEqual(window.player.channel_volume_percent(1), 100)
                self.assertEqual(window.statusBar().currentMessage(), "Channel volumes reset")

                dialog.unlock_programs_action.trigger()
                self.assertEqual(window.player.locked_channels(), set())
                self.assertEqual(window.statusBar().currentMessage(), "Program locks cleared")

                dialog.mute_all_action.trigger()
                self.assertEqual(window.player.muted_channels(), {0, 1})
                self.assertEqual(window.statusBar().currentMessage(), "All channels muted")

    def test_lyrics_dialog_defaults_to_large_font_and_window(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "timed-lyrics.mid")
            write_timed_lyrics_midi(path)
            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_lyrics_dialog()
                self.assertEqual(dialog.browser.font().pointSize(), 36)
                self.assertGreaterEqual(dialog.width(), 1000)
                self.assertGreaterEqual(dialog.height(), 650)
                window.close()

    def test_lyrics_dialog_restores_and_saves_user_geometry(self) -> None:
        FakeSettings.dialog_geometry_values = {"lyrics": (40, 50, 1000, 650)}
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "timed-lyrics.mid")
            write_timed_lyrics_midi(path)
            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_lyrics_dialog()
                dialog.show()
                self.app.processEvents()
                self.assertEqual((dialog.width(), dialog.height()), (1000, 650))

                dialog.resize(1200, 740)
                dialog.move(60, 70)
                dialog.hide()
                self.app.processEvents()
                saved = FakeSettings.dialog_geometry_values.get("lyrics")
                self.assertIsNotNone(saved)
                self.assertEqual(saved[2:], (1200, 740))
                window.close()

    def test_modal_dialog_geometry_is_restored_and_saved(self) -> None:
        FakeSettings.dialog_geometry_values = {"preferences": (30, 40, 600, 400)}
        seen: list[tuple[int, int]] = []

        def fake_exec(dialog: object) -> int:
            seen.append((dialog.width(), dialog.height()))
            dialog.resize(700, 500)
            return int(QDialog.DialogCode.Rejected)

        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            patch("dmidiplayer_py.app.PreferencesDialog.exec", fake_exec),
        ):
            window = MainWindow([])
            window.preferences_action.trigger()
            window.preferences_action.trigger()

        self.assertEqual(seen, [(600, 400), (700, 500)])
        self.assertEqual(FakeSettings.dialog_geometry_values.get("preferences"), (30, 40, 700, 500))

    def test_lyrics_dialog_shows_text_events(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "text.mid")
            write_text_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_lyrics_dialog()
                dialog.filter_combo.setCurrentIndex(dialog.filter_combo.findData("all"))
                text = dialog.browser.toPlainText()

                self.assertIn("Hello", text)
                self.assertIn("Sing!", text)
                self.assertIn("Verse", text)
                self.assertIn("Cue", text)
                self.assertNotIn("Lyric:", text)

    def test_lyrics_dialog_filter_selects_event_types(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "text.mid")
            write_text_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_lyrics_dialog()

                dialog.filter_combo.setCurrentIndex(dialog.filter_combo.findData("lyrics"))
                self.assertEqual(dialog.browser.toPlainText().strip(), "Sing!")

                dialog.filter_combo.setCurrentIndex(dialog.filter_combo.findData("marker"))
                self.assertEqual(dialog.browser.toPlainText().strip(), "Verse")

    def test_lyrics_dialog_track_filter_defaults_to_most_text_events(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "multitrack-text.mid")
            write_multitrack_text_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_lyrics_dialog()

                self.assertEqual(dialog.track_combo.currentText(), "Track 2")
                self.assertIn("Line1", dialog.browser.toPlainText())
                dialog.filter_combo.setCurrentIndex(dialog.filter_combo.findData("all"))
                text = dialog.browser.toPlainText()
                self.assertIn("Line1", text)
                self.assertIn("Line2", text)
                self.assertIn("Solo", text)
                self.assertNotIn("Intro", text)

    def test_lyrics_dialog_prefers_track_with_lyrics_over_plain_text_track(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "multitrack-text.mid")
            write_multitrack_text_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_lyrics_dialog()

                self.assertEqual(dialog.track_combo.currentText(), "Track 2")
                self.assertIn("Line1", dialog.browser.toPlainText())
                self.assertNotIn("Intro", dialog.browser.toPlainText())

    def test_lyrics_dialog_track_filter_can_show_all_tracks(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "multitrack-text.mid")
            write_multitrack_text_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_lyrics_dialog()

                dialog.filter_combo.setCurrentIndex(dialog.filter_combo.findData("all"))
                dialog.track_combo.setCurrentIndex(0)
                text = dialog.browser.toPlainText()

                self.assertIn("Intro", text)
                self.assertIn("Start", text)
                self.assertIn("Line1", text)
                self.assertNotIn("Track 1 -", text)

    def test_lyrics_dialog_track_filter_can_select_individual_track(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "multitrack-text.mid")
            write_multitrack_text_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_lyrics_dialog()

                dialog.filter_combo.setCurrentIndex(dialog.filter_combo.findData("all"))
                dialog.track_combo.setCurrentIndex(1)
                self.assertEqual(dialog.browser.toPlainText().strip(), "Intro\nStart")

    def test_lyrics_dialog_copy_button_uses_filtered_text(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "text.mid")
            write_text_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_lyrics_dialog()
                dialog.filter_combo.setCurrentIndex(dialog.filter_combo.findData("lyrics"))

                dialog.copy_button.click()

                self.assertEqual(QApplication.clipboard().text().strip(), "Sing!")

    def test_lyrics_dialog_font_button_updates_browser_font(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "text.mid")
            write_text_midi(path)
            chosen_font = QFont("Sans Serif", 15)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
                patch("dmidiplayer_py.app.QFontDialog.getFont", return_value=(chosen_font, True)),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_lyrics_dialog()

                dialog.font_button.click()

                self.assertEqual(dialog.browser.font().family(), chosen_font.family())
                self.assertEqual(dialog.browser.font().pointSize(), chosen_font.pointSize())

    def test_lyrics_dialog_save_button_writes_filtered_text(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "text.mid")
            save_path = Path(tmpdir, "lyrics.txt")
            write_text_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
                patch("dmidiplayer_py.app.QFileDialog.getSaveFileName", return_value=(str(save_path), "")),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_lyrics_dialog()
                dialog.filter_combo.setCurrentIndex(dialog.filter_combo.findData("lyrics"))

                dialog.save_button.click()

                self.assertEqual(save_path.read_text(encoding="utf-8").strip(), "Sing!")
                self.assertEqual(window.statusBar().currentMessage(), "Saved lyrics to lyrics.txt (utf-8)")

    def test_lyrics_dialog_save_button_uses_selected_encoding(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "text.mid")
            save_path = Path(tmpdir, "lyrics-latin1.txt")
            write_text_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
                patch("dmidiplayer_py.app.QFileDialog.getSaveFileName", return_value=(str(save_path), "")),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_lyrics_dialog()
                dialog.encoding_combo.setCurrentIndex(dialog.encoding_combo.findData("latin-1"))
                dialog.browser.setPlainText("Lyric: Canción")

                dialog.save_button.click()

                self.assertEqual(save_path.read_text(encoding="latin-1"), "Lyric: Canción")
                self.assertEqual(window.statusBar().currentMessage(), "Saved lyrics to lyrics-latin1.txt (latin-1)")

    def test_lyrics_dialog_fullscreen_button_toggles_window_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "text.mid")
            write_text_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_lyrics_dialog()
                dialog.show()

                dialog.fullscreen_button.click()

                self.assertTrue(dialog.isFullScreen())
                self.assertEqual(dialog.fullscreen_button.text(), "Window")

                dialog.fullscreen_button.click()

                self.assertFalse(dialog.isFullScreen())
                self.assertEqual(dialog.fullscreen_button.text(), "Fullscreen")

    def test_lyrics_dialog_escape_exits_fullscreen(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "text.mid")
            write_text_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_lyrics_dialog()
                dialog.show()
                dialog.fullscreen_button.setChecked(True)

                dialog.keyPressEvent(QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier))

                self.assertFalse(dialog.isFullScreen())
                self.assertFalse(dialog.fullscreen_button.isChecked())

    def test_lyrics_dialog_auto_detects_cp1252_text(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "cp1252.mid")
            write_cp1252_text_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_lyrics_dialog()

                self.assertEqual(dialog.encoding_combo.currentData(), None)
                self.assertIn("Precio €10", dialog.browser.toPlainText())
                if uchardet_available():
                    self.assertIn("WINDOWS-1252", dialog.encoding_combo.itemText(0))

    def test_lyrics_dialog_lists_extended_supported_encodings(self) -> None:
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])
            dialog = window._ensure_lyrics_dialog()
            values = [dialog.encoding_combo.itemData(index) for index in range(dialog.encoding_combo.count())]

            self.assertIn("cp437", values)
            self.assertIn("utf-16", values)
            self.assertNotEqual(dialog.encoding_combo.findData("latin-1"), -1)

    def test_lyrics_dialog_manual_encoding_override_redecodes_text(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "cp1252.mid")
            write_cp1252_text_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_lyrics_dialog()

                dialog.encoding_combo.setCurrentIndex(dialog.encoding_combo.findData("latin-1"))

                self.assertEqual(dialog.browser.toPlainText().strip(), "Precio \x8010")

    def test_lyrics_dialog_highlights_past_current_and_future_lines(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "timed-lyrics.mid")
            write_timed_lyrics_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_lyrics_dialog()
                dialog.filter_combo.setCurrentIndex(dialog.filter_combo.findData("lyrics"))

                self.assertEqual(dialog._event_state(0, dialog._visible_events), "current")
                self.assertEqual(dialog._event_state(1, dialog._visible_events), "future")

                window._update_position(120, 240)
                self.assertEqual(dialog._event_state(0, dialog._visible_events), "past")
                self.assertEqual(dialog._event_state(1, dialog._visible_events), "current")
                self.assertEqual(dialog._event_state(2, dialog._visible_events), "future")

                window._update_position(240, 240)
                self.assertEqual(dialog._event_state(2, dialog._visible_events), "current")

    @unittest.skipUnless(AL_LYRICS is not None, "karaoke lyric collection is not available")
    def test_lyrics_dialog_real_karaoke_follows_and_scrolls(self) -> None:
        assert AL_LYRICS is not None
        path = AL_LYRICS
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([str(path)], output_driver="dummy")
            dialog = window._ensure_lyrics_dialog()
            dialog.show()
            self.app.processEvents()

            self.assertEqual(dialog.filter_combo.currentData(), "lyrics")
            self.assertIn("2: Al estar ante ti", dialog.track_combo.currentText())
            text = dialog.browser.toPlainText()
            self.assertIn("adorando frente al mar de cristal", text)
            self.assertIn("\n", text)
            self.assertNotIn("Lyric:", text)
            self.assertGreater(len(dialog._ranges), 300)

            target = dialog._ranges[-4][0].tick
            window._update_position(target, 100_000)
            self.app.processEvents()
            self.assertEqual(dialog._last_current_index, len(dialog._ranges) - 4)
            self.assertGreater(dialog.browser.verticalScrollBar().value(), 0)

            current_event, current_start, _current_end = dialog._ranges[-4]
            previous_event, previous_start, _previous_end = dialog._ranges[-5]
            cursor = QTextCursor(dialog.browser.document())
            cursor.setPosition(current_start + 1)
            current_format = cursor.charFormat()
            self.assertEqual(current_format.foreground().color().name(), "#111827")
            self.assertEqual(current_format.background().color().name(), "#fde68a")
            cursor.setPosition(previous_start + 1)
            self.assertEqual(cursor.charFormat().foreground().color().name(), "#6b7280")
            self.assertLess(previous_event.tick, current_event.tick)
            dialog.close()
            window.close()

    @unittest.skipUnless(ABRE_LYRICS is not None, "karaoke lyric collection is not available")
    def test_lyrics_dialog_real_karaoke_uses_syllable_text(self) -> None:
        assert ABRE_LYRICS is not None
        path = ABRE_LYRICS
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([str(path)], output_driver="dummy")
            dialog = window._ensure_lyrics_dialog()
            text = dialog.browser.toPlainText()

            self.assertEqual(dialog.filter_combo.currentData(), "lyrics")
            self.assertTrue(text.startswith("Abre mis ojos"), text[:80])
            self.assertGreater(len(dialog._ranges), 200)
            self.assertNotIn("Lyric:", text)
            window.close()

    def test_lyrics_dialog_print_button_prints_filtered_text(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "text.mid")
            write_text_midi(path)
            printed: list[str] = []

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
                patch("dmidiplayer_py.app.QPrintDialog.exec", return_value=int(QDialog.DialogCode.Accepted)),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_lyrics_dialog()
                dialog.filter_combo.setCurrentIndex(dialog.filter_combo.findData("lyrics"))
                dialog._print_document = lambda printer: printed.append(dialog.current_text())

                dialog.print_button.click()

                self.assertEqual(printed, ["Sing!\n"])
                self.assertEqual(window.statusBar().currentMessage(), "Printed lyrics")

    def test_lyrics_dialog_print_button_respects_cancelled_dialog(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "text.mid")
            write_text_midi(path)
            printed: list[str] = []

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
                patch("dmidiplayer_py.app.QPrintDialog.exec", return_value=int(QDialog.DialogCode.Rejected)),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_lyrics_dialog()
                dialog._print_document = lambda printer: printed.append(dialog.current_text())

                dialog.print_button.click()

                self.assertEqual(printed, [])
                self.assertNotEqual(window.statusBar().currentMessage(), "Printed lyrics")

    def test_playback_actions_have_keyboard_shortcuts(self) -> None:
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])

            self.assertEqual(window.open_action.shortcut().toString(), "Ctrl+O")
            self.assertEqual(window.play_action.shortcut().toString(), "Space")
            self.assertEqual(window.pause_action.shortcut().toString(), "P")
            self.assertEqual(window.stop_action.shortcut().toString(), "Esc")
            self.assertEqual(window.previous_action.shortcut().toString(), "Ctrl+Left")
            self.assertEqual(window.next_action.shortcut().toString(), "Ctrl+Right")
            self.assertEqual(window.previous_bar_action.shortcut().toString(), "Alt+Left")
            self.assertEqual(window.next_bar_action.shortcut().toString(), "Alt+Right")
            self.assertEqual(window.jump_bar_action.shortcut().toString(), "Ctrl+J")
            self.assertEqual(window.move_up_action.shortcut().toString(), "Alt+Up")
            self.assertEqual(window.move_down_action.shortcut().toString(), "Alt+Down")

    def test_shared_actions_drive_reset_controls_and_jump(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "two-bars.mid")
            write_two_bar_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                window.pitch_control.setValue(5)
                window.tempo_control.setValue(150)
                window.volume_control.setValue(80)
                window.jump_bar.setValue(2)

                window.reset_pitch_action.trigger()
                window.reset_tempo_action.trigger()
                window.reset_volume_action.trigger()
                window.jump_bar_action.trigger()

                self.assertEqual(window.pitch_control.value(), 0)
                self.assertEqual(window.tempo_control.value(), 100)
                self.assertEqual(window.volume_control.value(), 100)
                self.assertEqual(window.player._position, 1920)

    def test_loading_new_file_resets_pitch_tempo_and_volume_without_song_settings(self) -> None:
        FakeSettings.auto_song_settings_value = False
        with tempfile.TemporaryDirectory() as tmpdir:
            first_path = Path(tmpdir, "first.mid")
            second_path = Path(tmpdir, "second.mid")
            write_two_bar_midi(first_path)
            write_two_bar_midi(second_path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(first_path)])
                window.pitch_control.setValue(5)
                window.tempo_control.setValue(150)
                window.volume_control.setValue(80)

                window.load_file(str(second_path))

                self.assertEqual(window.pitch_control.value(), 0)
                self.assertEqual(window.tempo_control.value(), 100)
                self.assertEqual(window.volume_control.value(), 100)

    def test_loading_new_file_resets_channel_mix_state_without_song_settings(self) -> None:
        FakeSettings.auto_song_settings_value = False
        with tempfile.TemporaryDirectory() as tmpdir:
            first_path = Path(tmpdir, "first.mid")
            second_path = Path(tmpdir, "second.mid")
            write_multichannel_midi(first_path)
            write_multichannel_midi(second_path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(first_path)])
                window.player.set_channel_muted(0, True)
                window.player.set_channel_solo(1, True)
                window.player.set_channel_volume_percent(0, 80)
                window.player.set_channel_program(0, 10)
                window.player.set_channel_locked(1, True)

                window.load_file(str(second_path))

                self.assertEqual(window.player.muted_channels(), set())
                self.assertEqual(window.player.solo_channels(), set())
                self.assertEqual(window.player.channel_volume_percent(0), 100)
                self.assertIsNone(window.player.channel_program(0))
                self.assertEqual(window.player.locked_channels(), set())

    def test_bar_navigation_actions_seek_to_neighboring_bar(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "two-bars.mid")
            write_two_bar_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])

                window.next_bar_action.trigger()
                self.assertEqual(window.player._position, 1920)

                window.previous_bar_action.trigger()
                self.assertEqual(window.player._position, 0)

    def test_stop_menu_action_turns_off_notes(self) -> None:
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])

            window.stop_action.trigger()

            self.assertEqual(window.output.all_notes_off_count, 1)

    def test_status_bar_reports_load_and_playback_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "simple.mid")
            write_simple_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([])
                window.load_file(str(path))

                self.assertEqual(window.statusBar().currentMessage(), "Ready: simple.mid")
                self.assertTrue(window.findChild(QWidget, "playback_indicator_ready").property("active"))

                window.player._playing = True
                window.player.started.emit()
                self.assertEqual(window.statusBar().currentMessage(), "Playing")
                self.assertTrue(window.findChild(QWidget, "playback_indicator_playing").property("active"))

                window.pause_action.trigger()
                self.assertEqual(window.statusBar().currentMessage(), "Paused")
                self.assertTrue(window.findChild(QWidget, "playback_indicator_paused").property("active"))

                window.stop_action.trigger()
                self.assertEqual(window.statusBar().currentMessage(), "Stopped")
                self.assertTrue(window.findChild(QWidget, "playback_indicator_stopped").property("active"))

                window.player.finished.emit()
                self.assertEqual(window.statusBar().currentMessage(), "End of sequence")
                self.assertTrue(window.findChild(QWidget, "playback_indicator_stopped").property("active"))

    def test_status_bar_ready_message_shows_song_title_and_filename_when_they_differ(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "anthem.mid")
            write_titled_midi(path, "Grand Finale")

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([])
                window.load_file(str(path))

                self.assertEqual(window.statusBar().currentMessage(), "Ready: Grand Finale - anthem.mid")

    def test_playback_actions_are_disabled_until_file_load(self) -> None:
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])

            self.assertFalse(window.play_action.isEnabled())
            self.assertFalse(window.pause_action.isEnabled())
            self.assertFalse(window.previous_action.isEnabled())
            self.assertFalse(window.next_action.isEnabled())
            self.assertFalse(window.previous_bar_action.isEnabled())
            self.assertFalse(window.next_bar_action.isEnabled())
            self.assertTrue(window.stop_action.isEnabled())

    def test_playback_actions_update_after_file_load_and_selection(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            write_simple_midi(first)
            write_simple_midi(second)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(first), str(second)])

                self.assertTrue(window.play_action.isEnabled())
                self.assertFalse(window.pause_action.isEnabled())
                self.assertFalse(window.previous_action.isEnabled())
                self.assertTrue(window.next_action.isEnabled())
                self.assertTrue(window.previous_bar_action.isEnabled())
                self.assertTrue(window.next_bar_action.isEnabled())

                window.next_file()

                self.assertTrue(window.previous_action.isEnabled())
                self.assertFalse(window.next_action.isEnabled())
                self.assertTrue(window.move_up_action.isEnabled())
                self.assertFalse(window.move_down_action.isEnabled())

    def test_toolbar_play_pause_stop_actions_follow_playback_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "simple.mid")
            write_simple_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])

                self.assertTrue(window.play_action.isEnabled())
                self.assertFalse(window.pause_action.isEnabled())
                self.assertTrue(window.stop_action.isEnabled())

                window.player._playing = True
                window._playback_started()

                self.assertFalse(window.play_action.isEnabled())
                self.assertTrue(window.pause_action.isEnabled())
                self.assertTrue(window.stop_action.isEnabled())

                window.player._playing = False
                window._pause_requested = True
                window._playback_stopped()

                self.assertTrue(window.play_action.isEnabled())
                self.assertFalse(window.pause_action.isEnabled())
                self.assertTrue(window.stop_action.isEnabled())

    def test_playlist_reorder_actions_are_disabled_until_selection_allows_them(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            write_simple_midi(first)
            write_simple_midi(second)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([])
                self.assertFalse(window.move_up_action.isEnabled())
                self.assertFalse(window.move_down_action.isEnabled())
                self.assertFalse(window.sort_playlist_action.isEnabled())

                window.open_paths([first, second], remember_folder=True)
                self.assertFalse(window.move_up_action.isEnabled())
                self.assertTrue(window.move_down_action.isEnabled())
                self.assertTrue(window.sort_playlist_action.isEnabled())

                window.next_file()
                self.assertTrue(window.move_up_action.isEnabled())
                self.assertFalse(window.move_down_action.isEnabled())

    def test_playlist_dialog_action_opens_non_modal_window(self) -> None:
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])

            self.assertIsNone(window.playlist_dialog)

            window.playlist_dialog_action.trigger()

            self.assertIsNotNone(window.playlist_dialog)
            assert window.playlist_dialog is not None
            self.assertEqual(window.playlist_dialog.windowTitle(), "Manage Playlists")
            self.assertTrue(window.playlist_dialog.isVisible())

    def test_window_menu_actions_toggle_independent_windows(self) -> None:
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])

            window.window_playlist_action.setChecked(True)
            window.window_channels_action.setChecked(True)
            window.window_pianola_action.setChecked(True)
            window.window_lyrics_action.setChecked(True)

            self.assertIsNotNone(window.playlist_dialog)
            self.assertTrue(window.playlist_dialog.isVisible())
            self.assertIsNotNone(window.channels_dialog)
            self.assertTrue(window.channels_dialog.isVisible())
            self.assertIsNotNone(window.pianola_dialog)
            self.assertTrue(window.pianola_dialog.isVisible())
            self.assertIsNotNone(window.lyrics_dialog)
            self.assertTrue(window.lyrics_dialog.isVisible())

            window.window_playlist_action.setChecked(False)
            window.window_channels_action.setChecked(False)
            window.window_pianola_action.setChecked(False)
            window.window_lyrics_action.setChecked(False)

            self.assertFalse(window.playlist_dialog.isVisible())
            self.assertFalse(window.channels_dialog.isVisible())
            self.assertFalse(window.pianola_dialog.isVisible())
            self.assertFalse(window.lyrics_dialog.isVisible())

    def test_window_menu_state_reflects_current_visible_windows(self) -> None:
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])
            window.playlist_dialog_action.trigger()
            window.channels_action.trigger()

            window._refresh_window_menu_state()

            self.assertTrue(window.window_playlist_action.isChecked())
            self.assertTrue(window.window_channels_action.isChecked())
            self.assertFalse(window.window_pianola_action.isChecked())
            self.assertFalse(window.window_lyrics_action.isChecked())

    def test_playlist_dialog_stays_in_sync_with_main_playlist_selection(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            write_simple_midi(first)
            write_simple_midi(second)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(first), str(second)])
                window.playlist_dialog_action.trigger()

                assert window.playlist_dialog is not None
                dialog = window.playlist_dialog
                self.assertEqual(dialog.list_widget.count(), 2)
                self.assertEqual(dialog.list_widget.currentRow(), 0)

                dialog.list_widget.setCurrentRow(1)

                self.assertEqual(window.playlist.currentRow(), 1)
                self.assertEqual(dialog.list_widget.currentRow(), 1)

                window.previous_file()

                self.assertEqual(window.playlist.currentRow(), 0)
                self.assertEqual(dialog.list_widget.currentRow(), 0)

    def test_playlist_dialog_buttons_reuse_main_playlist_actions(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            write_simple_midi(first)
            write_simple_midi(second)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(first), str(second)])
                window.playlist_dialog_action.trigger()

                assert window.playlist_dialog is not None
                dialog = window.playlist_dialog
                dialog.list_widget.setCurrentRow(0)
                dialog.move_down_button.click()

                self.assertEqual(window.playlist.item(0).data(Qt.ItemDataRole.UserRole), str(second))
                self.assertEqual(dialog.list_widget.item(0).data(Qt.ItemDataRole.UserRole), str(second))
                self.assertEqual(window.playlist.currentRow(), 1)

                dialog.remove_button.click()

                self.assertEqual(window.playlist.count(), 1)
                self.assertEqual(dialog.list_widget.count(), 1)
                self.assertEqual(window.playlist.item(0).data(Qt.ItemDataRole.UserRole), str(second))

    def test_playlist_dialog_title_tracks_playlist_file_and_unsaved_marker(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            write_simple_midi(first)
            write_simple_midi(second)
            playlist_path = Path(tmpdir, "examples.lst")
            playlist_path.write_text(f"{first}\n{second}\n", encoding="utf-8")

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([])
                window.load_playlist_file(playlist_path)
                window.playlist_dialog_action.trigger()

                assert window.playlist_dialog is not None
                self.assertEqual(window.playlist_dialog.windowTitle(), "Manage Playlists: examples.lst")

                window.add_file(str(first.parent / "third.mid"), mark_modified=False)

                third = first.parent / "third.mid"
                write_simple_midi(third)
                window.add_file(str(third))
                self.assertEqual(window.playlist_dialog.windowTitle(), "Manage Playlists: examples.lst (*)")

    def test_playlist_dialog_randomize_button_reorders_playlist(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            third = Path(tmpdir, "third.mid")
            write_simple_midi(first)
            write_simple_midi(second)
            write_simple_midi(third)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
                patch("dmidiplayer_py.app.random.shuffle", side_effect=lambda items: items.reverse()),
            ):
                window = MainWindow([str(first), str(second), str(third)])
                window.playlist_dialog_action.trigger()

                assert window.playlist_dialog is not None
                dialog = window.playlist_dialog
                dialog.randomize_button.click()

                self.assertEqual(
                    [window.playlist.item(row).data(Qt.ItemDataRole.UserRole) for row in range(window.playlist.count())],
                    [str(third), str(second), str(first)],
                )
                self.assertEqual(
                    [dialog.list_widget.item(row).data(Qt.ItemDataRole.UserRole) for row in range(dialog.list_widget.count())],
                    [str(third), str(second), str(first)],
                )
                self.assertEqual(window.statusBar().currentMessage(), "Playlist randomized")

    def test_move_selected_playlist_item_updates_order_and_title(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            third = Path(tmpdir, "third.mid")
            write_simple_midi(first)
            write_simple_midi(second)
            write_simple_midi(third)
            playlist_path = Path(tmpdir, "setlist.lst")
            playlist_path.write_text(f"{first}\n{second}\n{third}\n", encoding="utf-8")

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([])
                window.load_playlist_file(playlist_path)
                window.next_file()

                window.move_up_action.trigger()

                self.assertEqual(window.playlist.item(0).data(Qt.ItemDataRole.UserRole), str(second))
                self.assertEqual(window.playlist.item(1).data(Qt.ItemDataRole.UserRole), str(first))
                self.assertEqual(window.playlist.currentRow(), 0)
                self.assertEqual(window.windowTitle(), "second.mid [1/3] - *setlist.lst - dmidiplayer PyQt6")

    def test_playlist_rows_can_be_reordered_by_drag_and_drop(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            third = Path(tmpdir, "third.mid")
            write_simple_midi(first)
            write_simple_midi(second)
            write_simple_midi(third)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(first), str(second), str(third)])
                self.assertEqual(
                    window.playlist.dragDropMode(),
                    QAbstractItemView.DragDropMode.InternalMove,
                )
                self.assertEqual(
                    window.playlist.defaultDropAction(),
                    Qt.DropAction.MoveAction,
                )

                window.playlist.setCurrentRow(0)
                window.playlist.model().moveRow(QModelIndex(), 0, QModelIndex(), 3)
                self.app.processEvents()

                self.assertEqual(
                    [window.playlist.item(row).data(Qt.ItemDataRole.UserRole) for row in range(3)],
                    [str(second), str(third), str(first)],
                )
                self.assertEqual(window.playlist.currentRow(), 2)
                self.assertEqual(window._current_file, str(first))
                self.assertEqual(window.statusBar().currentMessage(), "Playlist reordered")

    def test_playlist_dialog_drag_reorder_syncs_main_list_and_marks_dirty(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            third = Path(tmpdir, "third.mid")
            write_simple_midi(first)
            write_simple_midi(second)
            write_simple_midi(third)
            playlist_path = Path(tmpdir, "setlist.lst")
            playlist_path.write_text(f"{first}\n{second}\n{third}\n", encoding="utf-8")

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([])
                window.load_playlist_file(playlist_path)
                window.playlist_dialog_action.trigger()
                assert window.playlist_dialog is not None
                dialog = window.playlist_dialog

                dialog.list_widget.setCurrentRow(0)
                dialog.list_widget.model().moveRow(QModelIndex(), 0, QModelIndex(), 3)
                self.app.processEvents()

                expected = [str(second), str(third), str(first)]
                self.assertEqual(
                    [window.playlist.item(row).data(Qt.ItemDataRole.UserRole) for row in range(3)],
                    expected,
                )
                self.assertEqual(
                    [dialog.list_widget.item(row).data(Qt.ItemDataRole.UserRole) for row in range(3)],
                    expected,
                )
                self.assertEqual(window.playlist.currentRow(), 2)
                self.assertEqual(window._current_file, str(first))
                self.assertEqual(dialog.windowTitle(), "Manage Playlists: setlist.lst (*)")
                self.assertEqual(window.statusBar().currentMessage(), "Playlist reordered")

    def test_sort_playlist_action_orders_rows_alphabetically_and_keeps_selection(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            zulu = Path(tmpdir, "zulu.mid")
            bravo = Path(tmpdir, "bravo.mid")
            alpha = Path(tmpdir, "alpha.mid")
            write_simple_midi(zulu)
            write_simple_midi(bravo)
            write_simple_midi(alpha)
            playlist_path = Path(tmpdir, "setlist.lst")
            playlist_path.write_text(f"{zulu}\n{bravo}\n{alpha}\n", encoding="utf-8")

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([])
                window.load_playlist_file(playlist_path)
                window.load_file(str(bravo))

                window.sort_playlist_action.trigger()

                self.assertEqual(
                    [window.playlist.item(row).data(Qt.ItemDataRole.UserRole) for row in range(window.playlist.count())],
                    [str(alpha), str(bravo), str(zulu)],
                )
                self.assertEqual(window.playlist.currentRow(), 1)
                self.assertEqual(window.windowTitle(), "bravo.mid [2/3] - *setlist.lst - dmidiplayer PyQt6")
                self.assertEqual(window.statusBar().currentMessage(), "Playlist sorted")

    def test_playlist_remove_selected_action_loads_neighbor_when_current_song_is_removed(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            write_simple_midi(first)
            write_simple_midi(second)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(first), str(second)])

                window.remove_selected_action.trigger()

                self.assertEqual(window.playlist.count(), 1)
                self.assertEqual(window.playlist.currentItem().data(Qt.ItemDataRole.UserRole), str(second))
                self.assertEqual(window.windowTitle(), "second.mid - dmidiplayer PyQt6")

    def test_playlist_clear_action_resets_loaded_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "solo.mid")
            write_simple_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])

                window.clear_playlist_action.trigger()

                self.assertEqual(window.playlist.count(), 0)
                self.assertEqual(window.windowTitle(), "dmidiplayer PyQt6")
                self.assertEqual(window.title_label.text(), "No file loaded")
                self.assertFalse(window.position.isEnabled())
                self.assertFalse(window.play_action.isEnabled())
                self.assertFalse(window.clear_playlist_action.isEnabled())
                self.assertEqual(window.statusBar().currentMessage(), "Playlist cleared")

    def test_window_title_tracks_current_song_and_playlist_position(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            write_simple_midi(first)
            write_simple_midi(second)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([])

                self.assertEqual(window.windowTitle(), "dmidiplayer PyQt6")

                window.open_paths([first, second], remember_folder=True)
                self.assertEqual(window.windowTitle(), "first.mid [1/2] - dmidiplayer PyQt6")

                window.next_file()
                self.assertEqual(window.windowTitle(), "second.mid [2/2] - dmidiplayer PyQt6")

    def test_window_title_uses_song_name_without_playlist_context_for_single_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "solo.mid")
            write_simple_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])

                self.assertEqual(window.windowTitle(), "solo.mid - dmidiplayer PyQt6")

    def test_save_playlist_file_uses_relative_entries_when_possible(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            songs = Path(tmpdir, "songs")
            songs.mkdir()
            first = songs / "first.mid"
            second = songs / "second.mid"
            playlist_path = Path(tmpdir, "setlist.lst")
            write_simple_midi(first)
            write_simple_midi(second)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(first), str(second)])
                window.save_playlist_file(playlist_path)

                self.assertEqual(playlist_path.read_text(encoding="utf-8"), "songs/first.mid\nsongs/second.mid\n")
                self.assertEqual(FakeSettings.playlist_path_value, playlist_path)

    def test_load_playlist_file_resolves_relative_entries_and_remembers_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            songs = Path(tmpdir, "songs")
            songs.mkdir()
            first = songs / "first.mid"
            second = songs / "second.mid"
            write_simple_midi(first)
            write_simple_midi(second)
            playlist_path = Path(tmpdir, "setlist.lst")
            playlist_path.write_text("songs/first.mid\nsongs/second.mid\n", encoding="utf-8")

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([])
                loaded = window.load_playlist_file(playlist_path)

                self.assertEqual(loaded, [first, second])
                self.assertEqual(window.playlist.count(), 2)
                self.assertEqual(window.windowTitle(), "first.mid [1/2] - setlist.lst - dmidiplayer PyQt6")
                self.assertEqual(FakeSettings.playlist_path_value, playlist_path)

    def test_saved_playlist_title_shows_unsaved_marker_after_modification(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            third = Path(tmpdir, "third.mid")
            write_simple_midi(first)
            write_simple_midi(second)
            write_simple_midi(third)
            playlist_path = Path(tmpdir, "setlist.lst")
            playlist_path.write_text(f"{first}\n{second}\n", encoding="utf-8")

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([])
                window.load_playlist_file(playlist_path)
                window.add_file(str(third))

                self.assertEqual(window.windowTitle(), "first.mid [1/3] - *setlist.lst - dmidiplayer PyQt6")

    def test_load_playlist_file_keeps_absolute_entries(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            write_simple_midi(first)
            write_simple_midi(second)
            playlist_path = Path(tmpdir, "absolute.lst")
            playlist_path.write_text(f"{first}\n{second}\n", encoding="utf-8")

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([])
                loaded = window.load_playlist_file(playlist_path)

                self.assertEqual(loaded, [first, second])
                self.assertEqual(window.playlist.item(0).data(Qt.ItemDataRole.UserRole), str(first))
                self.assertEqual(window.playlist.item(1).data(Qt.ItemDataRole.UserRole), str(second))

    def test_file_open_autoplays_by_default(self) -> None:
        FakeSettings.auto_play_on_load_value = True
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "open-auto.mid")
            write_simple_midi(path)
            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
                patch(
                    "dmidiplayer_py.app.QFileDialog.getOpenFileNames",
                    return_value=([str(path)], ""),
                ),
            ):
                window = MainWindow([])
                window.open_files()
                self.assertTrue(window.player._playing)
                window.stop()
                window.close()

    def test_file_open_can_disable_autoplay_from_preferences(self) -> None:
        FakeSettings.auto_play_on_load_value = False
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "open-manual.mid")
            write_simple_midi(path)
            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
                patch(
                    "dmidiplayer_py.app.QFileDialog.getOpenFileNames",
                    return_value=([str(path)], ""),
                ),
            ):
                window = MainWindow([])
                window.open_files()
                self.assertFalse(window.player._playing)
                window.close()

    def test_auto_play_on_load_preference_starts_playback(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "auto.mid")
            write_simple_midi(path)
            FakeSettings.auto_play_on_load_value = True

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([])
                window.load_file(str(path))

                self.assertTrue(window.player._playing)
                self.assertEqual(window.statusBar().currentMessage(), "Playing")

    def test_playback_preference_actions_persist_in_settings(self) -> None:
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])

            window.auto_play_on_load_action.setChecked(True)
            window.auto_advance_playlist_action.setChecked(False)

            self.assertTrue(FakeSettings.auto_play_on_load_value)
            self.assertFalse(FakeSettings.playlist_auto_advance_value)
            self.assertTrue(window.auto_play_on_load)
            self.assertFalse(window.auto_advance_playlist)

    def test_preferences_dialog_loads_current_settings_and_restores_defaults(self) -> None:
        FakeSettings.percussion_channel_value = 3
        FakeSettings.solo_volume_reduction_value = 35
        FakeSettings.auto_play_on_load_value = True
        FakeSettings.playlist_auto_advance_value = False
        FakeSettings.auto_song_settings_value = True
        FakeSettings.force_dark_mode_value = True
        FakeSettings.use_internal_icon_theme_value = True
        FakeSettings.toolbar_button_style_value = "text_under"
        FakeSettings.qt_style_value = "Fusion"
        FakeSettings.midi_reset_before_playback_value = True
        FakeSettings.lyrics_font_family_value = "Monospace"
        FakeSettings.lyrics_font_size_value = 18
        FakeSettings.lyrics_future_color_value = "#16a34a"
        FakeSettings.lyrics_past_color_value = "#9ca3af"
        FakeSettings.pianola_color_mode_value = "channel"
        FakeSettings.pianola_single_color_value = "#16a34a"
        FakeSettings.pianola_velocity_tinting_value = False
        FakeSettings.pianola_note_label_mode_value = "always"
        FakeSettings.pianola_note_font_family_value = "Monospace"
        FakeSettings.pianola_note_font_size_value = 11
        FakeSettings.pianola_octave_designation_value = "yamaha"
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])
            dialog = window._create_preferences_dialog()

            self.assertIsInstance(dialog, PreferencesDialog)
            self.assertEqual(dialog.tabs.tabText(0), "General")
            self.assertEqual(dialog.tabs.tabText(1), "Lyrics")
            self.assertEqual(dialog.tabs.tabText(2), "Player Piano")
            self.assertEqual(dialog.general_percussion_channel.value(), 3)
            self.assertEqual(dialog.general_solo_volume_reduction.value(), 35)
            self.assertTrue(dialog.general_auto_play_on_load.isChecked())
            self.assertFalse(dialog.general_playlist_auto_advance.isChecked())
            self.assertTrue(dialog.general_auto_song_settings.isChecked())
            self.assertTrue(dialog.general_force_dark_mode.isChecked())
            self.assertTrue(dialog.general_use_internal_icon_theme.isChecked())
            self.assertEqual(dialog.general_qt_style.currentData(), "Fusion")
            self.assertTrue(dialog.general_midi_reset_before_playback.isChecked())
            self.assertIn("Mono", dialog.lyrics_font_family.currentFont().family())
            self.assertEqual(dialog.lyrics_font_size.value(), 18)
            self.assertEqual(dialog.lyrics_future_color.currentData(), "#16a34a")
            self.assertEqual(dialog.lyrics_past_color.currentData(), "#9ca3af")
            self.assertEqual(dialog.pianola_color_mode.currentData(), "channel")
            self.assertEqual(dialog.pianola_single_color.currentData(), "#16a34a")
            self.assertFalse(dialog.pianola_velocity_tinting.isChecked())
            self.assertEqual(dialog.pianola_note_label_mode.currentData(), "always")
            self.assertIn("Mono", dialog.pianola_note_font_family.currentFont().family())
            self.assertEqual(dialog.pianola_note_font_size.value(), 11)
            self.assertEqual(dialog.pianola_octave_designation.currentData(), "yamaha")

            dialog.restore_defaults()

            self.assertEqual(dialog.general_percussion_channel.value(), 10)
            self.assertEqual(dialog.general_solo_volume_reduction.value(), 50)
            self.assertTrue(dialog.general_auto_play_on_load.isChecked())
            self.assertTrue(dialog.general_playlist_auto_advance.isChecked())
            self.assertTrue(dialog.general_auto_song_settings.isChecked())
            self.assertFalse(dialog.general_force_dark_mode.isChecked())
            self.assertFalse(dialog.general_use_internal_icon_theme.isChecked())
            self.assertEqual(dialog.general_qt_style.currentData(), "system")
            self.assertFalse(dialog.general_midi_reset_before_playback.isChecked())
            self.assertIn("Sans", dialog.lyrics_font_family.currentFont().family())
            self.assertEqual(dialog.lyrics_font_size.value(), 36)
            self.assertEqual(dialog.lyrics_future_color.currentData(), "#2563eb")
            self.assertEqual(dialog.lyrics_past_color.currentData(), "#6b7280")
            self.assertEqual(dialog.pianola_color_mode.currentData(), "blue")
            self.assertEqual(dialog.pianola_single_color.currentData(), "#1d4ed8")
            self.assertTrue(dialog.pianola_velocity_tinting.isChecked())
            self.assertEqual(dialog.pianola_note_label_mode.currentData(), "never")
            self.assertIn("Sans", dialog.pianola_note_font_family.currentFont().family())
            self.assertEqual(dialog.pianola_note_font_size.value(), 8)
            self.assertEqual(dialog.pianola_octave_designation.currentData(), "scientific")

    def test_preferences_dialog_applies_values_to_window_and_settings(self) -> None:
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])

            window._apply_preferences(
                12,
                40,
                True,
                False,
                True,
                True,
                True,
                "Fusion",
                True,
                "Monospace",
                16,
                "#16a34a",
                "#9ca3af",
                "channel",
                "#7c3aed",
                False,
                "minimal",
                "Monospace",
                12,
                "yamaha",
            )

            self.assertEqual(window.player.percussion_channel, 12)
            self.assertEqual(window.percussion_channel_control.value(), 12)
            self.assertEqual(window.solo_volume_reduction, 40)
            self.assertTrue(window.auto_play_on_load)
            self.assertFalse(window.auto_advance_playlist)
            self.assertTrue(window.auto_song_settings)
            self.assertTrue(window.force_dark_mode)
            self.assertTrue(window.use_internal_icon_theme)
            self.assertEqual(window.qt_style, "Fusion")
            self.assertTrue(window.player.send_reset_before_playback)
            self.assertEqual(window.lyrics_font_family, "Monospace")
            self.assertEqual(window.lyrics_font_size, 16)
            self.assertEqual(window.lyrics_future_color, "#16a34a")
            self.assertEqual(window.lyrics_past_color, "#9ca3af")
            self.assertEqual(window.pianola_color_mode, "channel")
            self.assertEqual(window.pianola_single_color, "#7c3aed")
            self.assertFalse(window.pianola_velocity_tinting)
            self.assertEqual(window.pianola_note_label_mode, "minimal")
            self.assertEqual(window.pianola_note_font_family, "Monospace")
            self.assertEqual(window.pianola_note_font_size, 12)
            self.assertEqual(window.pianola_octave_designation, "yamaha")
            self.assertEqual(FakeSettings.percussion_channel_value, 12)
            self.assertEqual(FakeSettings.solo_volume_reduction_value, 40)
            self.assertTrue(FakeSettings.auto_play_on_load_value)
            self.assertFalse(FakeSettings.playlist_auto_advance_value)
            self.assertTrue(FakeSettings.auto_song_settings_value)
            self.assertTrue(FakeSettings.force_dark_mode_value)
            self.assertTrue(FakeSettings.use_internal_icon_theme_value)
            self.assertEqual(FakeSettings.qt_style_value, "Fusion")
            self.assertTrue(FakeSettings.midi_reset_before_playback_value)
            self.assertEqual(FakeSettings.lyrics_font_family_value, "Monospace")
            self.assertEqual(FakeSettings.lyrics_font_size_value, 16)
            self.assertEqual(FakeSettings.lyrics_future_color_value, "#16a34a")
            self.assertEqual(FakeSettings.lyrics_past_color_value, "#9ca3af")
            self.assertEqual(FakeSettings.pianola_color_mode_value, "channel")
            self.assertEqual(FakeSettings.pianola_single_color_value, "#7c3aed")
            self.assertFalse(FakeSettings.pianola_velocity_tinting_value)
            self.assertEqual(FakeSettings.pianola_note_label_mode_value, "minimal")
            self.assertEqual(FakeSettings.pianola_note_font_family_value, "Monospace")
            self.assertEqual(FakeSettings.pianola_note_font_size_value, 12)
            self.assertEqual(FakeSettings.pianola_octave_designation_value, "yamaha")
            self.assertEqual(window.statusBar().currentMessage(), "Preferences updated")

    def test_lyrics_dialog_uses_saved_display_preferences(self) -> None:
        FakeSettings.lyrics_font_family_value = "Monospace"
        FakeSettings.lyrics_font_size_value = 17
        FakeSettings.lyrics_future_color_value = "#16a34a"
        FakeSettings.lyrics_past_color_value = "#9ca3af"
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "timed-lyrics.mid")
            write_timed_lyrics_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_lyrics_dialog()

                self.assertEqual(dialog.browser.font().family(), "Monospace")
                self.assertEqual(dialog.browser.font().pointSize(), 17)
                dialog.filter_combo.setCurrentIndex(dialog.filter_combo.findData("lyrics"))
                dialog.set_current_tick(120)
                html = dialog.browser.toHtml()
                self.assertIn("#16a34a", html)
                self.assertIn("#9ca3af", html)

    def test_pianola_dialog_uses_saved_display_preferences(self) -> None:
        FakeSettings.pianola_color_mode_value = "blue"
        FakeSettings.pianola_single_color_value = "#16a34a"
        FakeSettings.pianola_velocity_tinting_value = False
        FakeSettings.pianola_note_label_mode_value = "minimal"
        FakeSettings.pianola_note_font_family_value = "Monospace"
        FakeSettings.pianola_note_font_size_value = 13
        FakeSettings.pianola_octave_designation_value = "yamaha"
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "ranges.mid")
            write_track_range_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_pianola_dialog()
                keyboard_one = dialog.findChild(PianoKeyboard, "pianola_channel_keyboard_1")

                self.assertEqual(dialog.color_mode_combo.currentData(), "blue")
                self.assertEqual(dialog.note_labels_combo.currentData(), "minimal")
                self.assertEqual(dialog._single_highlight_color, "#16a34a")
                self.assertFalse(dialog._velocity_tinting)
                self.assertIn("Mono", dialog._note_label_font.family())
                self.assertEqual(dialog._note_label_font.pointSize(), 13)
                self.assertEqual(dialog.octave_designation_combo.currentData(), "yamaha")
                self.assertEqual(keyboard_one._note_label_mode, "minimal")
                self.assertFalse(keyboard_one._velocity_tinting_enabled)
                self.assertEqual(keyboard_one._white_high_color.name(), "#16a34a")
                self.assertIn("Mono", keyboard_one._note_label_font.family())
                self.assertEqual(keyboard_one._note_label_font.pointSize(), 13)
                self.assertEqual(keyboard_one.note_label(60), "C3")

    def test_song_settings_can_be_saved_and_loaded(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "song.mid")
            write_multichannel_midi(path)
            settings_dir = Path(tmpdir, ".dmidiplayer")

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
                patch.object(MainWindow, "_song_settings_dir", return_value=settings_dir),
            ):
                window = MainWindow([str(path)])
                window.pitch_control.setValue(-2)
                window.tempo_control.setValue(120)
                window.volume_control.setValue(90)
                window.lyrics_encoding = "latin-1"
                window._set_channel_label(0, "Piano")
                window.player.set_channel_volume_percent(0, 80)
                window.player.set_channel_program(0, 10)
                window.player.set_channel_solo(0, True)
                window.player.set_channel_muted(1, True)
                window.player.set_channel_locked(1, True)

                window.save_song_settings()

                cfg_path = settings_dir / "song.mid.cfg"
                self.assertTrue(cfg_path.exists())
                text = cfg_path.read_text(encoding="utf-8")
                self.assertIn("encoding = latin-1", text)
                self.assertIn(f"file = {path}", text)
                self.assertIn("label = Piano", text)

                window.pitch_control.setValue(3)
                window.tempo_control.setValue(105)
                window.volume_control.setValue(110)
                window.lyrics_encoding = None
                window._set_channel_label(0, "Changed")
                window.player.set_channel_volume_percent(0, 100)
                window.player.set_channel_program(0, 22)
                window.player.set_channel_solo(0, False)
                window.player.set_channel_muted(1, False)
                window.player.set_channel_locked(1, False)

                window.load_song_settings()

                self.assertEqual(window.player.pitch_shift, -2)
                self.assertEqual(window.player.tempo_percent, 120)
                self.assertEqual(window.player.volume_percent, 90)
                self.assertEqual(window.lyrics_encoding, "latin-1")
                self.assertEqual(window.player.sequence.text_encoding(), "latin-1")
                self.assertEqual(window.channel_labels[0], "Piano")
                self.assertEqual(window.player.channel_volume_percent(0), 80)
                self.assertEqual(window.player.channel_program(0), 10)
                self.assertEqual(window.player.solo_channels(), {0})
                self.assertEqual(window.player.muted_channels(), {1})
                self.assertEqual(window.player.locked_channels(), {1})

    def test_song_settings_database_restores_volume_and_history(self) -> None:
        FakeSettings.auto_song_settings_value = True
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "song.mid")
            write_multichannel_midi(path)
            settings_dir = Path(tmpdir, ".dmidiplayer")
            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
                patch.object(MainWindow, "_song_settings_dir", return_value=settings_dir),
            ):
                window = MainWindow([str(path)])
                window.player.set_channel_volume_percent(0, 42)
                window._flush_song_settings()
                store = window._get_song_store()
                self.assertTrue((settings_dir / "song-settings.sqlite3").exists())
                history = store.known_files()
                expected = str(path.resolve())
                self.assertEqual([row["path"] for row in history], [expected])
                window.close()

                restored = MainWindow([str(path)])
                self.assertEqual(restored.player.channel_volume_percent(0), 42)
                self.assertEqual(
                    restored._get_song_store().known_files()[0]["open_count"], 2
                )
                restored.close()

    def test_song_settings_can_auto_load_for_a_song(self) -> None:
        FakeSettings.auto_song_settings_value = True
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "song.mid")
            write_multichannel_midi(path)
            settings_dir = Path(tmpdir, ".dmidiplayer")
            settings_dir.mkdir(parents=True, exist_ok=True)
            (settings_dir / "song.mid.cfg").write_text(
                "\n".join(
                    [
                        "[song]",
                        f"file = {path}",
                        "encoding = cp1252",
                        "transpose = -1",
                        "tempo = 115",
                        "volume = 85",
                        "",
                        "[channel1]",
                        "label = Lead",
                        "volume = 75",
                        "program = 12",
                        "solo = true",
                        "mute = false",
                        "lock = true",
                    ]
                ),
                encoding="utf-8",
            )

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
                patch.object(MainWindow, "_song_settings_dir", return_value=settings_dir),
            ):
                window = MainWindow([str(path)])

                self.assertEqual(window.player.pitch_shift, -1)
                self.assertEqual(window.player.tempo_percent, 115)
                self.assertEqual(window.player.volume_percent, 85)
                self.assertEqual(window.lyrics_encoding, "cp1252")
                self.assertEqual(window.player.sequence.text_encoding(), "cp1252")
                self.assertEqual(window.channel_labels[0], "Lead")
                self.assertEqual(window.player.channel_volume_percent(0), 75)
                self.assertEqual(window.player.channel_program(0), 12)
                self.assertEqual(window.player.solo_channels(), {0})
                self.assertEqual(window.player.locked_channels(), {0})

    def test_cpp_song_settings_file_is_not_overwritten(self) -> None:
        FakeSettings.auto_song_settings_value = True
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "song.mid")
            write_multichannel_midi(path)
            settings_dir = Path(tmpdir, ".dmidiplayer")
            settings_dir.mkdir()
            cpp_cfg = settings_dir / "song.mid.cfg"
            cpp_text = "\n".join(
                [
                    "[Global]",
                    f"file={path}",
                    "pitch=0",
                    "timeskew=100",
                    "volume=100",
                    "",
                    "[MIDI%20Channel%20%201]",
                    "level=80",
                    "name=C++ label",
                ]
            )
            cpp_cfg.write_text(cpp_text, encoding="utf-8")
            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
                patch.object(MainWindow, "_song_settings_dir", return_value=settings_dir),
            ):
                window = MainWindow([str(path)])
                self.assertEqual(window.channel_labels[0], "C++ label")
                self.assertEqual(window.player.channel_volume_percent(0), 80)
                window.player.set_channel_volume_percent(0, 33)
                window.close()
            self.assertEqual(cpp_cfg.read_text(encoding="utf-8"), cpp_text)
            self.assertTrue((settings_dir / "song-settings.sqlite3").exists())

    def test_saved_qt_style_is_applied_on_startup(self) -> None:
        if "Fusion" not in available_qt_styles():
            self.skipTest("Fusion style is not available")
        original_style = QApplication.style().objectName()
        FakeSettings.qt_style_value = "Fusion"
        try:
            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([])
                self.assertEqual(window.qt_style, "Fusion")
                self.assertEqual(QApplication.style().objectName().casefold(), "fusion")
        finally:
            QApplication.setStyle(original_style)

    def test_saved_force_dark_mode_is_applied_on_startup(self) -> None:
        original_palette = QPalette(QApplication.palette())
        FakeSettings.force_dark_mode_value = True
        try:
            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                MainWindow([])
                self.assertEqual(
                    QApplication.palette().color(QPalette.ColorRole.Window).name(),
                    "#1f2937",
                )
        finally:
            QApplication.setPalette(original_palette)

    def test_saved_internal_icon_theme_is_applied_on_startup(self) -> None:
        FakeSettings.use_internal_icon_theme_value = True
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])
            self.assertTrue(window.use_internal_icon_theme)
            self.assertFalse(window.open_action.icon().isNull())

    def test_toolbar_button_style_actions_apply_and_persist(self) -> None:
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])

            window.toolbar_text_under_action.trigger()
            self.assertEqual(window.playback_toolbar.toolButtonStyle(), Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            self.assertEqual(FakeSettings.toolbar_button_style_value, "text_under")
            self.assertTrue(window.toolbar_text_under_action.isChecked())

            window.toolbar_icon_only_action.trigger()
            self.assertEqual(window.playback_toolbar.toolButtonStyle(), Qt.ToolButtonStyle.ToolButtonIconOnly)
            self.assertEqual(FakeSettings.toolbar_button_style_value, "icon_only")
            self.assertTrue(window.toolbar_icon_only_action.isChecked())

    def test_saved_toolbar_button_style_is_applied_on_startup(self) -> None:
        FakeSettings.toolbar_button_style_value = "text_beside"
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])
            self.assertEqual(window.toolbar_button_style, "text_beside")
            self.assertEqual(window.playback_toolbar.toolButtonStyle(), Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            self.assertTrue(window.toolbar_text_beside_action.isChecked())

    def test_toolbar_customization_dialog_can_add_remove_and_reorder_actions(self) -> None:
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])
            dialog = window._create_toolbar_customization_dialog()

            self.assertIsInstance(dialog, ToolbarCustomizationDialog)
            self.assertGreater(dialog.available_list.count(), 0)
            self.assertGreater(dialog.selected_list.count(), 0)

            dialog.available_list.setCurrentRow(0)
            added_label = dialog.available_list.currentItem().text()
            dialog.add_selected_action()
            self.assertIn(added_label, [dialog.selected_list.item(i).text() for i in range(dialog.selected_list.count())])

            dialog.selected_list.setCurrentRow(dialog.selected_list.count() - 1)
            dialog.move_selected_action(-1)
            self.assertEqual(dialog.selected_list.currentRow(), dialog.selected_list.count() - 2)

            first_selected = dialog.selected_list.item(0).text()
            dialog.selected_list.setCurrentRow(0)
            dialog.remove_selected_action()
            self.assertIn(first_selected, [dialog.available_list.item(i).text() for i in range(dialog.available_list.count())])

    def test_toolbar_customization_applies_and_persists_action_order(self) -> None:
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])

            window._apply_toolbar_actions(["play_action", "stop_action", "open_action"])

            self.assertEqual(window.toolbar_action_ids, ["play_action", "stop_action", "open_action"])
            self.assertEqual(FakeSettings.toolbar_actions_value, ["play_action", "stop_action", "open_action"])
            self.assertEqual(
                [action.objectName() for action in window.playback_toolbar.actions()],
                ["play_action", "stop_action", "open_action"],
            )

    def test_saved_toolbar_actions_are_applied_on_startup(self) -> None:
        FakeSettings.toolbar_actions_value = ["play_action", "pause_action", "stop_action"]
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])
            self.assertEqual(window.toolbar_action_ids, ["play_action", "pause_action", "stop_action"])
            self.assertEqual(
                [action.objectName() for action in window.playback_toolbar.actions()],
                ["play_action", "pause_action", "stop_action"],
            )

    def test_repeat_playlist_restarts_from_first_song_at_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            write_simple_midi(first)
            write_simple_midi(second)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(first), str(second)])
                window.next_file()
                window.repeat_playlist_action.setChecked(True)

                window.player.finished.emit()

                self.assertEqual(window.playlist.currentRow(), 0)
                self.assertEqual(window.windowTitle(), "first.mid [1/2] - dmidiplayer PyQt6")
                # Auto-advance deliberately started the first song again.
                # Do not leave a repeating playlist playing while the other
                # tests process Qt events.
                window.repeat_playlist_action.setChecked(False)
                window.stop()

    def test_playlist_auto_advance_preference_can_disable_end_of_song_navigation(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            write_simple_midi(first)
            write_simple_midi(second)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(first), str(second)])
                window.auto_advance_playlist_action.setChecked(False)

                window.player.finished.emit()

                self.assertEqual(window.playlist.currentRow(), 0)
                self.assertEqual(window.statusBar().currentMessage(), "End of sequence")

    def test_end_of_sequence_message_remains_when_repeat_playlist_is_disabled(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            write_simple_midi(first)
            write_simple_midi(second)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(first), str(second)])
                window.next_file()
                window.repeat_playlist_action.setChecked(False)

                window.player.finished.emit()

                self.assertEqual(window.playlist.currentRow(), 1)
                self.assertEqual(window.statusBar().currentMessage(), "End of sequence")

    def test_shuffle_playlist_changes_manual_next_target(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            third = Path(tmpdir, "third.mid")
            write_simple_midi(first)
            write_simple_midi(second)
            write_simple_midi(third)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
                patch("dmidiplayer_py.app.random.choice", return_value=2),
            ):
                window = MainWindow([str(first), str(second), str(third)])
                window.shuffle_playlist_action.setChecked(True)

                window.next_file()

                self.assertEqual(window.playlist.currentRow(), 2)
                self.assertEqual(window.windowTitle(), "third.mid [3/3] - dmidiplayer PyQt6")

    def test_shuffle_playlist_changes_auto_advance_target(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            first = Path(tmpdir, "first.mid")
            second = Path(tmpdir, "second.mid")
            third = Path(tmpdir, "third.mid")
            write_simple_midi(first)
            write_simple_midi(second)
            write_simple_midi(third)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
                patch("dmidiplayer_py.app.random.choice", return_value=0),
            ):
                window = MainWindow([str(first), str(second), str(third)])
                window.next_file()
                window.shuffle_playlist_action.setChecked(True)

                window.player.finished.emit()

                self.assertEqual(window.playlist.currentRow(), 0)
                self.assertEqual(window.windowTitle(), "first.mid [1/3] - dmidiplayer PyQt6")
                window.shuffle_playlist_action.setChecked(False)
                window.stop()

    def test_saved_midi_destination_is_reconnected_on_startup(self) -> None:
        FakeSettings.midi_destination_value = "129:0"
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeAlsaBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])

            self.assertEqual(window.output.connected_connections()[0].name, "129:0 Hardware Synth: MIDI")
            self.assertEqual(window.connection_combo.currentText(), "129:0 Hardware Synth: MIDI")
            self.assertEqual(FakeSettings.midi_destination_value, "129:0")

    def test_startup_output_connection_is_respected(self) -> None:
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeAlsaBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([], output_driver="alsa", output_connection="129:0")

            self.assertEqual(FakeAlsaBackendManager.last_driver, "alsa")
            self.assertEqual(FakeAlsaBackendManager.last_connection, "129:0")
            self.assertEqual(window.output.connected_connections()[0].name, "129:0 Hardware Synth: MIDI")
            self.assertEqual(window.connection_combo.currentText(), "129:0 Hardware Synth: MIDI")

    def test_main_passes_driver_and_connection_options_to_main_window(self) -> None:
        app_instance = MagicMock()
        app_instance.exec.return_value = 0
        fake_window = MagicMock()
        with (
            patch("dmidiplayer_py.app.QApplication", return_value=app_instance),
            patch("dmidiplayer_py.app.install_translator"),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            patch("dmidiplayer_py.app.MainWindow", return_value=fake_window) as main_window_class,
        ):
            exit_code = main(["--driver", "dummy", "--connection", "Test Port", "song.mid"])

            self.assertEqual(exit_code, 0)
            main_window_class.assert_called_once()
            _, kwargs = main_window_class.call_args
            self.assertEqual(kwargs["output_driver"], "dummy")
            self.assertEqual(kwargs["output_connection"], "Test Port")
            fake_window.show.assert_called_once()

    def test_main_uses_saved_midi_driver(self) -> None:
        app_instance = MagicMock()
        app_instance.exec.return_value = 0
        fake_window = MagicMock()
        previous = FakeSettings.midi_driver_value
        FakeSettings.midi_driver_value = "fluidsynth"
        try:
            with (
                patch("dmidiplayer_py.app.QApplication", return_value=app_instance),
                patch("dmidiplayer_py.app.install_translator"),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
                patch("dmidiplayer_py.app.MainWindow", return_value=fake_window) as main_window_class,
            ):
                exit_code = main(["song.mid"])
        finally:
            FakeSettings.midi_driver_value = previous

        self.assertEqual(exit_code, 0)
        _, kwargs = main_window_class.call_args
        self.assertEqual(kwargs["output_driver"], "fluidsynth")

    def test_use_qsynth_action_switches_to_alsa(self) -> None:
        FakeSettings.midi_destination_value = ""
        FakeSettings.midi_driver_value = "sonivox"
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeAlsaBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([], output_driver="sonivox")
            window.use_qsynth_action.trigger()

            self.assertEqual(window._output_driver, "alsa")
            self.assertEqual(FakeAlsaBackendManager.last_driver, "alsa")
            self.assertEqual(
                window.output.connected_connections()[0].name,
                "128:0 QSynth: MIDI",
            )

    def test_manual_midi_connection_is_saved(self) -> None:
        FakeSettings.midi_destination_value = ""
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeAlsaBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])
            window.connection_combo.setCurrentIndex(1)
            window._connect_selected_midi_output()

            self.assertEqual(window.output.connected_connections()[-1].name, "129:0 Hardware Synth: MIDI")
            self.assertEqual(FakeSettings.midi_destination_value, "129:0 Hardware Synth: MIDI")

    def test_tools_menu_midi_actions_drive_connection_flow(self) -> None:
        FakeSettings.midi_destination_value = ""
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeAlsaBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])

            self.assertEqual(window.connection_combo.count(), 2)

            window.refresh_midi_action.trigger()
            self.assertEqual(window.connection_combo.count(), 2)

            window.connection_combo.setCurrentIndex(1)
            window.connect_midi_action.trigger()
            self.assertEqual(window.output.connected_connections()[-1].name, "129:0 Hardware Synth: MIDI")

            window.disconnect_midi_action.trigger()
            self.assertEqual(window.output.connected_connections(), [])

    def test_help_doc_path_falls_back_to_existing_local_file(self) -> None:
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])

            path = window._help_doc_path()

            self.assertTrue(path.exists())
            self.assertEqual(path.name, "index.md")

    def test_user_guide_path_falls_back_to_existing_local_file(self) -> None:
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])

            path = window._user_guide_path()

            self.assertTrue(path.exists())
            self.assertEqual(path.name, "pyqt6-user-guide.md")

    def test_about_and_help_actions_open_dialogs(self) -> None:
        dialogs: list[str] = []

        def fake_exec(dialog: object) -> int:
            dialogs.append(getattr(dialog, "windowTitle")())
            return 0

        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            patch("PyQt6.QtWidgets.QDialog.exec", fake_exec),
        ):
            window = MainWindow([])
            window.about_action.trigger()
            window.help_contents_action.trigger()
            window.user_guide_action.trigger()
            window.channel_track_guide_action.trigger()

            self.assertEqual(dialogs, ["About", "Help Contents", "User Guide", "Channels and Tracks"])
            about_html = window._about_html()
            self.assertIn("Python/PyQt6 port", about_html)
            self.assertIn("Pedro Lopez-Cabanillas", about_html)
            self.assertIn("Washington Indacochea Delgado", about_html)
            self.assertIn("mailto:plcl@users.sf.net", about_html)
            self.assertIn("mailto:linuxfrontier@proton.me", about_html)
            self.assertIn('title="plcl@users.sf.net"', about_html)
            self.assertIn('title="linuxfrontier@proton.me"', about_html)
            self.assertIn("Technologies used in this port", about_html)
            self.assertIn("PyQt6 Qt Widgets", about_html)

    def test_preferences_action_opens_dialog(self) -> None:
        dialogs: list[str] = []

        def fake_exec(dialog: object) -> int:
            dialogs.append(getattr(dialog, "windowTitle")())
            return int(QDialog.DialogCode.Accepted)

        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            patch("dmidiplayer_py.app.PreferencesDialog.exec", fake_exec),
        ):
            window = MainWindow([])
            window.preferences_action.trigger()

            self.assertEqual(dialogs, ["Preferences"])

    def test_close_stops_player_and_closes_output(self) -> None:
        FakeSettings.midi_destination_value = ""
        FakeSettings.window_geometry_value = None
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeAlsaBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])
            window.close()

            self.assertEqual(window.output.all_notes_off_count, 1)
            self.assertEqual(window.output.close_count, 1)

    def test_window_geometry_is_restored_from_settings(self) -> None:
        FakeSettings.window_geometry_value = (40, 50, 640, 360)
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])

            self.assertEqual(window.width(), 640)
            self.assertEqual(window.height(), 360)

    def test_window_geometry_is_saved_on_close(self) -> None:
        FakeSettings.window_geometry_value = None
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeAlsaBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])
            window.resize(700, 420)
            window.close()

            self.assertIsNotNone(window.settings.saved_window_geometry)
            self.assertEqual(window.settings.saved_window_geometry[2:], (700, 420))

    def test_percussion_channel_setting_initializes_and_persists_control(self) -> None:
        FakeSettings.percussion_channel_value = 2
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])

            self.assertEqual(window.player.percussion_channel, 2)
            self.assertEqual(window.percussion_channel_control.value(), 2)

            window.percussion_channel_control.setValue(11)

            self.assertEqual(window.player.percussion_channel, 11)
            self.assertEqual(FakeSettings.percussion_channel_value, 11)

    def test_midi_reset_preference_initializes_player(self) -> None:
        FakeSettings.midi_reset_before_playback_value = True
        with (
            patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
            patch("dmidiplayer_py.app.AppSettings", FakeSettings),
        ):
            window = MainWindow([])

            self.assertTrue(window.player.send_reset_before_playback)

    def test_midi_track_infos_preserve_track_and_instrument_names(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            midi_path = Path(tmpdir, "named.mid")
            write_named_instrument_midi(midi_path)
            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(midi_path)])

                tracks = window.player.sequence.midi_track_infos()

                self.assertEqual(tracks[0]["track_name"], "Piano")
                self.assertEqual(tracks[0]["instrument_name"], "Grand Piano")
                self.assertEqual(tracks[0]["title"], "Piano")
                self.assertEqual(tracks[1]["track_name"], "")
                self.assertEqual(tracks[1]["instrument_name"], "Violin")
                self.assertEqual(tracks[1]["title"], "Violin")

    def test_channel_labels_default_to_track_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            midi_path = Path(tmpdir, "named.mid")
            write_named_instrument_midi(midi_path)
            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(midi_path)])

                self.assertEqual(window.channel_labels[0], "Grand Piano")
                self.assertEqual(window.channel_labels[1], "Violin")

    def test_song_settings_encoding_updates_default_channel_label_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            midi_path = Path(tmpdir, "named-cp1252.mid")
            write_cp1252_named_instrument_midi(midi_path)
            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(midi_path)])
                self.assertEqual(window.channel_labels[0], "Piano €")
                self.assertEqual(window.player.sequence.midi_track_infos()[0]["track_name"], "Piano €")

                window._set_lyrics_encoding("latin-1")
                window._reset_channel_labels()

                self.assertEqual(window.channel_labels[0], "Piano \x80")
                self.assertEqual(window.player.sequence.midi_track_infos()[0]["track_name"], "Piano \x80")

    def test_channel_labels_fall_back_to_program_and_percussion_names(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            midi_path = Path(tmpdir, "programs.mid")
            write_program_only_label_midi(midi_path)
            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(midi_path)])

                self.assertEqual(window.channel_labels[0], "Violin")
                self.assertEqual(window.channel_labels[9], "Percussion 36")

    def test_channels_dialog_shows_detected_bank_in_program_tooltip(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir, "banked.mid")
            write_bank_select_label_midi(path)

            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(path)])
                dialog = window._ensure_channels_dialog()

                program_combo = dialog.table.cellWidget(0, 7)
                self.assertIsInstance(program_combo, QComboBox)
                self.assertEqual(program_combo.toolTip(), "Bank 2051 (MSB 16, LSB 3)")
                self.assertEqual(dialog.table.item(0, 0).toolTip(), "Bank 2051 (MSB 16, LSB 3)")

    def test_rmid_info_metadata_appears_in_file_summary_tooltip(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            midi_path = Path(tmpdir, "info.rmi")
            write_rmid_info_midi(midi_path)
            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(midi_path)])

                tooltip = window.title_label.toolTip()
                self.assertIn("Artist: OpenAI Band", tooltip)
                self.assertIn("Software: dmidiplayer", tooltip)

    def test_rmid_info_name_is_used_in_main_summary_title(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            midi_path = Path(tmpdir, "info-title.rmi")
            write_rmid_info_title_midi(midi_path)
            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(midi_path)])

                self.assertIn("Info Title - info-title.rmi - format 0, 1 track(s)", window.title_label.text())

    def test_rmid_info_tooltip_redecodes_when_encoding_changes(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            midi_path = Path(tmpdir, "cp1252-info.rmi")
            write_rmid_cp1252_info_midi(midi_path)
            with (
                patch("dmidiplayer_py.app.BackendManager", FakeBackendManager),
                patch("dmidiplayer_py.app.AppSettings", FakeSettings),
            ):
                window = MainWindow([str(midi_path)])

                self.assertIn("Artist: Precio €10", window.title_label.toolTip())

                window._set_lyrics_encoding("latin-1")

                self.assertIn("Artist: Precio \x8010", window.title_label.toolTip())


if __name__ == "__main__":
    unittest.main()
