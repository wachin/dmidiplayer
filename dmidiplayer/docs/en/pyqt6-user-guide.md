# dmidiplayer PyQt6 User Guide

This guide explains the current PyQt6 interface in plain language. It is meant
to help you understand what each visible control does in the Python port as it
exists today.

## Main Window

The main window is split into two panes:

- Player on the left: the song title, position slider, elapsed/total time,
  `Loop`, `Volume`, and the playback options (`Pitch`, `Drums`, `Tempo`,
  `Jump bar`, and loop range) all visible by default.
- `Playlist` on the right: the MIDI files queued for playback.

The toolbar at the top is the primary transport: `Open`, `Previous`, `Play`,
`Pause`, `Stop`, and `Next`. The player surface avoids duplicate transport and
MIDI-destination controls; rhythm, MIDI routing, bar navigation and toolbar
customization remain in their menus.

If no file is loaded yet, the window starts in an empty state and waits for you
to open a MIDI file or playlist.

## File Menu

- `Open`: open one or more MIDI files or a `.lst` playlist file.
- `Open Playlist`: open a plain-text playlist file directly.
- `Open Example Playlist`: load the bundled sample playlist from the repository examples.
- `Play List...`: open the dedicated playlist manager window.
- `Open Recent`: reopen a recently loaded MIDI file.
- `Save Playlist`: save the current playlist to the current `.lst` file.
- `Save Playlist As`: save the current playlist to a new `.lst` file.
- `Move Up`: move the selected playlist row one step earlier.
- `Move Down`: move the selected playlist row one step later.
- `Sort Playlist`: sort the playlist alphabetically by file name.
- `Remove Selected`: remove the selected row from the playlist.
- `Clear Playlist`: remove every row from the playlist and unload the current
  song.
- `Exit`: close the application.

## Playback Menu

- `Previous`: load the previous playlist entry.
- `Play`: start playback from the current position.
- `Pause`: pause playback and keep the current position.
- `Stop`: stop playback and return to the beginning.
- `Next`: load the next playlist entry.
- `Bar -`: jump to the beginning of the previous bar.
- `Bar +`: jump to the beginning of the next bar.
- `Go`: jump to the bar number shown in the `Jump bar` control.
- `Repeat Playlist`: when playback reaches the last song, continue from the
  first one.
- `Shuffle Playlist`: choose the next playlist song randomly instead of in
  order.
- `Auto-Play On Load`: start playback automatically after loading a file. It is
  enabled by default and can be disabled in Preferences.
- `Playlist Auto-Advance`: automatically continue to the next playlist item
  when a song finishes.

## View Menu

- `Channels`: open the channels window, including activity and volume.
- `Piano Player`: open the Piano Player keyboards.
- `Lyrics`: open the text and lyrics window for the current song.
- `Rhythm`: show or hide the optional rhythm panel (hidden by default).
- `Toolbar`: show or hide the main toolbar.
- `Reset Window Size`: restore the compact default window size (`Ctrl+0`).
- `Status bar`: show or hide the status bar at the bottom.

There is no separate `Window` menu: auxiliary windows are under `View`, and the
playlist manager is under `File -> Play List...`.

## Tools Menu

- `Preferences`: open the current preferences dialog.
- `Refresh MIDI Destinations`: rescan the available MIDI outputs.
- `Connect MIDI Destination`: connect the selected MIDI destination.
- `Connections...`: choose the MIDI output driver and destination.
- `Use QSynth (ALSA)`: switch to the ALSA driver and connect to a running
  QSynth/FluidSynth input.
- `Disconnect MIDI Destinations`: disconnect all currently connected MIDI
  destinations.

## Help Menu

- `Help Contents`: open the general local help index.
- `User Guide`: open this guide.
- `About`: show project credits, clickable author links, license information,
  and the main technologies used in the Python/PyQt6 port.

## Toolbar

The toolbar exposes the main everyday actions:

- `Open`
- `Previous`
- `Play`
- `Pause`
- `Stop`
- `Next`

These are the quickest way to navigate and control playback once files are
loaded.

## Playlist Area

The `Playlist` on the right is the current playlist. The divider between the
player and the playlist remembers the width of both panels.

- Single-click a row to select it.
- Double-click a row to load that song.
- Drag a row to another position to reorder the playlist. The selected row
  follows the dragged file, and the loaded song is not interrupted.
- Opening multiple MIDI files creates a temporary playlist automatically.
- Opening a `.lst` playlist loads that saved playlist.
- Duplicate rows are avoided by default. If you open a file that is already in
  the playlist, the existing row is reused.

`File -> Play List...` opens a separate playlist manager window that mirrors the
same songs and current selection as the main window. From there you can add
files, drag entries to reorder them, move entries up or down, randomize the
order, remove entries, clear the list, and open or save `.lst` playlist files.
Order changes made in either list are reflected in the other one.

If the window title shows a `*` before the playlist file name, the playlist has
unsaved changes.

## Song Information

