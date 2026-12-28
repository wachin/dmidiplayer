"""Drumstick Drum Grid: a PyQt6 pattern editor and MIDI player."""

from __future__ import annotations

import argparse
import sys
from typing import Sequence

from PyQt6.QtCore import QAbstractTableModel, QModelIndex, QSettings, Qt, QTimer
from PyQt6.QtGui import QAction, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSlider,
    QSpinBox,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from ..file import MidiEvent
from ..rt import AlsaSequencerOutput, BackendManager, MidiOutputError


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
            before = self._data[index.row()][index.column()]
            value = self._last_value if not before else ""
        self._last_value = value
        self._data[index.row()][index.column()] = value
        self.dataChanged.emit(index, index)

    changeCell = change_cell

    def pattern_data(self, row: int) -> list[str]:
        return list(self._data[row]) if 0 <= row < len(self._data) else []

    def pattern_key(self, row: int) -> str:
        return str(self._keys[row]) if 0 <= row < len(self._keys) else "0"

    def pattern_hit(self, row: int, column: int) -> str:
        if 0 <= row < len(self._data) and 0 <= column < self._columns:
            return self._data[row][column].strip()
        return ""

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


class DrumGridWindow(QMainWindow):
    def __init__(self, backend: BackendManager | None = None, port: str | None = None) -> None:
        super().__init__()
        self.setWindowTitle(self.tr("Drumstick Drum Grid"))
        self.manager = backend or BackendManager(self)
        self.output: object | None = None
        if port:
            try:
                self.output = AlsaSequencerOutput("DrumGrid", parent=self)
                self.output.connect_to(port)
            except MidiOutputError as exc:
                QMessageBox.warning(self, self.tr("MIDI output"), str(exc))
        self.model = DrumGridModel(self)
        self.model.fill_sample_data()
        self.table = QTableView(self)
        self.table.setModel(self.model)
        self.table.horizontalHeader().setDefaultSectionSize(36)
        self.table.verticalHeader().setDefaultSectionSize(26)
        self.resize(760, 430)
        self.columns_spin = QSpinBox(self)
        self.columns_spin.setRange(2, 64)
        self.columns_spin.setValue(16)
        self.start_button = QPushButton(self.tr("start"), self)
        self.stop_button = QPushButton(self.tr("stop"), self)
        self.tempo_slider = QSlider(Qt.Orientation.Horizontal, self)
        self.tempo_slider.setRange(10, 250)
        self.tempo_slider.setValue(100)
        self.tempo_label = QLabel(self.tr("100 BPM"), self)
        self.beat = 0
        self.timer = QTimer(self)
        self.timer.setInterval(150)
        self.timer.timeout.connect(self._tick)
        self._setup_ui()
        self._setup_shortcuts()
        self._load_settings()
        self._update_timer()

    def _setup_ui(self) -> None:
        central = QWidget(self)
        layout = QVBoxLayout(central)
        top = QHBoxLayout()
        top.addWidget(QLabel(self.tr("Columns:"), self))
        top.addWidget(self.columns_spin)
        top.addWidget(self.start_button)
        top.addWidget(self.stop_button)
        top.addWidget(self.tempo_slider, 1)
        top.addWidget(self.tempo_label)
        layout.addLayout(top)
        layout.addWidget(self.table)
        self.setCentralWidget(central)
        self.statusBar().showMessage(self.tr("Ready"))
        file_menu = self.menuBar().addMenu(self.tr("File"))
        connect_action = QAction(self.tr("Connect MIDI..."), self)
        connect_action.triggered.connect(self._connect_midi)
        file_menu.addAction(connect_action)
        quit_action = QAction(self.tr("Quit"), self)
        quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)
        help_menu = self.menuBar().addMenu(self.tr("Help"))
        about_action = QAction(self.tr("About"), self)
        about_action.triggered.connect(
            lambda: QMessageBox.about(
                self,
                self.tr("Drumstick Drum Grid"),
                self.tr("A simple drum pattern editor and MIDI player.\n\nDrumstick Python/PyQt6 port."),
            )
        )
        help_menu.addAction(about_action)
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
        for key, value in zip(keys, values):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.activated.connect(lambda v=value: self._shortcut(v))

    def _shortcut(self, value: str) -> None:
        self.model.change_cell(self.table.currentIndex(), value)

    def _tempo_changed(self, value: int) -> None:
        self.tempo_label.setText(self.tr("{bpm} BPM").format(bpm=value))
        self._update_timer()

    def _update_timer(self) -> None:
        self.timer.setInterval(max(10, round(60000 / max(1, self.tempo_slider.value()) / 4)))

    def _columns_changed(self, columns: int) -> None:
        self.model.update_pattern_columns(columns)
        self.table.resizeColumnsToContents()

    def _connect_midi(self) -> None:
        from PyQt6.QtWidgets import QInputDialog

        items = [connection.name for connection in self.manager.connections("alsa")]
        item, accepted = QInputDialog.getItem(self, self.tr("MIDI port subscription"), self.tr("Output port:"), items, 0, False)
        if accepted and item:
            try:
                self.output = AlsaSequencerOutput("DrumGrid", parent=self)
                self.output.connect_to(item)
                self.statusBar().showMessage(self.tr("Connected to {port}").format(port=item), 5000)
            except MidiOutputError as exc:
                QMessageBox.warning(self, self.tr("MIDI output"), str(exc))

    def _ensure_output(self) -> object | None:
        if self.output is not None:
            return self.output
        for driver in self.manager.output_drivers():
            try:
                self.output = self.manager.create_output(driver)
                if self.output is not None:
                    return self.output
            except MidiOutputError:
                continue
        return None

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
        output = self._ensure_output()
        if output is None:
            return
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
                10,
                lambda note=note: output.send_event(
                    MidiEvent(tick=0, kind="note_off", channel=9, data=bytes([note, 0]))
                ),
            )
        self.table.selectColumn(column)
        self.beat += 1

    def stop(self) -> None:
        self.timer.stop()
        if self.output is not None:
            for channel in range(16):
                send = getattr(self.output, "send_event", None)
                if callable(send):
                    send(MidiEvent(tick=0, kind="control_change", channel=channel, data=bytes([123, 0])))
        self.statusBar().showMessage(self.tr("Stopped"))

    def _load_settings(self) -> None:
        settings = QSettings()
        self.tempo_slider.setValue(int(settings.value("DrumGrid/tempo", 100)))
        self.columns_spin.setValue(int(settings.value("DrumGrid/columns", 16)))

    def closeEvent(self, event) -> None:
        self.stop()
        settings = QSettings()
        settings.setValue("DrumGrid/tempo", self.tempo_slider.value())
        settings.setValue("DrumGrid/columns", self.columns_spin.value())
        super().closeEvent(event)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="drumstick-drumgrid", description="Drumstick Drum Grid")
    parser.add_argument("-p", "--port", metavar="client:port", help="MIDI Out Port.")
    args = parser.parse_args(argv)
    QApplication.setOrganizationName("drumstick.sourceforge.net")
    QApplication.setApplicationName("drumstick-drumgrid")
    app = QApplication([parser.prog])
    window = DrumGridWindow(port=args.port)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
