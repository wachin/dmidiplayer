# Qt/Python PyQt6 Port Roadmap

Last updated: 2026-11-04.

This file is the handoff document for continuing the migration in a future
session. Before changing code, read especially:

- `Current State At Handoff`
- `Quick Verification`
- `Next Session: Concrete Tasks`
- `Known Limitations`
- `Debian-Packaging-Notes.md` if the work touches licensing, bundled assets,
  sample files, or future Debian upload constraints

## Visual Reference

The original C++ sources remain the behavioral reference for the port.
Screenshot sets are not kept in the repository; capture a temporary image when
a window changes and compare it against the corresponding C++ behavior.

Keep this checklist active while porting:

- [ ] Capture the main window after layout changes.
- [ ] Capture every Piano Player tab at 1360x768 and 1920x1080.
- [ ] Capture Playlist, Lyrics, Channels and Rhythm windows when they change.
- [ ] When the implementation and C++ behavior differ, record the gap in the
  relevant roadmap section before calling the feature complete.

This repository contains two C++/Qt projects that must coexist during the port:

- `drumstick`: the MIDI library stack for Qt. In Python it lives as
  `drumstick_py` inside the same directory.
- `dmidiplayer`: the player application that depends on Drumstick. In Python it
  lives as `dmidiplayer_py` inside the same directory.

The conversion should be done in layers. Port `drumstick_py` first, then connect
`dmidiplayer_py` to that Python API. Keep the original C++ code as reference
until every module reaches functional parity and has tests.

## Full Drumstick Ecosystem

![Drumstick ecosystem](drumstick-ecosystem.webp)

The `drumstick-ecosystem.webp` image shows how the Drumstick family fits
together. Green blocks are Drumstick libraries or utilities; pink blocks are
external applications or external dependencies. For this port, the important
point is that `dmidiplayer_py` must not be treated as an isolated program: it
should depend on a Python equivalent of the original C++ Drumstick ecosystem.

Reference C++ libraries and expected Python equivalents:

- `Drumstick::ALSA`: Linux-only ALSA Sequencer layer. In Python this is being
  replaced inside `drumstick_py.rt` using `ctypes` over `libasound.so.2`.
- `Drumstick::File`: file I/O for `.mid`, `.kar`, `.rmi`, and `.wrk`. In Python
  this is replaced by `drumstick_py.file`.
- `Drumstick::RT`: realtime MIDI I/O with ALSA, FluidSynth, and other backends.
  In Python this should become a reusable input/output API for `dmidiplayer_py`,
  `vpiano_py`, and future utilities.
- `Drumstick::Widgets`: Qt MIDI widgets, especially virtual piano/keyboard
  widgets. In Python this is replaced by `drumstick_py.widgets`.

Besides `dmidiplayer_py`, the final goal includes complete PyQt6 ports of the
three graphical Drumstick utilities listed in `drumstick/readme.md`:

- `drumgrid`: "Drumstick Drum Grid", a graphical drum pattern editor/player.
  It mainly depends on the ALSA layer.
- `guiplayer`: "Drumstick ALSA MIDI Player", a graphical MIDI/WRK player based
  on Drumstick::ALSA and Drumstick::File. It is a direct reference for player
  behavior and comparison testing.
- `vpiano`: "Drumstick Virtual Piano", a graphical virtual piano based on
  Drumstick::RT and Drumstick::Widgets. It should validate realtime I/O and
  reusable widgets.

These three applications must have their own Python launcher scripts, complete
PyQt6 UIs, basic tests, and usage documentation. The repository should end up
providing a coherent family:

- `dmidiplayer-py`
- `drumstick-drumgrid-py`
- `drumstick-guiplayer-py`
- `drumstick-vpiano-py`

## Final Functional Parity Goal

The goal of this port is for `dmidiplayer_py`, using `drumstick_py`, to become a
complete and pleasant real-world MIDI player: open songs, sound good with MIDI
hardware or software synths, show useful musical information, help singers and
instrumentalists rehearse, and keep a practical UI for playlists, repertoire,
and karaoke.

This section summarizes the final expected features from the dmidiplayer and
Drumstick documentation. It is the target list for the whole migration.

### File Formats And Parsing

- [x] Open `.mid`, `.midi`, `.kar`, and RIFF-wrapped `.rmi` files.
- [x] Open Cakewalk `.wrk` files.
- [x] Port RIFF MIDI.
- [x] Preserve channel MIDI events, meta events, lyrics, text, markers, cue points,
  tempo changes, time signatures, key signatures, and SysEx.
- [x] Detect or allow choosing text/lyrics encoding.
- [x] Report file errors without closing the application.
- [x] Keep enough metadata for lyrics, channel views, player piano, duration, bars,
  and position lookup.

### MIDI Output And Synthesizers

- [x] Send MIDI to hardware ports through ALSA sequencer destinations.
- [x] Send MIDI to software synths through Drumstick backends:
  - [x] ALSA sequencer on Linux;
  - [x] SonivoxEAS through `libsonivox` and PulseAudio, matching the C++
    AppImage's first backend;
  - [x] Build the native Sonivox library from the bundled
    `Linux-SonivoxEas-devel/sonivox` source with `./build-sonivox.sh`; the
    Python wrapper discovers that build before system libraries;
  - [x] FluidSynth through libfluidsynth, with the configured drum channel
    forced to DRUM and the GM drum bank;
  - [ ] other backends available or reasonable in the Python version.
- [x] List MIDI destinations and connect/disconnect from the UI.
- [x] Support dummy output for automated tests.
- [x] Send a MIDI reset SysEx before playback when configured.
  - The Preferences checkbox currently sends a single **GM Reset**, matching
    the safest subset of C++ `SequencePlayer::sendResetMessage()`.
  - The C++ UI lets the user choose GM, GS or XG.  Adding that choice to the
    Python Preferences is still pending; sending all three in sequence was a
    defect because it left GS/XG-capable synthesizers in an inconsistent mode.
- [x] Reset controllers, programs and channel volumes at position 0 before the
  first score events, matching C++ `GUIPlayer::play()`.
- [x] Run `all_notes_off` when stopping, pausing, changing files, closing, seeking,
  or changing loop.
- [x] MIDI output failures must be recoverable UI errors, not process aborts.

### Playback Controls

- [x] Play, pause/resume, and stop.
- [x] Fast forward and rewind by bar.
- [x] Jump to a specific bar number.
- [x] Move the position with a slider.
- [x] Auto-play after loading a file is enabled by default; it can be disabled
  from Preferences or the Playback menu to keep the previous stopped behavior.
- [x] Show current state in the status bar: playing, stopped, paused, loading,
  error, etc.
- [x] Auto-advance to the next playlist item when the preference is enabled.
- [x] Use one `QElapsedTimer` as the authoritative playback clock for both MIDI
  dispatch and the position slider.
- [x] Stop the scheduler timer and set the exact final tick/microsecond at the
  end of the sequence; `finished` is emitted once.
- [x] Keep loop playback from entering the end-of-song state.
- [x] Seek while stopped, paused and playing; release active notes, invalidate
  pending events with `bisect_left`, and restore bank, program, volume,
  controllers and pitch bend at the new position.
- [x] Throttle position and status-label UI updates so they cannot starve the
  MIDI scheduler.

### Tempo, Transpose, And Volume

- [x] Transpose song tonality between -12 and +12 semitones.
- [x] Do not transpose the configured percussion channel, GM channel 10 by default.
- [x] Control global volume from 0% to 200%, sending MIDI CC7 while respecting the
  MIDI 0-127 range.
- [x] Reset global volume.
- [x] Scale tempo from 50% to 200%.
- [x] Reset tempo.
- [x] Show effective tempo in BPM, starting at 120 BPM when the file has no tempo.
- [x] Update visible BPM during playback when the file has tempo changes.
- [x] Apply pitch/tempo/volume to the scheduler and outgoing events, not just the UI.

### Jump, Loop, And Musical Positioning

- [x] Calculate bars from tempo and time-signature maps.
- [x] Jump to a bar number from 1 to the last bar of the song.
- [x] Define a loop between two bars.
- [x] Enable/disable loop during playback.
- [x] Keep the position slider synchronized with ticks, real time, and bars.
- [x] Allow arbitrary seek without leaving stuck notes.

### Per-Song Settings

- [x] Save and load per-song settings in `$HOME/.dmidiplayer`.
- [x] Use the song name plus `.cfg` suffix.
- [x] Allow automatic load/save depending on preferences.
- [x] Allow manual load/save from the menu.
- [x] Save:
  - [x] text/lyrics encoding;
  - [x] MIDI file path;
  - [x] transpose;
  - [x] tempo variation;
  - [x] global volume variation.
- [x] Save per channel:
  - [x] volume variation;
  - [x] editable label;
  - [x] MIDI patch/program;
  - [x] solo state;
  - [x] mute state;
  - [x] lock state.

