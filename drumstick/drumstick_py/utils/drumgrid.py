"""Drumstick Drum Grid using the original C++ UI and settings."""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from PyQt6.QtCore import QAbstractTableModel, QModelIndex, Qt, QTimer
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import QApplication, QInputDialog, QMainWindow, QMessageBox

from ..file import MidiEvent
from ..rt import AlsaSequencerOutput, BackendManager, MidiOutputError
from ..settingsfactory import SettingsFactory
from .about import AboutDialog
from .ui import drumgrid_ui, drumgridabout_ui


class DrumGridModel(QAbstractTableModel):
    KEY_NAMES = {46: "Open HH", 42: "Closed HH", 39: "Hand Claps", 38: "Snare Drum", 36: "Bass Drum"}
    DEFVAL = "f"

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._columns = 16
        self._last_value = self.DEFVAL
        self._data: list[list[str]] = []
        self._keys: list[int] = []
        self._temp_data: list[list[str]] = []
        self._temp_keys: list[int] = []

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._data)

    def columnCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else self._columns

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or role != Qt.ItemDataRole.DisplayRole:
            return None
        return self._data[index.row()][index.column()].strip()

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        if orientation == Qt.Orientation.Horizontal:
            return str((section % 10) + 1 if section % 10 != 9 else 0)
        return self.KEY_NAMES.get(self._keys[section] if 0 <= section < len(self._keys) else 0, "")

    def fill_sample_data(self) -> None:
        self.beginInsertRows(QModelIndex(), 0, 4)
        rows = [
            ",p,,,,p,,,,p,,,,p,,",
            "f,,,p,f,,,p,f,,,p,f,,,p",
            ",,,,,,,,,,,,,4,4,",
            ",,,,f,,,,,,,,f,,,",
            "f,,,,p,,,,f,,,,p,,,",
        ]
        self._data = [row.split(",") for row in rows]
        self._keys = [46, 42, 39, 38, 36]
        self.endInsertRows()

    def change_cell(self, index, value: str | None = None) -> None:
        if not index.isValid():
            return
        if value is None:
            value = self._last_value if not self._data[index.row()][index.column()] else ""
        self._last_value = value
        self._data[index.row()][index.column()] = value
        self.dataChanged.emit(index, index)

    changeCell = change_cell

    def clear_pattern(self) -> None:
        self.beginRemoveRows(QModelIndex(), 0, self.rowCount())
        self._data.clear()
        self._keys.clear()
        self._temp_data.clear()
        self._temp_keys.clear()
        self.endRemoveRows()

    clearPattern = clear_pattern

    def add_pattern_data(self, key: int, row: list[str]) -> None:
        self._temp_keys.insert(0, int(key))
        self._temp_data.insert(0, list(row))

    addPatternData = add_pattern_data

    def end_of_pattern(self) -> None:
        self.beginInsertRows(QModelIndex(), 0, len(self._temp_data))
        self._keys = self._temp_keys
        self._data = self._temp_data
        self.endInsertRows()

    endOfPattern = end_of_pattern

    def pattern_data(self, row: int) -> list[str]:
        return list(self._data[row]) if 0 <= row < len(self._data) else []

    patternData = pattern_data

    def pattern_key(self, row: int) -> str:
        return str(self._keys[row]) if 0 <= row < len(self._keys) else "0"

    patternKey = pattern_key

    def pattern_hit(self, row: int, column: int) -> str:
        if 0 <= row < len(self._data) and 0 <= column < self._columns:
            return self._data[row][column].strip()
        return ""

    patternHit = pattern_hit

    def update_pattern_columns(self, columns: int) -> None:
        columns = max(1, int(columns))
        if columns == self._columns:
            return
        if columns < self._columns:
            self.beginRemoveColumns(QModelIndex(), columns, self._columns - 1)
            for row in self._data:
                del row[columns:]
            self._columns = columns
            self.endRemoveColumns()
        else:
            self.beginInsertColumns(QModelIndex(), self._columns, columns - 1)
            for row in self._data:
                row.extend("" for _ in range(columns - len(row)))
            self._columns = columns
            self.endInsertColumns()

    updatePatternColumns = update_pattern_columns


