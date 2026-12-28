"""Persistent settings for the Drumstick VPiano utility."""

from __future__ import annotations

from PyQt6.QtCore import QByteArray, QObject, pyqtSignal
from PyQt6.QtGui import QFont

from ..settingsfactory import SettingsFactory
from ..widgets import (
    LabelAlteration,
    LabelCentralOctave,
    LabelNaming,
    LabelOrientation,
    LabelVisibility,
)


class VPianoSettings(QObject):
    ValuesChanged = pyqtSignal()
    _instance: "VPianoSettings | None" = None

    SHARP_NAMES = ["do", "do♯", "re", "re♯", "mi", "fa", "fa♯", "sol", "sol♯", "la", "la♯", "si"]
    FLAT_NAMES = ["do", "re♭", "re", "mi♭", "mi", "fa", "sol♭", "sol", "la♭", "la", "si♭", "si"]

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.reset_defaults()

    @classmethod
    def instance(cls) -> "VPianoSettings":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def reset_defaults(self) -> None:
        self.m_geometry = QByteArray()
        self.m_state = QByteArray()
        self.m_lastInputBackend = ""
        self.m_lastOutputBackend = ""
        self.m_lastInputConnection = ""
        self.m_lastOutputConnection = ""
        self.m_midiThru = False
        self.m_advanced = False
        self.m_inChannel = 0
        self.m_outChannel = 0
        self.m_velocity = 100
        self.m_baseOctave = 1
        self.m_numKeys = 88
        self.m_startingKey = 9
        self.m_namesVisibility = LabelVisibility.ShowNever
        self.m_namesAlteration = LabelAlteration.ShowSharps
        self.m_namesOrientation = LabelOrientation.HorizontalOrientation
        self.m_namesOctave = LabelCentralOctave.OctaveC4
        self.m_namingPolicy = LabelNaming.StandardNames
        self.m_namesFont = QFont()
        self.m_namesSharps = list(self.SHARP_NAMES)
        self.m_namesFlats = list(self.FLAT_NAMES)
        self.m_invertedKeys = False
        self.m_rawKeyboard = False
        self.m_keyboardInput = True
        self.m_mouseInput = True
        self.m_touchScreenInput = False
        self.m_octaveSubscript = True
        self.ValuesChanged.emit()

    def _settings(self):
        return SettingsFactory().get_qsettings()

    def read_settings(self) -> None:
        settings = self._settings()
        settings.beginGroup("Window")
        self.m_geometry = settings.value("Geometry", QByteArray())
        self.m_state = settings.value("State", QByteArray())
        settings.endGroup()
        settings.beginGroup("Connections")
        self.m_lastInputBackend = str(settings.value("inputBackend", ""))
        self.m_lastOutputBackend = str(settings.value("outputBackend", ""))
        self.m_lastInputConnection = str(settings.value("inputConnection", ""))
        self.m_lastOutputConnection = str(settings.value("outputConnection", ""))
        self.m_midiThru = bool(settings.value("midiThru", False))
        self.m_advanced = bool(settings.value("advanced", False))
        settings.endGroup()
        settings.beginGroup("Preferences")
        self.m_inChannel = int(settings.value("inputChannel", 0))
        self.m_outChannel = int(settings.value("outputChannel", 0))
        self.m_velocity = int(settings.value("velocity", 100))
        self.m_baseOctave = int(settings.value("baseOctave", 1))
        self.m_numKeys = int(settings.value("numKeys", 88))
        self.m_startingKey = int(settings.value("startingKey", 9))
        self.m_rawKeyboard = bool(settings.value("raw_keyboard", False))
        self.m_keyboardInput = bool(settings.value("keyboard_input", True))
        self.m_mouseInput = bool(settings.value("mouse_input", True))
        self.m_touchScreenInput = bool(settings.value("touchscreen_input", False))
        self.m_octaveSubscript = bool(settings.value("octave_subscript", True))
        settings.endGroup()
        settings.beginGroup("TextSettings")
        font = QFont()
        if font.fromString(str(settings.value("namesFont", QFont().toString()))):
            self.m_namesFont = font
        self.m_namesOrientation = LabelOrientation(int(settings.value("namesOrientation", int(LabelOrientation.HorizontalOrientation))))
        self.m_namesVisibility = LabelVisibility(int(settings.value("namesVisibility", int(LabelVisibility.ShowNever))))
        self.m_namesAlteration = LabelAlteration(int(settings.value("namesAlteration", int(LabelAlteration.ShowSharps))))
        self.m_namingPolicy = LabelNaming(int(settings.value("namingPolicy", int(LabelNaming.StandardNames))))
        self.m_namesOctave = LabelCentralOctave(int(settings.value("namesOctave", int(LabelCentralOctave.OctaveC4))))
        self.m_namesSharps = list(settings.value("names_sharps", self.SHARP_NAMES))
        self.m_namesFlats = list(settings.value("names_flats", self.FLAT_NAMES))
        self.m_invertedKeys = bool(settings.value("inverted_keys", False))
        settings.endGroup()
        self.ValuesChanged.emit()

    def save_settings(self) -> None:
        settings = self._settings()
        settings.beginGroup("Window")
        settings.setValue("Geometry", self.m_geometry)
        settings.setValue("State", self.m_state)
        settings.endGroup()
        settings.beginGroup("Connections")
        settings.setValue("inputBackend", self.m_lastInputBackend)
        settings.setValue("outputBackend", self.m_lastOutputBackend)
        settings.setValue("inputConnection", self.m_lastInputConnection)
        settings.setValue("outputConnection", self.m_lastOutputConnection)
        settings.setValue("midiThru", self.m_midiThru)
        settings.setValue("advanced", self.m_advanced)
        settings.endGroup()
        settings.beginGroup("Preferences")
        settings.setValue("inputChannel", self.m_inChannel)
        settings.setValue("outputChannel", self.m_outChannel)
        settings.setValue("velocity", self.m_velocity)
        settings.setValue("baseOctave", self.m_baseOctave)
        settings.setValue("numKeys", self.m_numKeys)
        settings.setValue("startingKey", self.m_startingKey)
        settings.setValue("raw_keyboard", self.m_rawKeyboard)
        settings.setValue("keyboard_input", self.m_keyboardInput)
        settings.setValue("mouse_input", self.m_mouseInput)
        settings.setValue("touchscreen_input", self.m_touchScreenInput)
        settings.setValue("octave_subscript", self.m_octaveSubscript)
        settings.endGroup()
        settings.beginGroup("TextSettings")
        settings.setValue("namesFont", self.m_namesFont.toString())
        settings.setValue("namesOrientation", int(self.m_namesOrientation))
        settings.setValue("namesVisibility", int(self.m_namesVisibility))
        settings.setValue("namesAlteration", int(self.m_namesAlteration))
        settings.setValue("namingPolicy", int(self.m_namingPolicy))
        settings.setValue("namesOctave", int(self.m_namesOctave))
        settings.setValue("names_sharps", self.m_namesSharps)
        settings.setValue("names_flats", self.m_namesFlats)
        settings.setValue("inverted_keys", self.m_invertedKeys)
        settings.endGroup()
        settings.sync()

    # Property accessors (snake_case and C++-style aliases)
    def _get(self, attr):
        return getattr(self, f"m_{attr}")

    def _set(self, attr, value):
        setattr(self, f"m_{attr}", value)

    def geometry(self): return self._get("geometry")
    def set_geometry(self, value): self._set("geometry", value)
    def state(self): return self._get("state")
    def set_state(self, value): self._set("state", value)
    def last_input_backend(self): return self._get("lastInputBackend")
    def set_last_input_backend(self, v): self._set("lastInputBackend", v)
    def last_output_backend(self): return self._get("lastOutputBackend")
    def set_last_output_backend(self, v): self._set("lastOutputBackend", v)
    def last_input_connection(self): return self._get("lastInputConnection")
    def set_last_input_connection(self, v): self._set("lastInputConnection", v)
    def last_output_connection(self): return self._get("lastOutputConnection")
    def set_last_output_connection(self, v): self._set("lastOutputConnection", v)
    def midi_thru(self): return self._get("midiThru")
    def set_midi_thru(self, v): self._set("midiThru", bool(v))
    def advanced(self): return self._get("advanced")
    def set_advanced(self, v): self._set("advanced", bool(v))
    def in_channel(self): return self._get("inChannel")
    def set_in_channel(self, v): self._set("inChannel", int(v))
    def out_channel(self): return self._get("outChannel")
    def set_out_channel(self, v): self._set("outChannel", int(v))
    def velocity(self): return self._get("velocity")
    def set_velocity(self, v): self._set("velocity", int(v))
    def base_octave(self): return self._get("baseOctave")
    def set_base_octave(self, v): self._set("baseOctave", int(v))
    def num_keys(self): return self._get("numKeys")
    def set_num_keys(self, v): self._set("numKeys", int(v))
    def starting_key(self): return self._get("startingKey")
    def set_starting_key(self, v): self._set("startingKey", int(v))
    def names_orientation(self): return self._get("namesOrientation")
    def set_names_orientation(self, v): self._set("namesOrientation", LabelOrientation(v))
    def names_visibility(self): return self._get("namesVisibility")
    def set_names_visibility(self, v): self._set("namesVisibility", LabelVisibility(v))
    def alterations(self): return self._get("namesAlteration")
    def set_names_alterations(self, v): self._set("namesAlteration", LabelAlteration(v))
    def names_font(self): return self._get("namesFont")
    def set_names_font(self, v): self._set("namesFont", QFont(v))
    def names_octave(self): return self._get("namesOctave")
    def set_names_octave(self, v): self._set("namesOctave", LabelCentralOctave(v))
    def naming_policy(self): return self._get("namingPolicy")
    def set_naming_policy(self, v): self._set("namingPolicy", LabelNaming(v))
    def names_sharps(self): return list(self._get("namesSharps"))
    def set_names_sharps(self, v): self._set("namesSharps", list(v))
    def names_flats(self): return list(self._get("namesFlats"))
    def set_names_flats(self, v): self._set("namesFlats", list(v))
    def inverted_keys(self): return self._get("invertedKeys")
    def set_inverted_keys(self, v): self._set("invertedKeys", bool(v))
    def raw_keyboard(self): return self._get("rawKeyboard")
    def set_raw_keyboard(self, v): self._set("rawKeyboard", bool(v))
    def keyboard_input(self): return self._get("keyboardInput")
    def set_keyboard_input(self, v): self._set("keyboardInput", bool(v))
    def mouse_input(self): return self._get("mouseInput")
    def set_mouse_input(self, v): self._set("mouseInput", bool(v))
    def touch_screen_input(self): return self._get("touchScreenInput")
    def set_touch_screen_input(self, v): self._set("touchScreenInput", bool(v))
    def octave_subscript(self): return self._get("octaveSubscript")
    def set_octave_subscript(self, v): self._set("octaveSubscript", bool(v))

    resetDefaults = reset_defaults
    ReadSettings = read_settings
    SaveSettings = save_settings
    readSettings = read_settings
    writeSettings = save_settings