### Channel View

- [x] Show up to 16 rows, one per used MIDI channel.
- [x] Show only channels that are actually present in the loaded MIDI file.
- [x] Show channel number and editable label.
- [x] Use track/instrument metadata as the default channel label when available.
- [x] Mute per channel.
- [x] Solo per channel, reducing other channels according to preference.
- [x] Activity/level indicator per channel.
- [x] Volume slider per channel.
- [x] Patch lock to prevent program changes sent by the file.
- [x] Patch/program selector.
- [x] Patch/program selector using General MIDI names.
- [x] Synchronize channel changes with realtime playback.

### Player Piano / Pianola

- [x] Show only the MIDI channels that are actually present in the loaded MIDI data.
  Verified against the original C++ source (`dmidiplayer/pianola.cpp`):
  `QFrame* m_frame[MIDI_STD_CHANNELS]` creates one frame per MIDI channel and
  `Pianola::initSong()` calls `enableChannel(i, m_song->channelUsed(i))`.
  Multiple tracks sharing the same channel are therefore merged into one row;
  the number of keyboards is channel-based, not track-based.
- [x] Use tabs inside the Pianola window when the MIDI file contains many channels.
  **The C++ Pianola has no tabs.**  It lays out all 16 channel frames in one
  window and hides unused ones.  Tabs of eight are a Python-port UX extension
  required by the current design, not C++ parity.
  - [x] First tab opens by default and shows up to 8 used MIDI channels.
  - [x] If the file uses more than 8 MIDI channels, show the next used channels
    in a second tab (for example 14 channels -> 8 + 6; 16 channels -> 8 + 8).
  - [x] Additional tabs are created automatically for any extended data model
    (verified with 17 synthetic parts -> 8 + 8 + 1).
  - [x] Each tab lets the user view the instruments/channels it contains.
- [x] Tab labels use the actual channel numbers when the set is not contiguous.
- [x] Show one row per used MIDI channel in the current Pianola window slice.
- [x] Each row has a channel/part label and a keyboard; a program change updates
  the heading when the row has no separate part name, and always updates the
  tooltip.
- [x] Responsive layout: rows share all available vertical space, with no
  trailing stretch.  At 1360x768 all eight keyboards of a tab are complete and
  unclipped; at 1920x1080 the keyboards grow to use the extra height.
- [x] First opening sizes the window from the available screen geometry; later
  openings restore the saved geometry, and fullscreen is available.
- [x] Highlight keys according to MIDI notes being played in the minimal keyboard.
- [x] Allow show/hide individual channel keyboards in the current Pianola window slice.
- [x] Allow show all / hide all channel keyboards in the current Pianola window slice.
- [x] Allow customizable colors per channel/state.
- [x] Allow velocity tinting.
- [x] Show note names according to preference:
  - [x] never;
  - [x] minimal;
  - [x] when active;
  - [x] always.
- [x] Support configurable octave designation.
- [x] Allow manual note playing with computer keyboard and mouse where appropriate.
- [ ] Window menu:
  - [x] fullscreen;
  - [x] adjust key range to actually used octaves;
  - [ ] more detailed visibility/view controls if the original window requires them.
- [x] Key range now uses the C++ global song-wide behavior (tightened octaves
  or fixed 88 keys) instead of per-track narrowing.
  - Only channels with actual note events contribute to the song range; a
    channel that contains only a program change no longer widens the range to
    the full 88 keys.

### Lyrics And Karaoke

- [x] Show MIDI/KAR meta text.
- [x] Prefer the track containing lyric meta events when the file has lyrics.
- [x] Filter by track:
  - [x] all tracks;
  - [x] individual track.
- [x] Automatically select the lyric track when present, otherwise the track with the most text data.
- [x] Filter by text type:
  - [x] lyrics;
  - [x] text;
  - [x] marker;
  - [x] cue point;
  - [x] other relevant types;
  - [x] all.
- [x] Detect encoding automatically and allow manual override.
- [x] Concatenate lyric syllables and preserve the line breaks embedded in the
  MIDI, matching the C++ `sanitizeText()` behavior.
- [x] Show track names in the track selector and the eight C++ text types.
- [x] Follow playback without rebuilding the document: past text is dimmed,
  the current event is highlighted, future text keeps the configured color,
  and the view scrolls to keep the current lyric visible.
- [x] Copy lyrics to clipboard.
- [x] Save lyrics to a file with selected encoding.
- [x] Print lyrics.
- [x] Change lyrics font; the default is the original 36-point size.
- [x] Open the lyrics window large enough for singing (minimum 1000x650, about
  90% of the screen by default) and remember user resizes.
- [x] Fullscreen lyrics view.

### Rhythm View

- [x] Port the embedded Rhythm view in the main window.
- [x] Allow showing/hiding it from the View menu.
- [x] Synchronize it with playback, tempo, and bars.

### Playlists And Repertoire

- [x] Manage playlists from `File -> Play List...`.
- [x] Create, modify, sort, open, and save playlists.
  - [x] Playlist rows now show friendly song titles while preserving the real file path internally.
  - [x] Open and save `.lst` playlists.
  - [x] Add and remove playlist entries.
  - [x] Reorder playlist entries up and down.
  - [x] Randomize playlist entry order from the playlist manager.
  - [x] Sort playlist entries alphabetically.
  - [x] Open `.lst` playlists from shared file-opening paths, including startup arguments.
- [x] Show the playlist file name in the window title.
- [x] Navigate manually with Next and Previous.
- [x] Create a temporary playlist when opening multiple command-line files.
- [x] Create a temporary playlist when dragging/dropping files into the window.
- [x] Remember the last opened or saved playlist.
- [x] Do not save playlists automatically unless explicitly requested.
- [x] Use plain text playlist files, one file per line.
- [x] Support absolute paths and paths relative to the `.lst` file.
- [x] Allow starting with an empty playlist.
- [x] Include an initial playlist with examples.

### File Opening And Recent Files

- [x] Open files from menu/toolbar.
- [x] The file chooser now accepts `.wrk` so the app can surface the explicit unsupported error path.
- [x] Recent files menu, remembering up to ten entries.
  - [x] Recent file actions now use friendly song titles while preserving the real file path internally.
- [x] Open files passed on the command line.
- [x] Open `.lst` playlists passed on the command line.
- [x] Integrate with file managers through "Open With...".
- [x] Support drag and drop into the main window.

### Preferences

- [x] Preferences dialog with Restore Defaults button.
- [ ] General tab:
  - [x] percussion channel, default 10, persisted in settings;
  - [x] solo volume reduction percentage, default 50%;
  - [x] auto-play on load;
  - [x] playlist auto-advance;
  - [x] auto-load/save song settings;
  - [ ] sticky window borders, if kept for Windows;
  - [x] force dark mode where applicable;
  - [x] use internal icon theme;
  - [x] Qt Widgets style;
  - [x] MIDI reset SysEx before playback.
- [ ] Lyrics tab:
  - [x] font;
  - [x] future text color;
  - [x] past text color.
- [ ] Player Piano tab:
  - [x] highlight palettes;
  - [x] single highlight color;
  - [x] velocity tinting;
  - [x] note-name font;
  - [x] note-name display mode;
  - [x] octave designation.
  - [x] Match C++ Pianola key range behavior (global song range, not per-track):
    - [x] Compute a *song-wide* MIDI note range `lowest..highest` (from all note on/off/key pressure events), and use that range for every displayed keyboard row (including additional tabs when there are >8 channels).
    - [x] Support a "Tighten the number of keys" option that switches between:
      - [x] Default fixed keyboard: 88 keys, starting key A (`DEFAULTNUMBEROFKEYS=88`, `DEFAULTSTARTINGKEY=9`, `DEFAULTBASEOCTAVE=1` in Drumstick).
      - [x] Tightened keyboard: expand to whole octaves covering the used range:
        - `octave_base = floor(lowest / 12)`
        - `upper_octave = floor(highest / 12)`
        - `num_keys = (upper_octave - octave_base + 1) * 12 + 1`
        - `start_key = 0`
        - apply `base octave = octave_base` to the keyboard(s)
    - [x] When the tighten option toggles, recompute and reapply the same global range to all visible keyboards.
  - [x] The per-track narrowed keyboard behavior was superseded by the global song range above.
- [x] Persist basic application preferences with `QSettings`.

### Toolbar Customization

- [x] Allow moving the toolbar through the default Qt toolbar.
- [x] Allow toolbar at top, bottom, or floating when Qt supports it.
- [ ] Customization dialog with:
  - [x] available actions;
  - [x] selected actions;
  - [x] add/remove;
  - [x] move up/down.