class DrumGridWindow(QMainWindow):
    TEMPO_DEFAULT = 120
    NOTE_DURATION = 10
    RESOLUTION = 120

    def __init__(self, backend: BackendManager | None = None, port: str | None = None) -> None:
        super().__init__()
        self.ui = drumgrid_ui.Ui_DrumGrid()
        self.ui.setupUi(self)
        self.manager = backend or BackendManager(self)
        self._custom_backend = backend is not None
        self.output: object | None = None
        self._connection_name = ""
        if port:
            self.subscribe(port)
        self.model = DrumGridModel(self)
        self.model.fill_sample_data()
        self.table = self.ui.tableView
        self.table.setModel(self.model)
        self.columns_spin = self.ui.gridColumns
        self.start_button = self.ui.startButton
        self.stop_button = self.ui.stopButton
        self.tempo_slider = self.ui.tempoSlider
        self.beat = 0
        self.timer = QTimer(self)
        self.timer.setInterval(150)
        self.timer.timeout.connect(self._tick)
        self.tempo_slider.setRange(25, 250)
        self.tempo_slider.setValue(self.TEMPO_DEFAULT)
        self._connect_actions()
        self._setup_shortcuts()
        self._load_settings()
        self._update_timer()

    def _connect_actions(self) -> None:
        self.ui.actionConnect.triggered.connect(self._connect_midi)
        self.ui.actionQuit.triggered.connect(self.close)
        self.ui.actionAbout.triggered.connect(self.about)
        self.ui.actionAbout_Qt.triggered.connect(QApplication.aboutQt)
        self.start_button.clicked.connect(self.play)
        self.stop_button.clicked.connect(self.stop)
        self.tempo_slider.valueChanged.connect(self._tempo_changed)
        self.columns_spin.valueChanged.connect(self._columns_changed)
        self.table.doubleClicked.connect(lambda index: self.model.change_cell(index))

    def _setup_shortcuts(self) -> None:
        values = ["f", "p", "1", "2", "3", "4", "5", "6", "7", "8", "9", ""]
        keys = [
            Qt.Key.Key_F, Qt.Key.Key_P, Qt.Key.Key_1, Qt.Key.Key_2, Qt.Key.Key_3,
            Qt.Key.Key_4, Qt.Key.Key_5, Qt.Key.Key_6, Qt.Key.Key_7, Qt.Key.Key_8,
            Qt.Key.Key_9, Qt.Key.Key_0, Qt.Key.Key_Delete,
        ]
        self._shortcuts = []
        for key, value in zip(keys, values):
            shortcut = QShortcut(QKeySequence(key), self.table)
            shortcut.activated.connect(lambda v=value: self._shortcut(v))
            self._shortcuts.append(shortcut)

    def _shortcut(self, value: str) -> None:
        self.model.change_cell(self.table.currentIndex(), value)

    def subscribe(self, port_name: str) -> bool:
        """Connect to one ALSA output and replace any previous port cleanly."""
        new_output = None
        try:
            new_output = AlsaSequencerOutput("DrumGrid", parent=self)
            new_output.connect_to(port_name)
        except MidiOutputError as exc:
            if new_output is not None:
                new_output.close()
            QMessageBox.warning(self, self.tr("MIDI port subscription"), str(exc))
            return False
        previous = self.output
        self.output = new_output
        self._connection_name = port_name
        if previous is not None and previous is not new_output:
            previous.close()
        self.statusBar().showMessage(
            self.tr("Connected to {connection}").format(connection=port_name), 5000
        )
        return True

    def _auto_connect_fluid_synth(self) -> bool:
        """Prefer an available QSynth/FluidSynth ALSA input when possible."""
        for connection in self.manager.connections("alsa"):
            text = f"{connection.client_name} {connection.port_name} {connection.name}".casefold()
            if "fluid" in text or "qsynth" in text:
                if self.subscribe(connection.name):
                    SettingsFactory().get_qsettings().setValue("MIDI/Connection", connection.name)
                    return True
        return False

    def _output_is_connected(self) -> bool:
        if self.output is None:
            return False
        checker = getattr(self.output, "connected_connections", None)
        if not callable(checker):
            return True
        try:
            return bool(checker())
        except MidiOutputError:
            return False

    def about(self) -> None:
        AboutDialog(drumgridabout_ui.Ui_AboutClass, self).exec()

    def _tempo_changed(self, value: int) -> None:
        self._update_timer()

    def _update_timer(self) -> None:
        self.timer.setInterval(max(10, round(60000 / max(1, self.tempo_slider.value()) / 4)))

    def _columns_changed(self, columns: int) -> None:
        self.model.update_pattern_columns(columns)
        self.table.resizeColumnsToContents()

    def _connect_midi(self) -> None:
        items = [connection.name for connection in self.manager.connections("alsa")]
        item, accepted = QInputDialog.getItem(
            self, self.tr("MIDI port subscription"), self.tr("Output port:"), items, 0, False
        )
        if accepted and item:
            if self.subscribe(item):
                SettingsFactory().get_qsettings().setValue("MIDI/Connection", item)

    def _ensure_output(self) -> object | None:
        if self.output is not None and self._output_is_connected():
            return self.output
        if self.output is not None:
            previous = self.output
            self.output = None
            previous.close()
        if self._auto_connect_fluid_synth():
            return self.output
        if not self._custom_backend:
            try:
                self.output = AlsaSequencerOutput("DrumGrid", parent=self)
                return self.output
            except MidiOutputError:
                pass
        for driver in self.manager.output_drivers():
            try:
                self.output = self.manager.create_output(driver)
                if self.output is not None:
                    return self.output
            except MidiOutputError:
                continue
        return None

    def note_duration_ms(self) -> int:
        """Mirror the C++ NoteEvent duration (10 ticks at PPQ 120)."""
        tempo = max(1, self.tempo_slider.value())
        return max(1, round(self.NOTE_DURATION * 60_000 / (tempo * self.RESOLUTION)))

    @staticmethod
    def decode_velocity(value: str) -> int:
        if value == "f":
            return 100
        if value == "p":
            return 50
        try:
            number = int(value)
        except (TypeError, ValueError):
            return 0
        return max(0, min(127, round(127 * number / 9)))

    def play(self) -> None:
        if self.output is None:
            self._auto_connect_fluid_synth()
        output = self._ensure_output()
        if output is None:
            self.statusBar().showMessage(self.tr("No MIDI output connection"), 5000)
            return
        reset = getattr(output, "reset_for_new_song", None)
        if callable(reset):
            reset()
        output.send_event(MidiEvent(tick=0, kind="program_change", channel=9, data=bytes([0])))
        output.send_event(MidiEvent(tick=0, kind="control_change", channel=9, data=bytes([7, 100])))
        output.send_event(MidiEvent(tick=0, kind="control_change", channel=9, data=bytes([10, 64])))
        self.beat = 0
        self._tick()
        self.timer.start()
        self.statusBar().showMessage(self.tr("Playing"))

    def _tick(self) -> None:
        output = self.output
        if output is None:
            return
        column = self.beat % self.model.columnCount()
        for row in range(self.model.rowCount()):
            hit = self.model.pattern_hit(row, column)
            if not hit:
                continue
            velocity = self.decode_velocity(hit)
            if velocity <= 0:
                continue
            note = int(self.model.pattern_key(row))
            output.send_event(MidiEvent(tick=0, kind="note_on", channel=9, data=bytes([note, velocity])))
            QTimer.singleShot(
                self.note_duration_ms(),
                lambda note=note: output.send_event(
                    MidiEvent(tick=0, kind="note_off", channel=9, data=bytes([note, 0]))
                ),
            )
        self.table.selectColumn(column)
        self.beat += 1

    def stop(self) -> None:
        self.timer.stop()
        if self.output is not None:
            send = getattr(self.output, "send_event", None)
            if callable(send):
                for channel in range(16):
                    send(MidiEvent(tick=0, kind="control_change", channel=channel, data=bytes([123, 0])))
        self.statusBar().showMessage(self.tr("Stopped"))

    def _load_settings(self) -> None:
        settings = SettingsFactory().get_qsettings()
        settings.beginGroup("Window")
        self.restoreGeometry(settings.value("Geometry", self.saveGeometry()))
        self.restoreState(settings.value("State", self.saveState()))
        settings.endGroup()
        settings.beginGroup("MIDI")
        self.tempo_slider.setValue(int(settings.value("Tempo", self.TEMPO_DEFAULT)))
        connection = str(settings.value("Connection", ""))
        settings.endGroup()
        if self._connection_name:
            # An explicit --port argument wins over the saved setting.
            pass
        elif connection:
            if not self.subscribe(connection):
                self._auto_connect_fluid_synth()
        elif not self._custom_backend:
            self._auto_connect_fluid_synth()
        settings.beginGroup("Pattern")
        keys = sorted(settings.allKeys())
        if keys:
            self.model.clear_pattern()
            for key in keys:
                row = settings.value(key)
                if isinstance(row, str):
                    row = row.split(",")
                self.model.add_pattern_data(int(key), list(row or []))
            self.model.end_of_pattern()
        settings.endGroup()

    def _save_settings(self) -> None:
        settings = SettingsFactory().get_qsettings()
        settings.beginGroup("Window")
        settings.setValue("Geometry", self.saveGeometry())
        settings.setValue("State", self.saveState())
        settings.endGroup()
        settings.beginGroup("MIDI")
        settings.setValue("Tempo", self.tempo_slider.value())
        settings.setValue("Connection", self._connection_name)
        settings.endGroup()
        settings.beginGroup("Pattern")
        for row in range(self.model.rowCount()):
            settings.setValue(self.model.pattern_key(row), self.model.pattern_data(row))
        settings.endGroup()
        settings.sync()

    def closeEvent(self, event) -> None:
        self.stop()
        self._save_settings()
        super().closeEvent(event)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="drumstick-drumgrid", description="Drumstick Drum Grid")
    parser.add_argument("-p", "--port", metavar="client:port", help="MIDI Out Port.")
    parser.add_argument("-v", "--version", action="version", version="%(prog)s 2.11.0")
    args = parser.parse_args(argv)
    QApplication.setOrganizationName("drumstick.sourceforge.net")
    QApplication.setApplicationName("drumstick-drumgrid")
    app = QApplication([parser.prog])
    window = DrumGridWindow(port=args.port)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
