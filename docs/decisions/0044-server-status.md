# 0044. Server status: shown only when offline, and blocking failures before they happen

**Status:** Accepted
**Date:** 2026-12-16

## Context

After task 3.3b's Chrome check, the user noticed that "Lost the connection to the
analysis server." stayed on the page after the server was back, until the next
recording. The message described that recording, but read as the server's state now,
and the page had no way to know the server was back: it only talked to it to upload a
file or record. The user suggested green and red lights for the server's state, and
task 3.3c was added for it.

Loading a file and recording both need the server, since all analysis runs in the
Python engine (ADR-0002). Practising a song already loaded doesn't: its audio and chart
are in the page.

## Decision

Decided with the user on 2026-12-16, one question at a time:

- **Status shows only when something is wrong.** No green light: in the normal case it
  says nothing you need, and it's one more thing on screen while practising. While the
  server is offline, the sources row shows a red dot and "Analysis server offline -
  start it with `make serve`", announced to screen readers. Steady, not blinking:
  blinking distracts and is an accessibility problem. Text as well as colour, for
  colour-blind users.
- **Prevent rather than report.** While offline, the file picker and an idle Record are
  disabled. Stop never is: the mic must always be stoppable. Everything for practising
  a loaded song stays enabled. A file analysis already under way isn't touched.
- **`GET /health`** returns `{"status": "ok"}`, does no work and loads no model. The
  page checks it straight away and every 5 s. Offline means no OK reply within 2 s
  (through Vite's dev proxy, a stopped API is an error status, not a network error);
  one OK reply means online. It's assumed online until the first answer, so the page
  doesn't flash the line on load. One failure is enough on localhost. Checks continue
  during a recording, which still reports its own drop. Not a contract change: the reply
  has no shared type.
- **Messages:** the lost-connection message now reads as past: "The connection to the
  analysis server was lost during this recording." When the server comes back, it and
  "Couldn't reach the analysis server." clear. Mic errors, a failed analysis, the
  coverage line and the dashed-chords note stay: they're not about the server being
  off, or they describe the song still on screen.
- **Tests:** `/health`; the check's timing with fake timers (straight away, every 5 s,
  the 2 s timeout, error status and network error, recovery, stopping); `RecordControls`
  (Record disabled offline but not Stop, connection messages cleared only on return, a
  mic error kept); `App` (the line and disabled controls, a loaded song still practised,
  the line and message cleared on return with the coverage line kept). Then a Chrome
  check stopping and restarting `make serve`.

Implementation choices:

- `api/health.ts` holds `watchServer(onAnswer)`, which returns a function that stops
  it, and `useServerOnline()`, a hook around it. The timeout uses an `AbortController`
  and `setTimeout`, so fake timers control it.
- A connection message clears on the change to online, not whenever online: right
  after a drop the page still thinks the server is up until its next check. It's done by
  comparing with the previous value during render, React's documented pattern, since
  oxlint rejects setting state from an effect.

## Alternatives considered

- A permanent green/red light: the green half carries no news.
- A WebSocket kept open for status: instant, but a second long-lived connection with
  reconnect logic.
- Checking only after a failure: wouldn't catch a server that's down before Record.
- Checking every 1-2 s: faster to notice, but no one needs it within a second.
- A banner across the page, or tooltips on disabled buttons: far from the controls it
  explains, or hidden behind hover and absent on touch screens.
- Disabling the whole page: blocks practice that needs no server.
- Clearing every message on return, or only rewording: hides the coverage line for a
  chart still shown, or leaves the stale message.

## Consequences

- If the server dies in the few seconds between checks, Record can still fail with
  "Couldn't reach the analysis server.", as before.
- The page sends one small request every 5 s for as long as it's open.
- When songs are saved (4.4), reopening one needs the server too, so the line will
  explain that as well.
