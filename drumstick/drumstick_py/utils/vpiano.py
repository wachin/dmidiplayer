"""Drumstick VPiano: a simple PyQt6 virtual piano keyboard."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QAction, QActionGroup
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QMainWindow,
    QMessageBox,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..file import MidiEvent
from ..pianopalette import PianoPalette
from ..rt import BackendManager, DummyMidiOutput, MidiOutputError
from ..settingsfactory import SettingsFactory
from ..widgets import PianoKeyboard, LabelVisibility


class ConnectionsDialog(QDialog):
    def __init__(self, manager: BackendManager, current_input: object = None, current_output: object = None, parent=None) -> None:
        super().__init__(parent)
        self.manager = manager
        self.setWindowTitle(self.tr("Connections"))
        self.input_driver = QComboBox(self)
        self.input_driver.addItem(self.tr("None"), "")
        for driver in manager.input_drivers():
            self.input_driver.addItem(driver, driver)
        self.input_connection = QComboBox(self)
        self.output_driver = QComboBox(self)
        for driver in manager.output_drivers():
            self.output_driver.addItem(driver, driver)
        self.output_connection = QComboBox(self)
        self.input_driver.currentIndexChanged.connect(self._refresh_input)
        self.output_driver.currentIndexChanged.connect(self._refresh_output)
        input_group = QGroupBox(self.tr("MIDI Input"), self)
        input_form = QFormLayout(input_group)
        input_form.addRow(self.tr("Driver:"), self.input_driver)
        input_form.addRow(self.tr("Port:"), self.input_connection)
        output_group = QGroupBox(self.tr("MIDI Output"), self)
        output_form = QFormLayout(output_group)
        output_form.addRow(self.tr("Driver:"), self.output_driver)
        output_form.addRow(self.tr("Port:"), self.output_connection)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            self,
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(input_group)
        layout.addWidget(output_group)
        layout.addWidget(buttons)
        if current_input is not None:
            index = self.input_driver.findData(getattr(current_input, "driver", ""))
            self.input_driver.setCurrentIndex(max(0, index))
        if current_output is not None:
            index = self.output_driver.findData(getattr(current_output, "driver", ""))
            self.output_driver.setCurrentIndex(max(0, index))
        self._refresh_input()
        self._refresh_output()

    def _refresh_input(self) -> None:
        driver = str(self.input_driver.currentData() or "")
        self.input_connection.clear()
        for connection in (self.manager.input_connections(driver) if driver else []):
            self.input_connection.addItem(connection.name, connection.name)

    def _refresh_output(self) -> None:
        driver = str(self.output_driver.currentData() or "")
        self.output_connection.clear()
        for connection in (self.manager.connections(driver) if driver else []):
            self.output_connection.addItem(connection.name, connection.name)

    def selection(self) -> tuple[str, str | None, str, str | None]:
        return (
            str(self.input_driver.currentData() or ""),
            self.input_connection.currentText() or None,
            str(self.output_driver.currentData() or ""),
            self.output_connection.currentText() or None,
        )


class PreferencesDialog(QDialog):
    def __init__(self, keyboard: PianoKeyboard, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Preferences"))
        self.channel = QSpinBox(self)
        self.channel.setRange(0, 15)
        self.channel.setValue(keyboard.get_channel())
        self.velocity = QSpinBox(self)
        self.velocity.setRange(1, 127)
        self.velocity.setValue(keyboard.get_velocity())
        self.transpose = QSpinBox(self)
        self.transpose.setRange(-12, 12)
        self.transpose.setValue(keyboard.get_transpose())
        self.keyboard_input = QCheckBox(self.tr("Computer keyboard input"), self)
        self.keyboard_input.setChecked(keyboard.is_keyboard_enabled())
        self.mouse_input = QCheckBox(self.tr("Mouse input"), self)
        self.mouse_input.setChecked(keyboard.is_mouse_enabled())
        form = QFormLayout()
        form.addRow(self.tr("MIDI channel:"), self.channel)
        form.addRow(self.tr("Velocity:"), self.velocity)
        form.addRow(self.tr("Transpose:"), self.transpose)
        form.addRow(self.keyboard_input)
        form.addRow(self.mouse_input)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            self,
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def apply(self, keyboard: PianoKeyboard) -> None:
        keyboard.set_channel(self.channel.value())
        keyboard.set_velocity(self.velocity.value())
        keyboard.set_transpose(self.transpose.value())
        keyboard.set_keyboard_enabled(self.keyboard_input.isChecked())
        keyboard.set_mouse_enabled(self.mouse_input.isChecked())


class VPianoWindow(QMainWindow):
    def __init__(self, backend: BackendManager | None = None) -> None:
        super().__init__()
        self.setWindowTitle(self.tr("Drumstick Virtual Piano"))
        self.manager = backend or BackendManager(self)
        self.keyboard = PianoKeyboard(self)
        self.keyboard.setMinimumSize(700, 180)
        self.setCentralWidget(self.keyboard)
        self.resize(1000, 300)
        self.input: object | None = None
        self.output: object | None = None
        self.input_driver_name = ""
        self.input_connection_name = ""
        self.output_driver_name = ""
        self.output_connection_name = ""
        self.keyboard.notePressed.connect(self._keyboard_note_on)
        self.keyboard.noteReleased.connect(self._keyboard_note_off)
        self._build_menus()
        self._open_default_output()
        self.statusBar().showMessage(self.tr("Ready"))

    def _build_menus(self) -> None:
        file_menu = self.menuBar().addMenu(self.tr("File"))
        exit_action = QAction(self.tr("Exit"), self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        edit_menu = self.menuBar().addMenu(self.tr("Edit"))
        connections_action = QAction(self.tr("Connections..."), self)
        connections_action.triggered.connect(self.connections_dialog)
        edit_menu.addAction(connections_action)
        preferences_action = QAction(self.tr("Preferences..."), self)
        preferences_action.triggered.connect(self.preferences_dialog)
        edit_menu.addAction(preferences_action)
        view_menu = self.menuBar().addMenu(self.tr("View"))
        names_menu = view_menu.addMenu(self.tr("Names"))
        group = QActionGroup(self)
        group.setExclusive(True)
        for label, visibility in (
            ("Never", LabelVisibility.ShowNever),
            ("Minimal", LabelVisibility.ShowMinimum),
            ("When Active", LabelVisibility.ShowActivated),
            ("Always", LabelVisibility.ShowAlways),
        ):
            action = QAction(self.tr(label), self)
            action.setCheckable(True)
            action.triggered.connect(lambda _checked=False, value=visibility: self.keyboard.set_show_labels(value))
            group.addAction(action)
            names_menu.addAction(action)
            if visibility == LabelVisibility.ShowNever:
                action.setChecked(True)
        help_menu = self.menuBar().addMenu(self.tr("Help"))
        about_action = QAction(self.tr("About"), self)
        about_action.triggered.connect(
            lambda: QMessageBox.about(
                self,
                self.tr("Drumstick Virtual Piano"),
                self.tr("A simple virtual piano keyboard.\n\nDrumstick Python/PyQt6 port."),
            )
        )
        help_menu.addAction(about_action)

    def _open_default_output(self) -> None:
        for driver in self.manager.output_drivers():
            try:
                self.output = self.manager.create_output(driver)
                self.output_driver_name = driver
                if self.output is not None:
                    self.statusBar().showMessage(self.tr("Output: {driver}").format(driver=driver))
                    return
            except MidiOutputError:
                continue
        try:
            self.output = DummyMidiOutput()
            self.output_driver_name = "dummy"
        except Exception:
            self.output = None

    def _keyboard_note_on(self, note: int, velocity: int) -> None:
        if self.output is not None:
            self.output.send_event(
                MidiEvent(tick=0, kind="note_on", channel=self.keyboard.get_channel(), data=bytes([max(0, min(127, note)), max(1, min(127, velocity))]))
            )
        self.statusBar().showMessage(self.tr("Note On: {note}").format(note=self.keyboard.note_label(note)), 2000)

    def _keyboard_note_off(self, note: int) -> None:
        if self.output is not None:
            self.output.send_event(
                MidiEvent(tick=0, kind="note_off", channel=self.keyboard.get_channel(), data=bytes([max(0, min(127, note)), 0]))
            )

    def _input_note_on(self, channel: int, note: int, velocity: int) -> None:
        del channel
        self.keyboard.show_note_on(note, velocity)
        self.statusBar().showMessage(self.tr("Note On: {note}").format(note=self.keyboard.note_label(note)), 2000)

    def _input_note_off(self, channel: int, note: int, velocity: int) -> None:
        del channel, velocity
        self.keyboard.show_note_off(note)

    def connections_dialog(self) -> None:
        dialog = ConnectionsDialog(self.manager, parent=self)
        if dialog.exec() == int(QDialog.DialogCode.Accepted):
            input_driver, input_connection, output_driver, output_connection = dialog.selection()
            self.apply_connections(input_driver, input_connection, output_driver, output_connection)

    def apply_connections(self, input_driver: str, input_connection: str | None, output_driver: str, output_connection: str | None) -> None:
        if self.input is not None:
            self.input.close()
            self.input = None
        if self.output is not None:
            self.output.close()
            self.output = None
        if input_driver:
            try:
                self.input = self.manager.create_input(input_driver, input_connection)
                self.input.midiNoteOn.connect(self._input_note_on)
                self.input.midiNoteOff.connect(self._input_note_off)
                self.input_driver_name = input_driver
                self.input_connection_name = input_connection or ""
            except MidiOutputError as exc:
                QMessageBox.warning(self, self.tr("MIDI input"), str(exc))
        if output_driver:
            try:
                self.output = self.manager.create_output(output_driver, output_connection)
                self.output_driver_name = output_driver
                self.output_connection_name = output_connection or ""
            except MidiOutputError as exc:
                QMessageBox.warning(self, self.tr("MIDI output"), str(exc))
        self.statusBar().showMessage(
            self.tr("Input: {input} / Output: {output}").format(
                input=self.input_driver_name or self.tr("none"),
                output=self.output_driver_name or self.tr("none"),
            ),
            5000,
        )

    def preferences_dialog(self) -> None:
        dialog = PreferencesDialog(self.keyboard, self)
        if dialog.exec() == int(QDialog.DialogCode.Accepted):
            dialog.apply(self.keyboard)

    def closeEvent(self, event) -> None:
        if self.input is not None:
            self.input.close()
        if self.output is not None:
            self.output.close()
        super().closeEvent(event)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="drumstick-vpiano", description="Drumstick Simple Virtual Piano")
    parser.add_argument("-p", "--portable", action="store_true", help="Portable settings mode")
    args = parser.parse_args(argv)
    if args.portable:
        SettingsFactory.set_file_name(str(Path.cwd() / "drumstick-vpiano.ini"))
    QApplication.setOrganizationName("drumstick.sourceforge.net")
    QApplication.setApplicationName("drumstick-vpiano")
    app = QApplication([parser.prog])
    window = VPianoWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
