# dmidiplayer PyQt6 port

This repository contains an ongoing port of Drumstick/dmidiplayer to
Qt/Python with PyQt6. The original C++ code is kept as a reference, and
the Python version lives in parallel packages inside the same source
tree:

-   `drumstick/drumstick_py`
-   `dmidiplayer/dmidiplayer_py`

If the project is eventually prepared for Debian packaging, see
`Debian-Packaging-Notes.md` for repository-specific notes about archive
compatibility, format support, and licensing concerns.

## Drumstick Python library

`drumstick/drumstick_py` now covers the library areas used by this project and
by the standalone Python port:

- **File:** SMF format 0/1/2 reading and writing (`MidiFile.write()`,
  `write_smf()`), RIFF RMID and Cakewalk WRK parsing, running status, SysEx,
  lyrics/text, tempo, time/key signatures and bar/tick conversion.
  Text metadata uses automatic `uchardet` detection when `libuchardet` or the
  `uchardet` command is available; every text event also remains manually
  overridable from the Lyrics encoding selector.
- **RT:** ALSA sequencer and Network MIDI input/output, FluidSynth, SonivoxEAS
  and dummy outputs, a streaming `MidiParser`, MIDI Thru support and a
  `BackendManager` that exposes input and output drivers.
- **Widgets:** the reusable `PianoKeyboard` (also exposed as `PianoKeybd`),
  `PianoPalette`, `SettingsFactory`, and FluidSynth, Sonivox, Network and DLS
  configuration dialogs.

The platform-specific Windows/macOS/OSS Drumstick backends are not part of this
Python package; the Linux backends and the cross-platform Network/FluidSynth
code are.

## Drumstick utilities

The ten utilities from `drumstick/utils` are ported under
`drumstick/drumstick_py/utils`.  For convenient launching from the repository
root there are `.sh` scripts with the same names:

``` bash
./dmidiplayer_py.sh                     # dmidiplayer PyQt6
./drumstick_py.sh                       # graphical utility chooser
./drumstick_py.sh vpiano                # launch one utility directly
./drumstick-vpiano.sh
./drumstick-guiplayer.sh song.mid
./drumstick-drumgrid.sh
./drumstick-dumpwrk.sh file.wrk
```

The graphical utility scripts (`drumstick-drumgrid.sh`,
`drumstick-guiplayer.sh` and `drumstick-vpiano.sh`) can be launched from a
file manager or terminal.  The CLI utilities have analogous
`drumstick-dumpsmf.sh`, `drumstick-dumpwrk.sh`, `drumstick-dumprmi.sh`,
`drumstick-dumpmid.sh`, `drumstick-playsmf.sh`, `drumstick-metronome.sh` and
`drumstick-sysinfo.sh` scripts.  `drumstick_py.sh` without arguments opens a
Qt chooser for dmidiplayer and all ten utilities (a terminal menu is used as a
fallback when no graphical display is available); with a utility name and
arguments it dispatches directly.

The ten utilities also have local launchers in `drumstick/`:

- `drumstick-guiplayer-py`: graphical SMF/KAR/WRK player.
- `drumstick-vpiano-py`: virtual piano with configurable MIDI input/output.
- `drumstick-drumgrid-py`: drum pattern grid and MIDI playback.
- `drumstick-dumpsmf-py`, `drumstick-dumpwrk-py`, `drumstick-dumprmi-py`:
  MIDI/WRK/RMID diagnostic dumpers.
- `drumstick-dumpmid-py`: prints incoming MIDI events.
- `drumstick-playsmf-py`: plays SMF files to an ALSA destination.
- `drumstick-metronome-py`: MIDI metronome.
- `drumstick-sysinfo-py`: driver/ALSA system information.

They can also be launched with `python3 -m drumstick_py.utils <utility>`.
The graphical programs use the original C++ `.ui` files converted with
`pyuic6` (under `drumstick_py/utils/ui`), including all menus, actions and
dialogs: `guiplayer` has its own original player window, `vpiano` includes
Preferences/Connections/About dialogs, and `drumgrid` includes its original
grid and About dialog.

## Piano Player

The main window does **not** contain a virtual keyboard.  All keyboard
visualization is provided by `View -> Piano Player`, which opens the
channel-based keyboards.  The number of keyboards comes from the used
MIDI channels, not from the track count, so several tracks sharing one
channel produce a single keyboard.  Each tab holds at most eight
channels (for example 14 channels are shown as 8 + 6).  The keyboard
rows share the available window height, so all eight keyboards remain
complete at 1360x768 and grow at 1920x1080.  The window can be switched
to fullscreen from its own button.  Seeking works while stopped, paused
or playing; active notes are released and the bank, program, volume,
controllers and pitch bend for the new position are restored.

