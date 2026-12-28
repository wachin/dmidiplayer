# MIDI Channels and Tracks: What Is the Difference?

This guide explains two terms that are easy to confuse when talking about MIDI
files. A **track** and a **channel** are not synonyms: they belong to different
layers of the file and of the player.

## Quick summary

| Concept | What it is | Where it appears in dmidiplayer |
|---|---|---|
| **Track** | A container of events in the MIDI file. It can contain notes, a track name, lyrics, markers, tempo changes, and more. | The track name is shown as a reference in the channel label and in some song settings. |
| **MIDI channel** | One of the 16 numbered destinations, 1 to 16. The synthesizer selects the instrument, volume, mute/solo and effects for each channel. Channel 10 is the General MIDI percussion channel. | `View -> Channels` shows one row for each used channel. |

## What a track is

A MIDI file is made of one or more tracks. A track is a list of events ordered
by time. For example, one track may contain:

- a name such as `Melody`, `Vocal`, `Piano` or `Flute`;
- the notes of the melody;
- lyric or text events;
- program changes, volume changes, or other controllers.

One track **may use several channels**, and several tracks **may share the same
channel**. A track is a file organization unit; a channel is a MIDI output
destination.

## What a channel is

A MIDI file has 16 MIDI channels, usually numbered 1 to 16 (the internal MIDI
data uses 0 to 15). Each channel carries its own state:

- program/instrument;
- volume (CC7) and other controllers;
- mute, solo, program lock, and label in this application;
- notes sounding on that channel.

Channel 10 is traditionally used for percussion in General MIDI, but the other
channels have no fixed instrument. The melody can be on channel 1, 2, 4, 5, or
any other channel. GS and XG MIDI files can also declare additional rhythm
parts with SysEx messages; dmidiplayer reads those declarations and labels all
of those channels as drums. The `Percussion channel` preference supplies the
General MIDI default when the file declares none.

## The relationship in practice

There are three cases to distinguish:

1. **One track on one channel**: the simplest case. Changing that channel's
   volume affects only that track.
2. **Several tracks on one channel**: they share the instrument and volume.
   Changing the channel volume affects all of them. Separating one track from
   another requires editing or remapping the MIDI.
3. **One track using several channels**: the track contains parts of several
   instruments; volume is controlled per channel, not per track.

**Lyrics and text events** are track events, not channel events. That is why
the track selector in `View -> Lyrics` can show the lyrics of one track or of
all tracks.

## Examples from real files

The project collection contains several different cases:

- `Abre mis ojos.mid` has a `melody` track on channel 1 and a `melody-2` track
  on channel 11. Percussion uses channel 10.
- `Vivo Por Ella.mid` has `Melody 1` on channel 4 and `Melody 2` on channel 5.
- `Al estar ante ti.mid` uses generic track names; the melody is on channel 2.
- `Las Avispas.mid` uses a track named `Flute` on channel 2.
- `Our God-Chris_Tomlin.mid` has a `Vocal` track shown on channel 8 in the
  Channels window.

Therefore, do not assume that “the voice” is always channel 1, or that a track
name automatically determines its channel.

## How to lower the voice or melody volume

1. Open the MIDI file.
2. Open `View -> Channels`.
3. Find the channel row that corresponds to the voice or melody. The `Label`
   column shows the track name when the file provides one; otherwise it shows
   `Channel N`.
4. Move the **Volume** slider on that row. `100%` is the original level; `0%`
   silences the channel. The **Activity** column is only a meter of the notes
   currently sounding; it does not change the volume.
5. The setting is saved for that file and loaded again when you reopen it,
   provided “Automatically load and save song settings” is enabled (it is on by
   default).

If two tracks share one channel, you cannot lower only one of them from the
Channels window without editing the MIDI file or changing its channel
assignment.

## How to request a change without ambiguity

It is useful to state explicitly whether you mean track or channel:

- “Lower the volume of **channel 8**” means every track using channel 8 is
  affected.
- “Mute the **Vocal track**” may affect an entire channel or require separating
  that track from the others.
- “The melody is on **channel 4** in this file” gives the program a reference,
  without assuming all files are the same.

The Channels window labels channels with available track names as a guide, but
the label is only an editable name: what actually sounds and what is controlled
is the **MIDI channel**.
