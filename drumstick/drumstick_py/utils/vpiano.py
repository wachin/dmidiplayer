"""Drumstick VPiano, using the original C++ UI and VPiano settings."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from PyQt6.QtCore import QEvent, QSettings
from PyQt6.QtGui import QActionGroup, QColor, QFont
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFontDialog,
    QInputDialog,
    QMainWindow,
    QMessageBox,
)

from ..file import MidiEvent
from ..pianopalette import PAL_FONT, PAL_KEYS, PianoPalette
from ..rt import AlsaSequencerInput, BackendManager, DummyMidiOutput, MidiOutputError
from ..settingsfactory import SettingsFactory
from ..widgets import (
    LabelAlteration,
    LabelCentralOctave,
    LabelNaming,
    LabelOrientation,
    LabelVisibility,
    PianoKeyboard,
)
from ..configurationdialogs import (
    configure_input_driver,
    configure_output_driver,
    input_driver_is_configurable,
    output_driver_is_configurable,
)
from .about import AboutDialog
from .ui import vpianoabout_ui, vpiano_ui, connections_ui, preferences_ui
from .vpianosettings import VPianoSettings


class PreferencesDialog(QDialog):
    """The C++ preferences.ui dialog, with Apply/Ok/Cancel behavior."""

    def __init__(self, parent=None, settings: VPianoSettings | None = None) -> None:
        super().__init__(parent)
        self.settings = settings or VPianoSettings.instance()
        self.ui = preferences_ui.Ui_PreferencesClass()
        self.ui.setupUi(self)
        self.ui.buttonBox.clicked.connect(self._button_clicked)

    def _button_clicked(self, button) -> None:
        if button == self.ui.buttonBox.button(QDialogButtonBox.StandardButton.Apply):
            self.apply()

    def showEvent(self, event: QEvent) -> None:
        values = self.settings
        self.ui.spinInChan.setValue(values.in_channel())
        self.ui.spinOutChan.setValue(values.out_channel())
        self.ui.spinVelocity.setValue(values.velocity())
        self.ui.spinBaseOctave.setValue(values.base_octave())
        self.ui.spinNumKeys.setValue(values.num_keys())
        self.ui.comboNotes.setCurrentIndex(values.starting_key())
        super().showEvent(event)

    def apply(self) -> None:
        values = self.settings
        values.set_in_channel(self.ui.spinInChan.value())
        values.set_out_channel(self.ui.spinOutChan.value())
        values.set_velocity(self.ui.spinVelocity.value())
        values.set_base_octave(self.ui.spinBaseOctave.value())
        values.set_num_keys(self.ui.spinNumKeys.value())
        values.set_starting_key(self.ui.comboNotes.currentIndex())
        values.save_settings()

    def accept(self) -> None:
        self.apply()
        super().accept()


class ConnectionsDialog(QDialog):
    """The C++ connections.ui dialog with input, output, thru and driver config."""

    def __init__(self, manager: BackendManager, settings: VPianoSettings, parent=None) -> None:
        super().__init__(parent)
        self.manager = manager
        self.settings = settings
        self.ui = connections_ui.Ui_ConnectionsClass()
        self.ui.setupUi(self)
        self.ui.m_advanced.setChecked(settings.advanced())
        self.ui.m_thru.setChecked(settings.midi_thru())
        for driver in manager.input_drivers():
            self.ui.m_inputBackends.addItem(driver, driver)
        for driver in manager.output_drivers():
            self.ui.m_outputBackends.addItem(driver, driver)
        self._select(self.ui.m_inputBackends, settings.last_input_backend())
        self._select(self.ui.m_outputBackends, settings.last_output_backend())
        self.ui.m_inputBackends.currentIndexChanged.connect(self.refresh_inputs)
        self.ui.m_outputBackends.currentIndexChanged.connect(self.refresh_outputs)
        self.ui.m_advanced.clicked.connect(lambda _checked: self.refresh())
        self.ui.btnInputDriverCfg.clicked.connect(self.configure_input)
        self.ui.btnOutputDriverCfg.clicked.connect(self.configure_output)
        self.refresh()

    @staticmethod
    def _select(combo, value: str) -> None:
        index = combo.findData(value)
        if index >= 0:
            combo.setCurrentIndex(index)

    def _refresh_ports(self, backend_combo, port_combo, connections, wanted: str) -> None:
        port_combo.clear()
        for connection in connections:
            port_combo.addItem(connection.name, connection.name)
        if wanted:
            index = port_combo.findText(wanted)
            if index >= 0:
                port_combo.setCurrentIndex(index)
        elif port_combo.count():
            port_combo.setCurrentIndex(0)

    def refresh_inputs(self, index: int | None = None) -> None:
        del index
        driver = str(self.ui.m_inputBackends.currentData() or "")
        self.ui.btnInputDriverCfg.setEnabled(
            bool(driver) and input_driver_is_configurable(driver)
        )
        connections = self.manager.input_connections(driver) if driver else []
        wanted = self.settings.last_input_connection() if driver == self.settings.last_input_backend() else ""
        self._refresh_ports(self.ui.m_inputBackends, self.ui.m_inputPorts, connections, wanted)

    def refresh_outputs(self, index: int | None = None) -> None:
        del index
        driver = str(self.ui.m_outputBackends.currentData() or "")
        self.ui.btnOutputDriverCfg.setEnabled(
            bool(driver) and output_driver_is_configurable(driver)
        )
        connections = self.manager.connections(driver) if driver else []
        wanted = self.settings.last_output_connection() if driver == self.settings.last_output_backend() else ""
        self._refresh_ports(self.ui.m_outputBackends, self.ui.m_outputPorts, connections, wanted)

    def refresh(self) -> None:
        self.refresh_inputs()
        self.refresh_outputs()

    def configure_input(self) -> None:
        driver = str(self.ui.m_inputBackends.currentData() or "")
        if driver and configure_input_driver(driver, self):
            self.refresh_inputs()

    def configure_output(self) -> None:
        driver = str(self.ui.m_outputBackends.currentData() or "")
        if driver and configure_output_driver(driver, self):
            self.refresh_outputs()

    def selection(self) -> tuple[str, str, str, str]:
        return (
            str(self.ui.m_inputBackends.currentData() or ""),
            self.ui.m_inputPorts.currentText(),
            str(self.ui.m_outputBackends.currentData() or ""),
            self.ui.m_outputPorts.currentText(),
        )

    def accept(self) -> None:
        self.settings.set_advanced(self.ui.m_advanced.isChecked())
        self.settings.set_midi_thru(self.ui.m_thru.isChecked())
        input_driver, input_connection, output_driver, output_connection = self.selection()
        self.settings.set_last_input_backend(input_driver)
        self.settings.set_last_input_connection(input_connection)
        self.settings.set_last_output_backend(output_driver)
        self.settings.set_last_output_connection(output_connection)
        self.settings.save_settings()
        super().accept()


class VPianoWindow(QMainWindow):
    def __init__(self, backend: BackendManager | None = None, settings: VPianoSettings | None = None) -> None:
        super().__init__()
        self.settings = settings or VPianoSettings.instance()
        self.settings.read_settings()
        self.manager = backend or BackendManager(self)
        self.ui = vpiano_ui.Ui_VPiano()
        self.ui.setupUi(self)
        placeholder = self.ui.pianokeybd
        parent_widget = placeholder.parentWidget()
        layout = parent_widget.layout() if parent_widget is not None else None
        self.keyboard = PianoKeyboard(parent_widget)
        self.keyboard.setObjectName("pianokeybd")
        if layout is not None:
            layout.replaceWidget(placeholder, self.keyboard)
            placeholder.deleteLater()
        self.ui.pianokeybd = self.keyboard
        self.input: object | None = None
        self.output: object | None = None
        self._connect_actions()
        self.keyboard.notePressed.connect(self._keyboard_note_on)
        self.keyboard.noteReleased.connect(self._keyboard_note_off)
        self.apply_settings_to_keyboard()
        self.open_connections_from_settings()
        if self.settings.geometry():
            self.restoreGeometry(self.settings.geometry())
        if self.settings.state():
            self.restoreState(self.settings.state())
        self.statusBar().showMessage(self.tr("Ready"))

    def _connect_actions(self) -> None:
        ui = self.ui
        ui.actionExit.triggered.connect(self.close)
        ui.actionAbout.triggered.connect(self.about)
        ui.actionAbout_Qt.triggered.connect(QApplication.aboutQt)
        ui.actionConnections.triggered.connect(self.connections_dialog)
        ui.actionPreferences.triggered.connect(self.preferences_dialog)
        ui.actionNames_Font.triggered.connect(self.change_font)
        ui.actionInverted_Keys_Color.triggered.connect(self.inverted_colors)
        ui.actionRaw_Computer_Keyboard.triggered.connect(self.raw_keyboard)
        ui.actionComputer_Keyboard_Input.triggered.connect(self.keyboard_input)
        ui.actionMouse_Input.triggered.connect(self.mouse_input)
        ui.actionTouch_Screen_Input.triggered.connect(self.touch_input)
        ui.actionOctave_Subscript_Designation.triggered.connect(self.octave_subscript)
        ui.actionStandard.triggered.connect(self.standard_names)
        ui.actionCustom_Sharps.triggered.connect(lambda: self.custom_names(True))
        ui.actionCustom_Flats.triggered.connect(lambda: self.custom_names(False))
        groups = [
            (ui.actionStandard, ui.actionCustom_Sharps, ui.actionCustom_Flats),
            (ui.actionNever, ui.actionMinimal, ui.actionWhen_Activated, ui.actionAlways),
            (ui.actionSharps, ui.actionFlats, ui.actionNothing),
            (ui.actionHorizontal, ui.actionVertical, ui.actionAutomatic),
            (ui.actionNoOctaves, ui.actionC3, ui.actionC4, ui.actionC5),
        ]
        for actions in groups:
            group = QActionGroup(self)
            group.setExclusive(True)
            for action in actions:
                group.addAction(action)
        ui.actionNever.triggered.connect(lambda: self.set_visibility(LabelVisibility.ShowNever))
        ui.actionMinimal.triggered.connect(lambda: self.set_visibility(LabelVisibility.ShowMinimum))
        ui.actionWhen_Activated.triggered.connect(lambda: self.set_visibility(LabelVisibility.ShowActivated))
        ui.actionAlways.triggered.connect(lambda: self.set_visibility(LabelVisibility.ShowAlways))
        ui.actionSharps.triggered.connect(lambda: self.set_alterations(LabelAlteration.ShowSharps))
        ui.actionFlats.triggered.connect(lambda: self.set_alterations(LabelAlteration.ShowFlats))
        ui.actionNothing.triggered.connect(lambda: self.set_alterations(LabelAlteration.ShowNothing))
        ui.actionHorizontal.triggered.connect(lambda: self.set_orientation(LabelOrientation.HorizontalOrientation))
        ui.actionVertical.triggered.connect(lambda: self.set_orientation(LabelOrientation.VerticalOrientation))
        ui.actionAutomatic.triggered.connect(lambda: self.set_orientation(LabelOrientation.AutomaticOrientation))
        ui.actionNoOctaves.triggered.connect(lambda: self.set_octave(LabelCentralOctave.OctaveNothing))
        ui.actionC3.triggered.connect(lambda: self.set_octave(LabelCentralOctave.OctaveC3))
        ui.actionC4.triggered.connect(lambda: self.set_octave(LabelCentralOctave.OctaveC4))
        ui.actionC5.triggered.connect(lambda: self.set_octave(LabelCentralOctave.OctaveC5))

    def apply_settings_to_keyboard(self) -> None:
        values = self.settings
        self.keyboard.set_note_label_font(values.names_font())
        if values.naming_policy() == LabelNaming.StandardNames:
            self.keyboard.use_standard_note_names()
            self.ui.actionStandard.setChecked(True)
        elif values.naming_policy() == LabelNaming.CustomNamesWithSharps:
            self.keyboard.use_custom_note_names(values.names_sharps())
            self.ui.actionCustom_Sharps.setChecked(True)
        else:
            self.keyboard.use_custom_note_names(values.names_flats())
            self.ui.actionCustom_Flats.setChecked(True)
        self.keyboard.set_label_orientation(values.names_orientation())
        self.keyboard.set_label_alterations(values.alterations())
        self.keyboard.set_show_labels(values.names_visibility())
        self.keyboard.set_label_octave(values.names_octave())
        self.keyboard.set_octave_subscript(values.octave_subscript())
        self.keyboard.set_base_octave(values.base_octave())
        self.keyboard.set_num_keys(values.num_keys(), values.starting_key())
        self.keyboard.set_channel(values.out_channel())
        self.keyboard.set_velocity(values.velocity())
        self.keyboard.set_transpose(0)
        self.keyboard.set_key_pressed_color(QColor("red"))
        self.keyboard.set_velocity_tint(False)
        self.keyboard.set_raw_keyboard_mode(values.raw_keyboard())
        self.keyboard.set_keyboard_enabled(values.keyboard_input())
        self.keyboard.set_mouse_enabled(values.mouse_input())
        self.keyboard.set_touch_enabled(values.touch_screen_input())
        self.inverted_colors(values.inverted_keys())
        for action, visible in (
            (self.ui.actionNever, LabelVisibility.ShowNever),
            (self.ui.actionMinimal, LabelVisibility.ShowMinimum),
            (self.ui.actionWhen_Activated, LabelVisibility.ShowActivated),
            (self.ui.actionAlways, LabelVisibility.ShowAlways),
        ):
            action.setChecked(visible == values.names_visibility())
        for action, alteration in (
            (self.ui.actionSharps, LabelAlteration.ShowSharps),
            (self.ui.actionFlats, LabelAlteration.ShowFlats),
            (self.ui.actionNothing, LabelAlteration.ShowNothing),
        ):
            action.setChecked(alteration == values.alterations())
        for action, orientation in (
            (self.ui.actionHorizontal, LabelOrientation.HorizontalOrientation),
            (self.ui.actionVertical, LabelOrientation.VerticalOrientation),
            (self.ui.actionAutomatic, LabelOrientation.AutomaticOrientation),
        ):
            action.setChecked(orientation == values.names_orientation())
        for action, octave in (
            (self.ui.actionNoOctaves, LabelCentralOctave.OctaveNothing),
            (self.ui.actionC3, LabelCentralOctave.OctaveC3),
            (self.ui.actionC4, LabelCentralOctave.OctaveC4),
            (self.ui.actionC5, LabelCentralOctave.OctaveC5),
        ):
            action.setChecked(octave == values.names_octave())
        self.ui.actionInverted_Keys_Color.setChecked(values.inverted_keys())
        self.ui.actionRaw_Computer_Keyboard.setChecked(values.raw_keyboard())
        self.ui.actionComputer_Keyboard_Input.setChecked(values.keyboard_input())
        self.ui.actionMouse_Input.setChecked(values.mouse_input())
        self.ui.actionTouch_Screen_Input.setChecked(values.touch_screen_input())
        self.ui.actionOctave_Subscript_Designation.setChecked(values.octave_subscript())

    def open_connections_from_settings(self) -> None:
        values = self.settings
        input_driver = values.last_input_backend()
        output_driver = values.last_output_backend()
        if input_driver not in self.manager.input_drivers():
            input_driver = self.manager.input_drivers()[0] if self.manager.input_drivers() else ""
        if output_driver not in self.manager.output_drivers():
            output_driver = self.manager.output_drivers()[0] if self.manager.output_drivers() else ""
        input_connection = values.last_input_connection()
        output_connection = values.last_output_connection()
        if input_driver:
            connections = self.manager.input_connections(input_driver)
            if connections and input_connection not in {c.name for c in connections}:
                input_connection = connections[0].name
        if output_driver:
            connections = self.manager.connections(output_driver)
            if connections and output_connection not in {c.name for c in connections}:
                output_connection = connections[0].name
        self.apply_connections(input_driver, input_connection, output_driver, output_connection, save=False)

    def apply_connections(self, input_driver: str, input_connection: str | None, output_driver: str, output_connection: str | None, *, save: bool = True) -> None:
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
            except MidiOutputError as exc:
                QMessageBox.warning(self, self.tr("MIDI input"), str(exc))
        if output_driver:
            try:
                self.output = self.manager.create_output(output_driver, output_connection)
            except MidiOutputError as exc:
                QMessageBox.warning(self, self.tr("MIDI output"), str(exc))
        if self.input is not None and self.output is not None:
            self.input.set_midi_thru_device(self.output)
            self.input.enable_midi_thru(self.settings.midi_thru())
        if save:
            self.settings.set_last_input_backend(input_driver)
            self.settings.set_last_input_connection(input_connection or "")
            self.settings.set_last_output_backend(output_driver)
            self.settings.set_last_output_connection(output_connection or "")
            self.settings.save_settings()
        self.statusBar().showMessage(
            self.tr("Input: {input} / Output: {output}").format(
                input=input_driver or self.tr("none"),
                output=output_driver or self.tr("none"),
            ),
            5000,
        )

    def _keyboard_note_on(self, note: int, velocity: int) -> None:
        if self.output is not None:
            self.output.send_event(
                MidiEvent(tick=0, kind="note_on", channel=self.settings.out_channel(), data=bytes([max(0, min(127, note)), max(1, min(127, velocity))]))
            )
        self.statusBar().showMessage(self.tr("Note On: {note}").format(note=self.keyboard.note_label(note)), 2000)

    def _keyboard_note_off(self, note: int) -> None:
        if self.output is not None:
            self.output.send_event(
                MidiEvent(tick=0, kind="note_off", channel=self.settings.out_channel(), data=bytes([max(0, min(127, note)), 0]))
            )

    def _input_note_on(self, channel: int, note: int, velocity: int) -> None:
        if channel != self.settings.in_channel():
            return
        if velocity > 0:
            self.keyboard.show_note_on(note, velocity)
        else:
            self.keyboard.show_note_off(note)
        self.statusBar().showMessage(self.tr("Note On: {note}").format(note=self.keyboard.note_label(note)), 2000)

    def _input_note_off(self, channel: int, note: int, velocity: int) -> None:
        del velocity
        if channel == self.settings.in_channel():
            self.keyboard.show_note_off(note)

    def connections_dialog(self) -> None:
        dialog = ConnectionsDialog(self.manager, self.settings, self)
        if dialog.exec() == int(QDialog.DialogCode.Accepted):
            input_driver, input_connection, output_driver, output_connection = dialog.selection()
            self.apply_connections(input_driver, input_connection or None, output_driver, output_connection or None)
            self.statusBar().showMessage(self.tr("Connections updated"), 3000)

    def preferences_dialog(self) -> None:
        dialog = PreferencesDialog(self, self.settings)
        if dialog.exec() == int(QDialog.DialogCode.Accepted):
            self.apply_settings_to_keyboard()

    def about(self) -> None:
        AboutDialog(vpianoabout_ui.Ui_AboutClass, self).exec()

    def change_font(self) -> None:
        font, accepted = QFontDialog.getFont(
            self.settings.names_font(), self, self.tr("Font to display note names")
        )
        if accepted:
            self.settings.set_names_font(font)
            self.keyboard.set_note_label_font(font)

    def standard_names(self) -> None:
        self.settings.set_naming_policy(LabelNaming.StandardNames)
        self.keyboard.use_standard_note_names()

    def custom_names(self, sharps: bool) -> None:
        names = self.settings.names_sharps() if sharps else self.settings.names_flats()
        text, accepted = QInputDialog.getMultiLineText(
            self, self.tr("Custom Note Names"), self.tr("Names:"), "\n".join(names)
        )
        if accepted and text:
            custom = text.splitlines()
            if sharps:
                self.settings.set_names_sharps(custom)
                self.settings.set_naming_policy(LabelNaming.CustomNamesWithSharps)
            else:
                self.settings.set_names_flats(custom)
                self.settings.set_naming_policy(LabelNaming.CustomNamesWithFlats)
            self.keyboard.use_custom_note_names(custom)
        else:
            self.standard_names()

    def set_visibility(self, visibility: LabelVisibility) -> None:
        self.settings.set_names_visibility(visibility)
        self.keyboard.set_show_labels(visibility)

    def set_alterations(self, alteration: LabelAlteration) -> None:
        self.settings.set_names_alterations(alteration)
        self.keyboard.set_label_alterations(alteration)
        if self.settings.naming_policy() == LabelNaming.CustomNamesWithSharps:
            self.keyboard.use_custom_note_names(self.settings.names_sharps())
        elif self.settings.naming_policy() == LabelNaming.CustomNamesWithFlats:
            self.keyboard.use_custom_note_names(self.settings.names_flats())

    def set_orientation(self, orientation: LabelOrientation) -> None:
        self.settings.set_names_orientation(orientation)
        self.keyboard.set_label_orientation(orientation)

    def set_octave(self, octave: LabelCentralOctave) -> None:
        self.settings.set_names_octave(octave)
        self.keyboard.set_label_octave(octave)

    def inverted_colors(self, checked: bool | None = None) -> None:
        checked = self.ui.actionInverted_Keys_Color.isChecked() if checked is None else checked
        self.settings.set_inverted_keys(checked)
        background = PianoPalette(PAL_KEYS)
        foreground = PianoPalette(PAL_FONT)
        if checked:
            background.set_color(0, QColor("black"))
            background.set_color(1, QColor("white"))
            foreground.set_color(0, QColor("white"))
            foreground.set_color(1, QColor("black"))
            foreground.set_color(2, QColor("white"))
            foreground.set_color(3, QColor("white"))
        else:
            background.set_color(0, QColor("ivory"))
            background.set_color(1, QColor(0x40, 0x10, 0x10))
            foreground.set_color(0, QColor("black"))
            foreground.set_color(1, QColor("white"))
            foreground.set_color(2, QColor("white"))
            foreground.set_color(3, QColor("white"))
        self.keyboard.set_background_palette(background)
        self.keyboard.set_foreground_palette(foreground)

    def raw_keyboard(self) -> None:
        checked = self.ui.actionRaw_Computer_Keyboard.isChecked()
        self.settings.set_raw_keyboard(checked)
        self.keyboard.set_raw_keyboard_mode(checked)

    def keyboard_input(self) -> None:
        checked = self.ui.actionComputer_Keyboard_Input.isChecked()
        self.settings.set_keyboard_input(checked)
        self.keyboard.set_keyboard_enabled(checked)

    def mouse_input(self) -> None:
        checked = self.ui.actionMouse_Input.isChecked()
        self.settings.set_mouse_input(checked)
        self.keyboard.set_mouse_enabled(checked)

    def touch_input(self) -> None:
        checked = self.ui.actionTouch_Screen_Input.isChecked()
        self.settings.set_touch_screen_input(checked)
        self.keyboard.set_touch_enabled(checked)

    def octave_subscript(self) -> None:
        checked = self.ui.actionOctave_Subscript_Designation.isChecked()
        self.settings.set_octave_subscript(checked)
        self.keyboard.set_octave_subscript(checked)

    def closeEvent(self, event) -> None:
        if self.input is not None:
            self.input.close()
        if self.output is not None:
            self.output.close()
        self.settings.set_geometry(self.saveGeometry())
        self.settings.set_state(self.saveState())
        self.settings.save_settings()
        super().closeEvent(event)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="drumstick-vpiano", description="Drumstick Simple Virtual Piano")
    parser.add_argument("-p", "--portable", action="store_true", help="Portable settings mode")
    parser.add_argument("-v", "--version", action="version", version="%(prog)s 2.11.0")
    args = parser.parse_args(argv)
    if args.portable:
        SettingsFactory.set_file_name(str(Path(__file__).resolve().parents[2] / "drumstick-vpiano.conf"))
    QApplication.setOrganizationName("drumstick.sourceforge.net")
    QApplication.setApplicationName("drumstick-vpiano")
    app = QApplication([parser.prog])
    window = VPianoWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
