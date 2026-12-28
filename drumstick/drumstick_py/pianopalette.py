"""Colour palettes used by Drumstick's virtual piano widgets."""

from __future__ import annotations

from enum import IntEnum

from PyQt6.QtCore import QObject
from PyQt6.QtGui import QColor, QGuiApplication

from .settingsfactory import SettingsFactory


class PalettePolicy(IntEnum):
    PAL_SINGLE = 0
    PAL_DOUBLE = 1
    PAL_CHANNELS = 2
    PAL_SCALE = 3
    PAL_KEYS = 4
    PAL_FONT = 5
    PAL_HISCALE = 6


PAL_SINGLE = int(PalettePolicy.PAL_SINGLE)
PAL_DOUBLE = int(PalettePolicy.PAL_DOUBLE)
PAL_CHANNELS = int(PalettePolicy.PAL_CHANNELS)
PAL_SCALE = int(PalettePolicy.PAL_SCALE)
PAL_KEYS = int(PalettePolicy.PAL_KEYS)
PAL_FONT = int(PalettePolicy.PAL_FONT)
PAL_HISCALE = int(PalettePolicy.PAL_HISCALE)

_PALETTE_SIZES = {
    PAL_SINGLE: 1,
    PAL_DOUBLE: 2,
    PAL_CHANNELS: 16,
    PAL_SCALE: 12,
    PAL_KEYS: 2,
    PAL_FONT: 4,
    PAL_HISCALE: 12,
}