The large title at the top of the player shows the loaded song. Full technical
details and MIDI metadata remain available as a tooltip; the normal window no
longer repeats format, track count, tick count, and duration as a second line
of text.

## Position Slider And Time Line

The horizontal slider shows the current playback position. Drag it to seek.

The time line shows:

- current time, for example `00:12`
- total song duration, for example `04:29`

Detailed BPM and bar information is available in the optional rhythm panel.

## Main Playback Controls

The toolbar contains `Previous`, `Next`, `Play`, `Pause`, and `Stop`. Below it,
the player shows `Loop`, the master `Volume` slider, and the playback options:

- `Previous` / `Next`: change playlist entry.
- `Play` / `Pause` / `Stop`: control playback.
- `Loop`: repeat the current loop range. The default range is the whole song.
- `Volume`: master volume from `0%` to `200%`.

## Playback Options

The following options are visible below the quick controls:

- `Pitch`: transpose the song between `-12` and `+12` semitones, with a reset
  button.
- `Drums`: choose which MIDI channel should be treated as percussion and left
  untransposed.
- `Tempo`: scale playback speed from `50%` to `200%`, with a reset button.
- `Jump bar` and `Go`: seek to a chosen bar.
- `Loop start` / `Loop end`: first and last bars of the loop range.

`Bar -` and `Bar +` remain available in the `Playback` menu.

## Rhythm Panel

The rhythm panel is hidden by default to keep the main window compact. Enable
it from `View -> Rhythm` when you want live musical position information:

- current time signature, for example `4/4`
- current bar number
- current beat number
- current BPM
- a strip of beats where the active beat is highlighted

## Channels Window

The `Channels` window is opened from the `View` menu. It shows one row for each
MIDI channel used by the loaded song.

Each row currently includes:

- `Channel`: the MIDI channel number
- `Label`: an inline editable text label for that channel
- `Mute`: silences that channel during playback
- `Solo`: keeps that channel at full level while reducing the others according
  to the current solo reduction preference
- `Level`: a compact combined area with live note activity and a volume slider
- `Program`: sends a program change for that channel and overrides later
  program-change events from the file. The selector now shows General MIDI
  instrument names instead of only raw program numbers
- `Lock`: ignores later program changes from the file for that channel

This is still an early Python port slice of the channels view, so there are
still richer channel behaviors pending.

## Piano Player Window

The `Piano Player` window is opened from the `View` menu.

This window shows one piano keyboard per MIDI channel (0-15) that is actually
used in the loaded file. This matches the original C++ dmidiplayer behaviour:
multiple tracks sharing the same channel are merged into a single row, so the
total number of rows never exceeds 16.

Channels are split across tabs with up to 8 channels per tab:

- the first tab opens by default
- channels 1-8 appear in the first tab
- channels 9-16 appear in the second tab when needed

Each visible row shows a channel label and a keyboard. During playback, note
activity is reflected in the keyboards for their respective MIDI channels.
Very short notes, such as one-tick drum hits, stay highlighted briefly so they
are still visible on screen.

GS and XG files can declare more than one rhythm channel. dmidiplayer reads
those declarations in the MIDI and labels every declared percussion channel as
drums; ordinary General MIDI files continue to use channel 10 by default.

Each row also has a `Show` checkbox so you can collapse that channel's keyboard
without removing the channel heading. The window includes `Show All` and `Hide
All` buttons for quick visibility changes across every displayed channel.

The window also includes a `Fullscreen` button. Press `Esc` to leave
fullscreen mode quickly.

The keyboard range uses a global song-wide behaviour: the note range covers
the lowest and highest notes across the entire file, applied identically to
every displayed keyboard.

Use the `Range` selector to switch between `Used octaves` (which expands the
display to complete octaves for a more comfortable reading layout) and `Fixed
88 keys` (standard piano layout).

Use the `Labels` selector to choose how note names appear on the keys:
`Never`, `Minimal`, `When active`, or `Always`.

Use the `Octaves` selector to choose the octave numbering convention for those
labels. The current options are `Scientific` and `Yamaha`.

Use the `Colors` selector to keep the current blue palette or switch to
`By channel`, which gives each track keyboard a channel-based color family.

The keyboard widget now includes black keys as part of that reduced range, so
the track view reads more like a real piano layout.

Active notes are also tinted by velocity, so softer and stronger hits are a
little easier to distinguish at a glance during playback.

You can also play notes directly from the keyboards:
- click keys with the mouse
- use the lower QWERTY row (`Z`, `S`, `X`, `D`, and so on) when a keyboard has focus

## Lyrics Window

The `Lyrics and Texts` window is opened from the `View` menu. It shows text-related MIDI
meta events from the loaded song.

The filter at the top lets you switch between:

- `All tracks`
- `Track 1`, `Track 2`, and so on for tracks that contain text
- `All`
- `Lyrics`
- `Text`
- `Marker`
- `Cue Point`
- `Other`

When a file has text in multiple tracks, the window automatically starts on the
track that contains lyric meta events when one exists. If the file has text but
no dedicated lyric track, it falls back to the track with the most text events.
Switching back to `All tracks` shows the track number before each line so mixed
sources stay readable.

