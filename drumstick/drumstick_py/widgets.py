"""Reusable PyQt6 widgets for the Drumstick Python port."""

from __future__ import annotations

from enum import IntEnum

from PyQt6.QtCore import QPointF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QKeyEvent, QMouseEvent, QPainter, QPaintEvent
from PyQt6.QtWidgets import QSizePolicy, QWidget

from .pianopalette import PAL_CHANNELS, PAL_DOUBLE, PAL_HISCALE, PAL_SINGLE, PianoPalette


class LabelVisibility(IntEnum):
    ShowNever = 0
    ShowMinimum = 1
    ShowActivated = 2
    ShowAlways = 3


class LabelAlteration(IntEnum):
    ShowSharps = 0
    ShowFlats = 1
    ShowNothing = 2


class LabelOrientation(IntEnum):
    HorizontalOrientation = 0
    VerticalOrientation = 1
    AutomaticOrientation = 2


class LabelNaming(IntEnum):
    StandardNames = 0
    CustomNamesWithSharps = 1
    CustomNamesWithFlats = 2


class LabelCentralOctave(IntEnum):
    OctaveNothing = -1
    OctaveC3 = 0
    OctaveC4 = 1
    OctaveC5 = 2


class PianoKeyboard(QWidget):
    notePressed = pyqtSignal(int, int)
    noteReleased = pyqtSignal(int)
    BLACK_KEY_CLASSES = {1, 3, 6, 8, 10}
    NOTE_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
    KEYBOARD_NOTE_STEPS = {
        int(Qt.Key.Key_Z): 0,
        int(Qt.Key.Key_S): 1,
        int(Qt.Key.Key_X): 2,
        int(Qt.Key.Key_D): 3,
        int(Qt.Key.Key_C): 4,
        int(Qt.Key.Key_V): 5,
        int(Qt.Key.Key_G): 6,
        int(Qt.Key.Key_B): 7,
        int(Qt.Key.Key_H): 8,
        int(Qt.Key.Key_N): 9,
        int(Qt.Key.Key_J): 10,
        int(Qt.Key.Key_M): 11,
        int(Qt.Key.Key_Comma): 12,
        int(Qt.Key.Key_L): 13,
        int(Qt.Key.Key_Period): 14,
        int(Qt.Key.Key_Semicolon): 15,
        int(Qt.Key.Key_Slash): 16,
    }

    def __init__(
        self,
        parent: QWidget | None = None,
        base_octave: int = 1,
        num_keys: int = 88,
        start_key: int = 9,
    ) -> None:
        # Accept both the Python order ``PianoKeyboard(parent)`` and the C++
        # order ``PianoKeybd(baseOctave, numKeys, startKey, parent)``.
        if isinstance(parent, int):
            cpp_parent = start_key if isinstance(start_key, QWidget) else None
            base_octave, num_keys, start_key = parent, base_octave, num_keys
            parent = cpp_parent
        super().__init__(parent)
        self._active: set[int] = set()
        self._active_counts: dict[int, int] = {}
        self._active_velocities: dict[int, int] = {}
        self._min_note = 21
        self._max_note = 108
        self._note_label_mode = "never"
        self._octave_offset = -1
        self._octave_visible = True
        self._note_label_font = QFont("Sans Serif", 8)
        self._base_octave = int(base_octave)
        self._start_key = max(0, min(11, int(start_key)))
        self._num_keys = max(1, int(num_keys))
        self._rotation = 0
        self._transpose = 0
        self._channel = 0
        self._velocity = 100
        self._keyboard_enabled = True
        self._mouse_enabled = True
        self._touch_enabled = True
        self._key_pressed_color = QColor()
        self._custom_note_names: list[str] | None = None
        self._label_alterations = LabelAlteration.ShowSharps
        self._label_orientation = LabelOrientation.HorizontalOrientation
        self._show_color_scale = False
        self._highlight_palette: PianoPalette | None = None
        self._background_palette: PianoPalette | None = None
        self._foreground_palette: PianoPalette | None = None
        self._piano_handler: object | None = None
        self._keyboard_map: object | None = None
        self._raw_keyboard_map: object | None = None
        self._raw_keyboard_mode = False
        self._octave_subscript = False
        self._use_key_pictures = False
        self._native_filter = False
        self._velocity_tinting_enabled = True
        self._white_low_color = QColor("#bfdbfe")
        self._white_high_color = QColor("#1d4ed8")
        self._black_low_color = QColor("#1d4ed8")
        self._black_high_color = QColor("#93c5fd")
        self._black_idle_color = QColor("#111827")
        self._white_idle_color = QColor("white")
        self._mouse_note: int | None = None
        self._pressed_keys: dict[int, int] = {}
        # The keyboard is designed to be stretched by a layout.  A small
        # minimum lets eight rows fit on a 1366x768 screen without clipping;
        # sizeHint() asks for a comfortable default height on larger screens.
        self.setMinimumHeight(40)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def sizeHint(self) -> QSize:
        return QSize(720, 92)

    def minimumSizeHint(self) -> QSize:
        return QSize(160, 40)

    def note_on(self, note: int, velocity: int = 127) -> None:
        # Several tracks may play the same pitch on the same channel.  Count
        # the active note-ons so one note-off does not clear a still sounding
        # voice in the visualization.
        self._active_counts[note] = self._active_counts.get(note, 0) + 1
        self._active.add(note)
        self._active_velocities[note] = max(1, min(127, velocity))
        self.update()

    def note_off(self, note: int) -> None:
        count = self._active_counts.get(note, 0)
        if count > 1:
            self._active_counts[note] = count - 1
            return
        self._active_counts.pop(note, None)
        self._active.discard(note)
        self._active_velocities.pop(note, None)
        self.update()

    def clear(self) -> None:
        self._active.clear()
        self._active_counts.clear()
        self._active_velocities.clear()
        self.update()

    def set_note_range(self, min_note: int, max_note: int) -> None:
        self._min_note = max(0, min(127, min_note))
        self._max_note = max(self._min_note, min(127, max_note))
        self.update()

    def set_note_label_mode(self, mode: str) -> None:
        if mode not in {"never", "minimal", "active", "always"}:
            mode = "never"
        self._note_label_mode = mode
        self.update()

    def set_octave_offset(self, offset: int) -> None:
        self._octave_offset = offset
        self.update()

    def set_note_label_font(self, font: QFont) -> None:
        self._note_label_font = QFont(font)
        self.update()

    def set_velocity_tinting_enabled(self, enabled: bool) -> None:
        self._velocity_tinting_enabled = bool(enabled)
        self.update()

    def set_active_colors(
        self,
        *,
        white_low: QColor | str,
        white_high: QColor | str,
        black_low: QColor | str,
        black_high: QColor | str,
        black_idle: QColor | str | None = None,
    ) -> None:
        self._white_low_color = QColor(white_low)
        self._white_high_color = QColor(white_high)
        self._black_low_color = QColor(black_low)
        self._black_high_color = QColor(black_high)
        if black_idle is not None:
            self._black_idle_color = QColor(black_idle)
        self.update()

    def visible_white_notes(self) -> list[int]:
        return [note for note in range(self._min_note, self._max_note + 1) if note % 12 not in self.BLACK_KEY_CLASSES]

    def visible_black_notes(self) -> list[int]:
        return [note for note in range(self._min_note, self._max_note + 1) if note % 12 in self.BLACK_KEY_CLASSES]

    def note_label(self, note: int) -> str:
        if self._custom_note_names:
            names = self._custom_note_names
            name = names[note % 12] if 0 <= note % 12 < len(names) else self.NOTE_NAMES[note % 12]
        else:
            name = self.NOTE_NAMES[note % 12]
            if self._label_alterations == LabelAlteration.ShowFlats:
                flats = ("C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B")
                name = flats[note % 12]
        if not self._octave_visible:
            return name
        octave = (note // 12) + self._octave_offset
        return f"{name}{octave}"

    def visible_note_labels(self) -> dict[int, str]:
        notes = self.visible_white_notes() + self.visible_black_notes()
        if self._label_alterations == LabelAlteration.ShowNothing:
            notes = [note for note in notes if note % 12 not in self.BLACK_KEY_CLASSES]
        if self._note_label_mode == "never":
            return {}
        if self._note_label_mode == "minimal":
            notes = [note for note in notes if note % 12 == 0]
        elif self._note_label_mode == "active":
            notes = [note for note in notes if note in self._active]
        return {note: self.note_label(note) for note in sorted(notes)}

    def active_note_color(self, note: int, black_key: bool = False) -> QColor:
        if self._key_pressed_color.isValid():
            return QColor(self._key_pressed_color)
        velocity = self._active_velocities.get(note, 127) if self._velocity_tinting_enabled else 127
        if black_key:
            low = self._black_low_color
            high = self._black_high_color
        else:
            low = self._white_low_color
            high = self._white_high_color
        return self._interpolate_color(low, high, velocity / 127.0)

    def _interpolate_color(self, low: QColor, high: QColor, ratio: float) -> QColor:
        ratio = max(0.0, min(1.0, ratio))
        return QColor(
            round(low.red() + (high.red() - low.red()) * ratio),
            round(low.green() + (high.green() - low.green()) * ratio),
            round(low.blue() + (high.blue() - low.blue()) * ratio),
        )

    def keyboard_base_note(self) -> int:
        for note in self.visible_white_notes():
            if note % 12 == 0:
                return note
        return self._min_note

    def mapped_key_note(self, key: int) -> int | None:
        step = self.KEYBOARD_NOTE_STEPS.get(int(key))
        if step is None:
            return None
        note = self.keyboard_base_note() + step
        if note < self._min_note or note > self._max_note:
            return None
        return note

    def note_at_position(self, position: QPointF) -> int | None:
        black_rects = self.black_key_rects()
        for note, (rect_x, rect_y, rect_w, rect_h) in black_rects.items():
            if rect_x <= position.x() <= rect_x + rect_w and rect_y <= position.y() <= rect_y + rect_h:
                return note
        white_rects = self.white_key_rects()
        for note, (rect_x, rect_y, rect_w, rect_h) in white_rects.items():
            if rect_x <= position.x() <= rect_x + rect_w and rect_y <= position.y() <= rect_y + rect_h:
                return note
        return None

    def white_key_rects(self) -> dict[int, tuple[int, int, int, int]]:
        white_notes = self.visible_white_notes()
        if not white_notes:
            white_notes = [n for n in range(21, 109) if n % 12 not in self.BLACK_KEY_CLASSES]
        key_width = max(1, self.width() / len(white_notes))
        rects: dict[int, tuple[int, int, int, int]] = {}
        for index, note in enumerate(white_notes):
            rect_x = round(index * key_width)
            rect_w = round((index + 1) * key_width) - rect_x
            rects[note] = (rect_x, 0, rect_w, self.height())
        return rects

    def black_key_rects(self) -> dict[int, tuple[int, int, int, int]]:
        white_rects = self.white_key_rects()
        white_notes = sorted(white_rects)
        if not white_notes:
            return {}
        key_width = max(1, self.width() / len(white_notes))
        black_height = max(8, round(self.height() * 0.62))
        black_width = max(4, round(key_width * 0.62))
        rects: dict[int, tuple[int, int, int, int]] = {}
        for note in self.visible_black_notes():
            previous_white = note - 1
            while previous_white >= self._min_note and previous_white % 12 in self.BLACK_KEY_CLASSES:
                previous_white -= 1
            if previous_white not in white_rects:
                continue
            base_x, _base_y, base_w, _base_h = white_rects[previous_white]
            rect_x = round(base_x + base_w - (black_width / 2))
            rects[note] = (rect_x, 0, black_width, black_height)
        return rects

    def _press_note(self, note: int, velocity: int | None = None) -> None:
        if velocity is None:
            velocity = self._velocity
        self.note_on(note, velocity)
        self.notePressed.emit(note + self._transpose, velocity)

    def _release_note(self, note: int) -> None:
        self.note_off(note)
        self.noteReleased.emit(note + self._transpose)

    def paintEvent(self, event: QPaintEvent) -> None:
        del event
        painter = QPainter(self)
        white_notes = self.visible_white_notes()
        labels = self.visible_note_labels()
        if not white_notes:
            white_notes = [n for n in range(21, 109) if n % 12 not in (1, 3, 6, 8, 10)]
        key_width = max(1, self.width() / len(white_notes))
        painter.setPen(Qt.GlobalColor.black)
        white_positions: dict[int, tuple[int, int]] = {}
        for index, note in enumerate(white_notes):
            rect_x = round(index * key_width)
            rect_w = round((index + 1) * key_width) - rect_x
            white_positions[note] = (rect_x, rect_w)
            painter.fillRect(
                rect_x,
                0,
                rect_w,
                self.height(),
                self.active_note_color(note) if note in self._active else self._idle_color(note, False),
            )
            painter.drawRect(rect_x, 0, rect_w, self.height() - 1)
            if note in labels:
                painter.setFont(self._note_label_font)
                painter.setPen(self._label_color(False))
                painter.drawText(rect_x, self.height() - 18, rect_w, 16, int(Qt.AlignmentFlag.AlignCenter), labels[note])
        black_height = max(8, round(self.height() * 0.62))
        black_width = max(4, round(key_width * 0.62))
        for note in self.visible_black_notes():
            previous_white = note - 1
            while previous_white >= self._min_note and previous_white % 12 in self.BLACK_KEY_CLASSES:
                previous_white -= 1
            if previous_white not in white_positions:
                continue
            base_x, base_w = white_positions[previous_white]
            rect_x = round(base_x + base_w - (black_width / 2))
            painter.fillRect(
                rect_x,
                0,
                black_width,
                black_height,
                self.active_note_color(note, black_key=True) if note in self._active else self._idle_color(note, True),
            )
            painter.drawRect(rect_x, 0, black_width, black_height)
            if note in labels:
                painter.setFont(self._note_label_font)
                painter.setPen(self._label_color(True))
                painter.drawText(rect_x, black_height - 16, black_width, 14, int(Qt.AlignmentFlag.AlignCenter), labels[note])

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if not self._mouse_enabled or event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return
        self.setFocus()
        note = self.note_at_position(event.position())
        if note is not None:
            self._mouse_note = note
            self._press_note(note)
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if not self._mouse_enabled or not (event.buttons() & Qt.MouseButton.LeftButton):
            super().mouseMoveEvent(event)
            return
        note = self.note_at_position(event.position())
        if note == self._mouse_note:
            event.accept()
            return
        if self._mouse_note is not None:
            self._release_note(self._mouse_note)
            self._mouse_note = None
        if note is not None:
            self._mouse_note = note
            self._press_note(note)
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._mouse_note is not None:
            self._release_note(self._mouse_note)
            self._mouse_note = None
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if not self._keyboard_enabled or event.isAutoRepeat():
            event.ignore()
            return
        note = self.mapped_key_note(event.key())
        if note is None:
            super().keyPressEvent(event)
            return
        if event.key() not in self._pressed_keys:
            self._pressed_keys[event.key()] = note
            self._press_note(note)
        event.accept()

    def keyReleaseEvent(self, event: QKeyEvent) -> None:
        if not self._keyboard_enabled or event.isAutoRepeat():
            event.ignore()
            return
        note = self._pressed_keys.pop(event.key(), None)
        if note is None:
            super().keyReleaseEvent(event)
            return
        self._release_note(note)
        event.accept()


    # Compatibility with the C++ PianoKeybd public API --------------------
    def set_transpose(self, transpose: int) -> None:
        self._transpose = max(-127, min(127, int(transpose)))

    def get_transpose(self) -> int:
        return self._transpose

    setTranspose = set_transpose
    getTranspose = get_transpose

    def set_channel(self, channel: int) -> None:
        self._channel = max(0, min(15, int(channel)))

    def get_channel(self) -> int:
        return self._channel

    setChannel = set_channel
    getChannel = get_channel

    def set_velocity(self, velocity: int) -> None:
        self._velocity = max(1, min(127, int(velocity)))

    def get_velocity(self) -> int:
        return self._velocity

    setVelocity = set_velocity
    getVelocity = get_velocity

    def set_keyboard_enabled(self, enabled: bool) -> None:
        self._keyboard_enabled = bool(enabled)

    def is_keyboard_enabled(self) -> bool:
        return self._keyboard_enabled

    setKeyboardEnabled = set_keyboard_enabled
    isKeyboardEnabled = is_keyboard_enabled

    def set_mouse_enabled(self, enabled: bool) -> None:
        self._mouse_enabled = bool(enabled)

    def is_mouse_enabled(self) -> bool:
        return self._mouse_enabled

    setMouseEnabled = set_mouse_enabled
    isMouseEnabled = is_mouse_enabled

    def set_touch_enabled(self, enabled: bool) -> None:
        self._touch_enabled = bool(enabled)

    def is_touch_enabled(self) -> bool:
        return self._touch_enabled

    setTouchEnabled = set_touch_enabled
    isTouchEnabled = is_touch_enabled

    def set_velocity_tint(self, enabled: bool) -> None:
        self.set_velocity_tinting_enabled(enabled)

    def velocity_tint(self) -> bool:
        return self._velocity_tinting_enabled

    setVelocityTint = set_velocity_tint
    velocityTint = velocity_tint

    def all_keys_off(self) -> None:
        self.clear()

    allKeysOff = all_keys_off

    def set_show_labels(self, visibility: LabelVisibility | int) -> None:
        mapping = {
            int(LabelVisibility.ShowNever): "never",
            int(LabelVisibility.ShowMinimum): "minimal",
            int(LabelVisibility.ShowActivated): "active",
            int(LabelVisibility.ShowAlways): "always",
        }
        self.set_note_label_mode(mapping.get(int(visibility), "never"))

    def show_labels(self) -> LabelVisibility:
        return {
            "never": LabelVisibility.ShowNever,
            "minimal": LabelVisibility.ShowMinimum,
            "active": LabelVisibility.ShowActivated,
            "always": LabelVisibility.ShowAlways,
        }.get(self._note_label_mode, LabelVisibility.ShowNever)

    setShowLabels = set_show_labels
    showLabels = show_labels

    def set_label_alterations(self, alteration: LabelAlteration | int) -> None:
        self._label_alterations = LabelAlteration(int(alteration))

    def label_alterations(self) -> LabelAlteration:
        return self._label_alterations

    setLabelAlterations = set_label_alterations
    labelAlterations = label_alterations

    def set_label_orientation(self, orientation: LabelOrientation | int) -> None:
        self._label_orientation = LabelOrientation(int(orientation))

    def label_orientation(self) -> LabelOrientation:
        return self._label_orientation

    setLabelOrientation = set_label_orientation
    labelOrientation = label_orientation

    def set_label_octave(self, octave: LabelCentralOctave | int) -> None:
        value = LabelCentralOctave(int(octave))
        if value == LabelCentralOctave.OctaveNothing:
            self._octave_visible = False
            return
        self._octave_visible = True
        self._octave_offset = int(value) - 2

    def label_octave(self) -> LabelCentralOctave:
        if not self._octave_visible:
            return LabelCentralOctave.OctaveNothing
        return LabelCentralOctave(self._octave_offset + 2)

    setLabelOctave = set_label_octave
    labelOctave = label_octave

    def use_custom_note_names(self, names: list[str]) -> None:
        self._custom_note_names = [str(name) for name in names] or None

    useCustomNoteNames = use_custom_note_names

    def use_standard_note_names(self) -> None:
        self._custom_note_names = None

    useStandardNoteNames = use_standard_note_names

    def custom_note_names(self) -> list[str]:
        return list(self._custom_note_names or [])

    customNoteNames = custom_note_names

    def standard_note_names(self) -> list[str]:
        return list(self.NOTE_NAMES)

    standardNoteNames = standard_note_names

    def retranslate(self) -> None:
        self.update()

    def set_show_color_scale(self, show: bool) -> None:
        self._show_color_scale = bool(show)

    def show_color_scale(self) -> bool:
        return self._show_color_scale

    setShowColorScale = set_show_color_scale
    showColorScale = show_color_scale

    def set_key_pressed_color(self, color: QColor | str) -> None:
        self._key_pressed_color = QColor(color)

    def get_key_pressed_color(self) -> QColor:
        return QColor(self._key_pressed_color)

    def reset_key_pressed_color(self) -> None:
        self._key_pressed_color = QColor()

    setKeyPressedColor = set_key_pressed_color
    getKeyPressedColor = get_key_pressed_color
    resetKeyPressedColor = reset_key_pressed_color

    def set_piano_handler(self, handler: object | None) -> None:
        self._piano_handler = handler

    def get_piano_handler(self) -> object | None:
        return self._piano_handler

    setPianoHandler = set_piano_handler
    getPianoHandler = get_piano_handler

    def set_keyboard_map(self, mapping: object | None) -> None:
        self._keyboard_map = mapping

    def get_keyboard_map(self) -> object | None:
        return self._keyboard_map

    def reset_keyboard_map(self) -> None:
        self._keyboard_map = None

    def set_raw_keyboard_map(self, mapping: object | None) -> None:
        self._raw_keyboard_map = mapping

    def get_raw_keyboard_map(self) -> object | None:
        return self._raw_keyboard_map

    def reset_raw_keyboard_map(self) -> None:
        self._raw_keyboard_map = None

    def set_raw_keyboard_mode(self, enabled: bool) -> None:
        self._raw_keyboard_mode = bool(enabled)

    def get_raw_keyboard_mode(self) -> bool:
        return self._raw_keyboard_mode

    def set_using_native_filter(self, enabled: bool) -> None:
        self._native_filter = bool(enabled)

    def is_using_native_filter(self) -> bool:
        return self._native_filter

    def set_octave_subscript(self, enabled: bool) -> None:
        self._octave_subscript = bool(enabled)

    def octave_subscript(self) -> bool:
        return self._octave_subscript

    def set_use_key_pictures(self, enabled: bool) -> None:
        self._use_key_pictures = bool(enabled)

    def get_use_key_pictures(self) -> bool:
        return self._use_key_pictures

    def set_key_picture(self, natural: bool, pixmap: object) -> None:
        del natural, pixmap

    def get_key_picture(self, natural: bool) -> object:
        del natural
        return None

    def set_base_octave(self, base_octave: int) -> None:
        self._base_octave = int(base_octave)
        self.set_note_range(self._base_octave * 12 + self._start_key, self._base_octave * 12 + self._start_key + self._num_keys - 1)

    def base_octave(self) -> int:
        return self._base_octave

    setBaseOctave = set_base_octave
    baseOctave = base_octave

    def set_start_key(self, start_key: int) -> None:
        self._start_key = max(0, min(11, int(start_key)))
        self.set_note_range(self._base_octave * 12 + self._start_key, self._base_octave * 12 + self._start_key + self._num_keys - 1)

    def start_key(self) -> int:
        return self._start_key

    setStartKey = set_start_key
    startKey = start_key

    def set_num_keys(self, num_keys: int, start_key: int = 9) -> None:
        self._num_keys = max(1, int(num_keys))
        self._start_key = max(0, min(11, int(start_key)))
        self.set_note_range(self._base_octave * 12 + self._start_key, self._base_octave * 12 + self._start_key + self._num_keys - 1)

    def num_keys(self) -> int:
        return self._num_keys

    setNumKeys = set_num_keys
    numKeys = num_keys

    def set_rotation(self, rotation: int) -> None:
        self._rotation = int(rotation)

    def get_rotation(self) -> int:
        return self._rotation

    setRotation = set_rotation
    getRotation = get_rotation

    def show_note_on(self, note: int, color: QColor | str | int | None = None, vel: int = -1) -> None:
        if isinstance(color, QColor) or isinstance(color, str):
            self.set_key_pressed_color(color)
        velocity = vel if vel >= 0 else (int(color) if isinstance(color, int) else 127)
        self.note_on(note, velocity)

    def show_note_off(self, note: int, vel: int = -1) -> None:
        del vel
        self.note_off(note)

    def handle_key_pressed(self, keycode: int) -> bool:
        note = self.mapped_key_note(keycode)
        if note is None:
            return False
        if keycode not in self._pressed_keys:
            self._pressed_keys[keycode] = note
            self._press_note(note)
        return True

    def handle_key_released(self, keycode: int) -> bool:
        note = self._pressed_keys.pop(keycode, None)
        if note is None:
            return False
        self._release_note(note)
        return True

    def _idle_color(self, note: int, black_key: bool) -> QColor:
        palette = self._background_palette
        if palette is not None:
            if palette.palette_id() == 2:  # PAL_KEYS
                return palette.color(1 if black_key else 0)
            if palette.palette_id() == 3:  # PAL_SCALE
                return palette.color(note % 12)
        return self._black_idle_color if black_key else self._white_idle_color

    def _label_color(self, black_key: bool) -> QColor:
        palette = self._foreground_palette
        if palette is not None:
            return palette.color(1 if black_key else 0)
        return QColor("white") if black_key else QColor("black")

    def set_highlight_palette(self, palette: PianoPalette) -> None:
        self._highlight_palette = palette
        if palette.palette_id() == PAL_SINGLE:
            color = palette.color(0)
            self.set_active_colors(white_low=color, white_high=color, black_low=color, black_high=color)
        elif palette.palette_id() == PAL_DOUBLE:
            self.set_active_colors(
                white_low=palette.color(0), white_high=palette.color(0),
                black_low=palette.color(1), black_high=palette.color(1),
            )
        elif palette.palette_id() == PAL_CHANNELS:
            color = palette.color(self._channel)
            self.set_active_colors(white_low=color, white_high=color, black_low=color, black_high=color)
        elif palette.palette_id() == PAL_HISCALE:
            self.set_active_colors(
                white_low=palette.color(0), white_high=palette.color(0),
                black_low=palette.color(1), black_high=palette.color(1),
            )

    def highlight_palette(self) -> PianoPalette | None:
        return self._highlight_palette

    setHighlightPalette = set_highlight_palette
    getHighlightPalette = highlight_palette

    def set_background_palette(self, palette: PianoPalette) -> None:
        self._background_palette = palette
        self.update()

    def background_palette(self) -> PianoPalette | None:
        return self._background_palette

    def set_foreground_palette(self, palette: PianoPalette) -> None:
        self._foreground_palette = palette
        self.update()

    def foreground_palette(self) -> PianoPalette | None:
        return self._foreground_palette

    setBackgroundPalette = set_background_palette
    getBackgroundPalette = background_palette
    setForegroundPalette = set_foreground_palette
    getForegroundPalette = foreground_palette


PianoKeybd = PianoKeyboard