- [ ] Button styles:
  - [x] icon only;
  - [x] text only;
  - [x] text beside icon;
  - [x] text under icon;
  - [x] follow Qt style.

### Main UI And Views

- [ ] Port File menu, View menu, tools, status bar, and main dialogs.
- [x] Auxiliary windows are reachable from `View` and `File -> Play List...`;
  the duplicate `Window` menu was removed.
- [x] Original SVG icons for the Channels, Piano Player and Lyrics actions.
- [x] Channels window UX: separate Activity/Volume columns, visible slider
  groove/handle, percentage readout, tooltips and an explanatory hint.
- [x] SQLite song-settings database keyed by full path, with opened-file history
  and legacy `.cfg` migration; automatic save/load enabled by default.
- [x] Spanish and English `channel-and-track.md` tutorials, linked from Help.
- [x] Channels, Piano Player and Lyrics title bars include Minimize and Maximize.
- [x] Main window now includes a transport summary panel with large time and compact tempo/volume/pitch readouts closer to the original reference.
- [x] Main window file summary now shows both song title and filename when they differ.
- [x] Main window now includes a compact playback indicator strip beside the file summary, closer to the original reference.
- [x] Main window now includes a compact bar:beat summary beside the transport slider, closer to the original reference.
- [x] Main window now includes a dedicated master-volume strip on the right side, closer to the original reference.
- [x] Main window now includes a dedicated bottom transport deck reusing the core playback actions, closer to the original reference.
- [x] The main window has **no virtual keyboard**.  The keyboard and its
  instrument/channel selector were removed at the user's request after the
  main-window layout proved unsuitable.  All keyboard visualization now lives
  in `View -> Piano Player`.
  - [x] The `View -> Keyboard` action and the selector row were deleted.
  - [x] Per-channel note activity is still tracked for the Channels dialog
    level bars, but it is no longer attached to a main-window keyboard.
  - [x] `Sequence.channel_infos()` remains the shared model used by the
    Piano Player and the Channels dialog.
  - [x] Tests assert that `MainWindow` contains no `PianoKeyboard` and no
    keyboard selector.
- [ ] Independent views:
  - [x] Channels;
  - [x] Lyrics;
  - [x] Piano Player.
  - [x] Channels window now uses a more compact row layout closer to the original reference.
  - [x] Channels window now includes a compact popup tools menu for global mute/solo/volume/lock actions, closer to the original reference controls.
  - [x] Lyrics window now uses a compact top control row with a popup actions menu closer to the original reference.
- [ ] Embedded views that can be shown/hidden:
  - [x] toolbar;
  - [x] status bar;
  - [x] Rhythm.
- [ ] Keep existing icons and internal theme where needed.
- [ ] Port Help and About window.
- [ ] Port translations, especially English and Spanish.

### Documentation, Help, And Distribution

- [x] Document installation and usage in README.
- [x] Keep testing notes for MX Linux 23, RT kernel, QjackCtl, QSynth, and
  `FluidR3.sf2`.
- [x] Port local help from existing markdown/html files.
  - [x] Add a dedicated PyQt6 user guide for the current interface.
- [ ] Prepare local packaging once the port is stable:
  - [x] launcher scripts;
  - [x] `.desktop` file;
  - [ ] resources;
  - [x] icons;
  - [ ] translations;
  - [ ] possible `pyproject.toml`.

### Success Criteria

- [x] dmidiplayer Python plays real files with initial realtime MIDI output.
- [ ] The main experience matches or improves the C++ version for opening, playing,
  pausing, stopping, navigating, changing tempo/pitch/volume, and using
  playlists.
- [ ] Channel, lyrics, player piano, and rhythm views are synchronized with playback.
- [ ] Preferences and song settings survive across sessions.
- [x] Automated tests cover parser, scheduler, dummy output, basic ALSA conversion,
  and critical UI flows.
- [x] The application never leaves stuck notes after stop, seek, close, or MIDI
  output failure.
- [ ] `drumgrid`, `guiplayer`, and `vpiano` also exist as complete PyQt6
  applications and reuse `drumstick_py` instead of duplicating MIDI logic.

## Current State At Handoff

A runnable Python base exists and stays inside each project directory without
removing or replacing the original C++ code.

- `drumstick/drumstick_py/`
  - [x] `file.py`: dependency-free SMF reader with tempo map, real duration,
    time signatures, key signatures, text metadata, bar calculations, basic
    metadata, and RIFF INFO metadata.  The tempo map is now shared by
    `tick_to_microseconds()` and `microseconds_to_tick()` as an exact cached
    inverse; this fixed seek drift after tempo changes.  System Common and
    real-time bytes are consumed safely.
  - [x] `rt.py`: `BackendManager`, dummy output, diagnostics with
    `python3-alsaaudio`, initial ALSA sequencer output through `libasound`, ALSA
    destination listing, and port connection.
  - [x] `widgets.py`: initial PyQt6 `PianoKeyboard`.
- `dmidiplayer/dmidiplayer_py/`
  - [x] `app.py`: PyQt6 window with list, controls, position slider, ALSA
    destination selector, compact toolbar, two-row musical controls,
    time/BPM/bar display, previous/next bar navigation, direct bar jump,
    bar-based loop controls, and a responsive tabbed Pianola that shows one
    keyboard per used MIDI channel.  The main window has no virtual keyboard.
  - [x] `i18n.py`: Qt `.qm` translation loading with English as source language.
  - [x] `settings.py`: persistent configuration through
    `QStandardPaths.AppConfigLocation` and `QSettings`.
  - [x] `sequence.py`: model that loads SMF through `drumstick_py`.
    `channel_infos()` is the shared per-channel model used by the Piano
    Player and Channels dialog; `pianola_channel_infos()` delegates to it.
  - [x] `player.py`: `QTimer` scheduler with one `QElapsedTimer` reference for
    dispatch and UI position, exact end-of-song handling, seek state
    restoration, program/bank/volume tracking, and active-note counts.
  - [x] `__main__.py`: `python3 -m dmidiplayer_py` entry point.
- [x] `dmidiplayer/dmidiplayer-py`: local launcher that configures `PYTHONPATH`.
- [x] Tests:
  - [x] `tests/test_smf_parser.py`
  - [x] `tests/test_alsa_event.py`
  - [x] `tests/test_sequence_player.py`
  - [x] `tests/test_i18n.py`
  - [x] `tests/test_settings.py`
  - [x] `tests/test_app_playlist.py`
  - [x] `tests/test_playback_timing.py`
  - [x] `tests/test_channel_selector_and_pianola.py`
  - [x] `tests/test_pianola_layout.py`
  - [x] `tests/test_midi_output_messages.py`
  - [x] `tests/test_midi_collection.py`
  - [x] `tests/test_smf_system_messages.py`
  - [x] `tests/test_platform_fallback.py`
- [x] Parser coverage added after the initial handoff:
  - [x] format 1 multi-track event merging;
  - [x] running status events and malformed running-status error reporting;
  - [x] SysEx `0xF0` and `0xF7` events;
  - [x] time signature, key signature, lyrics, marker, and RIFF INFO metadata.
- [x] ALSA connection handling added after the initial handoff:
  - [x] active output connections are tracked by `AlsaSequencerOutput`;
  - [x] the UI can disconnect active ALSA destinations;
  - [x] `snd_seq_event_t` layout is covered by a small ctypes test.
- [x] `README.md`: testing notes for MX Linux 23, RT kernel, QjackCtl, QSynth, and
  `FluidR3.sf2`.
- [x] `drumstick-ecosystem.webp`: diagram used in this Roadmap to document the full
  Drumstick ecosystem target.

Functional state:

- [x] `./dmidiplayer/dmidiplayer-py --help` works.
- [x] The PyQt6 window starts.
- [x] `.mid`, `.midi`, and `.kar` files can be loaded when they are SMF-compatible
  with the current parser.
- [x] The parser computes tempo map, bars, time signatures, key signatures, text,
  and real duration.
- [x] The player emits events to the configured output using real timing derived
  from the tempo map.
- [x] The position slider supports seek by tick while stopped, paused or
  playing. Seeking releases active notes, invalidates pending events, restores
  program/bank/controller state, and continues when playback was active.
- [x] The slider and MIDI dispatch share one clock; the timer stops at the
  exact sequence end and the final position is the last tick.
- [x] The main window contains no virtual keyboard; the Piano Player is the
  only keyboard view and does not filter the MIDI output of the whole song.
- [x] The Piano Player remains complete at 1360x768 and expands at 1920x1080.
- [x] The UI shows current/total time, effective BPM, and current/total bar. BPM
  respects MIDI tempo changes and the selected tempo percentage.
- [x] The UI has initial `Bar -` and `Bar +` actions for previous/next bar seek.
- [x] The UI has a `Jump bar` control with `Go` to seek directly to a specific bar.
- [x] The list works as a temporary playlist:
  - [x] multiple files can be loaded from the command line or file dialog;
  - [x] `Previous` and `Next` navigate the list;
  - [x] playback auto-advances to the next song at the end.
