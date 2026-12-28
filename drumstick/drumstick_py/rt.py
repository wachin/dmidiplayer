"""Realtime MIDI abstractions for the Python port."""

from __future__ import annotations

import contextlib
import ctypes
import os
import re
from dataclasses import dataclass
from typing import Protocol

from PyQt6.QtCore import QObject, QTimer, pyqtSignal
from PyQt6.QtNetwork import QAbstractSocket, QHostAddress, QNetworkInterface, QUdpSocket

from .file import MidiEvent

try:
    import alsaaudio
except ImportError:
    alsaaudio = None

MIDI_STD_CHANNELS = 16

_FLUIDSYNTH_VERSION: tuple[int, int, int] | None = None
_FLUIDSYNTH_VERSION_PROBED = False


def fluidsynth_library_version() -> tuple[int, int, int] | None:
    """Return the installed FluidSynth version, if it can be queried.

    QSynth links against the system libfluidsynth.  The 2.4.4 release has a
    regression (#1508) which breaks XG drum-kit bank selection; 2.4.5 fixed
    it.  Callers use this version only to enable a compatibility translation,
    never to change normal MIDI playback.
    """
    global _FLUIDSYNTH_VERSION, _FLUIDSYNTH_VERSION_PROBED
    if _FLUIDSYNTH_VERSION_PROBED:
        return _FLUIDSYNTH_VERSION
    _FLUIDSYNTH_VERSION_PROBED = True
    for library_name in (
        "libfluidsynth.so.3",
        "libfluidsynth.so",
        "libfluidsynth.dylib",
        "fluidsynth.dll",
    ):
        try:
            library = ctypes.CDLL(library_name)
        except OSError:
            continue
        function = getattr(library, "fluid_version", None)
        if function is None:
            continue
        major = ctypes.c_int()
        minor = ctypes.c_int()
        revision = ctypes.c_int()
        function.argtypes = [
            ctypes.POINTER(ctypes.c_int),
            ctypes.POINTER(ctypes.c_int),
            ctypes.POINTER(ctypes.c_int),
        ]
        function.restype = None
        try:
            function(ctypes.byref(major), ctypes.byref(minor), ctypes.byref(revision))
        except (OSError, ValueError):
            continue
        _FLUIDSYNTH_VERSION = (major.value, minor.value, revision.value)
        break
    return _FLUIDSYNTH_VERSION


class MidiOutput(Protocol):
    name: str

    def send_event(self, event: object) -> None:
        ...

    def all_notes_off(self) -> None:
        ...


class MidiOutputError(RuntimeError):
    """Raised when a realtime MIDI backend cannot be opened or used."""


def _should_suppress_alsa_stderr() -> bool:
    """Return True when ALSA library stderr should be silenced.

    ALSA can emit diagnostics directly to process stderr even when a Python
    caller checks the returned error code and raises a clean exception.
    Default to suppressing this noise while still exposing errors via
    snd_strerror(). Set DMIDIPLAYER_ALSA_VERBOSE=1 to opt out.
    """

    return os.environ.get("DMIDIPLAYER_ALSA_VERBOSE", "").strip() not in {"1", "true", "yes", "on"}


def _alsa_suppress_stderr(alsa: object) -> bool:
    return bool(getattr(alsa, "_suppress_stderr", _should_suppress_alsa_stderr()))


@contextlib.contextmanager
def _suppress_stderr_fd(enabled: bool = True):
    if not enabled:
        yield
        return
    try:
        saved = os.dup(2)
    except OSError:
        yield
        return
    devnull_fd: int | None = None
    try:
        devnull_fd = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull_fd, 2)
        yield
    finally:
        try:
            os.dup2(saved, 2)
        finally:
            os.close(saved)
            if devnull_fd is not None:
                os.close(devnull_fd)


@dataclass(slots=True)
class AlsaAudioInfo:
    available: bool
    cards: list[str]
    pcms: list[str]


def alsa_audio_info() -> AlsaAudioInfo:
    """Return PCM/card diagnostics from python3-alsaaudio when available."""

    if alsaaudio is None:
        return AlsaAudioInfo(available=False, cards=[], pcms=[])
    try:
        cards = [str(card) for card in alsaaudio.cards()]
    except Exception:
        cards = []
    try:
        pcms = [str(pcm) for pcm in alsaaudio.pcms()]
    except Exception:
        pcms = []
    return AlsaAudioInfo(available=True, cards=cards, pcms=pcms)


class MidiOutputCompat:
    """C++ MIDIOutput slot names implemented in terms of send_event()."""

    def send_note_off(self, chan: int, note: int, vel: int) -> None:
        self.send_event(MidiEvent(tick=0, kind="note_off", channel=chan, data=bytes([note & 0x7F, vel & 0x7F])))

    def send_note_on(self, chan: int, note: int, vel: int) -> None:
        self.send_event(MidiEvent(tick=0, kind="note_on", channel=chan, data=bytes([note & 0x7F, vel & 0x7F])))

    def send_key_pressure(self, chan: int, note: int, value: int) -> None:
        self.send_event(MidiEvent(tick=0, kind="key_pressure", channel=chan, data=bytes([note & 0x7F, value & 0x7F])))

    def send_controller(self, chan: int, control: int, value: int) -> None:
        self.send_event(MidiEvent(tick=0, kind="control_change", channel=chan, data=bytes([control & 0x7F, value & 0x7F])))

    def send_program(self, chan: int, program: int) -> None:
        self.send_event(MidiEvent(tick=0, kind="program_change", channel=chan, data=bytes([program & 0x7F])))

    def send_channel_pressure(self, chan: int, value: int) -> None:
        self.send_event(MidiEvent(tick=0, kind="channel_pressure", channel=chan, data=bytes([value & 0x7F])))

    def send_pitch_bend(self, chan: int, value: int) -> None:
        value = max(-8192, min(8191, int(value))) + 8192
        self.send_event(
            MidiEvent(
                tick=0,
                kind="pitch_bend",
                channel=chan,
                data=bytes([value & 0x7F, (value >> 7) & 0x7F]),
            )
        )

    def send_sysex(self, data: bytes | bytearray) -> None:
        self.send_event(MidiEvent(tick=0, kind="sysex", data=bytes(data)))

    def send_system_msg(self, status: int) -> None:
        kind = "system_realtime" if status >= 0xF8 else "system_common"
        self.send_event(MidiEvent(tick=0, kind=kind, data=bytes([status & 0xFF])))

    sendNoteOff = send_note_off
    sendNoteOn = send_note_on
    sendKeyPressure = send_key_pressure
    sendController = send_controller
    sendProgram = send_program
    sendChannelPressure = send_channel_pressure
    sendPitchBend = send_pitch_bend
    sendSysex = send_sysex
    sendSystemMsg = send_system_msg


class DummyMidiOutput(MidiOutputCompat, QObject):
    eventSent = pyqtSignal(object)
    driver = "dummy"

    def __init__(self, name: str = "Dummy output", parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.name = name
        self.events: list[object] = []

    def open(self, connection: object | None = None) -> None:
        del connection

    def close(self) -> None:
        self.events.clear()

    def send_event(self, event: object) -> None:
        self.events.append(event)
        self.eventSent.emit(event)

    def all_notes_off(self) -> None:
        self.events.clear()


class _SndSeqAddr(ctypes.Structure):
    _fields_ = [("client", ctypes.c_ubyte), ("port", ctypes.c_ubyte)]


class _SndSeqRealTime(ctypes.Structure):
    _fields_ = [("tv_sec", ctypes.c_uint), ("tv_nsec", ctypes.c_uint)]


class _SndSeqTimestamp(ctypes.Union):
    _fields_ = [("tick", ctypes.c_uint), ("time", _SndSeqRealTime)]


class _SndSeqEvNote(ctypes.Structure):
    _fields_ = [
        ("channel", ctypes.c_ubyte),
        ("note", ctypes.c_ubyte),
        ("velocity", ctypes.c_ubyte),
        ("off_velocity", ctypes.c_ubyte),
        ("duration", ctypes.c_uint),
    ]


class _SndSeqEvCtrl(ctypes.Structure):
    _fields_ = [
        ("channel", ctypes.c_ubyte),
        ("unused", ctypes.c_ubyte * 3),
        ("param", ctypes.c_uint),
        ("value", ctypes.c_int),
    ]


class _SndSeqEvExt(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("len", ctypes.c_uint), ("ptr", ctypes.c_void_p)]


class _SndSeqEvQueue(ctypes.Structure):
    # ALSA's snd_seq_ev_queue_control_t: 1 + 3 + a 12-byte union.
    _fields_ = [
        ("queue", ctypes.c_ubyte),
        ("unused", ctypes.c_ubyte * 3),
        ("param", ctypes.c_ubyte * 12),
    ]


class _SndSeqEventData(ctypes.Union):
    _fields_ = [
        ("note", _SndSeqEvNote),
        ("control", _SndSeqEvCtrl),
        ("ext", _SndSeqEvExt),
        ("queue", _SndSeqEvQueue),
        ("raw8", ctypes.c_ubyte * 16),
        ("raw32", ctypes.c_uint * 4),
    ]


class _SndSeqEvent(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_ubyte),
        ("flags", ctypes.c_ubyte),
        ("tag", ctypes.c_ubyte),
        ("queue", ctypes.c_ubyte),
        ("time", _SndSeqTimestamp),
        ("source", _SndSeqAddr),
        ("dest", _SndSeqAddr),
        ("data", _SndSeqEventData),
    ]


