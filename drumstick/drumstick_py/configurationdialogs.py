"""Configuration dialogs for Drumstick RT drivers (Python/PyQt6 port)."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt, QSettings
from PyQt6.QtNetwork import QNetworkInterface
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .settingsfactory import SettingsFactory


def _settings() -> QSettings:
    return SettingsFactory().get_qsettings()


def _dialog_buttons(dialog: QDialog) -> QDialogButtonBox:
    buttons = QDialogButtonBox(
        QDialogButtonBox.StandardButton.Ok
        | QDialogButtonBox.StandardButton.Cancel
        | QDialogButtonBox.StandardButton.RestoreDefaults,
        dialog,
    )
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    restore = buttons.button(QDialogButtonBox.StandardButton.RestoreDefaults)
    if restore is not None:
        restore.clicked.connect(dialog.restoreDefaults)
    return buttons


class FluidSettingsDialog(QDialog):
    QSTR_PREFERENCES = "FluidSynth"
    QSTR_INSTRUMENTSDEFINITION = "InstrumentsDefinition"
    QSTR_DATADIR = "soundfonts"
    QSTR_DATADIR2 = "sounds/sf2"
    QSTR_AUDIODRIVER = "AudioDriver"
    QSTR_PERIODSIZE = "PeriodSize"
    QSTR_PERIODS = "Periods"
    QSTR_SAMPLERATE = "SampleRate"
    QSTR_CHORUS = "Chorus"
    QSTR_REVERB = "Reverb"
    QSTR_GAIN = "Gain"
    QSTR_POLYPHONY = "Polyphony"
    QSTR_BUFFERTIME = "BufferTime"
    QSTR_PULSEAUDIO = "pulseaudio"
    QSTR_CHORUS_DEPTH = "chorus_depth"
    QSTR_CHORUS_LEVEL = "chorus_level"
    QSTR_CHORUS_NR = "chorus_nr"
    QSTR_CHORUS_SPEED = "chorus_speed"
    QSTR_REVERB_DAMP = "reverb_damp"
    QSTR_REVERB_LEVEL = "reverb_level"
    QSTR_REVERB_SIZE = "reverb_size"
    QSTR_REVERB_WIDTH = "reverb_width"

    DEFAULT_BUFFERTIME = 50
    DEFAULT_PERIODSIZE = 512
    DEFAULT_PERIODS = 8
    DEFAULT_SAMPLERATE = 44100.0
    DEFAULT_CHORUS = 1
    DEFAULT_REVERB = 1
    DEFAULT_GAIN = 1.0
    DEFAULT_POLYPHONY = 256
    DEFAULT_CHORUS_DEPTH = 4.25
    DEFAULT_CHORUS_LEVEL = 0.60
    DEFAULT_CHORUS_NR = 3
    DEFAULT_CHORUS_SPEED = 0.20
    DEFAULT_REVERB_DAMP = 0.30
    DEFAULT_REVERB_LEVEL = 0.70
    DEFAULT_REVERB_SIZE = 0.50
    DEFAULT_REVERB_WIDTH = 0.80
    CHORUS_REVERB_VALUE_SCALE = 100.0

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("FluidSynth Driver Settings"))
        self.audioDriver = QComboBox(self)
        self.audioDriver.addItems(["pulseaudio", "pipewire", "alsa", "jack", "dummy"])
        self.soundFont = QLineEdit(self)
        self.btnFile = QToolButton(self)
        self.btnFile.setText("...")
        self.btnFile.clicked.connect(self.showFileDialog)
        soundfont_row = QHBoxLayout()
        soundfont_row.addWidget(self.soundFont, 1)
        soundfont_row.addWidget(self.btnFile)
        self.gain = QDoubleSpinBox(self)
        self.gain.setRange(0.0, 10.0)
        self.gain.setDecimals(2)
        self.gain.setSingleStep(0.1)
        self.polyphony = QSpinBox(self)
        self.polyphony.setRange(16, 1024)
        self.sampleRate = QComboBox(self)
        self.sampleRate.setEditable(True)
        self.sampleRate.addItems(["8000", "11025", "16000", "22050", "24000", "32000", "40000", "44100", "48000", "56000", "64000", "72000", "80000", "88000", "96000"])
        self.periodSize = QSpinBox(self)
        self.periodSize.setRange(16, 8192)
        self.periods = QSpinBox(self)
        self.periods.setRange(1, 64)
        self.bufferTime = QSpinBox(self)
        self.bufferTime.setRange(0, 5000)
        self.chorus = QCheckBox(self.tr("Enable chorus"), self)
        self.reverb = QCheckBox(self.tr("Enable reverb"), self)
        self.chorus_depth = QSpinBox(self)
        self.chorus_level = QSpinBox(self)
        self.chorus_nr = QSpinBox(self)
        self.chorus_speed = QSpinBox(self)
        self.reverb_damp = QSpinBox(self)
        self.reverb_level = QSpinBox(self)
        self.reverb_size = QSpinBox(self)
        self.reverb_width = QSpinBox(self)
        for spin in (
            self.chorus_depth, self.chorus_level, self.chorus_speed,
            self.reverb_damp, self.reverb_level, self.reverb_size, self.reverb_width,
        ):
            spin.setRange(0, 1000)
        self.chorus_nr.setRange(0, 10)
        self.lblVersion = QLabel(self)
        self.lblStatus = QLabel(self)

        form = QFormLayout()
        form.addRow(self.tr("Audio Driver:"), self.audioDriver)
        form.addRow(self.tr("Sound Font:"), soundfont_row)
        form.addRow(self.tr("Gain:"), self.gain)
        form.addRow(self.tr("Polyphony:"), self.polyphony)
        form.addRow(self.tr("Sample Rate:"), self.sampleRate)
        form.addRow(self.tr("Period Size:"), self.periodSize)
        form.addRow(self.tr("# of Periods:"), self.periods)
        form.addRow(self.tr("Buffer Time:"), self.bufferTime)
        form.addRow(self.chorus, self.chorus_depth)
        form.addRow(self.tr("Chorus level:"), self.chorus_level)
        form.addRow(self.tr("Chorus voices:"), self.chorus_nr)
        form.addRow(self.tr("Chorus speed:"), self.chorus_speed)
        form.addRow(self.reverb, self.reverb_damp)
        form.addRow(self.tr("Reverb level:"), self.reverb_level)
        form.addRow(self.tr("Reverb size:"), self.reverb_size)
        form.addRow(self.tr("Reverb width:"), self.reverb_width)
        form.addRow(self.tr("FluidSynth Version:"), self.lblVersion)
        form.addRow(self.tr("Initialization Status:"), self.lblStatus)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(_dialog_buttons(self))
        self.readSettings()

    def readSettings(self) -> None:
        settings = _settings()
        settings.beginGroup(self.QSTR_PREFERENCES)
        self.audioDriver.setCurrentText(str(settings.value(self.QSTR_AUDIODRIVER, self.QSTR_PULSEAUDIO)))
        self.bufferTime.setValue(int(settings.value(self.QSTR_BUFFERTIME, self.DEFAULT_BUFFERTIME)))
        self.periodSize.setValue(int(settings.value(self.QSTR_PERIODSIZE, self.DEFAULT_PERIODSIZE)))
        self.periods.setValue(int(settings.value(self.QSTR_PERIODS, self.DEFAULT_PERIODS)))
        self.sampleRate.setCurrentText(str(settings.value(self.QSTR_SAMPLERATE, self.DEFAULT_SAMPLERATE)))
        self.gain.setValue(float(settings.value(self.QSTR_GAIN, self.DEFAULT_GAIN)))
        self.polyphony.setValue(int(settings.value(self.QSTR_POLYPHONY, self.DEFAULT_POLYPHONY)))
        self.soundFont.setText(str(settings.value(self.QSTR_INSTRUMENTSDEFINITION, "")))
        self.chorus_depth.setValue(round(float(settings.value(self.QSTR_CHORUS_DEPTH, self.DEFAULT_CHORUS_DEPTH)) * 100))
        self.chorus_level.setValue(round(float(settings.value(self.QSTR_CHORUS_LEVEL, self.DEFAULT_CHORUS_LEVEL)) * 100))
        self.chorus_nr.setValue(int(settings.value(self.QSTR_CHORUS_NR, self.DEFAULT_CHORUS_NR)))
        self.chorus_speed.setValue(round(float(settings.value(self.QSTR_CHORUS_SPEED, self.DEFAULT_CHORUS_SPEED)) * 100))
        self.reverb_damp.setValue(round(float(settings.value(self.QSTR_REVERB_DAMP, self.DEFAULT_REVERB_DAMP)) * 100))
        self.reverb_level.setValue(round(float(settings.value(self.QSTR_REVERB_LEVEL, self.DEFAULT_REVERB_LEVEL)) * 100))
        self.reverb_size.setValue(round(float(settings.value(self.QSTR_REVERB_SIZE, self.DEFAULT_REVERB_SIZE)) * 100))
        self.reverb_width.setValue(round(float(settings.value(self.QSTR_REVERB_WIDTH, self.DEFAULT_REVERB_WIDTH)) * 100))
        self.chorus.setChecked(bool(settings.value(self.QSTR_CHORUS, self.DEFAULT_CHORUS)))
        self.reverb.setChecked(bool(settings.value(self.QSTR_REVERB, self.DEFAULT_REVERB)))
        settings.endGroup()

    def writeSettings(self) -> None:
        settings = _settings()
        settings.beginGroup(self.QSTR_PREFERENCES)
        settings.setValue(self.QSTR_INSTRUMENTSDEFINITION, self.soundFont.text())
        settings.setValue(self.QSTR_AUDIODRIVER, self.audioDriver.currentText())
        settings.setValue(self.QSTR_BUFFERTIME, self.bufferTime.value())
        settings.setValue(self.QSTR_PERIODSIZE, self.periodSize.value())
        settings.setValue(self.QSTR_PERIODS, self.periods.value())
        settings.setValue(self.QSTR_SAMPLERATE, self.sampleRate.currentText())
        settings.setValue(self.QSTR_CHORUS, int(self.chorus.isChecked()))
        settings.setValue(self.QSTR_REVERB, int(self.reverb.isChecked()))
        settings.setValue(self.QSTR_GAIN, self.gain.value())
        settings.setValue(self.QSTR_POLYPHONY, self.polyphony.value())
        settings.setValue(self.QSTR_CHORUS_DEPTH, self.chorus_depth.value() / self.CHORUS_REVERB_VALUE_SCALE)
        settings.setValue(self.QSTR_CHORUS_LEVEL, self.chorus_level.value() / self.CHORUS_REVERB_VALUE_SCALE)
        settings.setValue(self.QSTR_CHORUS_NR, self.chorus_nr.value())
        settings.setValue(self.QSTR_CHORUS_SPEED, self.chorus_speed.value() / self.CHORUS_REVERB_VALUE_SCALE)
        settings.setValue(self.QSTR_REVERB_DAMP, self.reverb_damp.value() / self.CHORUS_REVERB_VALUE_SCALE)
        settings.setValue(self.QSTR_REVERB_LEVEL, self.reverb_level.value() / self.CHORUS_REVERB_VALUE_SCALE)
        settings.setValue(self.QSTR_REVERB_SIZE, self.reverb_size.value() / self.CHORUS_REVERB_VALUE_SCALE)
        settings.setValue(self.QSTR_REVERB_WIDTH, self.reverb_width.value() / self.CHORUS_REVERB_VALUE_SCALE)
        settings.endGroup()
        settings.sync()

    def restoreDefaults(self) -> None:
        self.audioDriver.setCurrentText(self.QSTR_PULSEAUDIO)
        self.bufferTime.setValue(self.DEFAULT_BUFFERTIME)
        self.periodSize.setValue(self.DEFAULT_PERIODSIZE)
        self.periods.setValue(self.DEFAULT_PERIODS)
        self.sampleRate.setCurrentText(str(self.DEFAULT_SAMPLERATE))
        self.gain.setValue(self.DEFAULT_GAIN)
        self.polyphony.setValue(self.DEFAULT_POLYPHONY)
        self.chorus.setChecked(bool(self.DEFAULT_CHORUS))
        self.reverb.setChecked(bool(self.DEFAULT_REVERB))
        self.chorus_depth.setValue(round(self.DEFAULT_CHORUS_DEPTH * 100))
        self.chorus_level.setValue(round(self.DEFAULT_CHORUS_LEVEL * 100))
        self.chorus_nr.setValue(self.DEFAULT_CHORUS_NR)
        self.chorus_speed.setValue(round(self.DEFAULT_CHORUS_SPEED * 100))
        self.reverb_damp.setValue(round(self.DEFAULT_REVERB_DAMP * 100))
        self.reverb_level.setValue(round(self.DEFAULT_REVERB_LEVEL * 100))
        self.reverb_size.setValue(round(self.DEFAULT_REVERB_SIZE * 100))
        self.reverb_width.setValue(round(self.DEFAULT_REVERB_WIDTH * 100))

    def changeSoundFont(self, file_name: str) -> None:
        self.soundFont.setText(str(file_name))

    def showFileDialog(self) -> None:
        file_name, _ = QFileDialog.getOpenFileName(self, self.tr("Select SoundFont"), "", self.tr("SoundFonts (*.sf2 *.sf3);;All files (*)"))
        if file_name:
            self.changeSoundFont(file_name)

    def setWidgetTip(self, widget: QWidget, tip: str) -> None:
        widget.setToolTip(tip)

    def accept(self) -> None:
        self.writeSettings()
        super().accept()

    def showEvent(self, event: object) -> None:
        self.readSettings()
        super().showEvent(event)  # type: ignore[arg-type]


class SonivoxSettingsDialog(QDialog):
    QSTR_PREFERENCES = "SonivoxEAS"
    QSTR_BUFFERTIME = "BufferTime"
    QSTR_REVERBTYPE = "ReverbType"
    QSTR_REVERBAMT = "ReverbAmt"
    QSTR_CHORUSTYPE = "ChorusType"
    QSTR_CHORUSAMT = "ChorusAmt"
    QSTR_SOUNDFONT = "InstrumentsDefinition"
    QSTR_DATADIR = "soundfonts"
    QSTR_DATADIR2 = "sounds/sf2"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("Sonivox EAS Synth"))
        self.soundfont_dls = QLineEdit(self)
        self.btn_soundfont = QToolButton(self)
        self.btn_soundfont.setText("...")
        self.btn_soundfont.clicked.connect(self.showFileDialog)
        soundfont_row = QHBoxLayout()
        soundfont_row.addWidget(self.soundfont_dls, 1)
        soundfont_row.addWidget(self.btn_soundfont)
        self.spnTime = QSpinBox(self)
        self.spnTime.setRange(10, 200)
        self.spnTime.setSuffix(" ms")
        self.dial_Reverb = QSpinBox(self)
        self.dial_Reverb.setRange(0, 32765)
        self.combo_Reverb = QComboBox(self)
        for label, value in (("Large Hall", 0), ("Hall", 1), ("Chamber", 2), ("Room", 3), ("None", -1)):
            self.combo_Reverb.addItem(self.tr(label), value)
        self.dial_Chorus = QSpinBox(self)
        self.dial_Chorus.setRange(0, 32765)
        self.combo_Chorus = QComboBox(self)
        for label, value in (("Preset 1", 0), ("Preset 2", 1), ("Preset 3", 2), ("Preset 4", 3), ("None", -1)):
            self.combo_Chorus.addItem(self.tr(label), value)
        self.lblStatusText = QLabel(self)
        form = QFormLayout()
        form.addRow(self.tr("SoundFont:"), soundfont_row)
        form.addRow(self.tr("Buffer Time:"), self.spnTime)
        form.addRow(self.tr("Reverb type:"), self.combo_Reverb)
        form.addRow(self.tr("Reverb amount:"), self.dial_Reverb)
        form.addRow(self.tr("Chorus type:"), self.combo_Chorus)
        form.addRow(self.tr("Chorus amount:"), self.dial_Chorus)
        form.addRow(self.tr("Init. Status:"), self.lblStatusText)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(_dialog_buttons(self))
        self.readSettings()

    def readSettings(self) -> None:
        settings = _settings()
        settings.beginGroup(self.QSTR_PREFERENCES)
        self.spnTime.setValue(int(settings.value(self.QSTR_BUFFERTIME, 30)))
        self._select_data(self.combo_Reverb, int(settings.value(self.QSTR_REVERBTYPE, 1)))
        self.dial_Reverb.setValue(int(settings.value(self.QSTR_REVERBAMT, 25800)))
        self._select_data(self.combo_Chorus, int(settings.value(self.QSTR_CHORUSTYPE, -1)))
        self.dial_Chorus.setValue(int(settings.value(self.QSTR_CHORUSAMT, 0)))
        self.soundfont_dls.setText(str(settings.value(self.QSTR_SOUNDFONT, "")))
        settings.endGroup()

    @staticmethod
    def _select_data(combo: QComboBox, value: int) -> None:
        index = combo.findData(value)
        combo.setCurrentIndex(max(0, index))

    def writeSettings(self) -> None:
        settings = _settings()
        settings.beginGroup(self.QSTR_PREFERENCES)
        settings.setValue(self.QSTR_BUFFERTIME, self.spnTime.value())
        settings.setValue(self.QSTR_REVERBTYPE, self.combo_Reverb.currentData())
        settings.setValue(self.QSTR_CHORUSTYPE, self.combo_Chorus.currentData())
        settings.setValue(self.QSTR_REVERBAMT, self.dial_Reverb.value())
        settings.setValue(self.QSTR_CHORUSAMT, self.dial_Chorus.value())
        settings.setValue(self.QSTR_SOUNDFONT, self.soundfont_dls.text())
        settings.endGroup()
        settings.sync()

    def restoreDefaults(self) -> None:
        self.spnTime.setValue(30)
        self._select_data(self.combo_Reverb, 1)
        self.dial_Reverb.setValue(25800)
        self._select_data(self.combo_Chorus, -1)
        self.dial_Chorus.setValue(0)
        self.soundfont_dls.clear()

    def changeSoundFont(self, file_name: str) -> None:
        self.soundfont_dls.setText(str(file_name))

    def showFileDialog(self) -> None:
        file_name, _ = QFileDialog.getOpenFileName(self, self.tr("Select SoundFont"), "", self.tr("SoundFonts (*.sf2 *.sf3 *.dls);;All files (*)"))
        if file_name:
            self.changeSoundFont(file_name)

    def accept(self) -> None:
        self.writeSettings()
        super().accept()

    def showEvent(self, event: object) -> None:
        self.readSettings()
        super().showEvent(event)  # type: ignore[arg-type]


class NetworkSettingsDialog(QDialog):
    QSTR_ADDRESS_IPV4 = "225.0.0.37"
    QSTR_ADDRESS_IPV6 = "ff12::37"

    def __init__(self, for_input: bool, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.input = bool(for_input)
        self.setWindowTitle(self.tr("Network MIDI Settings"))
        self.txtAddress = QLineEdit(self)
        self.checkIPv6 = QCheckBox(self.tr("IPv6 multicast"), self)
        self.checkIPv6.toggled.connect(self.toggledIPv6)
        self.comboInterface = QComboBox(self)
        self.lblStatusText = QLabel(self)
        form = QFormLayout()
        form.addRow(self.tr("Multicast address:"), self.txtAddress)
        form.addRow("", self.checkIPv6)
        form.addRow(self.tr("Interface:"), self.comboInterface)
        form.addRow(self.tr("Status:"), self.lblStatusText)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(_dialog_buttons(self))
        self.readSettings()

    def _populate_interfaces(self) -> None:
        current = self.comboInterface.currentData()
        self.comboInterface.clear()
        self.comboInterface.addItem(self.tr("Any"), "")
        for iface in QNetworkInterface.allInterfaces():
            flags = iface.flags()
            if (
                iface.isValid()
                and flags & QNetworkInterface.InterfaceFlag.CanMulticast
                and flags & QNetworkInterface.InterfaceFlag.IsUp
                and flags & QNetworkInterface.InterfaceFlag.IsRunning
                and not flags & QNetworkInterface.InterfaceFlag.IsLoopBack
            ):
                self.comboInterface.addItem(iface.humanReadableName(), iface.name())
        if current is not None:
            index = self.comboInterface.findData(current)
            self.comboInterface.setCurrentIndex(max(0, index))

    def readSettings(self) -> None:
        settings = _settings()
        settings.beginGroup("Network")
        ipv6 = bool(settings.value("ipv6", False))
        address = str(settings.value("address", self.QSTR_ADDRESS_IPV6 if ipv6 else self.QSTR_ADDRESS_IPV4))
        interface = str(settings.value("interface", ""))
        settings.endGroup()
        self.checkIPv6.setChecked(ipv6)
        self.txtAddress.setText(address)
        self._populate_interfaces()
        index = self.comboInterface.findData(interface)
        self.comboInterface.setCurrentIndex(max(0, index))
        self.lblStatusText.setText("")

    def writeSettings(self) -> None:
        settings = _settings()
        settings.beginGroup("Network")
        settings.setValue("address", self.txtAddress.text())
        settings.setValue("interface", self.comboInterface.currentData() or "")
        settings.setValue("ipv6", self.checkIPv6.isChecked())
        settings.endGroup()
        settings.sync()

    def restoreDefaults(self) -> None:
        self.checkIPv6.setChecked(False)
        self.txtAddress.setText(self.QSTR_ADDRESS_IPV4)
        self.comboInterface.setCurrentIndex(0)

    def toggledIPv6(self, checked: bool) -> None:
        self.txtAddress.setText(self.QSTR_ADDRESS_IPV6 if checked else self.QSTR_ADDRESS_IPV4)

    def accept(self) -> None:
        self.writeSettings()
        super().accept()

    def showEvent(self, event: object) -> None:
        self.readSettings()
        super().showEvent(event)  # type: ignore[arg-type]


class MacSynthSettingsDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(self.tr("DLS Synth Settings"))
        self.soundfont_dls = QLineEdit(self)
        self.btn_soundfont = QToolButton(self)
        self.btn_soundfont.setText("...")
        self.btn_soundfont.clicked.connect(self.showFileDialog)
        self.reverb_dls = QCheckBox(self.tr("Enable reverb"), self)
        self.default_dls = QCheckBox(self.tr("Use the system DLS sound set"), self)
        form = QFormLayout()
        form.addRow(self.tr("SoundFont:"), self.soundfont_dls)
        form.addRow("", self.reverb_dls)
        form.addRow("", self.default_dls)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(_dialog_buttons(self))
        self.readSettings()

    def readSettings(self) -> None:
        settings = _settings()
        self.reverb_dls.setChecked(bool(settings.value("reverb_dls", True)))
        self.default_dls.setChecked(bool(settings.value("default_dls", True)))
        self.soundfont_dls.setText(str(settings.value("soundfont_dls", "")))

    def writeSettings(self) -> None:
        settings = _settings()
        settings.setValue("reverb_dls", self.reverb_dls.isChecked())
        settings.setValue("default_dls", self.default_dls.isChecked())
        settings.setValue("soundfont_dls", self.soundfont_dls.text())
        settings.sync()

    def restoreDefaults(self) -> None:
        self.reverb_dls.setChecked(True)
        self.default_dls.setChecked(True)
        self.soundfont_dls.clear()

    def changeSoundFont(self, file_name: str) -> None:
        self.soundfont_dls.setText(str(file_name))

    def showFileDialog(self) -> None:
        file_name, _ = QFileDialog.getOpenFileName(self, self.tr("Select DLS SoundFont"), "", self.tr("DLS files (*.dls);;All files (*)"))
        if file_name:
            self.changeSoundFont(file_name)

    def accept(self) -> None:
        self.writeSettings()
        super().accept()

    def showEvent(self, event: object) -> None:
        self.readSettings()
        super().showEvent(event)  # type: ignore[arg-type]


_INPUT_CONFIGURABLE = {"network"}
_OUTPUT_CONFIGURABLE = {"network", "sonivox", "sonivoxeas", "fluidsynth", "dls synth", "macsynth"}


def inputDriverIsConfigurable(driver: str) -> bool:
    return driver.casefold() in _INPUT_CONFIGURABLE


def outputDriverIsConfigurable(driver: str) -> bool:
    return driver.casefold() in _OUTPUT_CONFIGURABLE


def configureInputDriver(driver: str, parent: QWidget | None = None) -> bool:
    if not inputDriverIsConfigurable(driver):
        return False
    return NetworkSettingsDialog(True, parent).exec() == int(QDialog.DialogCode.Accepted)


def configureOutputDriver(driver: str, parent: QWidget | None = None) -> bool:
    key = driver.casefold()
    if key == "network":
        dialog = NetworkSettingsDialog(False, parent)
    elif key in {"sonivox", "sonivoxeas"}:
        dialog = SonivoxSettingsDialog(parent)
    elif key == "fluidsynth":
        dialog = FluidSettingsDialog(parent)
    elif key in {"dls synth", "macsynth"}:
        dialog = MacSynthSettingsDialog(parent)
    else:
        return False
    return dialog.exec() == int(QDialog.DialogCode.Accepted)


def changeSoundFont(driver: str, file_name: str, parent: QWidget | None = None) -> None:
    del parent
    settings = _settings()
    key = driver.casefold()
    if key in {"fluidsynth", "sonivox", "sonivoxeas", "dls synth", "macsynth"}:
        group = "FluidSynth" if key == "fluidsynth" else "SonivoxEAS" if key in {"sonivox", "sonivoxeas"} else None
        if group:
            settings.beginGroup(group)
            settings.setValue("InstrumentsDefinition", str(file_name))
            settings.endGroup()
        else:
            settings.setValue("soundfont_dls", str(file_name))
        settings.sync()


def libraryVersion() -> str:
    return "2.11.0"


def input_driver_is_configurable(driver: str) -> bool:
    return inputDriverIsConfigurable(driver)


def output_driver_is_configurable(driver: str) -> bool:
    return outputDriverIsConfigurable(driver)


def configure_input_driver(driver: str, parent: QWidget | None = None) -> bool:
    return configureInputDriver(driver, parent)


def configure_output_driver(driver: str, parent: QWidget | None = None) -> bool:
    return configureOutputDriver(driver, parent)


def change_sound_font(driver: str, file_name: str, parent: QWidget | None = None) -> None:
    changeSoundFont(driver, file_name, parent)


def library_version() -> str:
    return libraryVersion()
