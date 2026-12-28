"""Minimal Standard MIDI File reader used by the PyQt6 port.

The original Drumstick file library supports SMF, RIFF MIDI, and Cakewalk WRK.
This module starts with SMF because it unlocks dmidiplayer's main workflow and
keeps the first Python version dependency-free on Debian 12. It also supports
the common RIFF/RMID wrapper used by some MIDI collections. Optional uchardet
text-encoding detection is shared with the Sequence model.
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field
from pathlib import Path
import struct

from .uchardet import CharsetDetector, normalize_encoding

WRK_HEADER = b"CAKEWALK"
WRK_CHUNK_NAMES: dict[int, str] = {
    1: "TRACK_CHUNK",
    2: "STREAM_CHUNK",
    3: "VARS_CHUNK",
    4: "TEMPO_CHUNK",
    5: "METER_CHUNK",
    6: "SYSEX_CHUNK",
    7: "MEMRGN_CHUNK",
    8: "COMMENTS_CHUNK",
    9: "TRKOFFS_CHUNK",
    10: "TIMEBASE_CHUNK",
    11: "TIMEFMT_CHUNK",
    12: "TRKREPS_CHUNK",
    14: "TRKPATCH_CHUNK",
    15: "NTEMPO_CHUNK",
    16: "THRU_CHUNK",
    18: "LYRICS_CHUNK",
    19: "TRKVOL_CHUNK",
    20: "SYSEX2_CHUNK",
    21: "MARKERS_CHUNK",
    22: "STRTAB_CHUNK",
    23: "METERKEY_CHUNK",
    24: "TRKNAME_CHUNK",
    26: "VARIABLE_CHUNK",
    27: "NTRKOFS_CHUNK",
    30: "TRKBANK_CHUNK",
    36: "NTRACK_CHUNK",
    44: "NSYSEX_CHUNK",
    45: "NSTREAM_CHUNK",
    49: "SGMNT_CHUNK",
    74: "SOFTVER_CHUNK",
    255: "END_CHUNK",
}


class MidiFileError(ValueError):
    """Raised when a MIDI file cannot be parsed."""


@dataclass(frozen=True, slots=True)
class _WrkHeader:
    major_version: int
    minor_version: int
    first_chunk_id: int | None = None
    first_chunk_length: int | None = None
    timebase: int | None = None
    software_version: str | None = None
    track_number: int | None = None
    track_name: str | None = None
    classic_track_number: int | None = None
    classic_track_name: str | None = None
    classic_track_channel: int | None = None
    classic_track_patch: int | None = None
    classic_track_selected: bool | None = None
    classic_track_muted: bool | None = None
    classic_track_loop: bool | None = None
    comments: str | None = None
    track_volume_track: int | None = None
    track_volume: int | None = None
    track_bank_track: int | None = None
    track_bank: int | None = None
    track_patch_track: int | None = None
    track_patch: int | None = None
    track_offset_track: int | None = None
    track_offset: int | None = None
    track_repetitions_track: int | None = None
    track_repetitions: int | None = None
    time_format: int | None = None
    time_format_offset: int | None = None
    new_track_offset_track: int | None = None
    new_track_offset: int | None = None
    track_chunk_number: int | None = None
    track_chunk_name: str | None = None
    track_chunk_channel: int | None = None
    track_chunk_patch: int | None = None
    marker_count: int | None = None
    first_marker_time: int | None = None
    first_marker_smpte: int | None = None
    first_marker_name: str | None = None
    segment_track: int | None = None
    segment_offset: int | None = None
    segment_name: str | None = None
    segment_events: int | None = None
    lyrics_stream_track: int | None = None
    lyrics_stream_events: int | None = None
    stream_track: int | None = None
    stream_events: int | None = None
    first_stream_time: int | None = None
    first_stream_status: int | None = None
    first_stream_data1: int | None = None
    first_stream_data2: int | None = None
    first_stream_duration: int | None = None
    new_stream_track: int | None = None
    new_stream_name: str | None = None
    new_stream_events: int | None = None
    string_table_rows: int | None = None
    first_string_table_name: str | None = None
    first_string_table_index: int | None = None
    variable_name: str | None = None
    variable_data_length: int | None = None
    vars_now: int | None = None
    vars_from: int | None = None
    vars_thru: int | None = None
    vars_end_all_time: int | None = None
    thru_mode: int | None = None
    thru_port: int | None = None
    thru_channel: int | None = None
    thru_key_plus: int | None = None
    thru_vel_plus: int | None = None
    thru_local_port: int | None = None
    meter_key_count: int | None = None
    first_meter_measure: int | None = None
    first_meter_numerator: int | None = None
    first_meter_denominator: int | None = None
    first_key_alterations: int | None = None
    meter_count: int | None = None
    plain_meter_measure: int | None = None
    plain_meter_numerator: int | None = None
    plain_meter_denominator: int | None = None
    tempo_count: int | None = None
    first_tempo_time: int | None = None
    first_tempo_value: int | None = None
    new_tempo_count: int | None = None
    first_new_tempo_time: int | None = None
    first_new_tempo_value: int | None = None
    sysex_bank: int | None = None
    sysex_length: int | None = None
    sysex_autosend: bool | None = None
    sysex_name: str | None = None
    sysex2_bank: int | None = None
    sysex2_length: int | None = None
    sysex2_port: int | None = None
    sysex2_autosend: bool | None = None
    sysex2_name: str | None = None
    new_sysex_bank: int | None = None
    new_sysex_length: int | None = None
    new_sysex_port: int | None = None
    new_sysex_autosend: bool | None = None
    new_sysex_name: str | None = None


TEXT_META_TYPES = {0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07}


def decode_midi_text(data: bytes, preferred_encoding: str | None = None) -> str:
    if preferred_encoding is not None:
        return data.decode(preferred_encoding, errors="replace")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        pass
    if any(0x80 <= value <= 0x9F for value in data):
        try:
            return data.decode("cp1252")
        except UnicodeDecodeError:
            pass
    return data.decode("latin-1", errors="replace")


@dataclass(slots=True)
class MidiEvent:
    tick: int
    kind: str
    track: int | None = None
    channel: int | None = None
    data: bytes = b""
    meta_type: int | None = None
    encoding: str | None = None

    @property
    def text(self) -> str:
        return decode_midi_text(self.data, self.encoding)

    @property
    def tempo_us_per_quarter(self) -> int | None:
        if self.kind == "meta" and self.meta_type == 0x51 and len(self.data) == 3:
            return int.from_bytes(self.data, "big")
        return None


@dataclass(frozen=True, slots=True)
class TempoChange:
    tick: int
    microseconds_per_quarter: int


@dataclass(frozen=True, slots=True)
class TimeSignature:
    tick: int
    numerator: int
    denominator: int
    clocks_per_metronome: int
    thirty_seconds_per_quarter: int


@dataclass(frozen=True, slots=True)
class KeySignature:
    tick: int
    sharps_flats: int
    minor: bool


@dataclass(frozen=True, slots=True)
class TextEvent:
    track: int
    tick: int
    meta_type: int
    data: bytes
    encoding: str | None = None

    @property
    def text(self) -> str:
        return decode_midi_text(self.data, self.encoding)

    def decoded_text(self, preferred_encoding: str | None = None) -> str:
        return decode_midi_text(self.data, preferred_encoding or self.encoding)


@dataclass(slots=True)
class MidiTrack:
    events: list[MidiEvent] = field(default_factory=list)
    name: str = ""
    instrument_name: str = ""
    name_data: bytes = b""
    instrument_name_data: bytes = b""


@dataclass(slots=True)
class MidiFile:
    path: Path
    format: int
    division: int
    tracks: list[MidiTrack]
    info: dict[str, str] = field(default_factory=dict)
    info_data: dict[str, bytes] = field(default_factory=dict)
    detected_charset: str | None = None
    detected_encoding: str | None = None
    _events_cache: list[MidiEvent] | None = field(default=None, init=False, repr=False)
    _length_ticks_cache: int | None = field(default=None, init=False, repr=False)
    _tempo_changes_cache: list[TempoChange] | None = field(default=None, init=False, repr=False)
    # (start tick, microseconds per quarter note, start time in microseconds)
    _tempo_segments_cache: list[tuple[int, int, int]] | None = field(default=None, init=False, repr=False)
    _tempo_segment_ticks_cache: list[int] | None = field(default=None, init=False, repr=False)
    _tempo_segment_times_cache: list[int] | None = field(default=None, init=False, repr=False)
    _time_signatures_cache: list[TimeSignature] | None = field(default=None, init=False, repr=False)
    _key_signatures_cache: list[KeySignature] | None = field(default=None, init=False, repr=False)
    _text_events_cache: list[TextEvent] | None = field(default=None, init=False, repr=False)
    _length_microseconds_cache: int | None = field(default=None, init=False, repr=False)
    _bar_count_cache: int | None = field(default=None, init=False, repr=False)
    _title_cache: str | None = field(default=None, init=False, repr=False)

    def decode_text(self, data: bytes, preferred_encoding: str | None = None) -> str:
        """Decode one text record using an override or this file's detection."""
        return decode_midi_text(data, preferred_encoding or self.detected_encoding)

    @property
    def events(self) -> list[MidiEvent]:
        if self._events_cache is None:
            self._events_cache = sorted((event for track in self.tracks for event in track.events), key=lambda e: e.tick)
        return self._events_cache

    @property
    def length_ticks(self) -> int:
        if self._length_ticks_cache is None:
            self._length_ticks_cache = max((event.tick for event in self.events), default=0)
        return self._length_ticks_cache

    @property
    def tempo_changes(self) -> list[TempoChange]:
        if self._tempo_changes_cache is not None:
            return self._tempo_changes_cache
        changes = [
            TempoChange(event.tick, tempo)
            for event in self.events
            if (tempo := event.tempo_us_per_quarter) is not None
        ]
        if not changes or changes[0].tick > 0:
            changes.insert(0, TempoChange(0, 500_000))
        elif changes[0].tick == 0 and changes[0].microseconds_per_quarter != 500_000:
            changes.insert(0, TempoChange(0, 500_000))
        self._tempo_changes_cache = _dedupe_tempo_changes(changes)
        return self._tempo_changes_cache

    @property
    def time_signatures(self) -> list[TimeSignature]:
        if self._time_signatures_cache is not None:
            return self._time_signatures_cache
        signatures: list[TimeSignature] = []
        for event in self.events:
            if event.kind == "meta" and event.meta_type == 0x58 and len(event.data) >= 4:
                signatures.append(
                    TimeSignature(
                        tick=event.tick,
                        numerator=event.data[0],
                        denominator=2 ** event.data[1],
                        clocks_per_metronome=event.data[2],
                        thirty_seconds_per_quarter=event.data[3],
                    )
                )
        self._time_signatures_cache = signatures
        return self._time_signatures_cache

    @property
    def key_signatures(self) -> list[KeySignature]:
        if self._key_signatures_cache is not None:
            return self._key_signatures_cache
        signatures: list[KeySignature] = []
        for event in self.events:
            if event.kind == "meta" and event.meta_type == 0x59 and len(event.data) >= 2:
                sf = event.data[0]
                if sf >= 128:
                    sf -= 256
                signatures.append(KeySignature(tick=event.tick, sharps_flats=sf, minor=bool(event.data[1])))
        self._key_signatures_cache = signatures
        return self._key_signatures_cache

    @property
    def text_events(self) -> list[TextEvent]:
        if self._text_events_cache is None:
            text_events: list[TextEvent] = []
            for track_number, track in enumerate(self.tracks):
                for event in track.events:
                    if event.kind == "meta" and event.meta_type in TEXT_META_TYPES:
                        text_events.append(
                            TextEvent(
                                track_number,
                                event.tick,
                                event.meta_type,
                                event.data,
                                self.detected_encoding,
                            )
                        )
            self._text_events_cache = sorted(text_events, key=lambda event: (event.tick, event.track, event.meta_type))
        return self._text_events_cache

    @property
    def length_microseconds(self) -> int:
        if self._length_microseconds_cache is None:
            self._length_microseconds_cache = self.tick_to_microseconds(self.length_ticks)
        return self._length_microseconds_cache

    @property
    def title(self) -> str:
        if self._title_cache is not None:
            return self._title_cache
        for event in self.events:
            if event.kind == "meta" and event.meta_type in (0x03, 0x01):
                text = self.decode_text(event.data).strip()
                if text:
                    self._title_cache = text
                    return self._title_cache
        info_name_data = self.info_data.get("Name", b"")
        if info_name_data:
            self._title_cache = self.decode_text(info_name_data).strip()
            return self._title_cache
        info_name = self.info.get("Name", "").strip()
        if info_name:
            self._title_cache = info_name
            return self._title_cache
        self._title_cache = self.path.name
        return self._title_cache

    @property
    def _tempo_segments(self) -> list[tuple[int, int, int]]:
        """Tempo map as ``(start_tick, tempo_us_per_quarter, start_us)``.

        ``start_us`` is the exact, integer-rounded time of ``start_tick``.
        Using one shared table for both directions guarantees that
        :meth:`microseconds_to_tick` is the inverse of
        :meth:`tick_to_microseconds` across tempo changes.  The earlier
        implementation forgot the tempo in effect at tick 0, so seeking
        produced a position that drifted (and could even pass the song end).
        """
        if self._tempo_segments_cache is not None:
            return self._tempo_segments_cache
        ticks_per_quarter = self.division
        if ticks_per_quarter <= 0:
            raise MidiFileError("Invalid MIDI division")

        changes = self.tempo_changes
        index = 0
        tempo = 500_000
        while index < len(changes) and changes[index].tick <= 0:
            tempo = changes[index].microseconds_per_quarter
            index += 1
        segments: list[tuple[int, int, int]] = [(0, tempo, 0)]
        previous_tick, previous_tempo, previous_us = segments[0]
        for change in changes[index:]:
            elapsed = previous_us + ((change.tick - previous_tick) * previous_tempo) // ticks_per_quarter
            segments.append((change.tick, change.microseconds_per_quarter, elapsed))
            previous_tick = change.tick
            previous_tempo = change.microseconds_per_quarter
            previous_us = elapsed
        self._tempo_segments_cache = segments
        self._tempo_segment_ticks_cache = [segment[0] for segment in segments]
        self._tempo_segment_times_cache = [segment[2] for segment in segments]
        return segments

    def tick_to_microseconds(self, tick: int) -> int:
        if tick <= 0:
            return 0
        if self.division & 0x8000:
            return _smpte_tick_to_microseconds(self.division, tick)

        ticks_per_quarter = self.division
        if ticks_per_quarter <= 0:
            raise MidiFileError("Invalid MIDI division")

        segments = self._tempo_segments
        segment_ticks = self._tempo_segment_ticks_cache or [segment[0] for segment in segments]
        index = max(0, bisect_right(segment_ticks, tick) - 1)
        start_tick, tempo, start_us = segments[index]
        return start_us + ((tick - start_tick) * tempo) // ticks_per_quarter

    def event_microseconds(self, event: MidiEvent) -> int:
        return self.tick_to_microseconds(event.tick)

    def microseconds_to_tick(self, microseconds: int) -> int:
        if microseconds <= 0:
            return 0
        if microseconds >= self.length_microseconds:
            return self.length_ticks
        if self.division & 0x8000:
            return _smpte_microseconds_to_tick(self.division, microseconds)

        ticks_per_quarter = self.division
        if ticks_per_quarter <= 0:
            raise MidiFileError("Invalid MIDI division")

        segments = self._tempo_segments
        segment_times = self._tempo_segment_times_cache or [segment[2] for segment in segments]
        index = max(0, bisect_right(segment_times, microseconds) - 1)
        start_tick, tempo, start_us = segments[index]
        return start_tick + ((microseconds - start_us) * ticks_per_quarter) // tempo

    def tempo_at_tick(self, tick: int) -> int:
        if self.division & 0x8000:
            return 500_000
        changes = self.tempo_changes
        index = bisect_right([change.tick for change in changes], max(0, tick)) - 1
        return changes[max(0, index)].microseconds_per_quarter

    def bpm_at_tick(self, tick: int) -> float:
        tempo = self.tempo_at_tick(tick)
        if tempo <= 0:
            return 120.0
        return 60_000_000 / tempo

    @property
    def bar_count(self) -> int:
        if self._bar_count_cache is None:
            self._bar_count_cache = self._bar_number_for_tick(self.length_ticks, round_up=True)
        return self._bar_count_cache

    def bar_number_at_tick(self, tick: int) -> int:
        return min(self.bar_count, self._bar_number_for_tick(tick, round_up=False))

    def tick_for_bar(self, bar_number: int) -> int:
        target = max(1, bar_number) - 1
        segment_start = 0
        ticks_per_bar = self._ticks_per_bar(self._initial_time_signature())
        for signature in self._time_signature_changes_after_zero():
            segment_bars = max(0, (signature.tick - segment_start) // ticks_per_bar)
            if target < segment_bars:
                return min(self.length_ticks, segment_start + target * ticks_per_bar)
            target -= segment_bars
            segment_start = signature.tick
            ticks_per_bar = self._ticks_per_bar(signature)
        return min(self.length_ticks, segment_start + target * ticks_per_bar)

    def _bar_number_for_tick(self, tick: int, round_up: bool) -> int:
        tick = max(0, tick)
        bar_index = 0
        segment_start = 0
        ticks_per_bar = self._ticks_per_bar(self._initial_time_signature())
        for signature in self._time_signature_changes_after_zero():
            if signature.tick >= tick:
                break
            segment_ticks = max(0, signature.tick - segment_start)
            bar_index += _divide_ticks_by_bar(segment_ticks, ticks_per_bar, round_up=False)
            segment_start = signature.tick
            ticks_per_bar = self._ticks_per_bar(signature)
        segment_ticks = max(0, tick - segment_start)
        bar_index += _divide_ticks_by_bar(segment_ticks, ticks_per_bar, round_up=round_up)
        return max(1, bar_index + 1 if not round_up else bar_index)

    def _time_signature_changes_after_zero(self) -> list[TimeSignature]:
        return [signature for signature in self.time_signatures if signature.tick > 0]

    def _initial_time_signature(self) -> TimeSignature:
        initial = _default_time_signature()
        for signature in self.time_signatures:
            if signature.tick > 0:
                break
            initial = signature
        return initial

    def _ticks_per_bar(self, signature: TimeSignature) -> int:
        if self.division & 0x8000:
            return max(1, self.division & 0xFF)
        ticks = (self.division * signature.numerator * 4) // signature.denominator
        return max(1, ticks)

    def write(self, file_name: str | Path) -> Path:
        """Write this file as a Standard MIDI File."""
        return write_smf(self, file_name)

    def write_to_file(self, file_name: str | Path) -> Path:
        return self.write(file_name)

    writeToFile = write_to_file


class _Reader:
    def __init__(self, data: bytes) -> None:
        self._data = data
        self._pos = 0

    def read(self, size: int) -> bytes:
        if self._pos + size > len(self._data):
            raise MidiFileError("Unexpected end of file")
        out = self._data[self._pos : self._pos + size]
        self._pos += size
        return out

    def read_u16(self) -> int:
        return struct.unpack(">H", self.read(2))[0]

    def read_u16_le(self) -> int:
        return struct.unpack("<H", self.read(2))[0]

    def read_u32(self) -> int:
        return struct.unpack(">I", self.read(4))[0]

    def read_u32_le(self) -> int:
        return struct.unpack("<I", self.read(4))[0]

    def read_varlen(self) -> int:
        value = 0
        for _ in range(4):
            byte = self.read(1)[0]
            value = (value << 7) | (byte & 0x7F)
            if not byte & 0x80:
                return value
        raise MidiFileError("Invalid variable-length quantity")

    @property
    def remaining(self) -> int:
        return len(self._data) - self._pos


def read_smf(file_name: str | Path) -> MidiFile:
    path = Path(file_name)
    return _read_midi_file_bytes(path.read_bytes(), path)


def _read_midi_file_bytes(data: bytes, path: Path) -> MidiFile:
    if _looks_like_wrk(data, path):
        header = _read_wrk_header(data, path)
        details = f"detected version {header.major_version}.{header.minor_version}"
        if header.timebase is not None:
            details += f", timebase {header.timebase}"
        if header.software_version:
            details += f", saved by {header.software_version}"
        if header.track_number is not None and header.track_name:
            details += f", track {header.track_number + 1} '{header.track_name}'"
        if header.classic_track_number is not None:
            details += f", classic track {header.classic_track_number + 1}"
            if header.classic_track_name:
                details += f" '{header.classic_track_name}'"
            if header.classic_track_channel is not None:
                details += f" channel {header.classic_track_channel + 1}"
            if header.classic_track_patch is not None:
                details += f" patch {header.classic_track_patch}"
            flags: list[str] = []
            if header.classic_track_selected:
                flags.append("selected")
            if header.classic_track_muted:
                flags.append("muted")
            if header.classic_track_loop:
                flags.append("loop")
            if flags:
                details += " " + ",".join(flags)
        if header.comments:
            details += f", comments '{header.comments}'"
        if header.track_volume_track is not None and header.track_volume is not None:
            details += f", track {header.track_volume_track + 1} volume {header.track_volume}"
        if header.track_bank_track is not None and header.track_bank is not None:
            details += f", track {header.track_bank_track + 1} bank {header.track_bank}"
        if header.track_patch_track is not None and header.track_patch is not None:
            details += f", track {header.track_patch_track + 1} patch {header.track_patch}"
        if header.track_offset_track is not None and header.track_offset is not None:
            details += f", track {header.track_offset_track + 1} offset {header.track_offset}"
        if (
            header.track_repetitions_track is not None
            and header.track_repetitions is not None
        ):
            details += (
                f", track {header.track_repetitions_track + 1} repetitions "
                f"{header.track_repetitions}"
            )
        if header.time_format is not None and header.time_format_offset is not None:
            details += (
                f", time format {header.time_format}"
                f" offset {header.time_format_offset}"
            )
        if (
            header.new_track_offset_track is not None
            and header.new_track_offset is not None
        ):
            details += (
                f", track {header.new_track_offset_track + 1} "
                f"new offset {header.new_track_offset}"
            )
        if header.track_chunk_number is not None:
            details += f", track {header.track_chunk_number + 1}"
            if header.track_chunk_name:
                details += f" '{header.track_chunk_name}'"
            if header.track_chunk_channel is not None:
                details += f" channel {header.track_chunk_channel + 1}"
            if header.track_chunk_patch is not None:
                details += f" patch {header.track_chunk_patch}"
        if header.marker_count is not None:
            details += f", markers {header.marker_count}"
            if header.first_marker_time is not None:
                details += f" first at {header.first_marker_time}"
            if header.first_marker_smpte is not None:
                details += f" smpte {header.first_marker_smpte}"
            if header.first_marker_name:
                details += f" '{header.first_marker_name}'"
        if header.segment_track is not None:
            details += f", segment track {header.segment_track + 1}"
            if header.segment_offset is not None:
                details += f" offset {header.segment_offset}"
            if header.segment_name:
                details += f" '{header.segment_name}'"
            if header.segment_events is not None:
                details += f" events {header.segment_events}"
        if header.lyrics_stream_track is not None:
            details += f", lyrics track {header.lyrics_stream_track + 1}"
            if header.lyrics_stream_events is not None:
                details += f" events {header.lyrics_stream_events}"
        if header.stream_track is not None:
            details += f", classic stream track {header.stream_track + 1}"
            if header.stream_events is not None:
                details += f" events {header.stream_events}"
            if header.first_stream_status is not None:
                first_kind = header.first_stream_status & 0xF0
                first_channel = (header.first_stream_status & 0x0F) + 1
                if first_kind == 0x90:
                    details += (
                        f" first note at {header.first_stream_time}"
                        f" ch {first_channel}"
                        f" key {header.first_stream_data1}"
                        f" vel {header.first_stream_data2}"
                        f" dur {header.first_stream_duration}"
                    )
                else:
                    details += (
                        f" first status 0x{header.first_stream_status:02X}"
                        f" at {header.first_stream_time}"
                    )
        if header.new_stream_track is not None:
            details += f", stream track {header.new_stream_track + 1}"
            if header.new_stream_name:
                details += f" '{header.new_stream_name}'"
            if header.new_stream_events is not None:
                details += f" events {header.new_stream_events}"
        if header.string_table_rows is not None:
            details += f", string table rows {header.string_table_rows}"
            if header.first_string_table_name is not None:
                details += f" first '{header.first_string_table_name}'"
            if header.first_string_table_index is not None:
                details += f" idx {header.first_string_table_index}"
        if header.variable_name is not None:
            details += f", variable '{header.variable_name}'"
            if header.variable_data_length is not None:
                details += f" bytes {header.variable_data_length}"
        if header.vars_now is not None:
            details += (
                f", now {header.vars_now}"
                f" from {header.vars_from}"
                f" thru {header.vars_thru}"
            )
            if header.vars_end_all_time is not None:
                details += f" end {header.vars_end_all_time}"
        if header.thru_mode is not None:
            details += (
                f", thru mode {header.thru_mode}"
                f" port {header.thru_port}"
                f" channel {header.thru_channel}"
                f" key+ {header.thru_key_plus}"
                f" vel+ {header.thru_vel_plus}"
                f" local {header.thru_local_port}"
            )
        if header.meter_key_count is not None:
            details += f", meter/key entries {header.meter_key_count}"
            if header.first_meter_measure is not None:
                details += (
                    f" first measure {header.first_meter_measure}"
                    f" {header.first_meter_numerator}/{header.first_meter_denominator}"
                    f" key {header.first_key_alterations}"
                )
        if header.meter_count is not None:
            details += f", meter entries {header.meter_count}"
            if header.plain_meter_measure is not None:
                details += (
                    f" first measure {header.plain_meter_measure}"
                    f" {header.plain_meter_numerator}/{header.plain_meter_denominator}"
                )
        if header.tempo_count is not None:
            details += f", tempo entries {header.tempo_count}"
            if header.first_tempo_time is not None:
                details += (
                    f" first at {header.first_tempo_time}"
                    f" tempo {header.first_tempo_value}"
                )
        if header.new_tempo_count is not None:
            details += f", new tempo entries {header.new_tempo_count}"
            if header.first_new_tempo_time is not None:
                details += (
                    f" first at {header.first_new_tempo_time}"
                    f" tempo {header.first_new_tempo_value}"
                )
        if header.sysex_bank is not None:
            details += (
                f", classic sysex bank {header.sysex_bank}"
                f" bytes {header.sysex_length}"
            )
            if header.sysex_autosend is not None:
                details += f" autosend {int(header.sysex_autosend)}"
            if header.sysex_name:
                details += f" '{header.sysex_name}'"
        if header.sysex2_bank is not None:
            details += (
                f", sysex bank {header.sysex2_bank}"
                f" bytes {header.sysex2_length}"
                f" port {header.sysex2_port}"
            )
            if header.sysex2_autosend is not None:
                details += f" autosend {int(header.sysex2_autosend)}"
            if header.sysex2_name:
                details += f" '{header.sysex2_name}'"
        if header.new_sysex_bank is not None:
            details += (
                f", new sysex bank {header.new_sysex_bank}"
                f" bytes {header.new_sysex_length}"
                f" port {header.new_sysex_port}"
            )
            if header.new_sysex_autosend is not None:
                details += f" autosend {int(header.new_sysex_autosend)}"
            if header.new_sysex_name:
                details += f" '{header.new_sysex_name}'"
        if (
            header.first_chunk_id is not None
            and header.first_chunk_id != 0xFF
            and details == f"detected version {header.major_version}.{header.minor_version}"
        ):
            chunk_name = WRK_CHUNK_NAMES.get(header.first_chunk_id)
            details += (
                f", first chunk {header.first_chunk_id}"
            )
            if chunk_name:
                details += f" {chunk_name}"
            details += f" length {header.first_chunk_length}"
        return _read_wrk_file_bytes(data, path)
    info: dict[str, str] = {}
    info_data: dict[str, bytes] = {}
    if data.startswith(b"RIFF"):
        data, info, info_data = _unwrap_rmid_data(data)
    reader = _Reader(data)
    if reader.read(4) != b"MThd":
        raise MidiFileError("Not a Standard MIDI File")
    header_size = reader.read_u32()
    if header_size < 6:
        raise MidiFileError("Invalid MIDI header")
    midi_format = reader.read_u16()
    track_count = reader.read_u16()
    division = reader.read_u16()
    if header_size > 6:
        reader.read(header_size - 6)

    tracks: list[MidiTrack] = []
    for track_number in range(track_count):
        if reader.read(4) != b"MTrk":
            raise MidiFileError("Missing MIDI track chunk")
        track_size = reader.read_u32()
        tracks.append(_read_track(reader.read(track_size), track_number))
    midi = MidiFile(
        path=path,
        format=midi_format,
        division=division,
        tracks=tracks,
        info=info,
        info_data=info_data,
    )
    _finalize_midi_text_encoding(midi)
    return midi


def _unwrap_rmid_data(data: bytes) -> tuple[bytes, dict[str, str], dict[str, bytes]]:
    reader = _Reader(data)
    if reader.read(4) != b"RIFF":
        raise MidiFileError("Not a Standard MIDI File")
    riff_size = reader.read_u32_le()
    if reader.remaining < 4:
        raise MidiFileError("Unexpected end of file")
    form_type = reader.read(4)
    if form_type != b"RMID":
        raise MidiFileError("Unsupported RIFF MIDI form")

    info: dict[str, str] = {}
    info_data: dict[str, bytes] = {}
    midi_data: bytes | None = None
    container_limit = min(len(data), riff_size + 8)
    while reader._pos + 8 <= container_limit:
        chunk_id = reader.read(4)
        chunk_size = reader.read_u32_le()
        if reader._pos + chunk_size > container_limit:
            raise MidiFileError("Unexpected end of file")
        chunk_data = reader.read(chunk_size)
        if chunk_size % 2 and reader._pos < container_limit:
            reader.read(1)
        if chunk_id == b"data":
            midi_data = chunk_data
        elif chunk_id == b"LIST" and len(chunk_data) >= 4 and chunk_data[:4] == b"INFO":
            parsed_info, parsed_info_data = _parse_riff_info(chunk_data[4:])
            info.update(parsed_info)
            info_data.update(parsed_info_data)
    if midi_data is not None:
        return midi_data, info, info_data
    raise MidiFileError("RIFF MIDI data chunk not found")


def _parse_riff_info(data: bytes) -> tuple[dict[str, str], dict[str, bytes]]:
    key_map = {
        b"IALB": "Album",
        b"IARL": "Archival Location",
        b"IART": "Artist",
        b"ICMS": "Commissioned",
        b"ICMT": "Comments",
        b"ICOP": "Copyright",
        b"ICRD": "Creation date",
        b"IENG": "Engineer",
        b"IGNR": "Genre",
        b"IKEY": "Keywords",
        b"IMED": "Medium",
        b"INAM": "Name",
        b"IPRD": "Product",
        b"ISBJ": "Subject",
        b"ISFT": "Software",
        b"ISRC": "Source",
        b"ISR": "Source Form",
        b"ITCH": "Technician",
    }
    info: dict[str, str] = {}
    info_data: dict[str, bytes] = {}
    reader = _Reader(data)
    while reader.remaining >= 8:
        chunk_id = reader.read(4)
        chunk_size = reader.read_u32_le()
        if reader.remaining < chunk_size:
            break
        chunk_data = reader.read(chunk_size)
        if chunk_size % 2 and reader.remaining:
            reader.read(1)
        text = chunk_data.rstrip(b"\x00").decode("latin-1", errors="replace").strip()
        if not text:
            continue
        key = key_map.get(chunk_id, chunk_id.decode("latin-1", errors="replace"))
        info[key] = text
        info_data[key] = chunk_data.rstrip(b"\x00")
    return info, info_data


def _looks_like_wrk(data: bytes, path: Path) -> bool:
    return data.startswith(WRK_HEADER) or path.suffix.casefold() == ".wrk"


def _read_wrk_header(data: bytes, path: Path) -> _WrkHeader:
    if not data.startswith(WRK_HEADER):
        raise MidiFileError("Invalid Cakewalk WRK file format")
    if len(data) < len(WRK_HEADER) + 3:
        raise MidiFileError("Unexpected end of file")
    reader = _Reader(data)
    reader.read(len(WRK_HEADER))
    reader.read(1)  # reserved gap byte
    minor_version = reader.read(1)[0]
    major_version = reader.read(1)[0]
    if reader.remaining <= 0:
        return _WrkHeader(major_version=major_version, minor_version=minor_version)
    first_chunk_id = reader.read(1)[0]
    if first_chunk_id == 0xFF:
        return _WrkHeader(
            major_version=major_version,
            minor_version=minor_version,
            first_chunk_id=first_chunk_id,
            first_chunk_length=0,
        )
    if reader.remaining < 4:
        raise MidiFileError("Corrupted Cakewalk WRK file")
    first_chunk_length = reader.read_u32_le()
    if reader.remaining < first_chunk_length:
        raise MidiFileError("Corrupted Cakewalk WRK file")
    timebase: int | None = None
    software_version: str | None = None
    track_number: int | None = None
    track_name: str | None = None
    classic_track_number: int | None = None
    classic_track_name: str | None = None
    classic_track_channel: int | None = None
    classic_track_patch: int | None = None
    classic_track_selected: bool | None = None
    classic_track_muted: bool | None = None
    classic_track_loop: bool | None = None
    comments: str | None = None
    track_volume_track: int | None = None
    track_volume: int | None = None
    track_bank_track: int | None = None
    track_bank: int | None = None
    track_patch_track: int | None = None
    track_patch: int | None = None
    track_offset_track: int | None = None
    track_offset: int | None = None
    track_repetitions_track: int | None = None
    track_repetitions: int | None = None
    time_format: int | None = None
    time_format_offset: int | None = None
    new_track_offset_track: int | None = None
    new_track_offset: int | None = None
    track_chunk_number: int | None = None
    track_chunk_name: str | None = None
    track_chunk_channel: int | None = None
    track_chunk_patch: int | None = None
    marker_count: int | None = None
    first_marker_time: int | None = None
    first_marker_smpte: int | None = None
    first_marker_name: str | None = None
    segment_track: int | None = None
    segment_offset: int | None = None
    segment_name: str | None = None
    segment_events: int | None = None
    lyrics_stream_track: int | None = None
    lyrics_stream_events: int | None = None
    stream_track: int | None = None
    stream_events: int | None = None
    first_stream_time: int | None = None
    first_stream_status: int | None = None
    first_stream_data1: int | None = None
    first_stream_data2: int | None = None
    first_stream_duration: int | None = None
    new_stream_track: int | None = None
    new_stream_name: str | None = None
    new_stream_events: int | None = None
    string_table_rows: int | None = None
    first_string_table_name: str | None = None
    first_string_table_index: int | None = None
    variable_name: str | None = None
    variable_data_length: int | None = None
    vars_now: int | None = None
    vars_from: int | None = None
    vars_thru: int | None = None
    vars_end_all_time: int | None = None
    thru_mode: int | None = None
    thru_port: int | None = None
    thru_channel: int | None = None
    thru_key_plus: int | None = None
    thru_vel_plus: int | None = None
    thru_local_port: int | None = None
    meter_key_count: int | None = None
    first_meter_measure: int | None = None
    first_meter_numerator: int | None = None
    first_meter_denominator: int | None = None
    first_key_alterations: int | None = None
    meter_count: int | None = None
    plain_meter_measure: int | None = None
    plain_meter_numerator: int | None = None
    plain_meter_denominator: int | None = None
    tempo_count: int | None = None
    first_tempo_time: int | None = None
    first_tempo_value: int | None = None
    new_tempo_count: int | None = None
    first_new_tempo_time: int | None = None
    first_new_tempo_value: int | None = None
    sysex_bank: int | None = None
    sysex_length: int | None = None
    sysex_autosend: bool | None = None
    sysex_name: str | None = None
    sysex2_bank: int | None = None
    sysex2_length: int | None = None
    sysex2_port: int | None = None
    sysex2_autosend: bool | None = None
    sysex2_name: str | None = None
    new_sysex_bank: int | None = None
    new_sysex_length: int | None = None
    new_sysex_port: int | None = None
    new_sysex_autosend: bool | None = None
    new_sysex_name: str | None = None
    if first_chunk_id == 1:
        if first_chunk_length < 9:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        classic_track_number = reader.read_u16_le()
        primary_name_length = reader.read(1)[0]
        if reader.remaining < primary_name_length + 1:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        primary_name = reader.read(primary_name_length).decode("latin-1", errors="replace")
        alternate_name_length = reader.read(1)[0]
        if reader.remaining < alternate_name_length + 5:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        alternate_name = reader.read(alternate_name_length).decode("latin-1", errors="replace")
        classic_track_channel = reader.read(1)[0] & 0x0F
        classic_track_patch = reader.read(1)[0]
        reader.read(2)  # velocity and port
        flags = reader.read(1)[0]
        classic_track_selected = (flags & 0x01) != 0
        classic_track_muted = (flags & 0x02) != 0
        classic_track_loop = (flags & 0x04) != 0
        classic_track_name = primary_name or alternate_name or None
    elif first_chunk_id == 10:
        if first_chunk_length < 2:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        timebase = reader.read_u16_le()
    elif first_chunk_id == 74:
        if first_chunk_length < 1:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        text_length = reader.read(1)[0]
        if first_chunk_length - 1 < text_length:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        software_version = reader.read(text_length).decode("latin-1", errors="replace")
    elif first_chunk_id == 24:
        if first_chunk_length < 3:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        track_number = reader.read_u16_le()
        text_length = reader.read(1)[0]
        if first_chunk_length - 3 < text_length:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        track_name = reader.read(text_length).decode("latin-1", errors="replace")
    elif first_chunk_id == 8:
        if first_chunk_length < 2:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        text_length = reader.read_u16_le()
        if first_chunk_length - 2 < text_length:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        comments = reader.read(text_length).decode("latin-1", errors="replace")
    elif first_chunk_id == 19:
        if first_chunk_length < 4:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        track_volume_track = reader.read_u16_le()
        track_volume = reader.read_u16_le()
    elif first_chunk_id == 30:
        if first_chunk_length < 4:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        track_bank_track = reader.read_u16_le()
        track_bank = reader.read_u16_le()
    elif first_chunk_id == 14:
        if first_chunk_length < 3:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        track_patch_track = reader.read_u16_le()
        track_patch = reader.read(1)[0]
    elif first_chunk_id == 9:
        if first_chunk_length < 4:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        track_offset_track = reader.read_u16_le()
        track_offset = struct.unpack("<h", reader.read(2))[0]
    elif first_chunk_id == 12:
        if first_chunk_length < 4:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        track_repetitions_track = reader.read_u16_le()
        track_repetitions = reader.read_u16_le()
    elif first_chunk_id == 11:
        if first_chunk_length < 4:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        time_format = reader.read_u16_le()
        time_format_offset = reader.read_u16_le()
    elif first_chunk_id == 27:
        if first_chunk_length < 6:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        new_track_offset_track = reader.read_u16_le()
        new_track_offset = reader.read_u32_le()
    elif first_chunk_id == 36:
        # NTRACK_CHUNK has a single name, unlike the classic TRACK_CHUNK.
        if first_chunk_length < 3:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        track_chunk_number = reader.read_u16_le()
        name_length = reader.read(1)[0]
        if reader.remaining < name_length:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        primary_name = reader.read(name_length).decode("latin-1", errors="replace")
        track_chunk_name = primary_name or None
        if reader.remaining >= 4 + 4 + 2 + 2 + 7 + 1 + 1 + 1:
            reader.read(4 + 4 + 2 + 2 + 7)  # bank, patch, volume, pan, key, velocity, gap
            reader.read(1)  # port
            track_chunk_channel = reader.read(1)[0] & 0x0F
    elif first_chunk_id == 21:
        if first_chunk_length < 4:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        marker_count = reader.read_u32_le()
        if marker_count > 0:
            if reader.remaining < 11:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            first_marker_smpte = reader.read(1)[0]
            reader.read(1)
            first_marker_time = int.from_bytes(reader.read(3), "little")
            reader.read(5)
            name_length = reader.read(1)[0]
            if reader.remaining < name_length:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            first_marker_name = reader.read(name_length).decode(
                "latin-1", errors="replace"
            )
    elif first_chunk_id == 49:
        if first_chunk_length < 35:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        segment_track = reader.read_u16_le()
        segment_offset = reader.read_u32_le()
        reader.read(8)
        name_length = reader.read(1)[0]
        if reader.remaining < name_length + 24:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        segment_name = reader.read(name_length).decode("latin-1", errors="replace")
        reader.read(20)
        segment_events = reader.read_u32_le()
    elif first_chunk_id == 18:
        if first_chunk_length < 6:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        lyrics_stream_track = reader.read_u16_le()
        lyrics_stream_events = reader.read_u32_le()
    elif first_chunk_id == 2:
        if first_chunk_length < 4:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        stream_track = reader.read_u16_le()
        stream_events = reader.read_u16_le()
        if stream_events > 0:
            if reader.remaining < 8:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            first_stream_time = int.from_bytes(reader.read(3), "little")
            first_stream_status = reader.read(1)[0]
            first_stream_data1 = reader.read(1)[0]
            first_stream_data2 = reader.read(1)[0]
            first_stream_duration = reader.read_u16_le()
    elif first_chunk_id == 45:
        if first_chunk_length < 7:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        new_stream_track = reader.read_u16_le()
        name_length = reader.read(1)[0]
        if reader.remaining < name_length + 4:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        new_stream_name = reader.read(name_length).decode("latin-1", errors="replace")
        new_stream_events = reader.read_u32_le()
    elif first_chunk_id == 22:
        if first_chunk_length < 2:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        string_table_rows = reader.read_u16_le()
        if string_table_rows > 0:
            if reader.remaining < 2:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            name_length = reader.read(1)[0]
            if reader.remaining < name_length + 1:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            first_string_table_name = reader.read(name_length).decode(
                "latin-1", errors="replace"
            )
            first_string_table_index = reader.read(1)[0]
    elif first_chunk_id == 26:
        if first_chunk_length < 32:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        name_bytes = bytearray()
        for _ in range(32):
            byte = reader.read(1)[0]
            if byte == 0:
                break
            name_bytes.append(byte)
        consumed = len(name_bytes) + 1
        if consumed < 32:
            reader.read(32 - consumed)
        variable_name = bytes(name_bytes).decode("latin-1", errors="replace")
        variable_data_length = first_chunk_length - 32
        reader.read(variable_data_length)
    elif first_chunk_id == 3:
        if first_chunk_length < 76:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        vars_now = reader.read_u32_le()
        vars_from = reader.read_u32_le()
        vars_thru = reader.read_u32_le()
        reader.read(4)  # key sig, clock, auto-save, play delay
        reader.read(1)  # gap
        reader.read(5)  # zero ctrls, send spp, send cont, patch search, auto stop
        reader.read_u32_le()  # stop time
        reader.read(1)  # auto rewind
        reader.read_u32_le()  # rewind time
        reader.read(4)  # metro play, metro record, metro accent, count-in
        reader.read(2)  # gap
        reader.read(1)  # thru on
        reader.read(19)  # gap
        reader.read(1)  # auto restart
        reader.read(4)  # current tempo ofs and tempo offsets 1..3
        reader.read(2)  # gap
        reader.read(1)  # punch enabled
        reader.read_u32_le()  # punch in
        reader.read_u32_le()  # punch out
        vars_end_all_time = reader.read_u32_le()
    elif first_chunk_id == 16:
        if first_chunk_length < 8:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        reader.read(2)  # gap
        thru_port = struct.unpack("<b", reader.read(1))[0]
        thru_channel = struct.unpack("<b", reader.read(1))[0]
        thru_key_plus = struct.unpack("<b", reader.read(1))[0]
        thru_vel_plus = struct.unpack("<b", reader.read(1))[0]
        thru_local_port = struct.unpack("<b", reader.read(1))[0]
        thru_mode = struct.unpack("<b", reader.read(1))[0]
    elif first_chunk_id == 23:
        if first_chunk_length < 2:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        meter_key_count = reader.read_u16_le()
        if meter_key_count > 0:
            if reader.remaining < 5:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            first_meter_measure = reader.read_u16_le()
            first_meter_numerator = reader.read(1)[0]
            first_meter_denominator = 2 ** reader.read(1)[0]
            first_key_alterations = struct.unpack("<b", reader.read(1))[0]
    elif first_chunk_id == 5:
        if first_chunk_length < 2:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        meter_count = reader.read_u16_le()
        if meter_count > 0:
            if reader.remaining < 12:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            reader.read(4)
            plain_meter_measure = reader.read_u16_le()
            plain_meter_numerator = reader.read(1)[0]
            plain_meter_denominator = 2 ** reader.read(1)[0]
            reader.read(4)
    elif first_chunk_id == 4:
        if first_chunk_length < 2:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        tempo_count = reader.read_u16_le()
        if tempo_count > 0:
            if reader.remaining < 18:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            first_tempo_time = reader.read_u32_le()
            reader.read(4)
            first_tempo_value = reader.read_u16_le() * 100
            reader.read(8)
    elif first_chunk_id == 15:
        if first_chunk_length < 2:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        new_tempo_count = reader.read_u16_le()
        if new_tempo_count > 0:
            if reader.remaining < 18:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            first_new_tempo_time = reader.read_u32_le()
            reader.read(4)
            first_new_tempo_value = reader.read_u16_le()
            reader.read(8)
    elif first_chunk_id == 6:
        if first_chunk_length < 5:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        sysex_bank = reader.read(1)[0]
        sysex_length = reader.read_u16_le()
        sysex_autosend = reader.read(1)[0] != 0
        name_length = reader.read(1)[0]
        if reader.remaining < name_length + sysex_length:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        sysex_name = reader.read(name_length).decode("latin-1", errors="replace")
        reader.read(sysex_length)
    elif first_chunk_id == 20:
        if first_chunk_length < 8:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        sysex2_bank = reader.read_u16_le()
        sysex2_length = reader.read_u32_le()
        flags = reader.read(1)[0]
        sysex2_port = (flags & 0xF0) >> 4
        sysex2_autosend = (flags & 0x0F) != 0
        name_length = reader.read(1)[0]
        if reader.remaining < name_length + sysex2_length:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        sysex2_name = reader.read(name_length).decode("latin-1", errors="replace")
        reader.read(sysex2_length)
    elif first_chunk_id == 44:
        if first_chunk_length < 10:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        new_sysex_bank = reader.read_u16_le()
        new_sysex_length = reader.read_u32_le()
        new_sysex_port = reader.read_u16_le()
        new_sysex_autosend = reader.read(1)[0] != 0
        name_length = reader.read(1)[0]
        if reader.remaining < name_length + new_sysex_length:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        new_sysex_name = reader.read(name_length).decode("latin-1", errors="replace")
        reader.read(new_sysex_length)
    return _WrkHeader(
        major_version=major_version,
        minor_version=minor_version,
        first_chunk_id=first_chunk_id,
        first_chunk_length=first_chunk_length,
        timebase=timebase,
        software_version=software_version,
        track_number=track_number,
        track_name=track_name,
        classic_track_number=classic_track_number,
        classic_track_name=classic_track_name,
        classic_track_channel=classic_track_channel,
        classic_track_patch=classic_track_patch,
        classic_track_selected=classic_track_selected,
        classic_track_muted=classic_track_muted,
        classic_track_loop=classic_track_loop,
        comments=comments,
        track_volume_track=track_volume_track,
        track_volume=track_volume,
        track_bank_track=track_bank_track,
        track_bank=track_bank,
        track_patch_track=track_patch_track,
        track_patch=track_patch,
        track_offset_track=track_offset_track,
        track_offset=track_offset,
        track_repetitions_track=track_repetitions_track,
        track_repetitions=track_repetitions,
        time_format=time_format,
        time_format_offset=time_format_offset,
        new_track_offset_track=new_track_offset_track,
        new_track_offset=new_track_offset,
        track_chunk_number=track_chunk_number,
        track_chunk_name=track_chunk_name,
        track_chunk_channel=track_chunk_channel,
        track_chunk_patch=track_chunk_patch,
        marker_count=marker_count,
        first_marker_time=first_marker_time,
        first_marker_smpte=first_marker_smpte,
        first_marker_name=first_marker_name,
        segment_track=segment_track,
        segment_offset=segment_offset,
        segment_name=segment_name,
        segment_events=segment_events,
        lyrics_stream_track=lyrics_stream_track,
        lyrics_stream_events=lyrics_stream_events,
        stream_track=stream_track,
        stream_events=stream_events,
        first_stream_time=first_stream_time,
        first_stream_status=first_stream_status,
        first_stream_data1=first_stream_data1,
        first_stream_data2=first_stream_data2,
        first_stream_duration=first_stream_duration,
        new_stream_track=new_stream_track,
        new_stream_name=new_stream_name,
        new_stream_events=new_stream_events,
        string_table_rows=string_table_rows,
        first_string_table_name=first_string_table_name,
        first_string_table_index=first_string_table_index,
        variable_name=variable_name,
        variable_data_length=variable_data_length,
        vars_now=vars_now,
        vars_from=vars_from,
        vars_thru=vars_thru,
        vars_end_all_time=vars_end_all_time,
        thru_mode=thru_mode,
        thru_port=thru_port,
        thru_channel=thru_channel,
        thru_key_plus=thru_key_plus,
        thru_vel_plus=thru_vel_plus,
        thru_local_port=thru_local_port,
        meter_key_count=meter_key_count,
        first_meter_measure=first_meter_measure,
        first_meter_numerator=first_meter_numerator,
        first_meter_denominator=first_meter_denominator,
        first_key_alterations=first_key_alterations,
        meter_count=meter_count,
        plain_meter_measure=plain_meter_measure,
        plain_meter_numerator=plain_meter_numerator,
        plain_meter_denominator=plain_meter_denominator,
        tempo_count=tempo_count,
        first_tempo_time=first_tempo_time,
        first_tempo_value=first_tempo_value,
        new_tempo_count=new_tempo_count,
        first_new_tempo_time=first_new_tempo_time,
        first_new_tempo_value=first_new_tempo_value,
        sysex_bank=sysex_bank,
        sysex_length=sysex_length,
        sysex_autosend=sysex_autosend,
        sysex_name=sysex_name,
        sysex2_bank=sysex2_bank,
        sysex2_length=sysex2_length,
        sysex2_port=sysex2_port,
        sysex2_autosend=sysex2_autosend,
        sysex2_name=sysex2_name,
        new_sysex_bank=new_sysex_bank,
        new_sysex_length=new_sysex_length,
        new_sysex_port=new_sysex_port,
        new_sysex_autosend=new_sysex_autosend,
        new_sysex_name=new_sysex_name,
    )


class _WrkReader:
    def __init__(self, data: bytes) -> None:
        self._reader = _Reader(data)

    @property
    def remaining(self) -> int:
        return self._reader.remaining

    def read(self, size: int) -> bytes:
        return self._reader.read(size)

    def read_u8(self) -> int:
        return self.read(1)[0]

    def read_u16_le(self) -> int:
        return self._reader.read_u16_le()

    def read_u32_le(self) -> int:
        return self._reader.read_u32_le()

    def read_u24_le(self) -> int:
        raw = self.read(3)
        return raw[0] | (raw[1] << 8) | (raw[2] << 16)

    def skip(self, size: int) -> None:
        if size <= 0:
            return
        self.read(size)

    def read_byte_array(self, length: int) -> bytes:
        if length <= 0:
            return b""
        raw = self.read(length)
        if b"\x00" in raw:
            raw = raw.split(b"\x00", 1)[0]
        return raw


@dataclass(frozen=True, slots=True)
class _WrkSysexBank:
    bank: int
    autosend: bool
    data: bytes


@dataclass(slots=True)
class _WrkTrackSettings:
    """Per-track settings from TRACK/NTRACK chunks, mirroring C++ TrackMapRec."""

    channel: int | None = None
    pitch: int = 0
    velocity: int = 0
    port: int = 0
    muted: bool = False


def _wrk_clamp(value: int) -> int:
    return max(0, min(127, value))


def _wrk_signed_u8(value: int) -> int:
    return value - 256 if value >= 128 else value


def _wrk_signed_u16(value: int) -> int:
    return value - 65536 if value >= 32768 else value


def _wrk_add_program(add_event: object, track_number: int, channel: int, patch: int) -> None:
    add = add_event  # type: ignore[assignment]
    if 0 <= patch < 128:
        add(
            track_number,
            MidiEvent(
                tick=0,
                kind="program_change",
                track=track_number,
                channel=channel,
                data=bytes([patch]),
            ),
        )


def _wrk_add_control(add_event: object, track_number: int, channel: int, controller: int, value: int) -> None:
    add = add_event  # type: ignore[assignment]
    add(
        track_number,
        MidiEvent(
            tick=0,
            kind="control_change",
            track=track_number,
            channel=channel,
            data=bytes([controller, _wrk_clamp(value)]),
        ),
    )


def _wrk_add_bank_select(add_event: object, track_number: int, channel: int, bank: int) -> None:
    # C++ Sequence::wrkTrackBank() assumes the GM/GS bank method: MSB then LSB.
    _wrk_add_control(add_event, track_number, channel, 0, bank // 0x80)
    _wrk_add_control(add_event, track_number, channel, 32, bank % 0x80)


def _wrk_add_track_volume(add_event: object, track_number: int, channel: int, volume: int) -> None:
    # C++ Sequence::wrkTrackVol(): plain CC7 below 128, otherwise LSB+MSB volume.
    if volume < 128:
        _wrk_add_control(add_event, track_number, channel, 7, volume)
        return
    _wrk_add_control(add_event, track_number, channel, 39, volume % 0x80)
    _wrk_add_control(add_event, track_number, channel, 7, volume // 0x80)


def _read_wrk_note_array(
    chunk: _WrkReader,
    track_number: int,
    events: int,
    sysex_banks: dict[int, _WrkSysexBank],
    add_event: object,
    settings_lookup: object,
) -> None:
    """Variable-length event records shared by NSTREAM, LYRICS and SGMNT chunks.

    Mirrors QWrk::processNoteArray(): channel voice records plus the special
    expression (5), hairpin (6), chord (7) and inline SysEx (8) records.
    """
    add = add_event  # type: ignore[assignment]
    settings = settings_lookup(track_number)  # type: ignore[operator]
    channel_override = settings.channel if 0 <= (settings.channel or -1) < 16 else None
    for _ in range(events):
        if chunk.remaining < 4:
            # The C++ reader stops at the chunk boundary instead of failing.
            break
        tick = chunk.read_u24_le()
        status = chunk.read_u8()
        if status >= 0x90:
            kind = status & 0xF0
            channel = channel_override if channel_override is not None else status & 0x0F
            if chunk.remaining < 1:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            data1 = chunk.read_u8()
            data2: int | None = None
            if kind in (0x90, 0xA0, 0xB0, 0xE0):
                if chunk.remaining < 1:
                    raise MidiFileError("Corrupted Cakewalk WRK file")
                data2 = chunk.read_u8()
            duration = 0
            if kind == 0x90:
                if chunk.remaining < 2:
                    raise MidiFileError("Corrupted Cakewalk WRK file")
                duration = chunk.read_u16_le()
            if kind == 0x90 and data2 is not None:
                key = _wrk_clamp(data1 + settings.pitch)
                velocity = _wrk_clamp(data2 + settings.velocity)
                add(
                    track_number,
                    MidiEvent(
                        tick=tick,
                        kind="note_on",
                        track=track_number,
                        channel=channel,
                        data=bytes([key, velocity]),
                    ),
                )
                add(
                    track_number,
                    MidiEvent(
                        tick=tick + duration,
                        kind="note_off",
                        track=track_number,
                        channel=channel,
                        data=bytes([key, velocity]),
                    ),
                )
            elif kind in (0xA0, 0xB0, 0xE0) and data2 is not None:
                add(
                    track_number,
                    MidiEvent(
                        tick=tick,
                        kind=_channel_kind(kind),
                        track=track_number,
                        channel=channel,
                        data=bytes([data1, data2]),
                    ),
                )
            elif kind in (0xC0, 0xD0):
                add(
                    track_number,
                    MidiEvent(
                        tick=tick,
                        kind=_channel_kind(kind),
                        track=track_number,
                        channel=channel,
                        data=bytes([data1]),
                    ),
                )
            elif kind == 0xF0:
                bank_data = sysex_banks.get(data1)
                if bank_data and bank_data.data:
                    add(
                        track_number,
                        MidiEvent(tick=tick, kind="sysex", track=track_number, data=bank_data.data),
                    )
        elif status == 5:  # expression
            if chunk.remaining < 2 + 4:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            chunk.read_u16_le()  # expression code
            text_len = chunk.read_u32_le()
            if chunk.remaining < text_len:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            text_bytes = chunk.read(text_len) if text_len else b""
            add(
                track_number,
                MidiEvent(tick=tick, kind="meta", track=track_number, data=text_bytes, meta_type=0x07),
            )
        elif status == 6:  # hairpin, no playback equivalent in the C++ player
            if chunk.remaining < 2 + 2 + 4:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            chunk.read_u16_le()
            chunk.read_u16_le()
            chunk.skip(4)
        elif status == 7:  # chord
            if chunk.remaining < 4:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            text_len = chunk.read_u32_le()
            if chunk.remaining < text_len + 13:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            text_bytes = chunk.read(text_len) if text_len else b""
            chunk.read(13)
            add(
                track_number,
                MidiEvent(tick=tick, kind="meta", track=track_number, data=text_bytes, meta_type=0x07),
            )
        elif status == 8:  # inline SysEx, stored as bank 0 like the C++ player does
            if chunk.remaining < 2:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            sysex_len = chunk.read_u16_le()
            if chunk.remaining < sysex_len:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            sysex_data = chunk.read(sysex_len) if sysex_len else b""
            if sysex_data:
                sysex_banks[0] = _WrkSysexBank(bank=0, autosend=False, data=sysex_data)
        else:
            if chunk.remaining < 4:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            text_len = chunk.read_u32_le()
            if chunk.remaining < text_len:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            text_bytes = chunk.read(text_len) if text_len else b""
            meta_type = status if status in (1, 2, 3, 4) else 0x01
            add(
                track_number,
                MidiEvent(tick=tick, kind="meta", track=track_number, data=text_bytes, meta_type=meta_type),
            )


def _finalize_midi_text_encoding(midi: MidiFile) -> None:
    """Detect the file charset the way C++ Sequence's uchardet handle does."""
    detector = CharsetDetector()
    for track in midi.tracks:
        for event in track.events:
            if event.kind == "meta" and event.meta_type in TEXT_META_TYPES:
                detector.feed(event.data)
    for data in midi.info_data.values():
        detector.feed(data)
    charset = detector.result()
    midi.detected_charset = charset
    midi.detected_encoding = normalize_encoding(charset)
    for track in midi.tracks:
        for event in track.events:
            if event.kind == "meta" and event.meta_type in TEXT_META_TYPES:
                event.encoding = midi.detected_encoding
    if midi.info_data:
        for key, value in midi.info_data.items():
            midi.info[key] = decode_midi_text(value, midi.detected_encoding).strip()
    for track in midi.tracks:
        if track.name_data:
            track.name = decode_midi_text(track.name_data, midi.detected_encoding).strip()
        if track.instrument_name_data:
            track.instrument_name = decode_midi_text(
                track.instrument_name_data, midi.detected_encoding
            ).strip()


def _read_wrk_file_bytes(data: bytes, path: Path) -> MidiFile:
    header = _read_wrk_header(data, path)
    reader = _WrkReader(data)
    reader.read(len(WRK_HEADER))
    reader.skip(1)  # reserved gap byte
    reader.skip(2)  # minor+major already validated by _read_wrk_header

    division = 120
    tracks: dict[int, MidiTrack] = {}
    sysex_banks: dict[int, _WrkSysexBank] = {}
    track_settings: dict[int, _WrkTrackSettings] = {}
    # C++ Sequence keeps a bar map so WRK meter/key events are placed at
    # the tick of their bar, not at an absolute measure offset.
    bars: list[tuple[int, int, int, int]] = []

    def wrk_bar_time(bar: int) -> int:
        if not bars:
            return 0
        for current_bar, _num, _den, time in bars:
            if current_bar == bar:
                return time
        last_bar, last_num, last_den, last_time = bars[-1]
        return last_time + (last_num * 4 * division // last_den) * (bar - last_bar)

    def wrk_add_time_signature(bar: int, numerator: int, denominator: int) -> None:
        if not any(current_bar == bar for current_bar, _n, _d, _t in bars):
            time = 0 if not bars else wrk_bar_time(bar)
            bars.append((bar, numerator, denominator, time))
        else:
            time = wrk_bar_time(bar)
        add_event(
            0,
            MidiEvent(
                tick=time,
                kind="meta",
                track=0,
                data=bytes([numerator, denominator.bit_length() - 1, 24, 8]),
                meta_type=0x58,
            ),
        )

    def wrk_add_key_signature(bar: int, alterations: int) -> None:
        add_event(
            0,
            MidiEvent(
                tick=wrk_bar_time(bar),
                kind="meta",
                track=0,
                data=bytes([alterations & 0xFF, 0]),
                meta_type=0x59,
            ),
        )

    def ensure_track(track_number: int) -> MidiTrack:
        track = tracks.get(track_number)
        if track is None:
            track = MidiTrack()
            tracks[track_number] = track
        return track

    def add_event(track_number: int, event: MidiEvent) -> None:
        ensure_track(track_number).events.append(event)

    def settings_for(track_number: int) -> _WrkTrackSettings:
        settings = track_settings.get(track_number)
        if settings is None:
            settings = _WrkTrackSettings()
            track_settings[track_number] = settings
        return settings

    def track_channel(track_number: int, fallback: int = 0) -> int:
        channel = settings_for(track_number).channel
        if channel is None or not 0 <= channel < 16:
            return fallback
        return channel

    while reader.remaining:
        chunk_id = reader.read_u8()
        if chunk_id == 0xFF:
            break
        if reader.remaining < 4:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        chunk_len = reader.read_u32_le()
        if reader.remaining < chunk_len:
            raise MidiFileError("Corrupted Cakewalk WRK file")
        payload = reader.read(chunk_len)
        chunk = _WrkReader(payload)

        if chunk_id == 3:  # VARS_CHUNK: global variables, including key signature
            if chunk.remaining < 13:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            chunk.skip(12)
            key_signature = chunk.read_u8()
            add_event(
                0,
                MidiEvent(
                    tick=0,
                    kind="meta",
                    track=0,
                    data=bytes([key_signature & 0xFF, 0]),
                    meta_type=0x59,
                ),
            )
            continue

        if chunk_id == 10:  # TIMEBASE_CHUNK
            if chunk.remaining < 2:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            division = chunk.read_u16_le()
            continue

        if chunk_id == 8:  # COMMENTS_CHUNK
            if chunk.remaining < 2:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            text_length = chunk.read_u16_le()
            if chunk.remaining < text_length:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            text_data = chunk.read(text_length) if text_length else b""
            if text_data:
                add_event(
                    0,
                    MidiEvent(tick=0, kind="meta", track=0, data=text_data, meta_type=0x01),
                )
            continue

        if chunk_id == 26:  # VARIABLE_CHUNK
            if chunk.remaining < 32:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            name_bytes = bytearray()
            for _ in range(32):
                byte = chunk.read_u8()
                if byte == 0:
                    break
                name_bytes.append(byte)
            if len(name_bytes) < 32:
                chunk.skip(32 - len(name_bytes) - 1)
            data = chunk.read(chunk.remaining)
            while data.endswith(b"\x00"):
                data = data[:-1]
            variable_name = bytes(name_bytes).decode("latin-1", errors="replace")
            meta_type = {
                "Title": 0x03,
                "Subtitle": 0x03,
                "Copyright": 0x02,
                "Author": 0x02,
                "Instructions": 0x01,
                "Keywords": 0x01,
            }.get(variable_name)
            if meta_type is not None and data:
                add_event(
                    0,
                    MidiEvent(tick=0, kind="meta", track=0, data=data, meta_type=meta_type),
                )
            continue

        if chunk_id == 24:  # TRKNAME_CHUNK
            if chunk.remaining >= 3:
                track_number = chunk.read_u16_le()
                name_len = chunk.read_u8()
                name_data = chunk.read_byte_array(name_len)
                track = ensure_track(track_number)
                if name_data:
                    track.name_data = name_data
                    track.name = decode_midi_text(name_data, "latin-1").strip()
                    add_event(
                        track_number,
                        MidiEvent(tick=0, kind="meta", track=track_number, data=name_data, meta_type=0x03),
                    )
            continue

        if chunk_id in (1, 36):  # TRACK_CHUNK / NTRACK_CHUNK (track header variants)
            if chunk_id == 1 and chunk.remaining >= 3:
                track_number = chunk.read_u16_le()
                primary_len = chunk.read_u8() if chunk.remaining else 0
                primary = chunk.read_byte_array(primary_len)
                secondary = b""
                if chunk.remaining:
                    alt_len = chunk.read_u8()
                    secondary = chunk.read_byte_array(alt_len)
                if primary or secondary:
                    track = ensure_track(track_number)
                    name_data = (primary + b" " + secondary).strip()
                    track.name_data = name_data
                    track.name = decode_midi_text(name_data, "latin-1").strip()
                    add_event(
                        track_number,
                        MidiEvent(tick=0, kind="meta", track=track_number, data=name_data, meta_type=0x03),
                    )
                settings = settings_for(track_number)
                if chunk.remaining >= 1 + 1 + 1 + 1 + 1:
                    settings.channel = chunk.read_u8() & 0x0F
                    settings.pitch = _wrk_signed_u8(chunk.read_u8())
                    settings.velocity = _wrk_signed_u8(chunk.read_u8())
                    settings.port = chunk.read_u8()
                    settings.muted = bool(chunk.read_u8() & 0x02)
            elif chunk_id == 36 and chunk.remaining >= 3:
                track_number = chunk.read_u16_le()
                name_len = chunk.read_u8() if chunk.remaining else 0
                name_data = chunk.read_byte_array(name_len)
                if name_data:
                    track = ensure_track(track_number)
                    track.name_data = name_data
                    track.name = decode_midi_text(name_data, "latin-1").strip()
                    add_event(
                        track_number,
                        MidiEvent(tick=0, kind="meta", track=track_number, data=name_data, meta_type=0x03),
                    )
                if chunk.remaining >= 2 + 2 + 2 + 2 + 1 + 1 + 7 + 1 + 1 + 1:
                    bank = _wrk_signed_u16(chunk.read_u16_le())
                    patch = _wrk_signed_u16(chunk.read_u16_le())
                    chunk.read_u16_le()  # volume
                    chunk.read_u16_le()  # pan
                    settings = settings_for(track_number)
                    settings.pitch = _wrk_signed_u8(chunk.read_u8())
                    settings.velocity = _wrk_signed_u8(chunk.read_u8())
                    chunk.skip(7)
                    settings.port = chunk.read_u8()
                    channel = _wrk_signed_u8(chunk.read_u8())
                    settings.channel = channel if channel >= 0 else None
                    settings.muted = chunk.read_u8() != 0
                    if bank > -1:
                        _wrk_add_bank_select(add_event, track_number, track_channel(track_number), bank)
                    if patch > -1:
                        _wrk_add_program(
                            add_event,
                            track_number,
                            track_channel(track_number),
                            patch,
                        )
            continue

        if chunk_id in (4, 15):  # TEMPO_CHUNK / NTEMPO_CHUNK
            factor = 100 if chunk_id == 4 else 1
            if chunk.remaining < 2:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            count = chunk.read_u16_le()
            for _ in range(count):
                if chunk.remaining < 4 + 4 + 2 + 8:
                    raise MidiFileError("Corrupted Cakewalk WRK file")
                tick = chunk.read_u32_le()
                chunk.skip(4)
                raw_tempo = chunk.read_u16_le()
                tempo_value = raw_tempo * factor
                chunk.skip(8)
                if chunk_id == 15 and raw_tempo and raw_tempo < 1000:
                    bpm = float(raw_tempo)
                else:
                    bpm = tempo_value / 100.0 if tempo_value else 0.0
                if bpm <= 0:
                    continue
                us_per_quarter = int(round(60_000_000 / bpm))
                if us_per_quarter <= 0 or us_per_quarter > 0xFFFFFF:
                    continue
                add_event(
                    0,
                    MidiEvent(
                        tick=tick,
                        kind="meta",
                        track=0,
                        data=us_per_quarter.to_bytes(3, "big"),
                        meta_type=0x51,
                    ),
                )
            continue

        if chunk_id in (5, 23):  # METER_CHUNK / METERKEY_CHUNK
            if chunk.remaining < 2:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            count = chunk.read_u16_le()
            for _ in range(count):
                if chunk_id == 5:
                    if chunk.remaining < 4 + 2 + 1 + 1 + 4:
                        raise MidiFileError("Corrupted Cakewalk WRK file")
                    chunk.skip(4)
                    measure = chunk.read_u16_le()
                    numerator = chunk.read_u8()
                    denominator = 2 ** chunk.read_u8()
                    chunk.skip(4)
                    wrk_add_time_signature(measure, numerator, denominator)
                else:
                    if chunk.remaining < 2 + 1 + 1 + 1:
                        raise MidiFileError("Corrupted Cakewalk WRK file")
                    measure = chunk.read_u16_le()
                    numerator = chunk.read_u8()
                    denominator = 2 ** chunk.read_u8()
                    alterations = chunk.read_u8()
                    wrk_add_time_signature(measure, numerator, denominator)
                    wrk_add_key_signature(measure, alterations)
            continue

        if chunk_id in (6, 20, 44):  # SYSEX_CHUNK / SYSEX2_CHUNK / NSYSEX_CHUNK
            if chunk_id == 6:
                if chunk.remaining < 1 + 2 + 1 + 1:
                    raise MidiFileError("Corrupted Cakewalk WRK file")
                bank = chunk.read_u8()
                length = chunk.read_u16_le()
                autosend = bool(chunk.read_u8())
                name_len = chunk.read_u8()
                chunk.read_byte_array(name_len)
                if chunk.remaining < length:
                    raise MidiFileError("Corrupted Cakewalk WRK file")
                sysex_data = chunk.read(length)
            elif chunk_id == 20:
                if chunk.remaining < 2 + 4 + 1 + 1:
                    raise MidiFileError("Corrupted Cakewalk WRK file")
                bank = chunk.read_u16_le()
                length = chunk.read_u32_le()
                flags = chunk.read_u8()
                autosend = bool(flags & 0x0F)
                name_len = chunk.read_u8()
                chunk.read_byte_array(name_len)
                if chunk.remaining < length:
                    raise MidiFileError("Corrupted Cakewalk WRK file")
                sysex_data = chunk.read(length)
            else:
                if chunk.remaining < 2 + 4 + 2 + 1 + 1:
                    raise MidiFileError("Corrupted Cakewalk WRK file")
                bank = chunk.read_u16_le()
                length = chunk.read_u32_le()
                chunk.read_u16_le()  # port
                autosend = bool(chunk.read_u8())
                name_len = chunk.read_u8()
                chunk.read_byte_array(name_len)
                if chunk.remaining < length:
                    raise MidiFileError("Corrupted Cakewalk WRK file")
                sysex_data = chunk.read(length)
            sysex_banks[bank] = _WrkSysexBank(bank=bank, autosend=autosend, data=sysex_data)
            if autosend and sysex_data:
                add_event(0, MidiEvent(tick=0, kind="sysex", track=0, data=sysex_data))
            continue

        if chunk_id == 14:  # TRKPATCH_CHUNK
            if chunk.remaining >= 2 + 1:
                track_number = chunk.read_u16_le()
                patch = _wrk_signed_u8(chunk.read_u8())
                _wrk_add_program(add_event, track_number, track_channel(track_number), patch)
            continue

        if chunk_id == 19:  # TRKVOL_CHUNK
            if chunk.remaining >= 2 + 2:
                track_number = chunk.read_u16_le()
                volume = chunk.read_u16_le()
                _wrk_add_track_volume(add_event, track_number, track_channel(track_number), volume)
            continue

        if chunk_id == 30:  # TRKBANK_CHUNK
            if chunk.remaining >= 2 + 2:
                track_number = chunk.read_u16_le()
                bank = chunk.read_u16_le()
                _wrk_add_bank_select(add_event, track_number, track_channel(track_number), bank)
            continue

        if chunk_id == 21:  # MARKERS_CHUNK
            if chunk.remaining < 4:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            markers = chunk.read_u32_le()
            for _ in range(markers):
                if chunk.remaining < 1 + 1 + 3 + 5 + 1:
                    raise MidiFileError("Corrupted Cakewalk WRK file")
                chunk.read_u8()  # smpte
                chunk.skip(1)
                tick = chunk.read_u24_le()
                chunk.skip(5)
                name_len = chunk.read_u8()
                if chunk.remaining < name_len:
                    raise MidiFileError("Corrupted Cakewalk WRK file")
                name_data = chunk.read(name_len) if name_len else b""
                if name_data:
                    add_event(
                        0,
                        MidiEvent(tick=tick, kind="meta", track=0, data=name_data, meta_type=0x06),
                    )
            continue

        if chunk_id == 49:  # SGMNT_CHUNK
            if chunk.remaining < 2 + 4 + 8 + 1 + 20 + 4:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            track_number = chunk.read_u16_le()
            offset = chunk.read_u32_le()
            chunk.skip(8)
            name_len = chunk.read_u8()
            if chunk.remaining < name_len + 20 + 4:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            name_data = chunk.read(name_len) if name_len else b""
            chunk.skip(20)
            if name_data:
                add_event(
                    track_number,
                    MidiEvent(tick=offset, kind="meta", track=track_number, data=name_data, meta_type=0x06),
                )
            segment_events = chunk.read_u32_le()
            _read_wrk_note_array(
                chunk,
                track_number,
                segment_events,
                sysex_banks,
                add_event,
                settings_for,
            )
            continue

        if chunk_id == 2:  # STREAM_CHUNK (fixed-size records)
            if chunk.remaining < 4:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            track_number = chunk.read_u16_le()
            events = chunk.read_u16_le()
            stream_settings = settings_for(track_number)
            stream_channel = (
                stream_settings.channel if 0 <= (stream_settings.channel or -1) < 16 else None
            )
            for _ in range(events):
                if chunk.remaining < 3 + 1 + 1 + 1 + 2:
                    raise MidiFileError("Corrupted Cakewalk WRK file")
                tick = chunk.read_u24_le()
                status = chunk.read_u8()
                data1 = chunk.read_u8()
                data2 = chunk.read_u8()
                duration = chunk.read_u16_le()
                kind = status & 0xF0
                channel = stream_channel if stream_channel is not None else status & 0x0F
                if kind == 0x90:
                    key = _wrk_clamp(data1 + stream_settings.pitch)
                    velocity = _wrk_clamp(data2 + stream_settings.velocity)
                    add_event(
                        track_number,
                        MidiEvent(
                            tick=tick,
                            kind="note_on",
                            track=track_number,
                            channel=channel,
                            data=bytes([key, velocity]),
                        ),
                    )
                    add_event(
                        track_number,
                        MidiEvent(
                            tick=tick + duration,
                            kind="note_off",
                            track=track_number,
                            channel=channel,
                            data=bytes([key, velocity]),
                        ),
                    )
                elif kind in (0xA0, 0xB0, 0xE0):
                    add_event(
                        track_number,
                        MidiEvent(
                            tick=tick,
                            kind=_channel_kind(kind),
                            track=track_number,
                            channel=channel,
                            data=bytes([data1, data2]),
                        ),
                    )
                elif kind in (0xC0, 0xD0):
                    add_event(
                        track_number,
                        MidiEvent(
                            tick=tick,
                            kind=_channel_kind(kind),
                            track=track_number,
                            channel=channel,
                            data=bytes([data1]),
                        ),
                    )
                elif kind == 0xF0:
                    bank = data1
                    bank_data = sysex_banks.get(bank)
                    if bank_data and bank_data.data:
                        add_event(track_number, MidiEvent(tick=tick, kind="sysex", track=track_number, data=bank_data.data))
            continue

        if chunk_id in (45, 18):  # NSTREAM_CHUNK / LYRICS_CHUNK
            if chunk.remaining < 2:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            track_number = chunk.read_u16_le()
            if chunk_id == 45:
                name_len = chunk.read_u8() if chunk.remaining else 0
                name_data = chunk.read_byte_array(name_len)
                if name_data:
                    add_event(
                        track_number,
                        MidiEvent(tick=0, kind="meta", track=track_number, data=name_data, meta_type=0x06),
                    )
            if chunk.remaining < 4:
                raise MidiFileError("Corrupted Cakewalk WRK file")
            events = chunk.read_u32_le()
            _read_wrk_note_array(
                chunk,
                track_number,
                events,
                sysex_banks,
                add_event,
                settings_for,
            )
            continue

        # Unused chunk types for playback are ignored for now.

    if not tracks:
        tracks[0] = MidiTrack()
    track_list = [tracks[index] for index in sorted(tracks)]
    midi = MidiFile(
        path=path,
        format=1,
        division=division,
        tracks=track_list,
        info={"wrk_version": f"{header.major_version}.{header.minor_version}"},
    )
    _finalize_midi_text_encoding(midi)
    return midi


def _read_track(data: bytes, track_number: int) -> MidiTrack:
    reader = _Reader(data)
    tick = 0
    running_status: int | None = None
    events: list[MidiEvent] = []
    track_name = ""
    instrument_name = ""
    track_name_data = b""
    instrument_name_data = b""

    while reader.remaining:
        tick += reader.read_varlen()
        status = reader.read(1)[0]
        if status < 0x80:
            if running_status is None:
                raise MidiFileError("Running status used before status byte")
            reader._pos -= 1
            status = running_status
        elif status < 0xF0:
            running_status = status

        if status == 0xFF:
            meta_type = reader.read(1)[0]
            payload = reader.read(reader.read_varlen())
            events.append(
                MidiEvent(
                    tick=tick,
                    kind="meta",
                    track=track_number,
                    data=payload,
                    meta_type=meta_type,
                )
            )
            text = decode_midi_text(payload).strip()
            if meta_type == 0x03 and text and not track_name:
                track_name = text
                track_name_data = payload
            elif meta_type == 0x04 and text and not instrument_name:
                instrument_name = text
                instrument_name_data = payload
            if meta_type == 0x2F:
                break
            continue

        if status in (0xF0, 0xF7):
            events.append(
                MidiEvent(
                    tick=tick,
                    kind="sysex",
                    track=track_number,
                    data=reader.read(reader.read_varlen()),
                )
            )
            continue

        if status >= 0xF8:
            # MIDI real-time messages may appear between any bytes and do not
            # clear running status.  They are not expected in an SMF track,
            # but tolerating them prevents the rest of the file from being
            # decoded as bogus channel events.
            continue

        if 0xF1 <= status <= 0xF6:
            # System Common messages.  They have no channel and are not valid
            # SMF track events, but some writers emit them.  Consume the
            # correct number of data bytes and clear running status.
            system_data_lengths = {0xF1: 1, 0xF2: 2, 0xF3: 1, 0xF4: 0, 0xF5: 0, 0xF6: 0}
            data_length = system_data_lengths.get(status, 0)
            if data_length:
                reader.read(data_length)
            # Keep the previous channel running status.  Drumstick's qSmf
            # reader also tolerates system messages between channel events,
            # and some real files rely on that behaviour.
            continue

        event_type = status & 0xF0
        channel = status & 0x0F
        size = 1 if event_type in (0xC0, 0xD0) else 2
        payload = reader.read(size)
        events.append(
            MidiEvent(
                tick=tick,
                kind=_channel_kind(event_type),
                track=track_number,
                channel=channel,
                data=payload,
            )
        )

    return MidiTrack(
        events=events,
        name=track_name,
        instrument_name=instrument_name,
        name_data=track_name_data,
        instrument_name_data=instrument_name_data,
    )


def _channel_kind(event_type: int) -> str:
    return {
        0x80: "note_off",
        0x90: "note_on",
        0xA0: "key_pressure",
        0xB0: "control_change",
        0xC0: "program_change",
        0xD0: "channel_pressure",
        0xE0: "pitch_bend",
    }.get(event_type, "channel")


def _dedupe_tempo_changes(changes: list[TempoChange]) -> list[TempoChange]:
    ordered = sorted(changes, key=lambda change: change.tick)
    result: list[TempoChange] = []
    for change in ordered:
        if result and result[-1].tick == change.tick:
            result[-1] = change
        else:
            result.append(change)
    return result


def _default_time_signature() -> TimeSignature:
    return TimeSignature(0, 4, 4, 24, 8)


def _divide_ticks_by_bar(ticks: int, ticks_per_bar: int, round_up: bool) -> int:
    if ticks <= 0:
        return 0
    if round_up:
        return (ticks + ticks_per_bar - 1) // ticks_per_bar
    return ticks // ticks_per_bar


def _smpte_tick_to_microseconds(division: int, tick: int) -> int:
    fps_byte = (division >> 8) & 0xFF
    ticks_per_frame = division & 0xFF
    if fps_byte >= 0x80:
        fps_byte -= 0x100
    frames_per_second = -fps_byte
    if frames_per_second == 29:
        frames_per_second = 29.97
    if frames_per_second <= 0 or ticks_per_frame <= 0:
        raise MidiFileError("Invalid SMPTE MIDI division")
    return int((tick * 1_000_000) / (frames_per_second * ticks_per_frame))


def _smpte_microseconds_to_tick(division: int, microseconds: int) -> int:
    fps_byte = (division >> 8) & 0xFF
    ticks_per_frame = division & 0xFF
    if fps_byte >= 0x80:
        fps_byte -= 0x100
    frames_per_second = -fps_byte
    if frames_per_second == 29:
        frames_per_second = 29.97
    if frames_per_second <= 0 or ticks_per_frame <= 0:
        raise MidiFileError("Invalid SMPTE MIDI division")
    return int((microseconds * frames_per_second * ticks_per_frame) / 1_000_000)


def _encode_varlen(value: int) -> bytes:
    if value < 0:
        raise MidiFileError("MIDI delta time cannot be negative")
    result = bytearray([value & 0x7F])
    value >>= 7
    while value:
        result.append((value & 0x7F) | 0x80)
        value >>= 7
    result.reverse()
    return bytes(result)


_CHANNEL_EVENT_STATUS = {
    "note_off": 0x80,
    "note_on": 0x90,
    "key_pressure": 0xA0,
    "control_change": 0xB0,
    "program_change": 0xC0,
    "channel_pressure": 0xD0,
    "pitch_bend": 0xE0,
}
_CHANNEL_EVENT_LENGTHS = {
    "note_off": 2,
    "note_on": 2,
    "key_pressure": 2,
    "control_change": 2,
    "program_change": 1,
    "channel_pressure": 1,
    "pitch_bend": 2,
}


def _serialize_track(track: MidiTrack, track_number: int) -> bytes:
    events = list(track.events)

    # Keep the human-readable track/instrument names if the caller built a
    # MidiTrack without creating the corresponding meta events.
    has_name = any(event.kind == "meta" and event.meta_type == 0x03 for event in events)
    has_instrument = any(event.kind == "meta" and event.meta_type == 0x04 for event in events)
    if track.name and not has_name:
        events.append(
            MidiEvent(
                tick=0,
                kind="meta",
                track=track_number,
                data=track.name.encode("utf-8"),
                meta_type=0x03,
            )
        )
    if track.instrument_name and not has_instrument:
        events.append(
            MidiEvent(
                tick=0,
                kind="meta",
                track=track_number,
                data=track.instrument_name.encode("utf-8"),
                meta_type=0x04,
            )
        )

    # A track must end with exactly one End Of Track meta event.  Keep the
    # original EOT tick when it is longer than the last event (trailing
    # silence is meaningful), then place the single EOT after the events.
    end_tick = max((event.tick for event in events), default=0)
    events = [event for event in events if not (event.kind == "meta" and event.meta_type == 0x2F)]
    events.sort(key=lambda event: event.tick)
    events.append(MidiEvent(tick=end_tick, kind="meta", track=track_number, data=b"", meta_type=0x2F))

    payload = bytearray()
    previous_tick = 0
    for event in events:
        tick = max(previous_tick, int(event.tick))
        payload.extend(_encode_varlen(tick - previous_tick))
        previous_tick = tick
        if event.kind == "meta":
            if event.meta_type is None:
                raise MidiFileError("MIDI meta event has no type")
            payload.extend((0xFF, int(event.meta_type) & 0x7F))
            payload.extend(_encode_varlen(len(event.data)))
            payload.extend(event.data)
        elif event.kind == "sysex":
            payload.append(0xF0)
            payload.extend(_encode_varlen(len(event.data)))
            payload.extend(event.data)
        elif event.kind in _CHANNEL_EVENT_STATUS:
            channel = 0 if event.channel is None else int(event.channel)
            if not 0 <= channel <= 15:
                raise MidiFileError("MIDI channel out of range")
            expected = _CHANNEL_EVENT_LENGTHS[event.kind]
            if len(event.data) < expected:
                raise MidiFileError(f"MIDI {event.kind} event has insufficient data")
            payload.append(_CHANNEL_EVENT_STATUS[event.kind] | channel)
            payload.extend(event.data[:expected])
        else:
            raise MidiFileError(f"Unsupported MIDI event kind: {event.kind}")
    return bytes(payload)


def write_smf(midi: MidiFile, file_name: str | Path) -> Path:
    """Write a :class:`MidiFile` to an SMF file and return its path.

    The writer emits format 0 or 1 files, preserves channel events, SysEx,
    text/meta events (including lyrics, tempo, time/key signatures, markers),
    and guarantees a final End Of Track event per track.
    """
    if midi.division <= 0 or midi.division > 0xFFFF:
        raise MidiFileError("Invalid MIDI division")
    if not midi.tracks:
        midi.tracks.append(MidiTrack())
    if midi.format not in (0, 1, 2):
        raise MidiFileError(f"Unsupported SMF format: {midi.format}")
    header = struct.pack(">HHH", int(midi.format), len(midi.tracks), int(midi.division))
    payload = bytearray()
    payload.extend(b"MThd")
    payload.extend(struct.pack(">I", len(header)))
    payload.extend(header)
    for number, track in enumerate(midi.tracks):
        track_payload = _serialize_track(track, number)
        payload.extend(b"MTrk")
        payload.extend(struct.pack(">I", len(track_payload)))
        payload.extend(track_payload)
    path = Path(file_name)
    path.write_bytes(bytes(payload))
    return path


def read_wrk(file_name: str | Path) -> MidiFile:
    """Read a Cakewalk WRK file (alias emphasising the input format)."""
    return read_smf(file_name)


def read_rmid(file_name: str | Path) -> MidiFile:
    """Read a RIFF RMID file (alias emphasising the input format)."""
    return read_smf(file_name)