## Lyrics and texts

`View -> Lyrics` opens the synchronized lyrics/text window.  It follows the
C++ behavior:

- The track selector shows MIDI track names; the type selector offers all
  types, text, copyright, sequence name, instrument name, lyric events,
  markers and cue points.
- Lyric syllables are joined as the C++ player does, preserving line breaks
  embedded as `@I`, `@K`, `/`, backslash or CR/LF.  Metadata types are separated by
  lines.
- During playback the past text is dimmed, the current event is highlighted,
  and the view scrolls to keep it visible.  Seeking updates the highlight
  immediately.
- Font, future/past colors, encoding, copy, save, print and fullscreen are
  available from the window.
- The default reading font is 36 points.  The window opens large (about 90% of
  the available screen, minimum 1000x650) and remembers any size and position
  the user chooses.  The other auxiliary windows remember their geometry too.

The repository includes karaoke files for manual testing under
`MIDI-Karaoke/with-lyrics/`.  The lyrics follow tests locate the files by
name (for example, the "Abre mis ojos" and "Al estar ante ti" songs), so the
tests keep working when files are renamed or more are added.

## Opening files and automatic playback

`File -> Open` starts playback automatically after loading the selected MIDI.
This is the default.  To open files in stopped state, disable
**Tools -> Preferences -> Auto-play after loading a file** (or the equivalent
`Auto-Play On Load` action in the Playback menu).  The option is also available
from the Preferences General tab.

The main menu bar has no separate `Window` menu.  Auxiliary windows are opened
from `View` (Channels, Piano Player, Lyrics, Rhythm) and `File -> Play List...`.
The Channels, Piano Player and Lyrics entries use original SVG icons.

## Channels, tracks and per-song settings

`View -> Channels` now separates the **Activity** meter from the **Volume**
slider. Each row shows the MIDI channel, its editable label, mute/solo, activity,
volume percentage, program lock and instrument. The volume slider is drawn with
a visible groove, blue fill and white handle; `100%` is the original level and
`0%` is silent.

A MIDI **track** is a container of events in the file, while a **channel** is one
of the 16 MIDI destinations. Several tracks can share a channel, and one track
can use several channels. Lowering a channel's volume affects every track using
that channel. This distinction is explained in the tutorials:

- [Canales y pistas MIDI](dmidiplayer/docs/es/channel-and-track.md)
- [MIDI Channels and Tracks](dmidiplayer/docs/en/channel-and-track.md)

Per-file settings are now restored automatically by default. The application
stores channel volumes, mute/solo, locked programs, labels, transposition,
tempo, master volume and lyric encoding in
`~/.dmidiplayer/song-settings.sqlite3`, keyed by the full path of the MIDI file.
Legacy `.cfg` files written by the Python port are still migrated and kept for
compatibility.  Files using the C++ player's older `[Global]` format are imported
into the database on first use but left untouched on disk.  Opening a file
records it in the database history. The preference
`Automatically load and save song settings` can be disabled temporarily if a
file should open with its defaults.

## MIDI output and drum-bank notes

The default output is **SonivoxEAS**, the same backend that the C++
dmidiplayer AppImage uses on Linux.  Drumstick prefers its MIDI outputs in
this order:

1. SonivoxEAS
2. FluidSynth
3. ALSA

SonivoxEAS is a compact General MIDI wave-table synthesizer with **embedded
samples**; it does not load an external SoundFont.  This is why it sounds
different from QSynth or FluidR3 even when the MIDI events are identical.

Install the Sonivox runtime on Debian/Ubuntu/MX:

```sh
sudo apt install libsonivox3
```

The repository also contains the complete Sonivox source under
`Linux-SonivoxEas-devel/sonivox`.  It can be built locally without installing
anything system-wide:

```sh
./build-sonivox.sh
```

The Python backend searches that build next, after the system `libsonivox3`,
so after building the next launch uses SonivoxEAS automatically.  The system
3.6.15 library is preferred for exact parity with the C++ 1.7.5 AppImage; the
bundled source is Sonivox 4.0 and is the fallback.  The DSP stays in native C
for realtime performance and sample-exact output; PyQt6/Python implements the
controller, event routing and PulseAudio output.  If SonivoxEAS is not
installed or built, the port falls back to its internal
**FluidSynth** output, then to ALSA/QSynth, then to the dummy output.

- SonivoxEAS receives the GM events, program changes, controllers, pitch bend
  and note data directly.  Its SysEx handling is skipped, matching Drumstick's
  `eassynth` backend.
- FluidSynth loads a General MIDI SoundFont (FluidR3_GM by default) and keeps
  the configured drum channel in the GM drum bank (128).  It resets its synth
  state at the start of every song so programs, banks, channel types and
  voices from a previous file cannot leak into the next one.
- ALSA remains the right choice for external hardware or for deliberately
  routing playback through QSynth.
- At position zero the player resets controllers, programs and channel
  volumes.  It does **not** force Bank Select to 0/0, matching C++
  `SequencePlayer::resetPrograms()`.
- Bank Select is sent to an ALSA destination only when the MIDI file
  explicitly contains one, also after seeking or unmuting.

Backend overrides:

```sh
# Force the internal FluidSynth backend and choose its SoundFont:
DMIDIPLAYER_SOUNDFONT=/path/to/FluidR3_GM.sf2 \
./dmidiplayer-py -d fluidsynth

# Use a non-system Sonivox library:
DMIDIPLAYER_SONIVOX_LIB=/path/to/libsonivox.so.3 ./dmidiplayer-py -d sonivox

# Choose the FluidSynth audio driver:
DMIDIPLAYER_FLUIDSYNTH_AUDIO=pulseaudio ./dmidiplayer-py -d fluidsynth
```