- [x] Initial pitch and tempo controls live in the main panel:
  - [x] transpose from -12 to +12 semitones;
  - [x] GM percussion channel 10 is not transposed;
  - [x] tempo from 50% to 200%, applied to scheduler timing.
- [x] Initial global volume control:
  - [x] scales MIDI CC7 from 0% to 200%;
  - [x] sends CC7 to all 16 channels when changed;
  - [x] clamps to MIDI range 0-127.
- [x] Basic bar-based loop:
  - [x] `Loop`, `Start bar`, and `End bar` controls in the main panel;
  - [x] the UI converts bar numbers to MIDI ticks with `tick_for_bar()`;
  - [x] reaching the loop end rewinds to the start and sends `all_notes_off`;
  - [x] loop dialog is available from `Playback -> Loop...` and applies the chosen bar range.
- [x] UI source strings are in English and can load Qt Linguist compiled
  translations from `dmidiplayer/dmidiplayer_py/translations`.
- [x] Configuration is stored under `.config` on Linux and AppData/equivalent on
  Windows through Qt. The last folder visited by the Open MIDI dialog is
  remembered.
- [x] The app tries ALSA sequencer first.
- [x] If ALSA sequencer fails, the app falls back to dummy output and still opens
  the UI.
- [x] `python3-alsaaudio` is used only for card/PCM diagnostics. It does not expose
  ALSA sequencer MIDI.
- [x] ALSA MIDI output is implemented with `ctypes` over `libasound.so.2`.
- [x] ALSA SysEx events are marked as variable length, avoiding `Invalid argument`
  with files such as `examples/test.mid`.
- [x] The UI lists ALSA destinations and can connect directly to QSynth, FluidSynth,
  or another compatible MIDI port. If QSynth/FluidSynth is detected at startup,
  it tries to auto-connect.
- [x] The Pianola shows one keyboard per MIDI channel (max 16), matching the
  C++ behaviour.  Each tab holds up to 8 channels.  The previous track-based
  display showed too many rows (e.g. 18 instead of 14 for a multi-track
  file) because multiple MIDI tracks can share the same channel.

Current execution:

```bash
./dmidiplayer/dmidiplayer-py file.mid
```

Real ALSA MIDI output has an initial implementation. If ALSA sequencer is not
available, the app automatically falls back to dummy output so parser, UI, and
timing can still be validated.

ALSA sequencer requires `/dev/snd/seq`. On Debian it is usually enabled by the
`snd-seq` kernel module. Check with:

```bash
aconnect -lo
```

If `aconnect -lo` fails with `open /dev/snd/seq failed`, load the module:

```bash
sudo modprobe snd-seq
```

After launching `dmidiplayer-py`, the ALSA port can be connected from the app's
`MIDI destination` selector. `aconnect` remains useful for manual diagnostics.

## Quick Verification

From the repository root:

```bash
./dmidiplayer/dmidiplayer-py --help
PYTHONPATH=drumstick:dmidiplayer python3 -m compileall drumstick/drumstick_py dmidiplayer/dmidiplayer_py tests
QT_QPA_PLATFORM=offscreen PYTHONPATH=drumstick:dmidiplayer python3 -m pytest tests -q
QT_QPA_PLATFORM=offscreen timeout 2s ./dmidiplayer/dmidiplayer-py
```

Notes:

- The offscreen command should end by `timeout` because the app remains open;
  that is normal.
- If `/dev/snd/seq` does not exist in the environment, ALSA will print a warning
  and the app will use dummy output. That is not an import failure.
- After `compileall`, generated `__pycache__` directories can be removed if
  desired.
- With a Sonivox library available (system or local build) the complete suite
  reports **432 passed**; without one the three Sonivox tests are
  skipped and the result is **429 passed, 3 skipped**.  An optional ALSA
  fixture can add one more skip when `/dev/snd/seq` is unavailable.
- UI layout tests render offscreen at 1360x768 and 1920x1080 and assert that
  every keyboard of every tab is inside its page, so they catch key clipping
  without a physical display.

Manual ALSA test:

```bash
aconnect -lo
./dmidiplayer/dmidiplayer-py file.mid
aconnect -lo
```

In another terminal, connect the `dmidiplayer PyQt6` port to FluidSynth,
hardware MIDI, QSynth, or another ALSA synthesizer.

## 2026-11 Playback, Channel And Responsive UI Audit

This audit compared the Python port against the original C++ sources rather
than assuming the previous roadmap notes were correct.

### Confirmed C++ behaviour

- `Pianola` is channel-based, not track-based: `m_frame[MIDI_STD_CHANNELS]`,
  `initSong()` -> `enableChannel(i, channelUsed(i))`.  The count is the number
  of used MIDI channels (max 16).  Tracks sharing a channel are merged.
- The C++ Pianola has **no tabs**.  Tabs of eight are a Python-port extension.
- `Pianola::setNoteRange()` uses the global song lowest/highest note and starts
  with `m_tightenKeys = true`.
- `GUIPlayer::play()` resets controllers, programs and volumes when the
  position is zero, and `SequencePlayer::sendResetMessage()` sends **one**
  selected reset SysEx message.
- A channel label receives the track name of the track with the most events on
  that channel (`smfTrackEnd`); program changes do not create extra tracks or
  channels.

### Root causes corrected

1. **Tempo-map inverse ignored the initial tempo.**  `microseconds_to_tick()`
   started from 500000 us/qn instead of the tempo at tick 0.  After any seek,
   the slider position drifted and could pass the song end, making playback
   appear broken.  Both directions now share a cached segment table.
2. **Playback end was detected by event exhaustion, not by the clock.**  The
   timer could stop at an event boundary or keep the UI moving after the
   scheduled sequence.  The scheduler now finishes only when the clock reaches
   `length_microseconds`, sets the exact final tick, stops the timer and emits
   `finished` once.  Loop mode is checked first.
3. **Seek did not restore channel state.**  Seeking now releases notes,
   rebuilds the tempo/tick position, discards obsolete events with
   `bisect_left`, and restores bank, program, volume, common controllers,
   pitch bend and channel pressure.
4. **A manual program selection permanently overrode the score.**  The old
   `_channel_program_event()` applied the UI patch to every later program
   change even when the channel was not locked.  It now matches C++: manual
   selection sends a program and updates the last program; score program
   changes play normally unless the channel is locked; a locked channel
   receives the locked program.
5. **Channel volume changes discarded the score's CC7 value.**  Global and
   per-channel volume now scale the last CC7 sent by the file
   (`_channel_base_volumes`) instead of assuming 100.
6. **All three GM+GS+XG reset messages were sent together.**  This could leave
   GS/XG synthesizers in an inconsistent mode.  Only a GM Reset is sent when
   the preference is enabled.
7. **Position/status UI updates competed with MIDI dispatch.**  Position
   signals are throttled to about 30 Hz and the informational event label to
   20 Hz; note visualization still updates for every note event.
8. **The main keyboard displayed every channel at once.**  A temporary
   selector was added, but the user subsequently decided that a keyboard in
   the main window does not fit the application.  The keyboard and selector
   were removed; the Piano Player remains the only virtual keyboard view.
9. **Piano Player rows were pinned to a 72-pixel minimum with a trailing
   stretch.**  Eight rows needed about 900 pixels, so a 1360x768 screen clipped
   the keys.  Rows now share the available height, the keyboard minimum is 40
   pixels, the dialog sizes itself from the screen on first open, and saved
   geometry is clamped to the screen.
10. **Channels without notes widened the tightened key range.**  Only channels
    with actual note events now contribute to the song-wide range.
11. **Every window creation re-applied the Qt style and palette.**  Repeating
    an identical `setStyle()`/`setPalette()` forced a full widget restyle, made
    long test runs slow and triggered a nondeterministic PyQt offscreen crash.
    Both operations are now skipped when the requested value is already active.
12. **The Python port preferred ALSA/QSynth while the C++ AppImage used
    SonivoxEAS.**  Inspection of `dmidiplayer-1.7.5-x86_64.AppImage` shows it
    bundles both `libsonivox.so.3` and `libdrumstick-rt-eassynth.so`, and
    Drumstick's Linux backend order is SonivoxEAS, FluidSynth, ALSA.  The port
    now implements the SonivoxEAS backend (embedded GM samples, PulseAudio
    output) and uses it first; FluidSynth and ALSA remain selectable.  This
    is the remaining explanation for timbre differences between the C++ and
    Python applications.
13. **FluidSynth retained state between songs.**  Programs, banks, channel
    types, controllers and voices survived loading another MIDI; returning to
    an earlier file could sound incomplete until the application was
    restarted.  The internal FluidSynth backend now resets the synth at the
    start of each song and re-applies the configured drum channel.
14. **The Python port reset Bank Select to 0/0 on every channel at playback
    start.**  C++ `resetPrograms()` sends only program 0 and leaves the bank
    untouched.  On FluidSynth in XG mode (and on some hardware), bank 0 on
    channel 10 changes it from a drum channel to a melodic channel, so the
    drum track plays a piano/guitar.  Bank Select is now sent only when the
    score explicitly contains one, including after seek and unmute.

### Verification

- `QT_QPA_PLATFORM=offscreen PYTHONPATH=drumstick:dmidiplayer python3 -m pytest tests -q`
  -> 432 passed with a Sonivox library; 429 passed, 3 skipped without one.
- Offscreen screenshots were used during the audit but are not kept in the
  repository.
- The six original files in `MIDI-Karaoke/` are loaded and analysed by
  `tests/test_midi_collection.py` (channel counts: 14, 16, 4, 11, 9, 10).
  The karaoke MIDI files under `MIDI-Karaoke/with-lyrics/` are exercised by the
  lyrics-follow tests.
- The internal FluidSynth output was exercised through the PipeWire/Pulse
  server in the audit container and produced audio; its drum channel selects
  bank 128 (Standard kit).  QSynth is still unavailable because `/dev/snd/seq`
  is absent, and tonal accuracy still needs a manual listening pass.

## Known Limitations

- [ ] The SMF parser covers PPQ and SMPTE timing, tempo/time-signature maps,
  running status, SysEx, RIFF MIDI and WRK, but files with unusual corporate
  extensions or invalid track structures still need real-world fixtures.
- [ ] The scheduler uses a precise `QTimer` and direct output (ALSA or the
  internal FluidSynth), like the C++ `SequencePlayer`.  It does not timestamp
  events on an ALSA queue, so it is not sample-accurate;
  `scheduler_diagnostics()` reports late events.
- [ ] QSynth playback could not be exercised in the audit environment because
  `/dev/snd/seq` is absent.  The internal FluidSynth output does work through
  PipeWire/Pulse, and automated tests verify parser events, scheduler timing,
  ALSA encoding and the selected drum preset, but they cannot judge how a
  SoundFont sounds.  Manual listening is still required.
- [ ] The Preferences checkbox sends a single GM Reset.  Selecting GM/GS/XG
  individually, as the C++ settings dialog does, is still pending.
- [ ] The Pianola tab grouping (8 channels per tab) is a Python-port extension;
  the C++ window uses one scrolling/stretched column of 16 channel frames.
- [ ] The PyQt6 window is still a hand-written adaptation, not a complete
  `guiplayer.ui` conversion; some original menu/view controls remain pending.
- [x] WRK parity and `uchardet` text-encoding integration are implemented.
- [ ] Initial transpose affects note events, but still needs integration with song
  settings, locked channels, and final UI.
- [x] Reset per-channel mute/solo/volume/program/lock state when loading a new
  file without song settings.
- [ ] Restoring original song/channel volume through song settings is still
  missing.
- [ ] ALSA output lists/connects destinations from the UI, but backend-querying
  active connection display is still missing.
- [ ] The current PyQt6 UI is a minimal hand-written window, not a full conversion
  of `guiplayer.ui`.
- [ ] Full channels, playlist dialog, lyrics, preferences, and help are
  not yet ported.
- [ ] Temporary playlist navigation and auto-advance exist, but full playlist dialog,
  `.lst` open/save, repeat, and shuffle are still missing.
- [x] Cakewalk WRK loads streams, tempo, meter/key, SysEx banks, markers, segments and
  per-track settings with the C++ `Sequence::wrk*` conversion behavior.
- [x] `uchardet` detection is connected to the Python parser, with a manual
  encoding override and command/library fallbacks.
- [ ] Automated tests exist but coverage still needs to grow.
- [x] The Spanish translation is translated and compiled to `.qm`.

## Next Session: Concrete Tasks

Recommended priority:

1. [x] Extend `drumstick_py.file` tests further:
   - [x] parser error cases around truncated chunks and invalid variable-length
     quantities;
   - [x] SMPTE division timing;
   - [x] tempo and time-signature maps with mid-song changes;
   - [x] RIFF MIDI fixtures and invalid-container cases;
   - [x] Cakewalk WRK fixtures once `qwrk.cpp` is ported.
2. [x] Improve `drumstick_py.rt`:
   - [x] query active ALSA subscriptions from the backend instead of only tracking
     connections made during this process;
   - [x] connect by a more flexible name search from preferences;
   - [x] expose ALSA errors without excessive stderr noise;
   - [x] add reconnect-to-last-destination preferences once settings are expanded.
3. [x] Start real UI conversion:
   - [x] decide between `pyuic6` and `PyQt6.uic.loadUi`;
   - [x] load `guiplayer.ui`;
   - [x] connect basic actions to the Python `SequencePlayer`.
4. [x] Translate `dmidiplayer_py_es.ts` and compile `.qm`.
5. [x] Port the full loop dialog when the C++ UI starts being loaded.
6. [x] Start the connections dialog or playlist dialog from the original C++ UI.

## Expanded Pending Task Backlog

This backlog is intentionally granular so future sessions can take larger,
clearer bites instead of rediscovering the next small step.

### Parser And File Formats

- [x] Compare parser timing and metadata against C++ Drumstick for
  `examples/test.mid`.
- [x] Compare parser timing and metadata against C++ Drumstick for
  `examples/mozart_diesirae.mid`.
- [ ] Add a karaoke `.kar` fixture with lyric meta events split across tracks.
- [x] Preserve original track numbers for meta text and channel events.
- [x] Preserve track names and instrument names as structured metadata.
- [x] Parse RIFF MIDI container headers and delegate embedded SMF data to
  `read_smf()`.
- [x] Add invalid RIFF MIDI tests for missing `RMID` and missing `data` chunks.
- [x] Study `qwrk.cpp` and define the minimum WRK event model needed by
  dmidiplayer.
- [x] Add WRK parser skeleton with explicit unsupported-feature errors.
  - [x] Detect the WRK header and report the file format version in the unsupported message.
  - [x] Include unknown first WRK chunk id/name/length when the scaffold cannot decode that chunk yet.
  - [x] Reject obviously corrupted WRK first-chunk headers before claiming generic unsupported status.
  - [x] Parse `TRACK_CHUNK` when it is the first WRK record and include the detected classic track summary in the unsupported message.
  - [x] Parse `TIMEBASE_CHUNK` when it is the first WRK record and include the detected timebase in the unsupported message.
  - [x] Parse `SOFTVER_CHUNK` when it is the first WRK record and include the detected saving software version in the unsupported message.
  - [x] Parse `TRKNAME_CHUNK` when it is the first WRK record and include the detected track name in the unsupported message.
  - [x] Parse `COMMENTS_CHUNK` when it is the first WRK record and include the detected comments text in the unsupported message.
  - [x] Parse `TRKVOL_CHUNK` when it is the first WRK record and include the detected track volume in the unsupported message.
  - [x] Parse `TRKBANK_CHUNK` when it is the first WRK record and include the detected track bank in the unsupported message.
  - [x] Parse `TRKPATCH_CHUNK` when it is the first WRK record and include the detected track patch in the unsupported message.
  - [x] Parse `TRKOFFS_CHUNK` when it is the first WRK record and include the detected track offset in the unsupported message.
  - [x] Parse `TRKREPS_CHUNK` when it is the first WRK record and include the detected track repetitions in the unsupported message.
  - [x] Parse `TIMEFMT_CHUNK` when it is the first WRK record and include the detected time format and offset in the unsupported message.
  - [x] Parse `NTRKOFS_CHUNK` when it is the first WRK record and include the detected 32-bit track offset in the unsupported message.
  - [x] Parse `NTRACK_CHUNK` when it is the first WRK record and include the detected track summary in the unsupported message.
  - [x] Parse `MARKERS_CHUNK` when it is the first WRK record and include the detected marker count and first marker summary in the unsupported message.
  - [x] Parse `SGMNT_CHUNK` when it is the first WRK record and include the detected segment summary in the unsupported message.
  - [x] Parse `LYRICS_CHUNK` when it is the first WRK record and include the detected lyrics-stream summary in the unsupported message.
  - [x] Parse `STREAM_CHUNK` when it is the first WRK record and include the detected classic stream summary in the unsupported message.
  - [x] Parse `NSTREAM_CHUNK` when it is the first WRK record and include the detected stream summary in the unsupported message.
  - [x] Parse `STRTAB_CHUNK` when it is the first WRK record and include the detected string-table summary in the unsupported message.
  - [x] Parse `VARIABLE_CHUNK` when it is the first WRK record and include the detected variable name and payload length in the unsupported message.
  - [x] Parse `VARS_CHUNK` when it is the first WRK record and include the detected global time markers in the unsupported message.
  - [x] Parse `THRU_CHUNK` when it is the first WRK record and include the detected thru settings in the unsupported message.
  - [x] Parse `METERKEY_CHUNK` when it is the first WRK record and include the detected meter/key summary in the unsupported message.
  - [x] Parse `METER_CHUNK` when it is the first WRK record and include the detected meter summary in the unsupported message.
  - [x] Parse `TEMPO_CHUNK` when it is the first WRK record and include the detected tempo summary in the unsupported message.
  - [x] Parse `NTEMPO_CHUNK` when it is the first WRK record and include the detected new tempo summary in the unsupported message.
  - [x] Parse `SYSEX_CHUNK` when it is the first WRK record and include the detected classic SysEx bank summary in the unsupported message.
  - [x] Parse `SYSEX2_CHUNK` when it is the first WRK record and include the detected SysEx bank summary in the unsupported message.
  - [x] Parse `NSYSEX_CHUNK` when it is the first WRK record and include the detected new SysEx bank summary in the unsupported message.
- [x] Add encoding detection tests with Latin-1 karaoke text.
- [x] Add user-selectable lyrics/text encoding to the sequence model.

### Playback Engine

- [x] Track active notes per channel in `SequencePlayer`.
- [x] Send note-off for active notes before seek instead of relying only on
  controller all-notes-off.
- [x] Reset pitch, tempo, and volume when loading a new file if song settings
  are not active.
- [x] Add preference-backed percussion channel instead of hardcoding channel 10.
- [x] Add per-channel mute filtering in `_playable_event()`.
- [x] Add per-channel solo filtering with configurable reduction.
- [x] Add per-channel volume scaling before global volume scaling.
- [x] Locked channels substitute their captured program for score program changes (C++ `m_lockedpgm`).
- [x] Add GM/GS/XG reset SysEx actions before playback.
- [x] Add latency/late-event counters for scheduler diagnostics.

### Main Window UX

- [x] Build a real menu bar: File, Playback, View, Tools, Help.
- [x] Add File -> Open, Open Recent, Clear Recent, Exit.
  - [x] Add File -> Open.
  - [x] Add File -> Exit.
  - [x] Add File -> Open Recent submenu.
  - [x] Add File -> Clear Recent.
- [x] Add Playback -> Play, Pause, Stop, Previous, Next.
- [x] Add View toggles for toolbar, status bar and rhythm view.
  - [x] Add toolbar visibility toggle.
  - [x] Add status bar visibility toggle.
  - [x] Add rhythm view visibility toggle.
  - [x] Remove the obsolete main-window keyboard visibility toggle.
- [x] Add Tools menu actions for MIDI connections and future preferences.
- [x] Add Help menu actions for About and local help.
- [x] Promote toolbar buttons to shared `QAction` instances everywhere.
- [x] Add enabled/disabled menu state when no file is loaded.
- [x] Add status bar state messages for loading, playing, paused, stopped, and
  errors.
- [x] Keep the window title synchronized with the current song and playlist.
- [x] Prevent duplicate playlist rows for the same file unless explicitly
  requested.
- [x] Add remove-selected and clear-playlist actions.
- [x] Add repeat playlist and shuffle toggles.
  - [x] Add repeat playlist toggle.
  - [x] Add shuffle toggle.
- [x] Save and restore main window size and position.
- [x] Save and restore the geometry of Playlist, Channels, Piano Player,
  Lyrics, Preferences, Connections, Loop, toolbar customization, About and
  Help windows.
- [x] Add keyboard shortcuts for open, play/pause, stop, next/previous, and
  seek by bar.

### Playlist Files

- [ ] Create a playlist model separate from `QListWidget`.
- [x] Open `.lst` playlist files with relative path resolution.
- [x] Save `.lst` playlist files using paths relative to the playlist location
  when possible.
- [x] Add Save Playlist and Save Playlist As actions.
- [x] Remember the last playlist path in settings.
- [x] Show unsaved playlist state in the window title.
- [x] Add tests for absolute and relative playlist entries.

### Dialogs And Original UI

- [ ] Decide `pyuic6` generated classes versus `PyQt6.uic.loadUi` for each
  original `.ui` file.
- [x] Load `guiplayer.ui` in a scratch module and document blockers.
  - Implemented with `PyQt6.uic.loadUi` in `dmidiplayer/dmidiplayer_py/guiplayer_ui.py`.
  - The original `.ui` references a C++ custom widget header (`rhythmview.h`),
    so runtime loading imports `rhythmview`. A shim is provided in
    `dmidiplayer/rhythmview.py` (wrapping `dmidiplayer_py.rhythmview.RhythmView`).
  - The `.ui` includes `guiplayer.qrc`. Python resource compilation is not wired
    yet, so `dmidiplayer/guiplayer_rc.py` and `dmidiplayer/dmidiplayer_py/guiplayer_rc.py`
    are currently stubs to keep `loadUi` working without icons.
- [ ] Compile `guiplayer.qrc` into a real `guiplayer_rc.py` once `pyrcc6` is available
  (likely requires installing the Debian package that provides `pyrcc6`).
- [ ] Port `connections.ui` as a standalone dialog.
- [ ] Port `loopdialog.ui` and connect it to current loop state.
- [ ] Port `playlist.ui` with open/save controls.
- [ ] Port `prefsdialog.ui` with settings read/write only, before wiring every
  behavior.
- [ ] Port `playerabout.ui` and wire Help -> About.
- [ ] Port `toolbareditdialog.ui` after menu/action names stabilize.

### Tests And Tooling

- [x] Add import/offscreen startup tests for the main window without ALSA.
- [x] Add UI tests for toolbar play/pause/stop state transitions.
- [ ] Add drag/drop event tests using real `QDropEvent` when practical.
- [ ] Add tests for recent files and playlist persistence.
  - [x] Add recent files persistence tests.
  - [ ] Add playlist persistence tests.
- [ ] Add tests for per-channel mute/solo/volume once channel controls exist.
- [ ] Add tests that close the app while playback is active.
- [ ] Add README instructions for running only fast tests versus manual ALSA
  tests.

Do not repeat:

- [x] Do not look for `python3-alsaaudio` bindings for MIDI sequencer. This was
  already checked; it only exposes PCM/mixer.
- [x] Do not delete the original C++ code; it remains the reference.
- [x] Do not move Python packages outside their current directories.
- [x] Do not introduce `pip` dependencies unless there is a strong reason.

## Debian 12 Dependencies

Already installed by the user:

- `python3-pyqt6`
- `uchardet`
- `pandoc`
- `python3-alsaaudio`

Recommended packages for real sound testing:

- `alsa-utils`: provides `aconnect`; `/usr/bin/aconnect` exists in the checked
  environment.
- `fluidsynth`: software synth for MIDI output.
- `fluid-soundfont-gm`: common Debian General MIDI soundfont.

Packages the user mentioned as available if needed:

- `python3-audioread`
- `python3-pydub`
- `python-soundfile-doc`
- `python3-pyao`
- `python3-pymad`
- `python-mutagen-doc`
- `python3-soundfile`
- `python3-mediafile`
- `python3-ecasound`
- `python3-jack-client`
- `python3-aubio`

Evaluation:

- `python3-jack-client` may be useful later if JACK support is ported.
- `python3-soundfile`, `python3-pydub`, and `python3-audioread` would only be
  useful for audio rendering/export, not realtime MIDI.
- `python3-aubio` is for audio analysis and is not a priority.
- `python3-pymad`, `python3-mediafile`, `python-mutagen-doc`, `python3-pyao`,
  and `python3-ecasound` are not needed for the current dmidiplayer path.

Recommended later dependencies:

- `python3-pyqt6.qtmultimedia`, if Qt Multimedia is used for audio.
- `python3-alsaaudio`, already installed, kept for PCM/mixer diagnostics.
- `fluidsynth` and, if available in repositories, Python FluidSynth bindings;
  otherwise use `ctypes` over `libfluidsynth`.
- `python3-pytest` for unit tests.
- `python3-pytestqt` for PyQt6 widget tests.
- `pyqt6-dev-tools` for `pylupdate6`.
- `qt6-tools-dev-tools`, `qttools5-dev-tools`, and `qtchooser` for Qt Linguist,
  `lupdate`, and `lrelease` depending on the local environment.
- `linguist-qt6`, available on MX Linux for editing `.ts` translations.

Do not introduce `pip` packages unless unavoidable. Prefer Debian 12 packages.

## [x] Phase 1: Python Base And Structure Compatibility

Status: started and usable as a skeleton.

- [x] Keep the original C++ code.
- [x] Use parallel Python packages:
  - [x] `drumstick/drumstick_py`
  - [x] `dmidiplayer/dmidiplayer_py`
