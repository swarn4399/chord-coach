# 0043. The live chart on the page: a progress view, then the recording becomes the song

**Status:** Accepted
**Date:** 2026-12-16

## Context

Task 3.3 (ADR-0042) made the server re-analyse a recording every ~5 s and send a chart
with a commit line, then a final chart on Stop; the page ignored the live charts. Task
3.3b draws them. ADR-0040 had left open how a recording and a loaded file share the
page. Until now `App` owned the chart while `RecordControls` kept each recording to
itself, with its own player.

The user's use case decided the shape: hear a song (say, on the radio), record it, and
practise it later. The live chart isn't for playing along - it runs 5-15 s behind and
its newest chords may change - but it is the only early sign that the mic is picking
up chords, while the song can still be caught (there's no level meter, ADR-0040).

## Decision

Decided with the user on 2026-12-16, one question at a time:

- **One current song, whichever came in last.** A recording clears the loaded song once
  it has actually started (a failed start keeps the song). After Stop the recording
  *becomes* the song: its WAV in the main player, its final chart in the chord panel,
  with look-ahead, loops, speed and Simple/Detailed as for a file. `RecordControls`'
  own player is gone. The file picker is disabled while recording and stopping.
- **While recording, the panel is a progress view:** the timeline with its playhead at
  the seconds recorded so far, and Simple/Detailed. No look-ahead, loop buttons, speed
  or player, and chord blocks can't be clicked. "First chords in a few seconds…" shows
  until the first chords arrive.
- **Provisional chords** (ending after `committed_until`) have a dashed outline and an
  italic label, at full opacity, so they differ from dimmed passing chords. A note under
  the strip says "Dashed chords may still change." They turn solid as the line passes.
- **On Stop** the live chart stays, playhead frozen, until `stopped` brings the final
  chart, which replaces it; the loop is cleared and the view kept.
- **On a failure** (server error or dropped connection, while recording or stopping) the
  recording still becomes the song, with the last live chart as it was: dashed chords
  stay dashed, with the note "Dashed chords weren't confirmed before the recording
  ended." A red line says how much it covers ("The chart covers the first 25 s.", or
  "No chords arrived before the recording ended.").
- **Tests:** the stream client, `RecordControls`' reports, `Timeline`'s dashed and
  disabled blocks, `ChordPanel`'s two modes, and the recording flow through `App`; then
  a Chrome check recording a song from another device.

Implementation choices:

- Sketched two shapes (architect skill): `RecordControls` reporting through one
  `onRecording(update)` callback (`started | progress | chart | finished`), or moving all
  recorder state into `App`. Built the first: `RecordControls` keeps the mic and status
  line, `App` keeps the song. The recording's object URL is handed over with `finished`,
  and `App` revokes it when the song is replaced.
- The recorder outlives renders, so it holds a ref to the current `onRecording`.
- The chord panel moved out of `App` into `chart/ChordPanel.tsx` (approved with the file
  list), with `practice: null` meaning the live view; `App` would otherwise have passed
  CLAUDE.md's ~50-line function limit.
- "Seconds recorded" is samples ÷ 22,050, not wall-clock time, so the playhead matches
  the audio the chart is about.
- Coverage is the end of the last chord in the kept chart, rounded to a second.
- A file's analysis that finishes after a recording has started is dropped, so it can't
  overwrite the live chart.
- The timeline's track stretches to the playhead, so it can scroll past the last chord.
- The red coverage line sits under the sources row, beside `RecordControls`' own error
  line, which still says why it failed.

## Alternatives considered

- Showing the chart only after Stop: calmer and simpler, but a song heard once would
  only be found unrecorded when it's over.
- Two areas (file and recording), or a recording that stays playback-only: duplicated
  controls, or a chart you can't practise against.
- A look-ahead with the latest chord as "now": it would show chords seconds old.
- Hatched or greyed provisional chords: busy across many blocks, or confused with
  passing chords.
- On failure, dropping the chart, or re-uploading the recording to `/analyze`: loses
  usable chords, or adds machinery for a rare case where the server is usually down.
- A pure reducer for the recording state: testable alone, but a new abstraction over
  state `App` already holds.

## Consequences

- A recording lives only in the page until Slice 4: reloading or recording again loses
  it. Task 4.4's row now says so.
- Pressing Record replaces whatever song is loaded, without asking.
- The live view refreshes about 10 times a second as audio arrives.
