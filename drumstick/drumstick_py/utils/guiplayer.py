"""Drumstick GUI Player using the original C++ .ui layout and PyQt6 player core."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from PyQt6.QtCore import QEvent, QSettings
from PyQt6.QtGui import QCloseEvent, QDragEnterEvent, QDropEvent
from PyQt6.QtWidgets import QApplication, QFileDialog, QInputDialog, QMainWindow, QMessageBox

from ..file import MidiFileError
from ..rt import AlsaSequencerOutput, BackendManager, MidiOutputError
from .about import AboutDialog
from .ui import guiplayer_ui, playerabout_ui


class GuiPlayerWindow(QMainWindow):
    def __init__(self, port: str | None = None, backend: BackendManager | None = None) -> None:
        super().__init__()
        self.ui = guiplayer_ui.Ui_GUIPlayerClass()
        self.ui.setupUi(self)
        self.manager = backend or BackendManager(self)
        self._custom_backend = backend is not None
        self._output: object | None = None
        self._connection = port or ""
        self._last_directory = ""
        self._initial_tempo = 500_000
        try:
            from dmidiplayer_py.player import SequencePlayer
        except ImportError as exc:  # pragma: no cover - packaging guard
            raise RuntimeError("guiplayer requires the dmidiplayer package") from exc
        self._make_output(port)
        self.player = SequencePlayer(self._output, self)
        self.player.started.connect(self._playback_started)
        self.player.stopped.connect(self._playback_stopped)
        self.player.finished.connect(self._finished)
        self._connect_actions()
        self._read_settings()
        self.setAcceptDrops(True)
        self._update_actions()
        self._update_time(0, 0)

    def _make_output(self, port: str | None) -> None:
        if self._output is not None and hasattr(self._output, "close"):
            self._output.close()
        try:
            if port:
                output = AlsaSequencerOutput("drumstick-guiplayer")
                output.connect_to(port)
                self._output = output
                return
            if not self._custom_backend:
                try:
                    self._output = AlsaSequencerOutput("drumstick-guiplayer")
                    return
                except MidiOutputError:
                    pass
            for driver in self.manager.output_drivers():
                try:
                    self._output = self.manager.create_output(driver)
                    if self._output is not None:
                        return
                except MidiOutputError:
                    continue
            self._output = self.manager.create_output("dummy")
        except MidiOutputError:
            raise

    def _connect_actions(self) -> None:
        ui = self.ui
        ui.actionOpen.triggered.connect(self.open)
        ui.actionQuit.triggered.connect(self.close)
        ui.actionPlay.triggered.connect(self.play)
        ui.actionPause.toggled.connect(self._pause_toggled)
        ui.actionStop.triggered.connect(self.stop)
        ui.actionAbout.triggered.connect(self.about)
        ui.actionAboutQt.triggered.connect(QApplication.aboutQt)
        ui.actionMIDISetup.triggered.connect(self.setup)
        ui.sliderTempo.valueChanged.connect(self._tempo_slider)
        ui.btnTempo.clicked.connect(lambda: ui.sliderTempo.setValue(100))
        ui.volumeSlider.valueChanged.connect(self._volume_slider)
        ui.btnVolume.clicked.connect(lambda: ui.volumeSlider.setValue(100))
        ui.spinPitch.valueChanged.connect(self._pitch_shift)

    def _read_settings(self) -> None:
        settings = QSettings()
        settings.beginGroup("Window")
        geometry = settings.value("Geometry")
        state = settings.value("State")
        settings.endGroup()
        if geometry:
            self.restoreGeometry(geometry)
        if state:
            self.restoreState(state)
        settings.beginGroup("Preferences")
        self._last_directory = str(settings.value("LastDirectory", ""))
        connection = str(settings.value("MIDIConnection", ""))
        settings.endGroup()
        if connection and connection != self._connection:
            try:
                self._make_output(connection)
                self.player.output = self._output
                self._connection = connection
            except MidiOutputError:
                pass

    def _write_settings(self) -> None:
        settings = QSettings()
        settings.beginGroup("Window")
        settings.setValue("Geometry", self.saveGeometry())
        settings.setValue("State", self.saveState())
        settings.endGroup()
        settings.beginGroup("Preferences")
        settings.setValue("LastDirectory", self._last_directory)
        settings.setValue("MIDIConnection", self._connection)
        settings.endGroup()

    def _update_actions(self, state: str | None = None) -> None:
        has_song = self.player.sequence.midi is not None
        if state is None:
            state = "stopped" if has_song else "empty"
        if state == "playing":
            self.ui.actionPlay.setEnabled(False)
            self.ui.actionPause.setEnabled(True)
            self.ui.actionStop.setEnabled(True)
        elif state == "paused":
            self.ui.actionPlay.setEnabled(False)
            self.ui.actionPause.setEnabled(True)
            self.ui.actionStop.setEnabled(True)
        elif state == "stopped":
            self.ui.actionPause.setChecked(False)
            self.ui.actionPause.setEnabled(False)
            self.ui.actionStop.setEnabled(False)
            self.ui.actionPlay.setEnabled(True)
        else:
            self.ui.actionPlay.setEnabled(False)
            self.ui.actionPause.setEnabled(False)
            self.ui.actionStop.setEnabled(False)
        self.ui.actionPlay.setEnabled(has_song and state != "playing" and state != "paused")
        self.ui.actionPause.setEnabled(has_song and state in {"playing", "paused"})
        self.ui.actionStop.setEnabled(has_song and state in {"playing", "paused"})
        self.ui.actionPause.blockSignals(True)
        self.ui.actionPause.setChecked(state == "paused")
        self.ui.actionPause.blockSignals(False)

    def _playback_started(self) -> None:
        self._update_actions("playing")
        self.ui.myStatusBar.showMessage("Playing")

    def _playback_stopped(self) -> None:
        self._update_actions("paused" if self.player._paused else "stopped")
        self.ui.myStatusBar.showMessage("Paused" if self.player._paused else "Stopped")

    def _finished(self) -> None:
        self._update_actions("stopped")
        self.ui.myStatusBar.showMessage("End of sequence")

    @staticmethod
    def _format_time(microseconds: int) -> str:
        milliseconds = microseconds // 1000
        seconds = milliseconds // 1000
        return f"{seconds // 60:02d}:{seconds % 60:02d}:{(milliseconds % 1000) // 10:02d}"

    def _update_time(self, ticks: int, total: int) -> None:
        midi = self.player.sequence.midi
        microseconds = 0 if midi is None else midi.tick_to_microseconds(ticks)
        self.ui.lblTime.setText(self._format_time(microseconds))
        self.ui.progressBar.setMaximum(max(1, total))
        self.ui.progressBar.setValue(min(max(0, ticks), max(0, total)))

    def _position_changed(self, tick: int, total: int) -> None:
        self._update_time(tick, total)
        midi = self.player.sequence.midi
        if midi is not None:
            self.ui.lblOther.setText(f"{midi.bpm_at_tick(tick):.2f} bpm")

    def _tempo_slider(self, value: int) -> None:
        factor = (value * value + 100.0 * value + 20000.0) / 40000.0
        self.player.set_tempo_percent(round(factor * 100))
        tip = f"{factor * 100.0:.0f} %"
        self.ui.sliderTempo.setToolTip(tip)
        if self.player.sequence.midi is not None:
            self.ui.lblOther.setText(f"{self.player.sequence.midi.bpm_at_tick(self.player.position) * factor:.2f} bpm")

    def _volume_slider(self, value: int) -> None:
        tip = f"{value}%"
        self.ui.lblVolume.setText(tip)
        self.ui.volumeSlider.setToolTip(tip)
        self.player.set_volume_percent(value)

    def _pitch_shift(self, value: int) -> None:
        self.player.set_pitch_shift(value)

    def _pause_toggled(self, checked: bool) -> None:
        if self.player.sequence.midi is None:
            return
        if checked:
            self.player.pause()
        else:
            self.player.play()

    def play(self) -> None:
        if self.player.sequence.midi is None:
            return
        self.player.play()

    def pause(self) -> None:
        self.player.pause()

    def stop(self) -> None:
        self.player.stop()
        self._update_actions("stopped")
        self.ui.myStatusBar.showMessage("Stopped")

    def open(self) -> None:
        file_name, _ = QFileDialog.getOpenFileName(
            self,
            self.tr("Open MIDI File"),
            self._last_directory,
            "All files (*.kar *.mid *.midi *rmi *.wrk);;Karaoke files (*.kar);;MIDI Files (*.mid *.midi);;RIFF MIDI Files (*.rmi);;Cakewalk files (*.wrk)",
        )
        if file_name:
            self.open_file(file_name)

    def open_file(self, file_name: str) -> bool:
        path = Path(file_name)
        if not path.exists():
            return False
        self.stop()
        try:
            self.player.load_file(str(path))
        except (MidiFileError, OSError) as exc:
            QMessageBox.warning(self, self.tr("Drumstick ALSA MIDI Player"), str(exc))
            return False
        self.ui.lblName.setText(path.name)
        self._last_directory = str(path.parent)
        midi = self.player.sequence.midi
        self._initial_tempo = midi.tempo_at_tick(0) if midi is not None else 500_000
        self.ui.lblOther.setText(f"{midi.bpm_at_tick(0):.2f} bpm" if midi else "")
        self.ui.progressBar.setValue(0)
        self.ui.lblTime.setText("00:00:00")
        self._update_actions("stopped")
        return True

    def setup(self) -> None:
        items = [connection.name for connection in self.manager.connections("alsa")]
        item, accepted = QInputDialog.getItem(
            self, self.tr("Player subscription"), self.tr("Output port:"), items,
            max(0, items.index(self._connection)) if self._connection in items else 0, False,
        )
        if accepted and item:
            try:
                self.stop()
                old = self._output
                self._make_output(item)
                if old is not None and old is not self._output and hasattr(old, "close"):
                    old.close()
                self.player.output = self._output
                self._connection = item
            except MidiOutputError as exc:
                QMessageBox.warning(self, self.tr("MIDI output"), str(exc))

    def about(self) -> None:
        AboutDialog(playerabout_ui.Ui_AboutClass, self).exec()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        urls = event.mimeData().urls() if event.mimeData().hasUrls() else []
        if not urls:
            return
        file_name = urls[0].toLocalFile()
        if Path(file_name).suffix.casefold() in {".mid", ".midi", ".kar", ".rmi", ".wrk"}:
            self.stop()
            self.open_file(file_name)
            event.accept()
        else:
            QMessageBox.warning(
                self, self.tr("Drumstick ALSA MIDI Player"),
                self.tr("Dropped file {file} is not supported").format(file=file_name),
            )

    def closeEvent(self, event: QCloseEvent) -> None:
        self.stop()
        if hasattr(self._output, "close"):
            self._output.close()
        self._write_settings()
        super().closeEvent(event)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="drumstick-guiplayer", description="ALSA Sequencer based MIDI file player")
    parser.add_argument("-p", "--port", metavar="client:port", help="MIDI Out Connection.")
    parser.add_argument("file", nargs="?", help="Input SMF/KAR/RMI/WRK file name.")
    parser.add_argument("-v", "--version", action="version", version="%(prog)s 2.11.0")
    args = parser.parse_args(argv)
    QApplication.setOrganizationName("drumstick.sourceforge.net")
    QApplication.setApplicationName("drumstick-guiplayer")
    app = QApplication([parser.prog])
    try:
        window = GuiPlayerWindow(port=args.port)
    except (MidiOutputError, RuntimeError) as exc:
        QMessageBox.critical(None, "MIDI output", str(exc))
        return 1
    if args.file:
        if not Path(args.file).exists():
            sys.stderr.write(f"File not found: {args.file}\n")
        else:
            window.open_file(args.file)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