SND_SEQ_OPEN_INPUT = 2
SND_SEQ_OPEN_OUTPUT = 1
SND_SEQ_NONBLOCK = 1
SND_SEQ_ADDRESS_SUBSCRIBERS = 254
SND_SEQ_ADDRESS_UNKNOWN = 253
SND_SEQ_QUEUE_DIRECT = 253
SND_SEQ_EVENT_LENGTH_FIXED = 0 << 2
SND_SEQ_EVENT_LENGTH_VARIABLE = 1 << 2
SND_SEQ_EVENT_LENGTH_MASK = 3 << 2
SND_SEQ_PORT_CAP_READ = 1 << 0
SND_SEQ_PORT_CAP_WRITE = 1 << 1
SND_SEQ_PORT_CAP_SUBS_READ = 1 << 5
SND_SEQ_PORT_CAP_SUBS_WRITE = 1 << 6
SND_SEQ_PORT_TYPE_MIDI_GENERIC = 1 << 1
SND_SEQ_PORT_TYPE_APPLICATION = 1 << 20
SND_SEQ_EVENT_NOTEON = 6
SND_SEQ_EVENT_NOTEOFF = 7
SND_SEQ_EVENT_KEYPRESS = 8
SND_SEQ_EVENT_CONTROLLER = 10
SND_SEQ_EVENT_PGMCHANGE = 11
SND_SEQ_EVENT_CHANPRESS = 12
SND_SEQ_EVENT_PITCHBEND = 13
SND_SEQ_EVENT_SYSEX = 130


class _AlsaLib:
    def __init__(self) -> None:
        try:
            self.lib = ctypes.CDLL("libasound.so.2")
        except OSError as exc:
            raise MidiOutputError("No se pudo cargar libasound.so.2") from exc
        self._suppress_stderr = _should_suppress_alsa_stderr()
        self._setup_prototypes()

    def _setup_prototypes(self) -> None:
        lib = self.lib
        lib.snd_seq_open.argtypes = [
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.c_char_p,
            ctypes.c_int,
            ctypes.c_int,
        ]
        lib.snd_seq_open.restype = ctypes.c_int
        lib.snd_seq_nonblock.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.snd_seq_nonblock.restype = ctypes.c_int
        lib.snd_seq_connect_from.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int]
        lib.snd_seq_connect_from.restype = ctypes.c_int
        lib.snd_seq_disconnect_from.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int]
        lib.snd_seq_disconnect_from.restype = ctypes.c_int
        lib.snd_seq_event_input.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.POINTER(_SndSeqEvent))]
        lib.snd_seq_event_input.restype = ctypes.c_int
        lib.snd_seq_event_input_pending.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.snd_seq_event_input_pending.restype = ctypes.c_int
        lib.snd_seq_close.argtypes = [ctypes.c_void_p]
        lib.snd_seq_close.restype = ctypes.c_int
        lib.snd_seq_client_id.argtypes = [ctypes.c_void_p]
        lib.snd_seq_client_id.restype = ctypes.c_int
        lib.snd_seq_set_client_name.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        lib.snd_seq_set_client_name.restype = ctypes.c_int
        lib.snd_seq_create_simple_port.argtypes = [
            ctypes.c_void_p,
            ctypes.c_char_p,
            ctypes.c_uint,
            ctypes.c_uint,
        ]
        lib.snd_seq_create_simple_port.restype = ctypes.c_int
        lib.snd_seq_delete_simple_port.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.snd_seq_delete_simple_port.restype = ctypes.c_int
        lib.snd_seq_connect_to.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int]
        lib.snd_seq_connect_to.restype = ctypes.c_int
        lib.snd_seq_disconnect_to.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int]
        lib.snd_seq_disconnect_to.restype = ctypes.c_int
        lib.snd_seq_event_output_direct.argtypes = [ctypes.c_void_p, ctypes.POINTER(_SndSeqEvent)]
        lib.snd_seq_event_output_direct.restype = ctypes.c_int
        lib.snd_seq_sync_output_queue.argtypes = [ctypes.c_void_p]
        lib.snd_seq_sync_output_queue.restype = ctypes.c_int
        lib.snd_seq_client_info_malloc.argtypes = [ctypes.POINTER(ctypes.c_void_p)]
        lib.snd_seq_client_info_malloc.restype = ctypes.c_int
        lib.snd_seq_client_info_free.argtypes = [ctypes.c_void_p]
        lib.snd_seq_client_info_free.restype = None
        lib.snd_seq_client_info_set_client.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.snd_seq_client_info_set_client.restype = None
        lib.snd_seq_client_info_get_client.argtypes = [ctypes.c_void_p]
        lib.snd_seq_client_info_get_client.restype = ctypes.c_int
        lib.snd_seq_client_info_get_name.argtypes = [ctypes.c_void_p]
        lib.snd_seq_client_info_get_name.restype = ctypes.c_char_p
        lib.snd_seq_query_next_client.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        lib.snd_seq_query_next_client.restype = ctypes.c_int
        lib.snd_seq_port_info_malloc.argtypes = [ctypes.POINTER(ctypes.c_void_p)]
        lib.snd_seq_port_info_malloc.restype = ctypes.c_int
        lib.snd_seq_port_info_free.argtypes = [ctypes.c_void_p]
        lib.snd_seq_port_info_free.restype = None
        lib.snd_seq_port_info_set_client.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.snd_seq_port_info_set_client.restype = None
        lib.snd_seq_port_info_set_port.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.snd_seq_port_info_set_port.restype = None
        lib.snd_seq_port_info_get_port.argtypes = [ctypes.c_void_p]
        lib.snd_seq_port_info_get_port.restype = ctypes.c_int
        lib.snd_seq_port_info_get_name.argtypes = [ctypes.c_void_p]
        lib.snd_seq_port_info_get_name.restype = ctypes.c_char_p
        lib.snd_seq_port_info_get_capability.argtypes = [ctypes.c_void_p]
        lib.snd_seq_port_info_get_capability.restype = ctypes.c_uint
        lib.snd_seq_query_next_port.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        lib.snd_seq_query_next_port.restype = ctypes.c_int
        lib.snd_seq_query_subscribe_malloc.argtypes = [ctypes.POINTER(ctypes.c_void_p)]
        lib.snd_seq_query_subscribe_malloc.restype = ctypes.c_int
        lib.snd_seq_query_subscribe_free.argtypes = [ctypes.c_void_p]
        lib.snd_seq_query_subscribe_free.restype = None
        lib.snd_seq_query_subscribe_set_client.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.snd_seq_query_subscribe_set_client.restype = None
        lib.snd_seq_query_subscribe_set_port.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.snd_seq_query_subscribe_set_port.restype = None
        lib.snd_seq_query_subscribe_set_root.argtypes = [ctypes.c_void_p, ctypes.POINTER(_SndSeqAddr)]
        lib.snd_seq_query_subscribe_set_root.restype = None
        lib.snd_seq_query_subscribe_set_type.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.snd_seq_query_subscribe_set_type.restype = None
        lib.snd_seq_query_subscribe_set_index.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.snd_seq_query_subscribe_set_index.restype = None
        lib.snd_seq_query_subscribe_get_num_subs.argtypes = [ctypes.c_void_p]
        lib.snd_seq_query_subscribe_get_num_subs.restype = ctypes.c_int
        lib.snd_seq_query_subscribe_get_addr.argtypes = [ctypes.c_void_p]
        lib.snd_seq_query_subscribe_get_addr.restype = ctypes.POINTER(_SndSeqAddr)
        lib.snd_seq_query_port_subscribers.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        lib.snd_seq_query_port_subscribers.restype = ctypes.c_int
        lib.snd_strerror.argtypes = [ctypes.c_int]
        lib.snd_strerror.restype = ctypes.c_char_p

    def error(self, code: int) -> str:
        message = self.lib.snd_strerror(code)
        if not message:
            return f"ALSA error {code}"
        return message.decode(errors="replace")