- [x] Keep class names close to the originals where helpful:
  - [x] `BackendManager`
  - [x] `Sequence`
  - [x] `SequencePlayer`
  - [x] `PianoKeyboard`
- [x] Create local launcher scripts without global installation at first.
- [x] Confirm `python3 -m compileall` passes for both packages.
- [x] Confirm `./dmidiplayer/dmidiplayer-py --help` works.

## [ ] Phase 2: Drumstick File

Status: started. Basic SMF reader exists in `drumstick_py/file.py`.

Goal: replace `library/file` in Python.

Tasks:

- [ ] Complete SMF reader:
  - [x] tempo `0x51`;
  - [x] time signature `0x58`;
  - [x] key signature `0x59`;
  - [x] text, lyrics, markers, cue points;
  - [x] full SysEx;
  - [x] running status basic support;
  - [x] running status edge-case tests;
  - [x] real duration in microseconds with tempo changes;
  - [x] bar count and bar/tick conversion.
- [x] Add SMF writer (`write_smf` / `MidiFile.write`) with event round-trips.
- [x] Port RIFF MIDI from `rmid.cpp`.
- [x] Port Cakewalk WRK from `qwrk.cpp` with C++ bar-relative meter/key
  timing, global variables, metadata, comments and note-off velocity parity.
  - [x] Load basic WRK projects with `TIMEBASE_CHUNK`, `TEMPO_CHUNK`, and stream chunks into `MidiFile`.
  - [x] Convert WRK stream note durations into `note_on`/`note_off` events.
  - [x] Parse WRK SysEx banks and resolve stream SysEx references.
  - [ ] Support more WRK chunks needed for parity (segments, markers, chords, global vars, per-track settings).
    - [x] Per-track settings from `TRACK_CHUNK`/`NTRACK_CHUNK`: channel, transposition
      (pitch), velocity offset, port and mute flag, applied to every stream event like
      C++ `TrackMapRec`.
    - [x] `TRKPATCH_CHUNK` emits a program change on the configured channel.
    - [x] `TRKVOL_CHUNK` emits CC7 (or CC39+CC7 for values of 128 and above).
    - [x] `TRKBANK_CHUNK` and the `NTRACK_CHUNK` bank field emit CC0/CC32 bank select.
    - [x] `MARKERS_CHUNK` emits marker meta events.
    - [x] `SGMNT_CHUNK` emits its segment name as a marker and shares the variable-length
      note-array reader with `NSTREAM_CHUNK`/`LYRICS_CHUNK`.
    - [x] Note-array special records: expression (5) and chord (7) become cue meta events,
      hairpin (6) is skipped, and inline SysEx (8) is stored as bank 0.
  - [x] Validate time signature/key signature mapping beyond the simple measure→tick approximation.
- [x] Integrate encoding detection:
  - [x] use `uchardet` through external command or `ctypes` binding;
  - [x] map encodings to Python codecs;
  - [x] preserve karaoke lyrics behavior.
- [x] Define Python exceptions equivalent to C++ load errors.
- [ ] Create small MIDI fixtures for tests:
  - [x] format 0;
  - [x] format 1 multi-track;
  - [ ] karaoke `.kar`;
  - [x] file with SysEx;
  - [x] file with tempo changes.

Exit criteria:

- [x] `drumstick_py.file.read_smf()` returns events sortable by tick.
- [ ] Duration and metadata match C++ dmidiplayer for test files.
- [x] File errors are reported without closing the application.

## [ ] Phase 3: Drumstick RT

Status: started. Dummy output and initial ALSA sequencer output exist in
`drumstick_py/rt.py`.

Goal: replace `library/rt` and the backends needed for Debian 12.

Linux/Debian priority:

- [x] ALSA sequencer output.
- [x] ALSA sequencer input, Network input/output, and Dummy input.
- [x] SonivoxEAS output with PulseAudio, matching Drumstick's eassynth backend.
- [x] FluidSynth output.
- [x] Dummy output for tests.

Tasks:

- [ ] Design stable Python interface:
  - [ ] `MIDIOutput.open()`
  - [x] `MIDIOutput.close()`
  - [x] `MIDIOutput.send_event()`
  - [x] `MIDIOutput.all_notes_off()`
  - [x] `BackendManager.output_drivers()`
  - [x] `BackendManager.connections()`
- [x] `python3-alsaaudio` covers PCM/mixer but not ALSA sequencer MIDI. Use it for
  diagnostics and keep MIDI on `ctypes` over `libasound.so`.
- [x] Port MIDI event conversion to raw messages.
- [x] Implement port listing and connection by name.
- [ ] Implement GM/GS/XG reset if dmidiplayer needs it.
- [x] Keep dummy backend for automated tests.

Exit criteria:

- [x] dmidiplayer Python can send notes to a visible ALSA port.
- [x] dmidiplayer Python can use SonivoxEAS if `libsonivox3` is installed.
- [x] dmidiplayer Python can use FluidSynth if available.
- [x] `all_notes_off` works on stop, pause, close, and file change.

## [ ] Phase 4: Drumstick Widgets

Status: only minimal `PianoKeyboard` exists.

Goal: replace `library/widgets`.

Tasks:

- [x] Expand `PianoKeyboard`/`PianoKeybd` with black keys, configurable range,
  colors, mouse/keyboard events, labels, transpose, velocity and palette API.
- [x] Port configuration dialogs:
  - [x] FluidSynth;
  - [x] Network;
  - [x] Sonivox;
  - [x] MacSynth/DLS settings dialog.
- [x] Port `SettingsFactory`.
- [x] Port `PianoPalette` with all palette policies and persistence.
- [ ] Reuse existing `.ui` files with `pyuic6` or load through `PyQt6.uic`, choosing
  whichever is more maintainable.

Exit criteria:

- [x] Widgets can be imported without depending on dmidiplayer.
- [x] Main auxiliary dialogs now save/restore geometry through `QSettings`.

## [ ] Phase 5: dmidiplayer Core

Status: started with minimal `Sequence` and `SequencePlayer`.

Goal: port the C++ dmidiplayer logic.

Original C++ files to cover:

- [ ] `events.*`
  - [x] create initial Python dataclasses/classes for MIDI, tempo, beat, and text events.
- [ ] `sequence.*`
  - [x] use `drumstick_py.file`;
  - [x] calculate real times with the tempo map;
  - [x] preserve text, lyrics, markers, bars, and key signatures;
  - [x] apply selected text encoding to track and instrument metadata in the sequence model;
  - [x] expose a broader supported text-encoding list to the Lyrics UI;
  - [x] decode RIFF INFO metadata through the selected sequence encoding;
  - [x] port codec lookup and metadata.
- [ ] `seqplayer.*`
  - [ ] replace simple timer with precise scheduler;
  - [x] respect tempo, pitch shift, volume, mute, lock, and programs;
  - [x] implement loop by bars/ticks;
  - [x] emit initial PyQt signals equivalent to C++.
- [ ] `settings.*`
  - [ ] port application constants;
  - [x] use `QSettings`;
  - [x] portable mode `--portable` and `--file`.
  - [x] command-line MIDI output driver and connection selection.
- [ ] `instrumentset.*`
  - [x] load General MIDI instrument names and percussion labels.
  - [x] parse and surface MIDI bank select values.
  - [ ] load bank names.
- [x] `recentfileshelper.*`
  - [x] save and populate recent files menu.

Exit criteria:

- [x] Open, play, pause, stop, and seek work with real MIDI output.
- [x] Channels respect mute, volume, program, and lock.
- [x] Loop behavior matches C++.

## [ ] Phase 6: dmidiplayer PyQt6 UI

Status: started with a minimal hand-written window. The full original UI is not
ported yet.

Goal: port all windows and dialogs.

`.ui` files to convert or load:

- [ ] `guiplayer.ui`
- [ ] `connections.ui`
- [ ] `loopdialog.ui`
- [ ] `playerabout.ui`
- [ ] `playlist.ui`
- [ ] `prefsdialog.ui`
- [ ] `toolbareditdialog.ui`

C++ widgets/views to port:

- [ ] `channels.*`
- [ ] `connections.*`
- [ ] `framelesswindow.*`
- [ ] `helpwindow.*`
- [x] `lyrics.*` (track/type filters, encodings, font, copy/save/print,
  fullscreen, synchronized follow and highlighting).
- [x] `pianola.*` (channel-based keyboards, tabs, program labels, responsive layout).
- [ ] `playlist.*`
- [ ] `prefsdialog.*`
- [ ] `rhythmview.*`
- [ ] `toolbareditdialog.*`
- [ ] `vumeter.*`

Tasks:

