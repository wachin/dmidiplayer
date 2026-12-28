"""Formatting and event helpers shared by Drumstick CLI utilities."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import TextIO

from ..file import MidiEvent, MidiFile, decode_midi_text, read_smf
from ..rt import MidiOutputError


def _hex_data(data: bytes) -> str:
    return " ".join(f"{byte:02x}" for byte in data)


def midi_event_label(event: MidiEvent) -> tuple[str, str]:
    kind = event.kind
    data = bytes(event.data)
    if kind == "note_on" and len(data) >= 2:
        return "Note On", f"{data[0]}, {data[1]}"
    if kind == "note_off" and len(data) >= 2:
        return "Note Off", f"{data[0]}, {data[1]}"
    if kind == "key_pressure" and len(data) >= 2:
        return "Key Pressure", f"{data[0]}, {data[1]}"
    if kind == "control_change" and len(data) >= 2:
        return "Control Change", f"{data[0]}, {data[1]}"
    if kind == "program_change" and data:
        return "Program Change", str(data[0])
    if kind == "channel_pressure" and data:
        return "Chan.Pressure", str(data[0])
    if kind == "pitch_bend" and len(data) >= 2:
        return "Pitch Bend", str(((data[1] << 7) | data[0]) - 8192)
    if kind == "sysex":
        return "SysEx", _hex_data(data)
    if kind == "meta":
        meta_type = event.meta_type
        if meta_type == 0x2F:
            return "Meta Event", "End Of Track"
        if meta_type == 0x51 and len(data) == 3:
            return "Tempo", str(int.from_bytes(data, "big"))
        if meta_type == 0x58 and len(data) >= 4:
            return "Time Signature", f"{data[0]}, {data[1]}, {data[2]}, {data[3]}"
        if meta_type == 0x59 and len(data) >= 2:
            return "Key Signature", f"{data[0]}, {data[1]}"
        if meta_type in (0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07):
            return f"Text ({meta_type})", decode_midi_text(data)
        return "Meta Event", f"type={meta_type} {_hex_data(data)}"
    return kind or "Event", _hex_data(data)


def format_midi_event(midi: MidiFile, event: MidiEvent) -> str:
    try:
        seconds = midi.tick_to_microseconds(event.tick) / 1_000_000.0
    except Exception:
        seconds = 0.0
    label, data = midi_event_label(event)
    channel = "--" if event.channel is None else str(event.channel)
    return f"{event.tick:7d}{seconds:10.4f}{channel:>3} {label:<15} {data}"


def dump_midi(midi: MidiFile, output: TextIO | None = None, *, tracks: bool = True) -> None:
    if output is None:
        output = sys.stdout
    output.write("__ticks __seconds ch event__________ data____\n")
    output.write(
        f"{0:7d}{0.0:10.4f} -- {'SMF Header':<15} "
        f"Format={midi.format}, Tracks={len(midi.tracks)}, Division={midi.division}\n"
    )
    if tracks:
        for number, track in enumerate(midi.tracks, 1):
            output.write(f"{0:7d}{0.0:10.4f} -- {'Track':<15} Start: {number}\n")
            for event in track.events:
                output.write(format_midi_event(midi, event) + "\n")
            output.write(f"{0:7d}{0.0:10.4f} -- {'Track':<15} End: {number}\n")
    else:
        for event in midi.events:
            output.write(format_midi_event(midi, event) + "\n")


def load_or_report(file_name: str, error_output: TextIO | None = None) -> MidiFile | None:
    if error_output is None:
        error_output = sys.stderr
    path = Path(file_name)
    if not path.exists():
        error_output.write(f"File not found: {file_name}\n")
        return None
    try:
        return read_smf(path)
    except Exception as exc:
        error_output.write(f"Error reading {file_name}: {exc}\n")
        return None


def create_alsa_output(port: str | None = None) -> object:
    from ..rt import AlsaSequencerOutput

    output = AlsaSequencerOutput("drumstick utility")
    if port:
        output.connect_to(port)
    return output


def print_output_error(exc: Exception) -> None:
    sys.stderr.write(f"MIDI output error: {exc}\n")


__all__ = [
    "MidiOutputError",
    "create_alsa_output",
    "dump_midi",
    "format_midi_event",
    "load_or_report",
    "midi_event_label",
    "print_output_error",
]