def _has_fluid_destination(output: object) -> bool:
    try:
        connections = output.connected_connections()
    except (AttributeError, MidiOutputError):
        return False
    for connection in connections:
        text = (
            f"{getattr(connection, 'name', '')} "
            f"{getattr(connection, 'client_name', '')} "
            f"{getattr(connection, 'port_name', '')}"
        ).casefold()
        if "fluid" in text or "qsynth" in text:
            return True
    return False


class AlsaSequencerOutput(MidiOutputCompat, QObject):
    eventSent = pyqtSignal(object)
    driver = "alsa"

    def __init__(self, name: str = "dmidiplayer PyQt6", parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.name = name
        self._alsa = _AlsaLib()
        self._seq = ctypes.c_void_p()
        self._port = -1
        self._client = -1
        self._connected: dict[tuple[int, int], MidiConnection] = {}
        self._open()

    def _open(self) -> None:
        with _suppress_stderr_fd(_alsa_suppress_stderr(self._alsa)):
            result = self._alsa.lib.snd_seq_open(ctypes.byref(self._seq), b"default", SND_SEQ_OPEN_OUTPUT, 0)
        if result < 0:
            raise MidiOutputError(
                f"No se pudo abrir ALSA sequencer: {self._alsa.error(result)}. "
                "Revisa que /dev/snd/seq exista; normalmente lo provee el modulo snd-seq."
            )
        self._client = self._alsa.lib.snd_seq_client_id(self._seq)
        self._alsa.lib.snd_seq_set_client_name(self._seq, self.name.encode())
        caps = SND_SEQ_PORT_CAP_READ | SND_SEQ_PORT_CAP_WRITE | SND_SEQ_PORT_CAP_SUBS_READ
        port_type = SND_SEQ_PORT_TYPE_MIDI_GENERIC | SND_SEQ_PORT_TYPE_APPLICATION
        with _suppress_stderr_fd(_alsa_suppress_stderr(self._alsa)):
            self._port = self._alsa.lib.snd_seq_create_simple_port(self._seq, b"MIDI out", caps, port_type)
        if self._port < 0:
            error = self._alsa.error(self._port)
            self._alsa.lib.snd_seq_close(self._seq)
            self._seq = ctypes.c_void_p()
            raise MidiOutputError(f"No se pudo crear el puerto ALSA MIDI: {error}")

    def connections(self) -> list["MidiConnection"]:
        return _list_alsa_output_ports(self._alsa, self._seq, self._client)

    def connect_to(self, connection: "MidiConnection | str") -> None:
        if isinstance(connection, str):
            candidates = [port for port in self.connections() if port.matches(connection)]
            if not candidates:
                raise MidiOutputError(f"No se encontro el puerto ALSA MIDI: {connection}")
            connection = candidates[0]
        if connection.client is None or connection.port is None:
            raise MidiOutputError(f"Puerto ALSA invalido: {connection.name}")
        key = (connection.client, connection.port)
        if key in self._connected:
            return
        with _suppress_stderr_fd(_alsa_suppress_stderr(self._alsa)):
            result = self._alsa.lib.snd_seq_connect_to(self._seq, self._port, connection.client, connection.port)
        if result < 0 and result != -16:
            raise MidiOutputError(f"No se pudo conectar a {connection.name}: {self._alsa.error(result)}")
        self._connected[key] = connection

    def disconnect_from(self, connection: "MidiConnection | str") -> None:
        if isinstance(connection, str):
            candidates = [port for port in self.connected_connections() if port.matches(connection)]
            if not candidates:
                raise MidiOutputError(f"No hay una conexion ALSA activa con: {connection}")
            connection = candidates[0]
        if connection.client is None or connection.port is None:
            raise MidiOutputError(f"Puerto ALSA invalido: {connection.name}")
        key = (connection.client, connection.port)
        if key not in self._connected:
            return
        with _suppress_stderr_fd(_alsa_suppress_stderr(self._alsa)):
            result = self._alsa.lib.snd_seq_disconnect_to(self._seq, self._port, connection.client, connection.port)
        if result < 0 and result != -2:
            raise MidiOutputError(f"No se pudo desconectar de {connection.name}: {self._alsa.error(result)}")
        self._connected.pop(key, None)

    def disconnect_all(self) -> None:
        # Always consult the kernel state first: ALSA subscriptions can be
        # created outside this process, and we still want a "disconnect all"
        # action to clear them.
        for connection in self.connected_connections():
            self.disconnect_from(connection)

    def connected_connections(self) -> list["MidiConnection"]:
        refresh = getattr(self, "_refresh_connected_connections", None)
        if callable(refresh):
            return refresh()
        connected = getattr(self, "_connected", {})
        if isinstance(connected, dict):
            return list(connected.values())
        return []

    def _refresh_connected_connections(self) -> list["MidiConnection"]:
        """Return active ALSA subscriptions for our output port.

        Previously this class only tracked connections created through this
        process. ALSA can carry subscriptions created elsewhere, so we query
        the kernel for current connections and refresh our cache.
        """

        active = _query_alsa_port_subscribers(
            self._alsa,
            self._seq,
            root_client=self._client,
            root_port=self._port,
            query_type=_SND_SEQ_QUERY_SUBS_READ,
        )
        available: dict[tuple[int, int], MidiConnection] = {}
        for port in self.connections():
            if port.client is None or port.port is None:
                continue
            available[(port.client, port.port)] = port
        refreshed: dict[tuple[int, int], MidiConnection] = {}
        for key in sorted(active):
            connection = self._connected.get(key) or available.get(key)
            if connection is None:
                client, port = key
                connection = MidiConnection(
                    driver="alsa",
                    name=f"{client}:{port}",
                    client=client,
                    port=port,
                )
            refreshed[key] = connection
        self._connected = refreshed
        return list(self._connected.values())

    def close(self) -> None:
        if self._seq:
            if self._port >= 0:
                self._alsa.lib.snd_seq_delete_simple_port(self._seq, self._port)
                self._port = -1
            self._alsa.lib.snd_seq_close(self._seq)
            self._seq = ctypes.c_void_p()

    def send_event(self, event: object) -> None:
        alsa_event = self._event_to_alsa(event)
        if alsa_event is None:
            return
        with _suppress_stderr_fd(_alsa_suppress_stderr(self._alsa)):
            result = self._alsa.lib.snd_seq_event_output_direct(self._seq, ctypes.byref(alsa_event))
        if result < 0:
            raise MidiOutputError(f"No se pudo enviar evento MIDI por ALSA: {self._alsa.error(result)}")
        self.eventSent.emit(event)

    def _fluid_destination_connected(self) -> bool:
        return _has_fluid_destination(self)

    def legacy_xg_bank_workaround_required(self) -> bool:
        """Whether this destination needs the FluidSynth 2.4.4 XG workaround.

        FluidSynth 2.4.4 broke XG drum-preset selection.  When QSynth uses
        that library, an XG System On can leave a percussion channel on a
        melodic bank instead of the drum bank.  The player translates such
        files to GS rhythm parts for this destination only.  Real hardware
        and fixed FluidSynth versions are left untouched.
        """
        if not self._fluid_destination_connected():
            return False
        version = fluidsynth_library_version()
        return version is not None and (2, 4, 4) <= version < (2, 4, 5)

    def reset_for_new_song(self) -> None:
        """Work around QSynth 1.0.3 initializing channel 10 as melodic.

        QSynth 1.0.3 can expose the General MIDI drum channel as a melodic
        glockenspiel until the user manually assigns bank 128 to channel 10.
        A GM System On message restores the FluidSynth channel types and drum
        bank.  Only send it when a QSynth/FluidSynth destination is connected,
        so ordinary hardware destinations are not reset unexpectedly.
        """
        if _has_fluid_destination(self):
            self.send_event(
                MidiEvent(
                    tick=0,
                    kind="sysex",
                    data=bytes.fromhex("f07e7f0901f7"),  # GM System On
                )
            )

    def all_notes_off(self) -> None:
        for channel in range(MIDI_STD_CHANNELS):
            self._send_controller(channel, 123, 0)
            self._send_controller(channel, 120, 0)
        self._alsa.lib.snd_seq_sync_output_queue(self._seq)

    def _event_to_alsa(self, event: object) -> _SndSeqEvent | None:
        kind = getattr(event, "kind", "")
        channel = getattr(event, "channel", None)
        data = bytes(getattr(event, "data", b""))
        if channel is None:
            if kind == "sysex":
                return self._make_sysex_event(data)
            return None
        if kind == "note_on" and len(data) >= 2:
            event_type = SND_SEQ_EVENT_NOTEOFF if data[1] == 0 else SND_SEQ_EVENT_NOTEON
            return self._make_note_event(event_type, channel, data[0], data[1])
        if kind == "note_off" and len(data) >= 2:
            return self._make_note_event(SND_SEQ_EVENT_NOTEOFF, channel, data[0], data[1])
        if kind == "key_pressure" and len(data) >= 2:
            return self._make_note_event(SND_SEQ_EVENT_KEYPRESS, channel, data[0], data[1])
        if kind == "control_change" and len(data) >= 2:
            return self._make_control_event(SND_SEQ_EVENT_CONTROLLER, channel, data[0], data[1])
        if kind == "program_change" and data:
            return self._make_control_event(SND_SEQ_EVENT_PGMCHANGE, channel, 0, data[0])
        if kind == "channel_pressure" and data:
            return self._make_control_event(SND_SEQ_EVENT_CHANPRESS, channel, 0, data[0])
        if kind == "pitch_bend" and len(data) >= 2:
            value = ((data[1] << 7) | data[0]) - 8192
            return self._make_control_event(SND_SEQ_EVENT_PITCHBEND, channel, 0, value)
        return None

    def _base_event(self, event_type: int) -> _SndSeqEvent:
        event = _SndSeqEvent()
        event.type = event_type
        event.flags &= ~SND_SEQ_EVENT_LENGTH_MASK
        event.flags |= SND_SEQ_EVENT_LENGTH_FIXED
        event.queue = SND_SEQ_QUEUE_DIRECT
        # The kernel normally fills the source client, but setting both parts
        # of the address explicitly matches the C++ SequencerEvent usage and
        # avoids clients that reject a zero source client.
        event.source.client = self.__dict__.get("_client", 0)
        event.source.port = self._port
        event.dest.client = SND_SEQ_ADDRESS_SUBSCRIBERS
        event.dest.port = SND_SEQ_ADDRESS_UNKNOWN
        return event

    def _make_note_event(self, event_type: int, channel: int, note: int, velocity: int) -> _SndSeqEvent:
        event = self._base_event(event_type)
        event.data.note.channel = channel
        event.data.note.note = note
        event.data.note.velocity = velocity
        return event

    def _make_control_event(self, event_type: int, channel: int, param: int, value: int) -> _SndSeqEvent:
        event = self._base_event(event_type)
        event.data.control.channel = channel
        event.data.control.param = param
        event.data.control.value = value
        return event

    def _make_sysex_event(self, data: bytes) -> _SndSeqEvent:
        event = self._base_event(SND_SEQ_EVENT_SYSEX)
        event.flags &= ~SND_SEQ_EVENT_LENGTH_MASK
        event.flags |= SND_SEQ_EVENT_LENGTH_VARIABLE
        payload = data if data.startswith(b"\xf0") else b"\xf0" + data
        if not payload.endswith(b"\xf7"):
            payload += b"\xf7"
        buffer = ctypes.create_string_buffer(payload)
        event.data.ext.len = len(payload)
        event.data.ext.ptr = ctypes.cast(buffer, ctypes.c_void_p)
        event._payload = buffer
        return event

    def _send_controller(self, channel: int, controller: int, value: int) -> None:
        event = self._make_control_event(SND_SEQ_EVENT_CONTROLLER, channel, controller, value)
        self._alsa.lib.snd_seq_event_output_direct(self._seq, ctypes.byref(event))

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass


@dataclass(slots=True)
class MidiConnection:
    driver: str
    name: str
    client: int | None = None
    port: int | None = None
    client_name: str = ""
    port_name: str = ""
    capability: int = 0

    @property
    def address(self) -> str:
        if self.client is None or self.port is None:
            return ""
        return f"{self.client}:{self.port}"

    def matches(self, text: str) -> bool:
        query = text.strip()
        if not query:
            return False
        address = self.address
        if address and query.casefold() == address.casefold():
            return True
        needle = _normalize_connection_query(query)
        if not needle:
            return False
        haystacks = [
            self.name,
            address,
            self.client_name,
            self.port_name,
            f"{self.client_name}:{self.port_name}" if self.client_name or self.port_name else "",
        ]
        for hay in haystacks:
            normalized = _normalize_connection_query(hay)
            if normalized and needle in normalized:
                return True
        words = [word for word in needle.split(" ") if word]
        if not words:
            return False
        combined = _normalize_connection_query(" ".join(haystacks))
        return all(word in combined for word in words)


def _normalize_connection_query(value: str) -> str:
    """Normalize ALSA connection search text to make matching preferences robust.

    This keeps only alphanumerics plus ':', collapses whitespace, and removes
    space around ':' so queries like "128 : 0" match "128:0".
    """

    text = value.casefold()
    text = re.sub(r"\\s+", " ", text).strip()
    text = re.sub(r"\\s*:\\s*", ":", text)
    text = re.sub(r"[^0-9a-z:_ ]+", " ", text)
    return re.sub(r"\\s+", " ", text).strip()


class BackendManager(QObject):
    """Small stand-in for Drumstick::rt::BackendManager.

    ALSA, the internal FluidSynth backend and the dummy output are available;
    other Drumstick backends remain tracked in ROADMAP.md.
    """

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._output = DummyMidiOutput(parent=self)

    def output_drivers(self) -> list[str]:
        # Drumstick's Linux output preference: SonivoxEAS, FluidSynth, ALSA.
        drivers: list[str] = []
        try:
            from .sonivox import sonivox_available

            if sonivox_available():
                drivers.append("sonivox")
        except MidiOutputError:
            pass
        try:
            from .fluidsynth import fluidsynth_available

            if fluidsynth_available():
                drivers.append("fluidsynth")
        except MidiOutputError:
            pass
        drivers.append("alsa")
        drivers.append("network")
        drivers.append("dummy")
        return drivers

    def input_drivers(self) -> list[str]:
        """Drivers that can receive MIDI input on this platform."""
        drivers: list[str] = []
        if os.path.exists("/dev/snd/seq"):
            drivers.append("alsa")
        drivers.extend(["network", "dummy"])
        return drivers

    def input_connections(self, driver: str = "dummy") -> list[MidiConnection]:
        if driver == "alsa":
            try:
                return list_alsa_input_ports()
            except MidiOutputError:
                return []
        if driver == "network":
            return [
                MidiConnection(driver="network", name=str(port), port=port, port_name="MIDI In")
                for port in range(NetworkMidiInput.MULTICAST_PORT, NetworkMidiInput.LAST_PORT)
            ]
        return [MidiConnection(driver="dummy", name="Dummy input")]

    def create_input(self, driver: str = "dummy", connection: str | None = None) -> "MidiInput":
        if driver == "alsa":
            input_port = AlsaSequencerInput("Drumstick Python", parent=self)
            if connection:
                input_port.connect_to(connection)
            return input_port
        if driver == "network":
            input_port = NetworkMidiInput(parent=self)
            if connection:
                input_port.connect_to(connection)
            return input_port
        input_port = DummyMidiInput(parent=self)
        if connection:
            input_port.open(connection)
        return input_port

    def connections(self, driver: str = "dummy") -> list[MidiConnection]:
        if driver == "alsa":
            try:
                return list_alsa_output_ports()
            except MidiOutputError:
                return []
        if driver == "fluidsynth":
            try:
                from .fluidsynth import fluidsynth_available

                if fluidsynth_available():
                    return [MidiConnection(driver="fluidsynth", name="FluidSynth")]
            except MidiOutputError:
                pass
            return []
        if driver == "sonivox":
            try:
                from .sonivox import sonivox_available

                if sonivox_available():
                    return [MidiConnection(driver="sonivox", name="SonivoxEAS")]
            except MidiOutputError:
                pass
            return []
        if driver == "network":
            return [
                MidiConnection(driver="network", name=str(port), port=port, port_name="MIDI Out")
                for port in range(NetworkMidiInput.MULTICAST_PORT, NetworkMidiInput.LAST_PORT)
            ]
        return [MidiConnection(driver=driver, name=self._output.name)]

    def alsa_audio_info(self) -> AlsaAudioInfo:
        return alsa_audio_info()

    def create_output(self, driver: str = "dummy", connection: str | None = None) -> MidiOutput:
        if driver == "alsa":
            output = AlsaSequencerOutput("dmidiplayer PyQt6", parent=self)
            if connection:
                output.connect_to(connection)
            return output
        if driver == "network":
            output = NetworkMidiOutput(parent=self)
            if connection:
                output.connect_to(connection)
            return output
        if driver == "fluidsynth":
            from .fluidsynth import FluidSynthOutput

            return FluidSynthOutput(parent=self)
        if driver == "sonivox":
            from .sonivox import SonivoxOutput

            return SonivoxOutput(parent=self)
        self._output.name = connection or self._output.name
        return self._output


def list_alsa_output_ports() -> list[MidiConnection]:
    alsa = _AlsaLib()
    seq = ctypes.c_void_p()
    with _suppress_stderr_fd(_alsa_suppress_stderr(alsa)):
        result = alsa.lib.snd_seq_open(ctypes.byref(seq), b"default", SND_SEQ_OPEN_OUTPUT, 0)
    if result < 0:
        raise MidiOutputError(f"No se pudo abrir ALSA sequencer: {alsa.error(result)}")
    try:
        client = alsa.lib.snd_seq_client_id(seq)
        return _list_alsa_output_ports(alsa, seq, client)
    finally:
        alsa.lib.snd_seq_close(seq)


def _list_alsa_output_ports(alsa: _AlsaLib, seq: ctypes.c_void_p, own_client: int) -> list[MidiConnection]:
    client_info = ctypes.c_void_p()
    result = alsa.lib.snd_seq_client_info_malloc(ctypes.byref(client_info))
    if result < 0:
        raise MidiOutputError(f"No se pudo reservar informacion de clientes ALSA: {alsa.error(result)}")
    ports: list[MidiConnection] = []
    try:
        alsa.lib.snd_seq_client_info_set_client(client_info, -1)
        while alsa.lib.snd_seq_query_next_client(seq, client_info) >= 0:
            client = alsa.lib.snd_seq_client_info_get_client(client_info)
            if client == own_client:
                continue
            client_name = _decode_alsa_string(alsa.lib.snd_seq_client_info_get_name(client_info))
            ports.extend(_list_client_output_ports(alsa, seq, client, client_name))
    finally:
        alsa.lib.snd_seq_client_info_free(client_info)
    return ports


def _list_client_output_ports(
    alsa: _AlsaLib,
    seq: ctypes.c_void_p,
    client: int,
    client_name: str,
) -> list[MidiConnection]:
    port_info = ctypes.c_void_p()
    result = alsa.lib.snd_seq_port_info_malloc(ctypes.byref(port_info))
    if result < 0:
        raise MidiOutputError(f"No se pudo reservar informacion de puertos ALSA: {alsa.error(result)}")
    ports: list[MidiConnection] = []
    try:
        alsa.lib.snd_seq_port_info_set_client(port_info, client)
        alsa.lib.snd_seq_port_info_set_port(port_info, -1)
        while alsa.lib.snd_seq_query_next_port(seq, port_info) >= 0:
            capability = alsa.lib.snd_seq_port_info_get_capability(port_info)
            required = SND_SEQ_PORT_CAP_WRITE | SND_SEQ_PORT_CAP_SUBS_WRITE
            if capability & required != required:
                continue
            port = alsa.lib.snd_seq_port_info_get_port(port_info)
            port_name = _decode_alsa_string(alsa.lib.snd_seq_port_info_get_name(port_info))
            ports.append(
                MidiConnection(
                    driver="alsa",
                    name=f"{client}:{port} {client_name}: {port_name}",
                    client=client,
                    port=port,
                    client_name=client_name,
                    port_name=port_name,
                    capability=capability,
                )
            )
    finally:
        alsa.lib.snd_seq_port_info_free(port_info)
    return ports


def _decode_alsa_string(value: bytes | None) -> str:
    if not value:
        return ""
    return value.decode(errors="replace")


_SND_SEQ_QUERY_SUBS_READ = 0
_SND_SEQ_QUERY_SUBS_WRITE = 1


def _query_alsa_port_subscribers(
    alsa: _AlsaLib,
    seq: ctypes.c_void_p,
    *,
    root_client: int,
    root_port: int,
    query_type: int,
) -> set[tuple[int, int]]:
    """Return (client, port) subscriber addresses for a given port."""

    query = ctypes.c_void_p()
    result = alsa.lib.snd_seq_query_subscribe_malloc(ctypes.byref(query))
    if result < 0:
        raise MidiOutputError(f"No se pudo reservar consulta de suscripciones ALSA: {alsa.error(result)}")
    try:
        root_addr = _SndSeqAddr(root_client, root_port)
        alsa.lib.snd_seq_query_subscribe_set_root(query, ctypes.byref(root_addr))
        alsa.lib.snd_seq_query_subscribe_set_client(query, root_client)
        alsa.lib.snd_seq_query_subscribe_set_port(query, root_port)
        alsa.lib.snd_seq_query_subscribe_set_type(query, query_type)
        subscribers: set[tuple[int, int]] = set()
        index = 0
        max_seen: int | None = None
        while True:
            alsa.lib.snd_seq_query_subscribe_set_index(query, index)
            res = alsa.lib.snd_seq_query_port_subscribers(seq, query)
            if res < 0:
                break
            addr_ptr = alsa.lib.snd_seq_query_subscribe_get_addr(query)
            if addr_ptr:
                addr = addr_ptr.contents
                subscribers.add((int(addr.client), int(addr.port)))
            if max_seen is None:
                count = int(alsa.lib.snd_seq_query_subscribe_get_num_subs(query))
                max_seen = count if count > 0 else None
            index += 1
            if max_seen is not None and index >= max_seen:
                break
        return subscribers
    finally:
        alsa.lib.snd_seq_query_subscribe_free(query)


# ---------------------------------------------------------------------------
# MIDI input and streaming parser
# ---------------------------------------------------------------------------

_YAMAHA_SYSEX = 0x7E


def event_to_midi_bytes(event: object) -> bytes:
    """Convert a MidiEvent-like object to raw MIDI bytes for network output."""
    if isinstance(event, (bytes, bytearray, memoryview)):
        return bytes(event)
    kind = getattr(event, "kind", "")
    data = bytes(getattr(event, "data", b""))
    channel = 0 if getattr(event, "channel", None) is None else int(getattr(event, "channel", 0))
    statuses = {
        "note_off": 0x80,
        "note_on": 0x90,
        "key_pressure": 0xA0,
        "control_change": 0xB0,
        "program_change": 0xC0,
        "channel_pressure": 0xD0,
        "pitch_bend": 0xE0,
    }
    if kind in statuses:
        expected = 1 if kind in {"program_change", "channel_pressure"} else 2
        if len(data) < expected:
            return b""
        return bytes([statuses[kind] | (channel & 0x0F)]) + data[:expected]
    if kind == "sysex":
        payload = data
        if not payload.startswith(b"\xF0"):
            payload = b"\xF0" + payload
        if not payload.endswith(b"\xF7"):
            payload += b"\xF7"
        return payload
    if kind in {"system_common", "system_realtime"}:
        return data
    return b""


class MidiParser:
    """Streaming MIDI parser with running status and SysEx support.

    The parser accepts arbitrary byte chunks (network datagrams, serial
    reads, or complete messages) and returns :class:`MidiEvent` objects.
    """

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._status: int | None = None
        self._data = bytearray()
        self._sysex: bytearray | None = None
        self._system_remaining = 0

    @staticmethod
    def _channel_kind(status: int) -> str:
        return {
            0x80: "note_off",
            0x90: "note_on",
            0xA0: "key_pressure",
            0xB0: "control_change",
            0xC0: "program_change",
            0xD0: "channel_pressure",
            0xE0: "pitch_bend",
        }.get(status & 0xF0, "channel")

    def parse(self, data: bytes | bytearray | memoryview | int) -> list[MidiEvent]:
        if isinstance(data, int):
            raw = bytes([data & 0xFF])
        else:
            raw = bytes(data)
        events: list[MidiEvent] = []
        for byte in raw:
            self._feed(byte, events)
        return events

    def _feed(self, byte: int, events: list[MidiEvent]) -> None:
        if self._sysex is not None:
            if byte >= 0xF8:
                events.append(MidiEvent(tick=0, kind="system_realtime", data=bytes([byte])))
                return
            self._sysex.append(byte)
            if byte == 0xF7:
                events.append(MidiEvent(tick=0, kind="sysex", data=bytes(self._sysex)))
                self._sysex = None
                self._status = None
            return

        if byte >= 0xF8:
            events.append(MidiEvent(tick=0, kind="system_realtime", data=bytes([byte])))
            return

        if byte == 0xF0:
            self._sysex = bytearray([byte])
            self._status = None
            self._data.clear()
            self._system_remaining = 0
            return

        if byte == 0xF7:
            self._status = None
            self._system_remaining = 0
            return

        if byte >= 0x80:
            self._data.clear()
            self._system_remaining = 0
            if byte < 0xF0:
                self._status = byte
                return
            system_lengths = {0xF1: 1, 0xF2: 2, 0xF3: 1, 0xF4: 0, 0xF5: 0, 0xF6: 0}
            self._system_remaining = system_lengths.get(byte, 0)
            events.append(MidiEvent(tick=0, kind="system_common", data=bytes([byte])))
            self._status = None
            return

        if self._system_remaining:
            self._system_remaining -= 1
            return

        if self._status is None:
            return
        self._data.append(byte)
        status = self._status
        expected = 1 if status & 0xF0 in (0xC0, 0xD0) else 2
        if len(self._data) < expected:
            return
        events.append(
            MidiEvent(
                tick=0,
                kind=self._channel_kind(status),
                channel=status & 0x0F,
                data=bytes(self._data),
            )
        )
        self._data.clear()


class MidiInput(QObject):
    """Base class and signals for MIDI input backends."""

    eventReceived = pyqtSignal(object)
    midiNoteOff = pyqtSignal(int, int, int)
    midiNoteOn = pyqtSignal(int, int, int)
    midiKeyPressure = pyqtSignal(int, int, int)
    midiController = pyqtSignal(int, int, int)
    midiProgram = pyqtSignal(int, int)
    midiChannelPressure = pyqtSignal(int, int)
    midiPitchBend = pyqtSignal(int, int)
    midiSysex = pyqtSignal(object)
    midiSystemCommon = pyqtSignal(int)
    midiSystemRealtime = pyqtSignal(int)

    driver = ""

    def __init__(self, name: str = "MIDI input", parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.name = name
        self._thru_device: object | None = None
        self._thru_enabled = False
        self._parser = MidiParser()

    def connections(self, advanced: bool = False) -> list[MidiConnection]:
        del advanced
        return []

    def open(self, connection: object | None = None) -> None:
        raise NotImplementedError

    def close(self) -> None:
        raise NotImplementedError

    def connect_to(self, connection: MidiConnection | str) -> None:
        if isinstance(connection, str):
            candidates = [port for port in self.connections() if port.matches(connection)]
            if not candidates:
                raise MidiOutputError(f"No se encontro el puerto MIDI de entrada: {connection}")
            connection = candidates[0]
        self.open(connection)

    def disconnect_from(self, connection: MidiConnection | str) -> None:
        del connection
        self.close()

    def disconnect_all(self) -> None:
        self.close()

    def connected_connections(self) -> list[MidiConnection]:
        current = self.current_connection()
        return [current] if current is not None else []

    def current_connection(self) -> MidiConnection | None:
        return None

    def set_midi_thru_device(self, device: object | None) -> None:
        self._thru_device = device

    def enable_midi_thru(self, enabled: bool) -> None:
        self._thru_enabled = bool(enabled)

    def is_midi_thru_enabled(self) -> bool:
        return self._thru_enabled and self._thru_device is not None

    def parse_raw(self, data: bytes | bytearray | memoryview) -> list[MidiEvent]:
        events = self._parser.parse(data)
        for event in events:
            self._emit_event(event)
        return events

    def _emit_event(self, event: MidiEvent) -> None:
        self.eventReceived.emit(event)
        kind = event.kind
        channel = 0 if event.channel is None else int(event.channel)
        data = bytes(event.data)
        if kind == "note_on" and len(data) >= 2:
            self.midiNoteOn.emit(channel, data[0], data[1])
        elif kind == "note_off" and len(data) >= 2:
            self.midiNoteOff.emit(channel, data[0], data[1])
        elif kind == "key_pressure" and len(data) >= 2:
            self.midiKeyPressure.emit(channel, data[0], data[1])
        elif kind == "control_change" and len(data) >= 2:
            self.midiController.emit(channel, data[0], data[1])
        elif kind == "program_change" and data:
            self.midiProgram.emit(channel, data[0])
        elif kind == "channel_pressure" and data:
            self.midiChannelPressure.emit(channel, data[0])
        elif kind == "pitch_bend" and len(data) >= 2:
            value = ((data[1] << 7) | data[0]) - 8192
            self.midiPitchBend.emit(channel, value)
        elif kind == "sysex":
            self.midiSysex.emit(data)
        elif kind == "system_common" and data:
            self.midiSystemCommon.emit(data[0])
        elif kind == "system_realtime" and data:
            self.midiSystemRealtime.emit(data[0])
        if self.is_midi_thru_enabled() and self._thru_device is not None:
            send = getattr(self._thru_device, "send_event", None)
            if callable(send):
                send(event)


class DummyMidiInput(MidiInput):
    driver = "dummy"

    def __init__(self, name: str = "Dummy input", parent: QObject | None = None) -> None:
        super().__init__(name, parent)
        self._open = False
        self._current: MidiConnection | None = None

    def connections(self, advanced: bool = False) -> list[MidiConnection]:
        del advanced
        return [MidiConnection(driver="dummy", name=self.name)]

    def open(self, connection: object | None = None) -> None:
        if isinstance(connection, str):
            connection = MidiConnection(driver="dummy", name=connection)
        self._current = connection if isinstance(connection, MidiConnection) else MidiConnection(driver="dummy", name=self.name)
        self._open = True

    def close(self) -> None:
        self._open = False
        self._current = None

    def current_connection(self) -> MidiConnection | None:
        return self._current

    def send_event(self, event: MidiEvent) -> None:
        if self._open:
            self._emit_event(event)

    inject_event = send_event


class AlsaSequencerInput(MidiInput):
    driver = "alsa"

    def __init__(self, name: str = "Drumstick Python", parent: QObject | None = None) -> None:
        super().__init__(name, parent)
        self._alsa = _AlsaLib()
        self._seq = ctypes.c_void_p()
        self._port = -1
        self._client = -1
        self._connected: dict[tuple[int, int], MidiConnection] = {}
        self._current: MidiConnection | None = None
        self._timer = QTimer(self)
        self._timer.setInterval(10)
        self._timer.timeout.connect(self._poll)
        self._open_sequencer()

    def _open_sequencer(self) -> None:
        with _suppress_stderr_fd(_alsa_suppress_stderr(self._alsa)):
            result = self._alsa.lib.snd_seq_open(
                ctypes.byref(self._seq), b"default", SND_SEQ_OPEN_INPUT, SND_SEQ_NONBLOCK
            )
        if result < 0:
            raise MidiOutputError(
                f"No se pudo abrir ALSA sequencer para entrada: {self._alsa.error(result)}. "
                "Revisa que /dev/snd/seq exista."
            )
        self._client = self._alsa.lib.snd_seq_client_id(self._seq)
        self._alsa.lib.snd_seq_set_client_name(self._seq, self.name.encode())
        caps = SND_SEQ_PORT_CAP_WRITE | SND_SEQ_PORT_CAP_SUBS_WRITE
        port_type = SND_SEQ_PORT_TYPE_MIDI_GENERIC | SND_SEQ_PORT_TYPE_APPLICATION
        with _suppress_stderr_fd(_alsa_suppress_stderr(self._alsa)):
            self._port = self._alsa.lib.snd_seq_create_simple_port(
                self._seq, b"MIDI in", caps, port_type
            )
        if self._port < 0:
            error = self._alsa.error(self._port)
            self._alsa.lib.snd_seq_close(self._seq)
            self._seq = ctypes.c_void_p()
            raise MidiOutputError(f"No se pudo crear el puerto ALSA de entrada: {error}")

    def connections(self, advanced: bool = False) -> list[MidiConnection]:
        del advanced
        return _list_alsa_input_ports(self._alsa, self._seq, self._client)

    def open(self, connection: object | None = None) -> None:
        if connection is not None:
            self.connect_to(connection)
        self._timer.start()

    def connect_to(self, connection: MidiConnection | str) -> None:
        if isinstance(connection, str):
            candidates = [port for port in self.connections() if port.matches(connection)]
            if not candidates:
                raise MidiOutputError(f"No se encontro el puerto ALSA MIDI de entrada: {connection}")
            connection = candidates[0]
        if connection.client is None or connection.port is None:
            raise MidiOutputError(f"Puerto ALSA invalido: {connection.name}")
        key = (connection.client, connection.port)
        if key in self._connected:
            self._current = connection
            return
        with _suppress_stderr_fd(_alsa_suppress_stderr(self._alsa)):
            result = self._alsa.lib.snd_seq_connect_from(
                self._seq, self._port, connection.client, connection.port
            )
        if result < 0 and result != -16:
            raise MidiOutputError(
                f"No se pudo conectar la entrada a {connection.name}: {self._alsa.error(result)}"
            )
        self._connected[key] = connection
        self._current = connection
        self._timer.start()

    def disconnect_from(self, connection: MidiConnection | str) -> None:
        if isinstance(connection, str):
            candidates = [port for port in self.connected_connections() if port.matches(connection)]
            if not candidates:
                raise MidiOutputError(f"No hay una conexion ALSA de entrada con: {connection}")
            connection = candidates[0]
        if connection.client is None or connection.port is None:
            raise MidiOutputError(f"Puerto ALSA invalido: {connection.name}")
        key = (connection.client, connection.port)
        if key not in self._connected:
            return
        with _suppress_stderr_fd(_alsa_suppress_stderr(self._alsa)):
            result = self._alsa.lib.snd_seq_disconnect_from(
                self._seq, self._port, connection.client, connection.port
            )
        if result < 0 and result != -2:
            raise MidiOutputError(
                f"No se pudo desconectar la entrada de {connection.name}: {self._alsa.error(result)}"
            )
        self._connected.pop(key, None)
        self._current = next(iter(self._connected.values()), None)
        if self._current is None:
            self._timer.stop()

    def disconnect_all(self) -> None:
        for connection in list(self._connected.values()):
            self.disconnect_from(connection)

    def connected_connections(self) -> list[MidiConnection]:
        return list(self._connected.values())

    def current_connection(self) -> MidiConnection | None:
        return self._current

    def close(self) -> None:
        self._timer.stop()
        if self._seq:
            self.disconnect_all()
            if self._port >= 0:
                self._alsa.lib.snd_seq_delete_simple_port(self._seq, self._port)
                self._port = -1
            self._alsa.lib.snd_seq_close(self._seq)
            self._seq = ctypes.c_void_p()

    def _poll(self) -> None:
        if not self._seq:
            return
        while self._alsa.lib.snd_seq_event_input_pending(self._seq, 1) > 0:
            event_ptr = ctypes.POINTER(_SndSeqEvent)()
            result = self._alsa.lib.snd_seq_event_input(self._seq, ctypes.byref(event_ptr))
            if result < 0:
                break
            event = event_ptr.contents
            midi_event = self._convert_event(event)
            if midi_event is not None:
                self._emit_event(midi_event)

    @staticmethod
    def _convert_event(event: _SndSeqEvent) -> MidiEvent | None:
        event_type = int(event.type)
        if event_type == SND_SEQ_EVENT_NOTEON:
            note = event.data.note
            return MidiEvent(tick=0, kind="note_on", channel=int(note.channel), data=bytes([note.note, note.velocity]))
        if event_type == SND_SEQ_EVENT_NOTEOFF:
            note = event.data.note
            return MidiEvent(tick=0, kind="note_off", channel=int(note.channel), data=bytes([note.note, note.velocity]))
        if event_type == SND_SEQ_EVENT_KEYPRESS:
            note = event.data.note
            return MidiEvent(tick=0, kind="key_pressure", channel=int(note.channel), data=bytes([note.note, note.velocity]))
        if event_type == SND_SEQ_EVENT_CONTROLLER:
            control = event.data.control
            return MidiEvent(
                tick=0,
                kind="control_change",
                channel=int(control.channel),
                data=bytes([int(control.param) & 0x7F, int(control.value) & 0x7F]),
            )
        if event_type == SND_SEQ_EVENT_PGMCHANGE:
            control = event.data.control
            return MidiEvent(
                tick=0,
                kind="program_change",
                channel=int(control.channel),
                data=bytes([int(control.value) & 0x7F]),
            )
        if event_type == SND_SEQ_EVENT_CHANPRESS:
            control = event.data.control
            return MidiEvent(
                tick=0,
                kind="channel_pressure",
                channel=int(control.channel),
                data=bytes([int(control.value) & 0x7F]),
            )
        if event_type == SND_SEQ_EVENT_PITCHBEND:
            control = event.data.control
            value = (int(control.value) + 8192) & 0x3FFF
            return MidiEvent(
                tick=0,
                kind="pitch_bend",
                channel=int(control.channel),
                data=bytes([value & 0x7F, (value >> 7) & 0x7F]),
            )
        if event_type == SND_SEQ_EVENT_SYSEX:
            length = int(event.data.ext.len)
            pointer = event.data.ext.ptr
            if length and pointer:
                return MidiEvent(tick=0, kind="sysex", data=ctypes.string_at(pointer, length))
        return None

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass


def list_alsa_input_ports() -> list[MidiConnection]:
    alsa = _AlsaLib()
    seq = ctypes.c_void_p()
    with _suppress_stderr_fd(_alsa_suppress_stderr(alsa)):
        result = alsa.lib.snd_seq_open(ctypes.byref(seq), b"default", SND_SEQ_OPEN_INPUT, 0)
    if result < 0:
        raise MidiOutputError(f"No se pudo abrir ALSA sequencer: {alsa.error(result)}")
    try:
        client = alsa.lib.snd_seq_client_id(seq)
        return _list_alsa_input_ports(alsa, seq, client)
    finally:
        alsa.lib.snd_seq_close(seq)


def _list_alsa_input_ports(alsa: _AlsaLib, seq: ctypes.c_void_p, own_client: int) -> list[MidiConnection]:
    client_info = ctypes.c_void_p()
    result = alsa.lib.snd_seq_client_info_malloc(ctypes.byref(client_info))
    if result < 0:
        raise MidiOutputError(f"No se pudo reservar informacion de clientes ALSA: {alsa.error(result)}")
    ports: list[MidiConnection] = []
    try:
        alsa.lib.snd_seq_client_info_set_client(client_info, -1)
        while alsa.lib.snd_seq_query_next_client(seq, client_info) >= 0:
            client = alsa.lib.snd_seq_client_info_get_client(client_info)
            if client == own_client:
                continue
            client_name = _decode_alsa_string(alsa.lib.snd_seq_client_info_get_name(client_info))
            ports.extend(_list_client_input_ports(alsa, seq, client, client_name))
    finally:
        alsa.lib.snd_seq_client_info_free(client_info)
    return ports


def _list_client_input_ports(
    alsa: _AlsaLib, seq: ctypes.c_void_p, client: int, client_name: str
) -> list[MidiConnection]:
    port_info = ctypes.c_void_p()
    result = alsa.lib.snd_seq_port_info_malloc(ctypes.byref(port_info))
    if result < 0:
        raise MidiOutputError(f"No se pudo reservar informacion de puertos ALSA: {alsa.error(result)}")
    ports: list[MidiConnection] = []
    try:
        alsa.lib.snd_seq_port_info_set_client(port_info, client)
        alsa.lib.snd_seq_port_info_set_port(port_info, -1)
        while alsa.lib.snd_seq_query_next_port(seq, port_info) >= 0:
            capability = alsa.lib.snd_seq_port_info_get_capability(port_info)
            required = SND_SEQ_PORT_CAP_READ | SND_SEQ_PORT_CAP_SUBS_READ
            if capability & required != required:
                continue
            port = alsa.lib.snd_seq_port_info_get_port(port_info)
            port_name = _decode_alsa_string(alsa.lib.snd_seq_port_info_get_name(port_info))
            ports.append(
                MidiConnection(
                    driver="alsa",
                    name=f"{client}:{port} {client_name}: {port_name}",
                    client=client,
                    port=port,
                    client_name=client_name,
                    port_name=port_name,
                    capability=capability,
                )
            )
    finally:
        alsa.lib.snd_seq_port_info_free(port_info)
    return ports


class NetworkMidiInput(MidiInput):
    driver = "network"
    STR_ADDRESS_IPV4 = "225.0.0.37"
    STR_ADDRESS_IPV6 = "ff12::37"
    MULTICAST_PORT = 21928
    LAST_PORT = 21948

    def __init__(self, name: str = "MIDI In", parent: QObject | None = None) -> None:
        super().__init__(name, parent)
        self._ipv6 = False
        self._group = QHostAddress(self.STR_ADDRESS_IPV4)
        self._interface: QNetworkInterface | None = None
        self._socket: QUdpSocket | None = None
        self._current: MidiConnection | None = None

    def initialize(self, settings: object | None = None, *, ipv6: bool | None = None, address: str | None = None, interface: str | None = None) -> None:
        if settings is not None:
            group = "Network"
            getter = getattr(settings, "value", None)
            if callable(getter):
                ipv6 = bool(getter(f"{group}/ipv6", ipv6 or False))
                address = str(getter(f"{group}/address", address or "")) or address
                interface = str(getter(f"{group}/interface", interface or "")) or interface
        if ipv6 is not None:
            self._ipv6 = bool(ipv6)
        if address:
            self._group = QHostAddress(address)
        elif ipv6 is not None:
            self._group = QHostAddress(self.STR_ADDRESS_IPV6 if self._ipv6 else self.STR_ADDRESS_IPV4)
        if interface:
            self._interface = QNetworkInterface.interfaceFromName(interface)

    def connections(self, advanced: bool = False) -> list[MidiConnection]:
        del advanced
        return [
            MidiConnection(driver="network", name=str(port), port=port, port_name="MIDI In")
            for port in range(self.MULTICAST_PORT, self.LAST_PORT)
        ]

    def open(self, connection: object | None = None) -> None:
        if isinstance(connection, str):
            candidates = [port for port in self.connections() if port.matches(connection)]
            if not candidates:
                raise MidiOutputError(f"No se encontro el puerto de red MIDI: {connection}")
            connection = candidates[0]
        if connection is None:
            connection = MidiConnection(driver="network", name=str(self.MULTICAST_PORT), port=self.MULTICAST_PORT)
        port = getattr(connection, "port", None)
        if port is None:
            try:
                port = int(str(getattr(connection, "name", connection)))
            except (TypeError, ValueError):
                port = self.MULTICAST_PORT
        socket = QUdpSocket(self)
        bind_mode = QUdpSocket.BindFlag.ShareAddress
        result = socket.bind(
            QHostAddress.SpecialAddress.AnyIPv6 if self._ipv6 else QHostAddress.SpecialAddress.AnyIPv4,
            int(port),
            bind_mode,
        )
        if not result:
            raise MidiOutputError(f"No se pudo enlazar el puerto UDP MIDI: {socket.errorString()}")
        if self._interface is not None and self._interface.isValid():
            joined = socket.joinMulticastGroup(self._group, self._interface)
        else:
            joined = socket.joinMulticastGroup(self._group)
        if not joined:
            socket.close()
            raise MidiOutputError(f"No se pudo unirse al grupo multicast MIDI: {socket.errorString()}")
        self._socket = socket
        self._current = connection
        socket.readyRead.connect(self._read_pending)

    def _read_pending(self) -> None:
        if self._socket is None:
            return
        while self._socket.hasPendingDatagrams():
            datagram = self._socket.receiveDatagram()
            for event in self._parser.parse(bytes(datagram.data())):
                self._emit_event(event)

    def close(self) -> None:
        if self._socket is not None:
            self._socket.close()
            self._socket.deleteLater()
            self._socket = None
        self._current = None

    def current_connection(self) -> MidiConnection | None:
        return self._current


class NetworkMidiOutput(MidiOutputCompat, QObject):
    eventSent = pyqtSignal(object)
    driver = "network"
    STR_ADDRESS_IPV4 = NetworkMidiInput.STR_ADDRESS_IPV4
    STR_ADDRESS_IPV6 = NetworkMidiInput.STR_ADDRESS_IPV6
    MULTICAST_PORT = NetworkMidiInput.MULTICAST_PORT
    LAST_PORT = NetworkMidiInput.LAST_PORT

    def __init__(self, name: str = "MIDI Out", parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.name = name
        self._ipv6 = False
        self._group = QHostAddress(self.STR_ADDRESS_IPV4)
        self._interface: QNetworkInterface | None = None
        self._socket: QUdpSocket | None = None
        self._current: MidiConnection | None = None
        self._port = 0

    def initialize(self, settings: object | None = None, *, ipv6: bool | None = None, address: str | None = None, interface: str | None = None) -> None:
        if settings is not None:
            getter = getattr(settings, "value", None)
            if callable(getter):
                ipv6 = bool(getter("Network/ipv6", ipv6 or False))
                address = str(getter("Network/address", address or "")) or address
                interface = str(getter("Network/interface", interface or "")) or interface
        if ipv6 is not None:
            self._ipv6 = bool(ipv6)
        if address:
            self._group = QHostAddress(address)
        elif ipv6 is not None:
            self._group = QHostAddress(self.STR_ADDRESS_IPV6 if self._ipv6 else self.STR_ADDRESS_IPV4)
        if interface:
            self._interface = QNetworkInterface.interfaceFromName(interface)

    def connections(self, advanced: bool = False) -> list[MidiConnection]:
        del advanced
        return [
            MidiConnection(driver="network", name=str(port), port=port, port_name="MIDI Out")
            for port in range(self.MULTICAST_PORT, self.LAST_PORT)
        ]

    def open(self, connection: object | None = None) -> None:
        if isinstance(connection, str):
            candidates = [port for port in self.connections() if port.matches(connection)]
            if not candidates:
                raise MidiOutputError(f"No se encontro el puerto de red MIDI: {connection}")
            connection = candidates[0]
        if connection is None:
            connection = MidiConnection(driver="network", name=str(self.MULTICAST_PORT), port=self.MULTICAST_PORT)
        port = getattr(connection, "port", None)
        if port is None:
            try:
                port = int(str(getattr(connection, "name", connection)))
            except (TypeError, ValueError):
                port = self.MULTICAST_PORT
        socket = QUdpSocket(self)
        if not socket.bind(
            QHostAddress.SpecialAddress.AnyIPv6 if self._ipv6 else QHostAddress.SpecialAddress.AnyIPv4, 0
        ):
            raise MidiOutputError(f"No se pudo enlazar el socket UDP MIDI: {socket.errorString()}")
        socket.setSocketOption(QAbstractSocket.SocketOption.MulticastTtlOption, 1)
        if self._interface is not None and self._interface.isValid():
            socket.setMulticastInterface(self._interface)
        self._socket = socket
        self._port = int(port)
        self._current = connection

    def close(self) -> None:
        if self._socket is not None:
            self._socket.close()
            self._socket.deleteLater()
            self._socket = None
        self._current = None

    def current_connection(self) -> MidiConnection | None:
        return self._current

    def connect_to(self, connection: MidiConnection | str) -> None:
        self.open(connection)

    def send_event(self, event: object) -> None:
        if self._socket is None:
            return
        data = event_to_midi_bytes(event)
        if data:
            self._socket.writeDatagram(data, self._group, self._port)
            self.eventSent.emit(event)

    def all_notes_off(self) -> None:
        for channel in range(MIDI_STD_CHANNELS):
            self.send_event(MidiEvent(tick=0, kind="control_change", channel=channel, data=bytes([123, 0])))
            self.send_event(MidiEvent(tick=0, kind="control_change", channel=channel, data=bytes([120, 0])))

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass
