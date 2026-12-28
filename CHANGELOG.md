# Changelog

All notable changes to the dmidiplayer PyQt6 port are documented in this file.

Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Left-side player controls and persisted panel widths (2026-12-28)

- Swapped the main panes: the player controls are now on the left and the
  playlist is on the right, matching the user's preferred workspace.
- The horizontal splitter remembers the width of both panels between sessions.
  The initial defaults preserve the supplied 430 px controls / 535 px playlist
  proportions; each user resize is saved on close.
- All player controls are visible by default; the temporary show/hide button
  was removed. Added settings and UI tests for the new order and splitter
  persistence.

### Compact player interface and window-growth fix (2026-12-28)

- Redesigned the main window around the everyday workflow: current song,
  position/time, `Loop`, master `Volume`, and the playback options. The
  duplicate bottom transport deck, vertical volume strip, rhythm panel, raw
  MIDI event label, technical song-information line, and MIDI destination row
  are no longer part of the normal player surface.
- Playback options (pitch, drum channel, tempo, jump-to-bar, and loop range)
  stay visible below the quick controls; rhythm, MIDI routing, bar navigation
  and the toolbar customizer remain in their menus.
- Long song titles now elide with the full text in a tooltip. Hidden dynamic
  labels no longer reserve layout width, so loading or playing additional MIDI
  files no longer expands the window. Saved geometry is clamped to the
  available screen and `View -> Reset Window Size` (`Ctrl+0`) restores the
  compact default.
- The playlist and player now share a resizable splitter; the rhythm panel is
  hidden by default (`View -> Rhythm`).
- Added regression tests for the compact surface, always-visible playback
  options, long labels, window reset, and window growth. Spanish translations
  updated.

### Drag-and-drop playlist reordering (2026-12-28)

- The main playlist and the `Play List...` manager now support dragging rows
  to a new position. Both views stay synchronized, the selected row follows
  the dragged file, and the currently loaded song is not interrupted.
- Keyboard and button reordering (`Alt+Up`/`Alt+Down`, `Move Up`, `Move
  Down`) remains available. The playlist's unsaved-file marker and save order
  follow the new order.
- Added tests for reordering the main list and the playlist dialog.

### General XG/GS percussion handling and short-note visibility (2026-12-28)

- The Piano Player now keeps very short notes visible for 150 ms without
  delaying MIDI output.  Drum hits that are only one tick long (such as those
  in `Amor_amor_amor-Annette_Moreno.mid`) can finally be seen on the
  percussion keyboard.
- `Sequence` now reads Yamaha XG Part Mode and Roland GS rhythm-part SysEx
  declarations.  Every declared rhythm channel is labelled and displayed as a
  drum channel instead of being misidentified by its melodic program number.
  The configured `Percussion channel` preference remains the General MIDI
  default.