The top row also includes:

- `Encoding`: controls how embedded MIDI text is decoded in the window.
  `Auto` uses the built-in guesser, while `UTF-8`, `Latin-1`, and `CP1252`
  let you override the display manually.
- menu button: opens actions for `Copy to Clipboard`, `Save to File...`,
  `Print...`, `Fullscreen`, and `Font...`

`Save` writes the currently filtered text to a file. When `Auto` is selected,
files are saved as `UTF-8`; otherwise the selected encoding is used.

`Print` sends the currently filtered text to a printer through the standard Qt
print dialog.

`Copy` places the currently filtered text into the clipboard. `Font` chooses a
more comfortable display font for the lyrics pane. `Fullscreen` expands the
lyrics window for rehearsal or singing along, and `Esc` returns to the normal
window.

During playback, the visible lines are highlighted by state: earlier lines fade,
the current line is emphasized, and upcoming lines remain easy to spot.

## MIDI Destination

MIDI output is configured from the `Tools` menu rather than from a permanent
row in the player:

- `Connections...`: choose the output driver and destination.
- `Use QSynth (ALSA)`: switch to ALSA and connect to a running QSynth/FluidSynth.
- `Refresh MIDI Destinations`: rescan ports.
- `Connect MIDI Destination` / `Disconnect MIDI Destinations`: manage the
  selected connection.

Remember that a MIDI player sends MIDI events, not audio. You still need a
software or hardware synthesizer connected to hear sound.

## Keyboard View

The main window is deliberately table-free and keyboard-free. Note activity is
available in `View -> Channels` (level bars) and `View -> Piano Player`
(per-channel keyboards).

## Status Bar

The status bar reports what the app is doing, for example:

- `Loading ...`
- `Ready: ...`
- `Playing`
- `Paused`
- `Stopped`
- `End of sequence`
- MIDI or file-loading errors

## Preferences Dialog

The current `General` tab includes:

- `Percussion channel`: the channel treated as drums.
- `Solo volume reduction`: reserved setting for upcoming channel-solo behavior.
- `Auto-play after loading a file`
- `Auto-advance to the next playlist item`
- `Automatically load and save song settings`
- `Force dark mode`
- `Use internal icon theme`
- `Qt Widgets style`
- `Send GM reset before playback`

From the `File` menu, the current port also includes `Song Settings -> Load`
and `Song Settings -> Save`. These store a `.cfg` file in
`$HOME/.dmidiplayer` using the loaded song filename plus `.cfg`.

The current `Lyrics` tab includes:

- `Font`
- `Font size`
- `Future text color`
- `Past text color`

The current `Player Piano` tab includes:

- `Highlight colors`: `Single color` or `By channel`
- `Single highlight color`
- `Use note velocity for highlight strength`
- `Note names`: `Never`, `Minimal`, `When active`, or `Always`
- `Note-name font`
- `Note-name size`
- `Octave designation`: `Scientific` or `Yamaha`

- `Restore Defaults`: return the visible options to their default values.

## Useful Shortcuts

- `Ctrl+O`: Open
- `Space`: Play
- `P`: Pause
- `Esc`: Stop
- `Ctrl+Left`: Previous song
- `Ctrl+Right`: Next song
- `Alt+Left`: Previous bar
- `Alt+Right`: Next bar
- `Alt+Up`: Move selected playlist row up
- `Alt+Down`: Move selected playlist row down
- `Ctrl+J`: Jump to the selected bar
- `Ctrl+0`: Reset the window to its compact default size

## Toolbar

The current port lets you:

- show or hide the toolbar from `View`
- move the toolbar using standard Qt toolbar handling
- open `Customize Toolbar` from `View` to manage which actions appear
- choose button styles from `View -> Toolbar Buttons`:
  - `Icon Only`
  - `Text Only`
  - `Text Beside Icon`
  - `Text Under Icon`
  - `Follow Qt Style`

The `Customize Toolbar` dialog currently provides:

- `Available Actions`
- `Selected Actions`
- `Add`
- `Remove`
- `Move Up`
- `Move Down`

## Channels and Tracks

A track is a container of events inside the file; a channel is one of the 16
MIDI destinations. Several tracks can share one channel, and one track can use
several channels. For a complete explanation, examples, and how to request
changes without ambiguity, see:

- [MIDI Channels and Tracks](channel-and-track.md)

## Per-Song Settings

The application automatically stores, per MIDI file, each channel's volume,
mute, solo, program lock, labels, transposition, tempo, master volume, and lyric
encoding. The settings are restored when the same file is opened again.

Persistence uses a SQLite database named `song-settings.sqlite3` inside
`~/.dmidiplayer`; `.cfg` files written by the port are also kept for
compatibility, while C++ player files (`[Global]` / `[MIDI Channel …]`) are
imported on first use and left untouched on disk. The opened-file history is
stored in the same database. The option
`Automatically load and save song settings` is enabled by default. To open a
file without restoring its settings, temporarily disable it in Preferences.
