"""Global QSettings factory matching Drumstick::Widgets."""

from __future__ import annotations

from PyQt6.QtCore import QSettings


class SettingsFactory:
    """Create one shared QSettings object, optionally backed by an INI file."""

    _file_name = ""

    def __init__(self) -> None:
        self._settings: QSettings | None = None

    @classmethod
    def set_file_name(cls, name: str) -> None:
        cls._file_name = str(name or "")
        if cls._file_name:
            QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        else:
            QSettings.setDefaultFormat(QSettings.Format.NativeFormat)

    @classmethod
    def setFileName(cls, name: str) -> None:
        cls.set_file_name(name)

    @classmethod
    def file_name(cls) -> str:
        return cls._file_name

    @classmethod
    def fileName(cls) -> str:
        return cls.file_name()

    @classmethod
    def format(cls) -> QSettings.Format:
        return QSettings.defaultFormat()

    def get_qsettings(self) -> QSettings:
        if self._settings is None:
            if not self._file_name or QSettings.defaultFormat() == QSettings.Format.NativeFormat:
                self._settings = QSettings()
            else:
                self._settings = QSettings(self._file_name, QSettings.Format.IniFormat)
            if hasattr(self._settings, "setAtomicSyncRequired"):
                self._settings.setAtomicSyncRequired(True)
        return self._settings

    def getQSettings(self) -> QSettings:
        return self.get_qsettings()

    @property
    def settings(self) -> QSettings:
        return self.get_qsettings()
