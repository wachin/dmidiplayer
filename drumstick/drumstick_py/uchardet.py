"""Optional automatic text-encoding detection backed by uchardet.

The C++ dmidiplayer feeds all MIDI text metadata into ``uchardet`` and uses
the detected charset for track names, metadata, lyrics and other text.  This
module provides the same capability without requiring a Python extension:

* the system ``libuchardet`` is used through :mod:`ctypes` when available;
* if the library is unavailable, the ``uchardet`` command is used as a
  fallback;
* if neither is available, detection returns ``None`` and callers keep their
  existing UTF-8/Latin-1 fallback.

The public :class:`CharsetDetector` class mirrors the incremental
``uchardet_new`` / ``uchardet_handle_data`` / ``uchardet_data_end`` /
``uchardet_get_charset`` workflow of the C++ library.
"""

from __future__ import annotations

import codecs
import ctypes
import ctypes.util
import os
import subprocess
from typing import Optional

__all__ = [
    "CharsetDetector",
    "detect_charset",
    "detect_text_encoding",
    "normalize_encoding",
    "uchardet_available",
]


# uchardet reports a few names that Python's codec registry knows under
# another spelling.  This mirrors QWrk/Sequence's extra MIB aliases.
_ENCODING_ALIASES = {
    "UHC": "cp949",
    "ISO-8859-11": "iso8859_11",
    "VISCII": "viscii",
    "IBM852": "cp852",
    "IBM855": "cp855",
    "ISO-2022-CN": "iso2022_cn",
    "ISO-2022-KR": "iso2022_kr",
    "HZ-GB-2312": "hz",
    "UCS-2": "utf-16-le",
    "UTF-16": "utf-16",
    "UTF-16LE": "utf-16-le",
    "UTF-16BE": "utf-16-be",
    "X-MAC-CE": "mac_latin2",
    "X-MAC-CYRILLIC": "mac_cyrillic",
    "MAC-CYRILLIC": "mac_cyrillic",
    "MACINTOSH": "mac_roman",
    "ASCII": "ascii",
}


class _UCharDetLibrary:
    """Small ctypes wrapper around the stable libuchardet C API."""

    def __init__(self) -> None:
        self.lib = self._load()
        self.lib.uchardet_new.restype = ctypes.c_void_p
        self.lib.uchardet_new.argtypes = []
        self.lib.uchardet_reset.argtypes = [ctypes.c_void_p]
        self.lib.uchardet_reset.restype = None
        self.lib.uchardet_handle_data.argtypes = [
            ctypes.c_void_p,
            ctypes.c_char_p,
            ctypes.c_size_t,
        ]
        self.lib.uchardet_handle_data.restype = ctypes.c_int
        self.lib.uchardet_data_end.argtypes = [ctypes.c_void_p]
        self.lib.uchardet_data_end.restype = None
        self.lib.uchardet_get_charset.argtypes = [ctypes.c_void_p]
        self.lib.uchardet_get_charset.restype = ctypes.c_char_p
        self.lib.uchardet_delete.argtypes = [ctypes.c_void_p]
        self.lib.uchardet_delete.restype = None

    @staticmethod
    def _load():
        candidates: list[str] = []
        configured = os.environ.get("UCHARDET_LIBRARY")
        if configured:
            candidates.append(configured)
        discovered = ctypes.util.find_library("uchardet")
        if discovered:
            candidates.append(discovered)
        candidates.extend(
            [
                "libuchardet.so.0",
                "libuchardet.so",
                "libuchardet.dylib",
                "uchardet.dll",
                "libuchardet.dll",
                "uchardet",
            ]
        )
        seen: set[str] = set()
        for candidate in candidates:
            if candidate in seen:
                continue
            seen.add(candidate)
            try:
                return ctypes.CDLL(candidate)
            except OSError:
                continue
        raise OSError("libuchardet is not available")


_LIBRARY: _UCharDetLibrary | None | bool = False
_COMMAND_CHECKED = False
_COMMAND_PATH: str | None = None


def _library() -> _UCharDetLibrary | None:
    global _LIBRARY
    if _LIBRARY is False:
        try:
            _LIBRARY = _UCharDetLibrary()
        except OSError:
            _LIBRARY = None
    return _LIBRARY if _LIBRARY is not None else None


def _command() -> str | None:
    global _COMMAND_CHECKED, _COMMAND_PATH
    if not _COMMAND_CHECKED:
        _COMMAND_CHECKED = True
        candidate = os.environ.get("UCHARDET_COMMAND") or "uchardet"
        try:
            subprocess.run(
                [candidate, "--version"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
                timeout=5,
            )
            _COMMAND_PATH = candidate
        except (OSError, subprocess.SubprocessError):
            _COMMAND_PATH = None
    return _COMMAND_PATH


def uchardet_available() -> bool:
    """Return whether a usable uchardet library or command is installed."""
    return _library() is not None or _command() is not None


def normalize_encoding(charset: str | None) -> str | None:
    """Convert a uchardet charset name to a Python codec name.

    Returns ``None`` for an unknown/empty charset so callers can use their
    normal fallback decoding instead of silently choosing a wrong codec.
    """
    if not charset:
        return None
    name = charset.strip().strip("\r\n\x00")
    if not name:
        return None
    alias = _ENCODING_ALIASES.get(name.upper())
    if alias is None:
        # uchardet also reports spellings such as ISO-8859-1 and
        # WINDOWS-1252, which Python's codec lookup accepts directly.
        alias = name
    try:
        return codecs.lookup(alias).name
    except LookupError:
        return None


def _detect_with_library(library: _UCharDetLibrary, data: bytes) -> str | None:
    handle = library.lib.uchardet_new()
    if not handle:
        return None
    try:
        if data:
            library.lib.uchardet_handle_data(handle, data, len(data))
        library.lib.uchardet_data_end(handle)
        charset = library.lib.uchardet_get_charset(handle)
        if not charset:
            return None
        return charset.decode("ascii", errors="replace").strip() or None
    finally:
        library.lib.uchardet_delete(handle)


def _detect_with_command(command: str, data: bytes) -> str | None:
    try:
        result = subprocess.run(
            [command],
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    charset = result.stdout.decode("ascii", errors="replace").strip()
    return charset or None


def detect_charset(data: bytes) -> str | None:
    """Return uchardet's raw charset name for *data*, or ``None``.

    The system library is preferred because it is fast and has no subprocess
    dependency.  The command fallback keeps detection usable on systems where
    only the ``uchardet`` executable is installed.
    """
    if not data:
        return None
    library = _library()
    if library is not None:
        return _detect_with_library(library, data)
    command = _command()
    if command is not None:
        return _detect_with_command(command, data)
    return None


def detect_text_encoding(data: bytes) -> str | None:
    """Return a Python-normalized encoding for *data*, or ``None``."""
    return normalize_encoding(detect_charset(data))


class CharsetDetector:
    """Incremental uchardet detector.

    ``feed()`` may be called as metadata records are parsed; ``result()`` is
    called after the complete file has been read.  Asking for the result
    finalizes the detector, matching C++'s one-shot ``uchardet_data_end``.
    """

    def __init__(self) -> None:
        self._data = bytearray()

    def reset(self) -> None:
        self._data.clear()

    def feed(self, data: bytes) -> None:
        if data:
            self._data.extend(data)

    def result(self) -> str | None:
        if not self._data:
            return None
        return detect_charset(bytes(self._data))

    def encoding(self) -> str | None:
        return normalize_encoding(self.result())