`Tools -> MIDI Connections` lists every available driver.  Choose
**ALSA (QSynth / hardware)** and then the QSynth/FluidSynth input port.  The
convenience action **Tools -> Use QSynth (ALSA)** selects ALSA and connects to
the running QSynth input automatically; the choice and destination are saved.
QSynth 1.0.3 has a known issue where MIDI channel 10 starts as a melodic
glockenspiel instead of the percussion bank.  When dmidiplayer or Drum Grid is
connected to QSynth/FluidSynth, they now send a GM System On reset before
playback to restore the drum bank.  XG files also need FluidSynth 2.4.5 or
newer because 2.4.4 broke XG drum-bank selection (FluidSynth issue #1508);
dmidiplayer automatically translates XG rhythm parts to GS rhythm parts for
that affected library, while fixed libraries keep native XG support.  Updating
QSynth to 1.0.5 and FluidSynth to 2.4.5 or newer is recommended.

The Preferences option "Send MIDI reset SysEx before playback" currently
sends a single GM Reset.  Selecting GM, GS or XG individually, as the
original C++ settings do, is still pending.

## Current Test Environment

Manual testing is currently being done on MX Linux 23.

On that system, the RT kernel available from the MX Linux 23
repositories was installed and configured together with the packages
used during this migration, including PyQt6, ALSA, and MIDI utilities.

For real MIDI playback, the test system also has:

-   QjackCtl
-   QSynth
-   `fluid-soundfont-gm`

The C++ AppImage and the Python port both prefer the internal SonivoxEAS
synthesizer, which uses its own embedded GM samples. The optional FluidSynth
backend loads `/usr/share/sounds/sf2/FluidR3_GM.sf2` automatically. QSynth
remains available as an ALSA destination and loads its own SoundFont through
the `Soundfonts` configuration page.

With QSynth open, select `Tools -> Use QSynth (ALSA)` or choose the
**ALSA (QSynth / hardware)** output in `Tools -> MIDI Connections` and select
the QSynth/FluidSynth input port.  dmidiplayer PyQt6 can then send MIDI events
through the ALSA sequencer to QSynth. The application includes an ALSA MIDI
destination selector so the output can be connected directly from the UI.

## Tested on AV Linux MX Edition 25.2 (MX Linux 25 / Debian 13)

The PyQt6 port has also been manually tested on [AV Linux MX Edition
(AVL-MXe)](https://www.bandshed.net/avlinux/), release 25.2 "Ease". This
release is based on MX Linux 25 / Debian Trixie (Debian 13) and uses a
low-latency Liquorix kernel. The test described below was made while
using **Fluxbox instead of the default Enlightenment desktop**, showing
that the low-latency audio setup does not depend on running
Enlightenment.

The tested kernel was:

``` bash
uname -r
# 7.0.10-1-liquorix-amd64
```

### AV Linux MXe uses PipeWire for the audio graph

On this installation, PipeWire and WirePlumber are already running and
AV Linux provides its **Cable** frontend for PipeWire configuration. The
system reported:

``` text
PulseAudio (on PipeWire 1.4.5)
```

This means applications using the PulseAudio protocol are being handled
by PipeWire; it does not mean that the old standalone PulseAudio server
is being used.

The installation also contains `pipewire-alsa`, `pipewire-pulse`, and
`pipewire-jack`. Therefore, applications such as QSynth can use their
JACK audio driver through PipeWire's JACK compatibility layer. It is
**not necessary to start a separate `jackd` server or QjackCtl** for
this dmidiplayer + QSynth setup.

dmidiplayer itself sends MIDI through the **ALSA Sequencer**,
independently of the audio server. The resulting path during these tests
was:

``` text
dmidiplayer PyQt6
        |
        | ALSA Sequencer MIDI
        v
      QSynth
        |
        | JACK API
        v
   pipewire-jack
        |
        v
     PipeWire
        |
        v
       ALSA
        |
        v
   audio hardware
```

`aconnect -lo` can be used to verify that QSynth has created its ALSA
MIDI input. With QSynth open, the test machine showed a destination
similar to:

``` text
client 128: 'FLUID Synth (...)' [type=user]
    0 'Synth input port (...:0)'
```

dmidiplayer can select this port from its **MIDI destination** control.

### Cable defaults

On this AV Linux installation, Cable initially showed:

-   Sample rate: **48000 Hz**
-   Quantum: **1024 samples**
-   Reported quantum latency: **21.33 ms**

![](images/01-av-linux-mxe-cable-default.png)

For MIDI/instrument use, the quantum was first changed from 1024 to
**256** while keeping the AV Linux sample rate at **48000 Hz**.

![](images/02-cable-quantum-256.png)

At 48 kHz, Cable reports a 256-sample quantum as approximately **5.33
ms**. This is the duration of one PipeWire quantum, not the complete
MIDI-to-speaker end-to-end latency.

### Important: match the QSynth sample rate to PipeWire

QSynth initially used its JACK audio driver at **44100 Hz**:

![](images/03-qsynth-default-44100.png)

With Cable at 48000 Hz / 256 samples but QSynth still at 44100 Hz, a
complete MIDI playback test in dmidiplayer accumulated **2 xruns**.

![](images/04-256-48000-qsynth-44100-2-xruns.png)

QSynth was therefore changed to **48000 Hz** so that its sample rate
matched PipeWire/Cable:

![](images/05-qsynth-48000.png)

The tested QSynth audio settings were:

``` text
Audio Driver:  jack
Sample Format: 16bits
Sample Rate:   48000
Buffer Size:   64
Buffer Count:  2
Polyphony:     256
Auto Connect JACK Outputs: enabled
```

With both PipeWire and QSynth at 48000 Hz, dmidiplayer played a complete
MIDI file at a PipeWire quantum of **256** with **0 xruns**.

![](images/06-quantum-256-48000-0-xruns.png)

### Successful 128-sample low-latency test

The quantum was then lowered to **128 samples**, while keeping both
Cable and QSynth at **48000 Hz**. A complete MIDI file was played in
dmidiplayer and Cable remained at **0 xruns** for the entire playback.

Cable reported:

``` text
Quantum:     128
Sample Rate: 48000 Hz
Latency:     2.67 ms
Xruns:       0
DSP load:    about 4% during the test
```

![](images/07-quantum-128-48000-dmidiplayer-0-xruns.png)

For this particular test machine, **48000 Hz / 128 samples** is
therefore a verified working low-latency configuration. A quantum of
**256 samples** is also verified and provides a more conservative
setting. Lower values were not tested as part of this verification.

The 2.67 ms value displayed by Cable is the duration of one 128-sample
quantum at 48 kHz; it should **not** be interpreted as the total
real-world latency from a MIDI event to sound at the speakers.

### Recommended AV Linux MXe procedure

1.  Open **Cable**.
2.  Keep the sample rate at **48000 Hz**.
3.  Start with a quantum of **256**; after confirming stable playback,
    **128** can be tried on hardware that can sustain it without xruns.
4.  Open **QSynth -\> Setup -\> Audio**.
5.  Use the `jack` audio driver. On AV Linux MXe this can be served by
    `pipewire-jack`; a separately running `jackd` server is not
    required.
6.  Set QSynth's sample rate to **48000 Hz** to match Cable/PipeWire.
7.  Load the FluidR3 GM SoundFont in **QSynth -\> Setup -\>
    Soundfonts**.
8.  Start dmidiplayer. It uses its internal SonivoxEAS output by default
    (install `libsonivox3` first). To route through QSynth instead, choose
    `ALSA` in **Tools -> MIDI Connections** and select the QSynth/FluidSynth
    destination.
9.  Play a complete MIDI file and watch Cable's **Xruns** counter. If
    xruns increase, use a larger quantum (for example, return from 128
    to 256).

Useful diagnostic commands are:

``` bash
pactl info | grep "Server Name"
systemctl --user status pipewire --no-pager
systemctl --user status wireplumber --no-pager
pw-metadata -n settings
aconnect -lo
pw-top
```

The successful Fluxbox test also confirms that AV Linux's low-latency
PipeWire configuration continues to work when using another window
manager. What may change is only how AV Linux utilities such as Cable
are exposed in the desktop menus.

## Dependencies

Dependencies needed so far on MX Linux 23 / Debian 12:

``` bash
sudo apt install python3-pyqt6 python3-alsaaudio alsa-utils
```

For good-quality MIDI playback through QSynth/FluidSynth:

``` bash
sudo apt install qjackctl qsynth fluidsynth libfluidsynth3 libsonivox3 fluid-soundfont-gm
```

Packages used or expected during the migration:

``` bash
sudo apt install uchardet pandoc pyqt6-dev-tools qt6-tools-dev-tools qttools5-dev-tools qtchooser linguist-qt6
```

The current tests use Python `unittest`, so `pytest` is not required
yet. Later these packages may be useful:

``` bash
sudo apt install python3-pytest python3-pytestqt
```

Notes:

-   `alsa-utils` provides `aconnect`, which is useful for inspecting
    ALSA MIDI ports.
-   `python3-alsaaudio` is used only for PCM/card diagnostics. ALSA
    sequencer MIDI output is implemented with `ctypes` over
    `libasound.so.2`.
-   ALSA sequencer requires `/dev/snd/seq`. If `aconnect -lo` fails with
    `open /dev/snd/seq failed`, the `snd-seq` kernel module usually
    needs to be loaded.
-   `fluid-soundfont-gm` installs `FluidR3.sf2`, which can be loaded in
    QSynth from `Soundfonts`.
-   `pyqt6-dev-tools` provides `pylupdate6` to extract translatable
    strings from Python code.
-   `qt6-tools-dev-tools` / `qttools5-dev-tools` and `qtchooser` provide
    Qt Linguist and `lrelease`/`lupdate`, depending on the local Qt
    setup.
-   MX Linux also provides `linguist-qt6`, which installs Qt Linguist
    for visually editing `.ts` files.

## Internationalization

The source language of the UI is English. The application loads compiled
Qt translations (`.qm`) from:

``` text
dmidiplayer/dmidiplayer_py/translations/
```

English is used by default:

``` bash
./dmidiplayer/dmidiplayer-py dmidiplayer/examples/test.mid
```

To request another language:

``` bash
./dmidiplayer/dmidiplayer-py --language es dmidiplayer/examples/test.mid
./dmidiplayer/dmidiplayer-py --language system dmidiplayer/examples/test.mid
```

Portable settings are also available:

``` bash
./dmidiplayer/dmidiplayer-py --portable dmidiplayer/examples/test.mid
./dmidiplayer/dmidiplayer-py --file my-portable.conf dmidiplayer/examples/test.mid
./dmidiplayer/dmidiplayer-py --driver dummy --connection "Practice Port" dmidiplayer/examples/test.mid
```

If the requested `.qm` file does not exist, the application falls back
to English.

Translation workflow with Qt Linguist:

``` bash
pylupdate6 dmidiplayer/dmidiplayer_py --ts dmidiplayer/dmidiplayer_py/translations/dmidiplayer_py_es.ts
linguist dmidiplayer/dmidiplayer_py/translations/dmidiplayer_py_es.ts
lrelease dmidiplayer/dmidiplayer_py/translations/dmidiplayer_py_es.ts -qm dmidiplayer/dmidiplayer_py/translations/dmidiplayer_py_es.qm
```

After saving and compiling the `.qm`, run:

``` bash
./dmidiplayer/dmidiplayer-py --language es dmidiplayer/examples/test.mid
```

## How To Test

Use one of the `.mid` files under `dmidiplayer/examples`, for example:

``` bash
./dmidiplayer/dmidiplayer-py dmidiplayer/examples/test.mid
```

The current parser also accepts RIFF-wrapped MIDI files such as `.rmi`.

Another useful example:

``` bash
./dmidiplayer/dmidiplayer-py dmidiplayer/examples/mozart_diesirae.mid
```

aquí otro:

``` bash
./dmidiplayer/dmidiplayer-py ../Amor_amor_amor-Annette_Moreno_MIDI_Jorge_Gómez.mid
```

There is also a bundled example playlist with several songs:

``` bash
./dmidiplayer/dmidiplayer-py dmidiplayer/examples/examples.lst
```

You can open the same curated set from the app with
`File -> Open Example Playlist`.

Several files can also be passed at once. They become a temporary
playlist, and `Previous` / `Next` navigate through it:

``` bash
./dmidiplayer/dmidiplayer-py dmidiplayer/examples/test.mid dmidiplayer/examples/haendel_hallelujah.mid
```

The application window should open and playback should be available:

![](images/00-dmidiplayer.png)

Other examples:

``` bash
./dmidiplayer/dmidiplayer-py dmidiplayer/examples/Schubert_Standchen.mid
./dmidiplayer/dmidiplayer-py dmidiplayer/examples/haendel_hallelujah.mid
./dmidiplayer/dmidiplayer-py dmidiplayer/examples/mozart_aveverum.mid
```

Run these commands from the repository root:

``` bash
cd /home/wachin/Dev/dmidiplayer
./dmidiplayer/dmidiplayer-py dmidiplayer/examples/test.mid
```

The default output is the internal SonivoxEAS/FluidSynth backend. If you
select `ALSA` in **Tools -> MIDI Connections**, the app tries to connect
automatically to a destination that looks like QSynth/FluidSynth. If it
does not, use the `MIDI destination` selector, press `Refresh`, and then press
`Connect`.

Below the position slider there are initial controls split across two
rows: one for `Pitch`, `Tempo`, `Volume`, and bar navigation, and
another for direct bar jump plus the basic bar-based loop.

`Pitch` transposes between -12 and +12 semitones without changing the GM
percussion channel 10. `Tempo` plays between 50% and 200% of the
original speed. `Volume` sends MIDI CC7 to channels and scales CC7
events from the file between 0% and 200%. `Loop` repeats the range
between `Start bar` and `End bar`. The top toolbar is reserved for
primary actions such as open, playlist navigation, play, pause, and
stop. The line below the slider shows current/total time, effective BPM,
and current/total bar. `Bar -` and `Bar +` jump to the beginning of the
previous or next bar. `Jump bar` plus `Go` seeks directly to the
requested bar.

## Configuration

The application stores its configuration in the location selected by Qt
(`QStandardPaths.AppConfigLocation`).

## Desktop Integration

The repository already includes a desktop launcher definition for the
PyQt6 port:

``` text
dmidiplayer/org.dmidiplayer.dmidiplayer.desktop
```

It is configured to start the current launcher script:

``` text
Exec=dmidiplayer-py %F
```

and advertises MIDI, Karaoke, and Cakewalk file associations for future
packaging work.

For local desktop integration from the current checkout, run:

``` bash
./tools/install-local-desktop.sh
```

That helper installs:

-   a desktop file under `~/.local/share/applications/`
-   application icons under `~/.local/share/icons/hicolor/`

using the current repository launcher path.

On Linux this is normally equivalent to:

``` text
~/.config/dmidiplayer/dmidiplayer-py/settings.ini
```

When `--portable` is used, settings are stored beside the launcher in a
local portable config file such as `dmidiplayer-py.conf`. When
`--file name.conf` is used, that portable config file name or path is
used instead.

On Windows it corresponds to the user's AppData location, normally under
`%AppData%` or the equivalent path selected by Qt. The app currently
stores the last folder visited by the `Open MIDI` dialog, so the next
file picker starts there.

## Quick Verification

``` bash
./dmidiplayer/dmidiplayer-py --help
PYTHONPATH=drumstick:dmidiplayer python3 -m compileall drumstick/drumstick_py dmidiplayer/dmidiplayer_py tests
PYTHONPATH=drumstick:dmidiplayer python3 -m unittest tests.test_smf_parser tests.test_alsa_event tests.test_sequence_player tests.test_i18n tests.test_settings tests.test_app_playlist
```