class PianoPalette(QObject):
    """A set of named colours for one piano palette policy."""

    QSTR_PALETTEPREFIX = "Palette_"

    def __init__(self, palette_id: int) -> None:
        super().__init__()
        self._palette_id = int(palette_id)
        size = _PALETTE_SIZES.get(self._palette_id, 0)
        self._colors: list[QColor] = [QColor() for _ in range(size)]
        self._names: list[str] = ["" for _ in range(size)]
        self._palette_name = ""
        self._palette_text = ""
        self.reset_colors()
        self.retranslate_strings()

    # Properties and classification -------------------------------------
    def palette_id(self) -> int:
        return self._palette_id

    def paletteId(self) -> int:
        return self.palette_id()

    def num_colors(self) -> int:
        return len(self._colors)

    def getNumColors(self) -> int:
        return self.num_colors()

    def is_highlight(self) -> bool:
        return self._palette_id in (PAL_SINGLE, PAL_DOUBLE, PAL_CHANNELS, PAL_HISCALE)

    def isHighLight(self) -> bool:
        return self.is_highlight()

    def is_background(self) -> bool:
        return self._palette_id in (PAL_SCALE, PAL_KEYS)

    def isBackground(self) -> bool:
        return self.is_background()

    def is_foreground(self) -> bool:
        return self._palette_id == PAL_FONT

    def isForeground(self) -> bool:
        return self.is_foreground()

    def palette_name(self) -> str:
        return self._palette_name

    def paletteName(self) -> str:
        return self.palette_name()

    def set_palette_name(self, name: str) -> None:
        self._palette_name = str(name)

    def setPaletteName(self, name: str) -> None:
        self.set_palette_name(name)

    def palette_text(self) -> str:
        return self._palette_text

    def paletteText(self) -> str:
        return self.palette_text()

    def set_palette_text(self, text: str) -> None:
        self._palette_text = str(text)

    def setPaletteText(self, text: str) -> None:
        self.set_palette_text(text)

    # Colour access ------------------------------------------------------
    def color(self, index: int) -> QColor:
        if 0 <= index < len(self._colors):
            return QColor(self._colors[index])
        return QColor()

    def getColor(self, index: int) -> QColor:
        return self.color(index)

    def color_name(self, index: int) -> str:
        if 0 <= index < len(self._names):
            return self._names[index]
        return ""

    def getColorName(self, index: int) -> str:
        return self.color_name(index)

    def set_color_name(self, index: int, name: str) -> None:
        if 0 <= index < len(self._names):
            self._names[index] = str(name)

    def setColorName(self, index: int, name: str) -> None:
        self.set_color_name(index, name)

    def set_color(self, index: int, color_or_name: QColor | str, color: QColor | str | None = None) -> None:
        if not 0 <= index < len(self._colors):
            return
        if color is None:
            self._colors[index] = QColor(color_or_name)
        else:
            self._names[index] = str(color_or_name)
            self._colors[index] = QColor(color)

    def setColor(self, index: int, *args: QColor | str) -> None:
        self.set_color(index, *args)

    # Initialisation -----------------------------------------------------
    @staticmethod
    def _highlight_color() -> QColor:
        if QGuiApplication.instance() is not None:
            return QGuiApplication.palette().highlight().color()
        return QColor("#308cc6")

    def reset_colors(self) -> None:
        highlight = self._highlight_color()
        if self._palette_id == PAL_SINGLE:
            self._colors[0] = highlight
        elif self._palette_id == PAL_DOUBLE:
            self._colors[:] = [highlight, QColor("lawngreen")]
        elif self._palette_id == PAL_CHANNELS:
            names = [str(number) for number in range(1, 17)]
            colors = [
                "red", "lime", "blue", "gold", "maroon", "green", "navy",
                "darkorange", "purple", None, "teal", "chocolate", "fuchsia",
                "olivedrab", "aqua", "greenyellow",
            ]
            for index, value in enumerate(colors):
                self._colors[index] = highlight if value is None else QColor(value)
                self._names[index] = names[index]
        elif self._palette_id in (PAL_SCALE, PAL_HISCALE):
            self._colors[:] = [
                QColor(255, 0, 0), QColor(255, 127, 0), QColor(255, 255, 0),
                QColor(127, 255, 0), QColor(0, 255, 0), QColor(0, 255, 127),
                QColor(0, 255, 255), QColor(0, 127, 255), QColor(0, 0, 255),
                QColor(127, 0, 255), QColor(255, 0, 255), QColor(255, 0, 127),
            ]
        elif self._palette_id == PAL_KEYS:
            self._colors[:] = [QColor("white"), QColor("black")]
        elif self._palette_id == PAL_FONT:
            self._colors[:] = [QColor("black"), QColor("white"), QColor("white"), QColor("white")]

    def resetColors(self) -> None:
        self.reset_colors()

    def retranslate_strings(self) -> None:
        if self._palette_id == PAL_SINGLE:
            self._palette_name = self.tr("Single color highlight")
            self._palette_text = self.tr("A single color to highlight all note events")
            self._names[:] = [""]
        elif self._palette_id == PAL_DOUBLE:
            self._palette_name = self.tr("Two colors highlight")
            self._palette_text = self.tr("One color to highlight natural notes and a different one for accidentals")
            self._names[:] = [self.tr("N"), self.tr("#")]
        elif self._palette_id == PAL_CHANNELS:
            self._palette_name = self.tr("MIDI Channels highlight")
            self._palette_text = self.tr("A different color to highlight each MIDI channel. Enable Omni mode in the MIDI IN connection")
            self._names[:] = [str(number) for number in range(1, 17)]
        elif self._palette_id == PAL_SCALE:
            self._palette_name = self.tr("Chromatic scale background")
            self._palette_text = self.tr("One color for each note in the chromatic scale")
            self._names[:] = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
        elif self._palette_id == PAL_KEYS:
            self._palette_name = self.tr("Keys background")
            self._palette_text = self.tr("One color for natural notes and another for accidentals")
            self._names[:] = [self.tr("N"), self.tr("#")]
        elif self._palette_id == PAL_FONT:
            self._palette_name = self.tr("Font foreground")
            self._palette_text = self.tr("Colors for note names")
            self._names[:] = [self.tr("N"), self.tr("#"), self.tr("N*"), self.tr("#*")]
        elif self._palette_id == PAL_HISCALE:
            self._palette_name = self.tr("Chromatic scale highlight")
            self._palette_text = self.tr("One color for each note in the chromatic scale")
            self._names[:] = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

    def retranslateStrings(self) -> None:
        self.retranslate_strings()

    # Persistence --------------------------------------------------------
    def save_colors(self, settings: object | None = None) -> None:
        if settings is None:
            settings = SettingsFactory().get_qsettings()
        settings.beginWriteArray(f"{self.QSTR_PALETTEPREFIX}{self._palette_id}")
        for index, color in enumerate(self._colors):
            settings.setArrayIndex(index)
            settings.setValue("color", color)
        settings.endArray()
        settings.sync()

    def saveColors(self) -> None:
        self.save_colors()

    def load_colors(self, settings: object | None = None) -> None:
        if settings is None:
            settings = SettingsFactory().get_qsettings()
        size = min(int(settings.beginReadArray(f"{self.QSTR_PALETTEPREFIX}{self._palette_id}")), len(self._colors))
        for index in range(size):
            settings.setArrayIndex(index)
            value = settings.value("color", QColor())
            self._colors[index] = QColor(value) if not isinstance(value, QColor) else value
        settings.endArray()

    def loadColors(self) -> None:
        self.load_colors()

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, PianoPalette):
            return NotImplemented
        return self._palette_id == other._palette_id and self._colors == other._colors

    def __ne__(self, other: object) -> bool:
        result = self.__eq__(other)
        if result is NotImplemented:
            return NotImplemented
        return not result