- For the FluidSynth 2.4.4 XG bank-selection regression (issue #1508), the
  player translates XG rhythm parts to GS rhythm parts when the ALSA or
  internal FluidSynth destination reports that exact version.  This keeps XG
  drum channels audible with QSynth 1.0.3 on Debian 13 while leaving fixed
  FluidSynth versions, hardware destinations and normal MIDI files unchanged.
- Pitch transposition now also leaves every MIDI-declared percussion channel
  untransposed.
- Added regression tests for the short-note visual hold and XG percussion
  detection/translation.

### QSynth 1.0.3 drum-channel workaround (2026-12-28)

- QSynth 1.0.3 can initialize MIDI channel 10 as a melodic glockenspiel instead
  of the General MIDI percussion bank (QSynth issue #90).  When an ALSA output
  is connected to QSynth/FluidSynth, dmidiplayer and Drum Grid now send a
  GM System On reset before playback, restoring channel 10 to the drum bank.
  Updating QSynth to 1.0.5 is recommended as the upstream fix.
- Hardware ALSA destinations are not reset by this workaround.
- Added coverage for the QSynth-only reset hook.

### dmidiplayer QSynth shortcut (2026-12-28)

- Added `Tools -> Use QSynth (ALSA)`, which switches from the internal
  synthesizer to ALSA and connects to the running QSynth/FluidSynth MIDI input.
  The selected driver and destination are persisted.
- The MIDI connections dialog now distinguishes `FluidSynth (internal)` from
  `ALSA (QSynth / hardware)` so users do not confuse the embedded synth with the
  QSynth ALSA port.
- The user guides document the shortcut and the ALSA/QSynth workflow.

### Drum Grid / QSynth connection fix (2026-12-28)

- Drum Grid now auto-connects to an available QSynth/FluidSynth ALSA MIDI
  input when there is no saved connection, or when the saved QSynth port is
  stale after a restart.  The explicitly selected port still wins.
- Selecting a port now cleanly closes the previous output instead of leaving
  duplicate DrumGrid clients connected, and reports the connection in the
  status bar.
- The selected connection is now persisted again (it was being overwritten
  with an empty value on close), so reopening Drum Grid keeps the destination.
- Note gates now use the C++ 10-tick duration (about 42 ms at 120 BPM/PPQ 120)
  instead of a fixed 10 ms.
- Fixed the ALSA port-subscription query direction so `connected_connections()`
  sees active subscribers.
- Added tests for the note duration and QSynth auto-connection behavior.

### Root launchers (2026-12-28)

- Added repository-root `.sh` launchers for the main application
  (`dmidiplayer_py.sh`), the Drumstick utility dispatcher
  (`drumstick_py.sh`) and each utility under `drumstick/drumstick_py/utils`.
- `drumstick_py.sh` without arguments opens a Qt chooser for dmidiplayer and
  all graphical/CLI utilities, with an arguments field and terminal launch for
  CLI tools.  It falls back to the terminal menu when no display is available.
- The dispatcher accepts utility names and arguments, for example
  `./drumstick_py.sh vpiano` or `./drumstick_py.sh guiplayer song.mid`.
- Added launcher coverage to the utility tests.

### Automatic uchardet text-encoding detection (2026-12-28)

#### Added

- `drumstick_py.uchardet` provides `detect_charset()`,
  `detect_text_encoding()`, `normalize_encoding()` and the incremental
  `CharsetDetector`.  It uses the system `libuchardet` through `ctypes`, falls
  back to the `uchardet` command, and keeps the existing UTF-8/Latin-1
  heuristic when neither is installed.
- MIDI, RIFF MIDI and WRK parsers now feed all text metadata to uchardet after
  loading and store both the raw charset and the normalized Python codec in
  `MidiFile.detected_charset` / `MidiFile.detected_encoding`.  Title,
  info metadata, track names, instrument names, event text and WRK metadata
  use the detected encoding by default.
- `Sequence` keeps uchardet auto mode when no encoding is selected, reports
  `detected_encoding()` / `current_charset()`, and still gives an explicit
  `set_text_encoding()` override priority.  The Lyrics dialog's Auto entry
  shows the detected charset.
- Added regression tests for charset normalization, incremental detection,
  MIDI parser integration and Sequence auto/manual behavior.

### Exact utility UIs and WRK parity (2026-12-28)

#### Added

- The graphical utilities now load Python UI modules generated from the
  original C++ `.ui` files, preserving their menus, actions, toolbar and
  dialogs: `guiplayer.ui`, `vpiano.ui`, `connections.ui`, `preferences.ui`,
  `drumgrid.ui` and the three About dialogs.
- Ported `VPianoSettings` with the C++ settings groups/keys and defaults, plus
  the C++ custom note names, label visibility/orientation/octave, inverted
  colors, keyboard/mouse/touch options and MIDI Thru.
- Ported `guiplayer` with the original player window, its MIDI Setup dialog,
  toolbar/status-bar toggles and About dialogs.
- Ported `drumgrid` with the original pattern grid, shortcuts, MIDI connect
  dialog, About dialogs and C++ settings groups.
- WRK parity improvements: VARS global key signature, comments and variable
  records, track-name metadata, NSTREAM/segment markers, bar-relative meter/key
  timing and C++-compatible note-off velocities.
- Added the embedded C++ `fileTest2` WRK fixture as a regression test.

### Drumstick utilities port (2026-12-28)

#### Added

- PyQt6 ports of all ten Drumstick utilities: `drumgrid`, `guiplayer`, `vpiano`,
  `dumpsmf`, `dumpwrk`, `dumprmi`, `dumpmid`, `playsmf`, `metronome` and
  `sysinfo`.
- Ten `drumstick-*-py` local launchers plus the
  `python -m drumstick_py.utils <utility>` dispatcher.
- CLI dumpers for SMF/WRK/RMID, RIFF MIDI extraction, incoming-MIDI monitoring,
  SMF playback, metronome and system information.
- GUI `drumgrid` table/pattern player, `vpiano` keyboard/MIDI connectivity
  window, and a `guiplayer` wrapper using the existing PyQt6 player window.
- Tests for the CLI dumpers/extraction and all three graphical utilities.

### Drumstick Python library completion (2026-12-28)

#### Added

- Drumstick File: SMF writer (`write_smf()` / `MidiFile.write()` with
  `write_to_file` aliases), preserving channel events, meta/lyrics, SysEx,
  track names and End Of Track timing; RMID/WRK reader aliases.
- Drumstick RT: ALSA sequencer input, Network multicast input/output,
  Dummy input, streaming `MidiParser`, MIDI Thru, input signals matching the
  C++ API, and input driver/connection APIs on `BackendManager`.
- Drumstick Widgets: `PianoPalette` with all seven palette policies and
  persistence, `SettingsFactory`, and FluidSynth/Sonivox/Network/DLS
  configuration dialogs with read/write settings methods.
- `PianoKeyboard` compatibility methods and `PianoKeybd` alias for transpose,
  channel, velocity, keyboard/mouse enable, labels, octave naming, custom note
  names, palettes and note display.
- Tests for SMF round-trips, MIDI parsing/input, palettes, settings factory and
  configuration dialogs.

### Playback, channel and responsive-UI audit (2026-11-04)

#### Added

- **Internal SonivoxEAS output backend, now the default.**  This mirrors
  Drumstick's Linux `eassynth` backend, which the C++ AppImage uses first.
  The port drives `libsonivox` through ctypes, renders EAS audio in a worker
  thread and writes it to PulseAudio via `libpulse-simple`.  It uses
  Sonivox's embedded General MIDI samples, so the C++ and Python applications
  now use the same synthesis engine and do not depend on QSynth's SoundFont.
  Install `libsonivox3`, or build the source tree added under
  `Linux-SonivoxEas-devel/sonivox` with `./build-sonivox.sh`; without either
  the port falls back to FluidSynth.  The ctypes binding recognizes both the
  3.x (64-bit EAS types) and 4.x (32-bit EAS types) `S_EAS_LIB_CONFIG` layouts.
- **Internal FluidSynth output backend** as the second preference.  It loads
  a GM SoundFont (FluidR3_GM by default, or `DMIDIPLAYER_SOUNDFONT`) and sends
  notes, programs, controllers, pitch bend and SysEx directly to it.
- The configured percussion channel is explicitly kept in FluidSynth's DRUM
  mode and the GM drum bank (128).  Bank Select messages on that channel are
  ignored, so a stray `CC0=0` can no longer turn the drum track into a piano or
  guitar.  Additional GS/XG drum channels are left untouched.
- `Tools -> MIDI Connections` lists `sonivox`, `fluidsynth`, `alsa` and
  `dummy` as available; the selected driver is persisted and restored on the
  next launch.
- The FluidSynth audio driver can be overridden with
  `DMIDIPLAYER_FLUIDSYNTH_AUDIO`; soundfonts with `DMIDIPLAYER_SOUNDFONT` and
  the Sonivox library with `DMIDIPLAYER_SONIVOX_LIB`.

#### Removed

- **The main-window virtual keyboard and its instrument/channel selector were
  removed at the user's request.**  The keyboard did not fit the main interface
  and the user asked for it to be deleted to avoid malfunction.  All keyboard
  visualization remains available in `View -> Piano Player`, which uses the
  same channel-based model and the improved responsive layout.
- The `View -> Keyboard` action and the selector row above the old main
  keyboard were deleted.  The main window no longer creates a `PianoKeyboard`.
- Main-window keyboard/selector tests were removed; a regression test now
  asserts that `MainWindow` contains no `PianoKeyboard` and no selector.
- Per-channel note activity is still tracked for the Channels dialog level
  bars; it is no longer attached to a main-window keyboard.

#### Changed

- The Channels, Piano Player and Lyrics windows now use a normal top-level
  window type, so their title bars expose Minimize and Maximize in addition to
  Close.
- **Channels window redesigned for clarity.**  Activity is now a separate
  meter, Volume has its own column with a clear groove, blue fill, white handle
  and percentage readout, and the table explains the controls with a short
  hint. The dialog opens larger and includes accessible names/tooltips.
- **Per-song settings now persist automatically by default.**  A SQLite
  database `song-settings.sqlite3` records every loaded file, its full path,
  open count and timestamps, and stores the per-file channel volumes,
  mute/solo/lock, programs, labels, transposition, tempo, master volume and
  lyric encoding. Legacy `.cfg` files written by the Python port are migrated
  and still written as a compatibility copy.
- Existing C++ `.cfg` song settings (`[Global]` and `[MIDI Channel N]`) are
  imported read-only into SQLite on first use; the original files are not
  rewritten.
- Added original documentation about the difference between MIDI tracks and
  channels in Spanish and English, linked from the Help index and a new
  `Help -> Channels and Tracks` action.
- Updated the user guides to remove the obsolete `Window` menu and keyboard
  view references.

- Added original SVG icons for `View -> Channels`, `View -> Piano Player` and
  `View -> Lyrics`: a mixer/fader, a piano keyboard with a note, and a lyrics
  speech bubble with a music note.  They are applied directly and do not depend
  on the system icon theme.

- **`File -> Open` now starts playback automatically by default.**  The
  Preferences option "Auto-play after loading a file" and the Playback menu
  action can disable it, preserving the previous stopped behavior.
- Removed the duplicate `Window` menu.  Auxiliary windows remain available from
  `View` and `File -> Play List...`.

#### Fixed

- **Lyrics starts with the original 36-point font and a large window.**  The
  window opens at about 90% of the available screen (minimum 1000x650) so it is
  usable for singing, while a user resize is still remembered.  Preferences,
  Connections, Loop, toolbar customization, About and Help now also restore
  their last geometry; the Playlist, Channels, Piano Player and Lyrics windows
  already did.

- **The Lyrics and Texts window now behaves like the C++ one.**  Lyric
  syllables are concatenated instead of being rendered as one labeled
  paragraph per event; line breaks embedded in the MIDI (`@I`, `@K`, `/`, `\`,
  CR/LF) are honored.  Track names and all eight text types are available.
  Playback now updates character formats and scroll position in place instead
  of rebuilding the HTML on every position tick, so the current lyric remains
  visible and the view no longer jumps to the top.  Past, current and future
  text use the configured colors, with the current event highlighted.
  Added real-file tests with the three `MIDI-Karaoke/with-lyrics/` songs.

- **A tab containing fewer than eight channels no longer stretches its last
  keyboard over the full page.**  Every tab now reserves eight equal vertical
  slots; a single-channel tab keeps the same row height as the eight-row tab
  and leaves empty space below.  Hiding a channel still lets the remaining
  visible rows expand.  Added a regression test using
  `Our_God-Chris_Tomlin.mid` at 1360x768 and 1920x1080.

- **Seeking after a tempo change no longer drifts or jumps to the end.**
  `MidiFile.microseconds_to_tick()` used 500000 us/qn as the initial tempo
  instead of the file's tempo at tick 0.  The forward and inverse tempo maps now
  share one cached segment table, so `tick_to_microseconds()` and
  `microseconds_to_tick()` are consistent across every tempo change.  This was
  the root cause of the slider jumping backwards after a seek and of seeks near
  the end finishing immediately.

- **Playback now ends at the exact sequence end and stops the timer.**
  The scheduler previously ended when all events had been dispatched.  It now
  waits for the authoritative clock to reach `length_microseconds`, sets the
  final tick/microsecond, stops the `QTimer`, releases any active notes and
  emits `finished` exactly once.  Loop playback still rewinds to the loop start
  without entering the end-of-song state.

- **Seeking works while stopped, paused and playing.**  A seek releases active
  notes, invalidates pending events with `bisect_left` on the new tick, and
  restores the score state at the destination: bank select, program, channel
  volume, common controllers (pan, expression, sustain, etc.), pitch bend and
  channel pressure.  Repeated forward/backward seeks are covered by tests.

- **A manual program choice no longer overrides the whole song.**
  Selecting a patch in the Channels dialog sent it immediately, but the player
  also rewrote every later score program change with that patch, even when the
  channel was not locked.  The C++ behaviour is now matched: the manual patch
  updates the last program, score program changes are delivered normally, and
  only a locked channel substitutes the locked program.  A locked channel with
  no manual patch now receives its captured program instead of dropping the
  event.

- **Global and per-channel volume preserve the score's CC7 value.**
  Volume changes now scale the last volume controller sent by the file instead
  of assuming 100.  This prevents a file's quiet/balanced channels from being
  reset to full volume when the user moves the master slider.

- **Only one MIDI reset SysEx message is sent.**  The previous implementation
  sent GM Reset, GS Reset and XG Reset consecutively, which can leave a
  GS/XG-capable synthesizer in an inconsistent mode.  A single GM Reset is sent
  when the preference is enabled.

- **Controller, program and volume state is reset at position zero.**  This
  matches `GUIPlayer::play()` and prevents a new song from starting with a
  patch, bank or volume left over from another file or application.

- **Unmuting a channel resynchronizes its patch and controllers.**  Muted
  channels drop program/controller events; unmuting now sends the current bank,
  program, volume, common controllers and pitch bend so later notes do not sound
  with the wrong instrument.

- **Overlapping notes on the same pitch are tracked by count.**  One note-off
  no longer clears a still sounding voice in the player or in `PianoKeyboard`,
  and panic/silence paths send the required number of note-offs plus
  `all_notes_off`.

- **UI updates no longer starve the MIDI scheduler.**  Position signals are
  emitted at about 30 Hz instead of every 2 ms tick, and the informational event
  label at about 20 Hz.  Note visualization and channel activity still update on
  every note event.

- **Piano Player keyboards are no longer clipped at 1360x768.**  Rows used a
  72-pixel keyboard minimum plus a trailing stretch, requiring about 900 pixels
  for eight rows.  Rows now share all available vertical space, the keyboard
  minimum is 40 pixels, headers are font-metric sized, and a hidden channel
  releases its space to the other rows.  The dialog sizes itself from the
  available screen on first open, restores saved geometry afterwards, and
  clamps restored geometry to the current screen.  At 1920x1080 the keyboards
  grow to use the extra height.

- **Channels containing only a program change no longer widen the tightened
  key range.**  Only channels with actual note events contribute to the
  song-wide lowest/highest note.

- **System Common and real-time bytes in an SMF track are consumed safely**
  instead of being misdecoded as channel events.  Running status remains
  tolerant, matching Drumstick's reader.

- **The drum channel keeps its drum bank.**  The Python reset path was sending
  Bank Select 0/0 to all 16 channels before program 0, unlike C++
  `SequencePlayer::resetPrograms()`, which sends only the program.  On
  FluidSynth in XG mode (and on some hardware), Bank Select 0 switches channel
  10 from drums to a melodic channel, so the drum track plays a piano or guitar.
  The port no longer resets banks; after a seek or unmute it sends Bank Select
  only when the score explicitly selected a bank.  This now matches the C++
  instrument-loading behavior.

- **Identical Qt styles and palettes are no longer re-applied on every window
  creation.**  Repeated `QApplication.setStyle()`/`setPalette()` calls forced a
  full restyle of every live widget, slowed window creation and caused a
  nondeterministic PyQt offscreen crash in long test runs.  Style and palette
  changes are now skipped when the requested value is already active.

#### Added

- `Sequence.channel_infos()`, `Sequence.instrument_at_tick()` and
  `Sequence.channel_part_names()` as the shared channel model for the Piano
  Player and the Channels dialog.
- `PianoKeyboard.sizeHint()` / `minimumSizeHint()`, expanding size policy,
  overlap-aware note state and smaller black-key geometry for compact layouts.
- `PianoDialog.set_channel_instrument()` so program changes update Piano Player
  headings or tooltips.
- `PianoDialog.show_active_notes()` so opening the window during playback shows
  notes that are already sounding.
- Channel program/volume resynchronization after unmute and solo changes.

#### Changed

- The Piano Player tab label now reflects the actual channel numbers of its
  slice; contiguous slices still read "Channels 1-8" / "Channels 9-16".
- Tab grouping is documented as a Python-port UX extension.  The original C++
  Pianola has one frame per channel and no tabs.
- The scheduler uses one `QElapsedTimer` for both MIDI dispatch and the position
  reported to the UI.

#### Tests

- Added `tests/test_playback_timing.py`: tempo-map inversion, seek in stopped /
  paused / playing states, exact end position, timer stop, one `finished`
  signal, loop behaviour, program/volume reset at start, one reset SysEx,
  synchronous tick-zero dispatch, overlapping notes, seek state restoration and
  unmute resynchronization.
- Added `tests/test_channel_selector_and_pianola.py`: the merged per-channel
  model, tracks sharing a channel, percussion labels, manual-note channel
  routing, 4/7/9/14/16/17-part tab distribution, per-channel note routing and
  note-range filtering.
- Added `tests/test_pianola_layout.py`: 1360x768 and 1920x1080 geometry,
  no clipping for every keyboard in every tab, expanding space at larger
  resolutions, hidden-row redistribution and fullscreen.
- Added `tests/test_midi_output_messages.py`: note on/off, velocity-zero
  note-on, all 16 channels, program change, bank select, key/channel pressure,
  pitch bend, SysEx framing and same-tick dispatch order.
- Added `tests/test_midi_collection.py`: analysis of the six supplied
  `MIDI-Karaoke` files, expected channel counts, note pairing, invertible tempo
  maps, percussion entries, shared-channel merging and SysEx preservation.
- Added `tests/test_smf_system_messages.py`: System Common, real-time and
  truncated system-message parsing.
- Added `tests/test_platform_fallback.py`: the window remains usable with dummy
  output when ALSA/libasound is unavailable (Windows/macOS path).
- Full suite: **433 passed** with a Sonivox library available (system or local build); **430 passed, 3 skipped** without one.

#### Verification limits

- Real QSynth/FluidSynth listening was not possible in the audit environment:
  `/dev/snd/seq` is absent.  Parser events, scheduler timing and the exact ALSA
  message fields are tested, but tonal accuracy and SoundFont behaviour still
  require a manual listening pass with QSynth/FluidR3.
- The Preferences checkbox currently sends GM Reset only; choosing GM/GS/XG
  individually (as in C++) remains pending.

### Earlier channel-based Pianola correction

#### Fixed

- **Pianola shows one keyboard per MIDI channel, not per track.** The C++
  `Pianola` class displays exactly one piano keyboard per MIDI channel (0–15),
  hiding channels that are not used in the loaded file. The Python port
  previously created one keyboard per MIDI track, which could produce more rows
  than the C++ version because multiple tracks can share the same channel.

  For example, the file `Amor_amor_amor-Annette_Moreno_MIDI_Jorge_Gómez.mid`
  has 18 tracks with MIDI data but only 14 unique channels. The old
  implementation displayed 18 pianos (10 + 8 across two tabs); the corrected
  implementation displays 14 pianos (8 + 6 across two tabs), matching the C++
  AppImage.

#### Changed

- `Sequence.pianola_channel_infos()` replaces the track-based data source for
  the Pianola. It returns one dict per used MIDI channel with keys `channel`,
  `title`, `min_note`, and `max_note`.

- `PianolaDialog.set_channels()` replaces `set_tracks()`. The internal data
  structures now map channel numbers to keyboards, checkboxes, and containers
  instead of track numbers.

- `PianolaDialog.note_on()` and `note_off()` now route directly to the
  channel's keyboard in O(1) instead of iterating over all tracks to find
  matching channels.

- Tab labels changed from "Tracks 1–8" to "Channels 1–8".

- Status bar messages changed from "Track N" to "Channel N" when showing/hiding
  individual pianos.

#### Tests

- Updated `test_pianola_dialog_shows_only_channels_with_midi` to expect channel
  labels ("Channel 2 - Part 2") instead of track labels.
- Updated `test_pianola_dialog_splits_channels_into_tabs_of_eight` to expect 2
  tabs of 16 channels instead of 3 tabs of 17 tracks.
- Updated object name references from `pianola_track_*` to `pianola_channel_*`
  across all pianola-related tests.
- Historical result at that time: 17 pianola tests and 87 parser/sequence/settings/i18n tests passed.

#### Technical Details

**Root cause:** The C++ `Pianola` class uses a fixed array of 16 frames
(`m_frame[MIDI_STD_CHANNELS]`), one per MIDI channel. `initSong()` calls
`channelUsed(i)` for each channel to show/hide rows. The Python port
incorrectly used `midi_track_infos()` which returns one entry per MIDI track.

**Key files changed:**
- `dmidiplayer/dmidiplayer_py/sequence.py` — added `pianola_channel_infos()`
- `dmidiplayer/dmidiplayer_py/app.py` — refactored `PianolaDialog` for
  channel-based display
- `tests/test_app_playlist.py` — updated pianola test assertions and object names
- `ROADMAP.md` — updated documentation to reflect channel-based Pianola