- [ ] Convert `.qrc` to Python resources or resolve icons from local paths.
- [ ] Reuse existing icons in `dmidiplayer/icons`.
- [ ] Port menus, toolbars, and actions.
- [x] Implement drag and drop.
- [ ] Implement connections dialog using `BackendManager`.
- [ ] Implement full preferences.
- [ ] Implement playlist with repeat and shuffle.
- [x] Implement synchronized lyrics/karaoke.
- [x] Implement pianola and rhythm view.
- [ ] Implement help using markdown converted with `pandoc` where appropriate.

Exit criteria:

- [ ] Python UI allows the same main flows as C++.
- [x] No main buttons remain connected to placeholders in the minimal UI.
- [x] The app closes without leaving stuck notes.

## [ ] Phase 7: Translations And Documentation

Tasks:

- [ ] Review existing `.ts` files.
- [x] Decide whether to keep Qt Linguist (`.qm`) translations with PyQt6.
- [x] Port dynamic language loading.
- [ ] Regenerate help/manpages with `pandoc`.
- [x] Document Python execution in `README.md`.
- [x] Keep notes about differences from C++ during migration.

Exit criteria:

- [ ] English and Spanish work in the Python UI.
- [x] Help opens from the application.

## [x] Phase 8: Drumstick Utilities

Goal: port utilities under `drumstick/utils` to Python/PyQt6, keeping CLI tools
as diagnostics and fully converting graphical utilities.

Mandatory graphical priority:

- [x] `utils/drumgrid` -> `drumstick-drumgrid-py`.
  - [x] Complete PyQt6 UI for creating and playing drum patterns.
  - [x] Reuse `drumstick_py.rt` for ALSA/realtime output.
  - [x] Match the C++ "Drumstick Drum Grid" behavior.
- [x] `utils/guiplayer` -> `drumstick-guiplayer-py`.
  - [x] Complete PyQt6 UI for playing SMF/WRK with ALSA output.
  - [x] Reuse `drumstick_py.file` and `drumstick_py.rt`.
  - [x] Use it as a reference application for comparison with dmidiplayer.
- [x] `utils/vpiano` -> `drumstick-vpiano-py`.
  - [x] Complete PyQt6 virtual piano UI.
  - [x] Reuse and expand `drumstick_py.widgets.PianoKeyboard` with mouse/keyboard
    interaction.
  - [x] Reuse `drumstick_py.rt` for realtime MIDI input/output.

These three utilities are not optional; they are part of the final Python
Drumstick ecosystem goal.

CLI and diagnostic priority:

- [x] `utils/playsmf`
- [x] `utils/dumpsmf`
- [x] `utils/dumpmid`
- [x] `utils/dumprmi`
- [x] `utils/dumpwrk`
- [x] `utils/sysinfo`
- [x] `utils/metronome`

Each utility should have its own package or module under `drumstick_py/utils`.

Exit criteria:

- [x] Each graphical utility starts from the source tree with a local script.
- [x] Each graphical utility can use dummy output for tests and ALSA for manual
  testing.
- [x] `drumgrid`, `guiplayer`, and `vpiano` have import/offscreen startup tests.
- [x] README explains how to run every Python utility.

## [ ] Phase 9: Tests

Status: substantially expanded.  Current tests cover parser basics, ALSA event
conversion, sequence player behavior, i18n fallback, settings persistence,
playlist UI, time/BPM display, bar navigation, direct bar jump, bar-based loop
controls, the six supplied MIDI-Karaoke files, tempo-map inversion, playback
start/end/seek, channel-based Pianola tabs, removal of the main-window
keyboard, ALSA message encoding, and responsive layout at 1360x768 /
1920x1080.

Minimum tests to keep expanding:

- [ ] Parser SMF:
  - [x] invalid header;
  - [x] meta event;
  - [x] running status;
  - [x] SysEx;
  - [x] tempo;
  - [x] format 0 and 1;
  - [x] bar mapping with time-signature changes;
  - [x] tempo-map inverse (`microseconds_to_tick`) across mid-song changes;
  - [x] System Common and real-time bytes;
  - [x] analysis of the six MIDI-Karaoke files.
- [ ] Scheduler:
  - [x] event order;
  - [x] variable tempo;
  - [x] loop;
  - [x] stop/all notes off;
  - [x] exact end position and one `finished` signal;
  - [x] seek while stopped, paused and playing;
  - [x] program/bank/controller restoration after seek;
  - [x] overlapping note counts and unmute resynchronization.
- [ ] UI:
  - [x] opens main window;
  - [x] loads file;
  - [x] changes play/pause/stop state;
  - [x] main window contains no virtual keyboard or selector;
  - [x] Piano Player channel tabs and note routing;
  - [x] no clipping at 1360x768 and larger keyboards at 1920x1080;
  - [ ] connections dialog lists backends.

Expected commands:

```bash
PYTHONPATH=drumstick:dmidiplayer python3 -m compileall drumstick/drumstick_py dmidiplayer/dmidiplayer_py tests
PYTHONPATH=drumstick:dmidiplayer python3 -m dmidiplayer_py --help
QT_QPA_PLATFORM=offscreen PYTHONPATH=drumstick:dmidiplayer python3 -m pytest tests -q
```

## [ ] Phase 10: Local Packaging

Tasks:

- [ ] Create `pyproject.toml` if installing as a package becomes useful.
- [ ] Create scripts:
  - [x] `dmidiplayer-py`
  - [ ] `drumstick-*` utilities.
- [ ] Evaluate `/usr/local` installation only at the end.
- [x] Create `.desktop` file for the Python version.
- [ ] Ensure resources, icons, and translations are found both from source tree and
  installation.

## Recommended Work Order

1. [ ] Expand automated tests for parser and scheduler.
2. [x] Complete `drumstick_py.rt` with ALSA active connection listing and
   disconnect/reconnect.
3. [ ] Port `settings`, `sequence`, and `events` to C++ parity.
4. [ ] Convert/load `.ui` files and connect real actions.
5. [x] Port channels, lyrics, playlist, loop dialog, pianola, and rhythm.
6. [ ] Port preferences, connections, help, and translations.
7. [ ] Port graphical Drumstick utilities:
   - [ ] `drumstick-guiplayer-py`
   - [ ] `drumstick-vpiano-py`
   - [ ] `drumstick-drumgrid-py`
8. [ ] Port remaining Drumstick CLI utilities.
9. [ ] Prepare packaging and installation.

## Python Files Created So Far

- [x] `drumstick/drumstick_py/__init__.py`
- [x] `drumstick/drumstick_py/file.py`
- [x] `drumstick/drumstick_py/rt.py`
- [x] `drumstick/drumstick_py/fluidsynth.py`
- [x] `drumstick/drumstick_py/sonivox.py`
- [x] `drumstick/drumstick_py/widgets.py`
- [x] `dmidiplayer/dmidiplayer_py/__init__.py`
- [x] `dmidiplayer/dmidiplayer_py/__main__.py`
- [x] `dmidiplayer/dmidiplayer_py/app.py`
- [x] `dmidiplayer/dmidiplayer_py/i18n.py`
- [x] `dmidiplayer/dmidiplayer_py/player.py`
- [x] `dmidiplayer/dmidiplayer_py/sequence.py`
- [x] `dmidiplayer/dmidiplayer_py/settings.py`
- [x] `dmidiplayer/dmidiplayer_py/translations/dmidiplayer_py_es.ts`
- [x] `dmidiplayer/dmidiplayer-py`
- [x] `tests/test_smf_parser.py`
- [x] `tests/test_alsa_event.py`
- [x] `tests/test_sequence_player.py`
- [x] `tests/test_i18n.py`
- [x] `tests/test_settings.py`
- [x] `tests/test_app_playlist.py`

## Notes From Previous Investigation

- `python3-alsaaudio` exists but is not useful for ALSA sequencer MIDI. It only
  exposes PCM/mixer/card diagnostics.
- `drumstick_py.rt` uses `libasound.so.2` through `ctypes` for sequencer output.
- ALSA event conversion currently supports channel voice events and variable
  length SysEx payloads.
- Output port is created as a writable source port so other ALSA clients can
  subscribe.
- Destination listing uses `snd_seq_query_next_client` and
  `snd_seq_query_next_port`.
- The UI can auto-connect to destinations whose names look like QSynth,
  FluidSynth, or Fluid.
- If ALSA fails, the app shows a status bar message and uses dummy output.
- `dmidiplayer_py.settings` uses Qt AppConfigLocation, so Linux paths normally
  look like `~/.config/dmidiplayer/dmidiplayer-py/settings.ini` and Windows uses
  AppData/equivalent.
- The current toolbar is minimal: open, previous, play, pause, stop, next.
- Tone/tempo/volume/bar navigation/direct bar jump/loop/MIDI destination
  controls live in compact rows inside the main panel to avoid overloading the
  toolbar or making the window unnecessarily wide.
