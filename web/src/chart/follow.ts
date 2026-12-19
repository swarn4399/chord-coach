import type { Loop } from '../player/loop'

/** How long the timeline stops following the playhead after the user scrolls (ADR-0047). */
export const FOLLOW_PAUSE_MS = 3000

/** A time change bigger than this between two updates is a jump; playback moves ~0.02 s. */
const JUMP_SECONDS = 1

/** How close to the loop's start a jump must land to be the loop restarting. */
const LOOP_START_TOLERANCE = 0.05

/** Whether the playhead going from `previous` to `current` is a seek the user made: a jump
 * that isn't the loop restarting (that lands on the loop's start, ADR-0047). */
export function isUserSeek(previous: number, current: number, loop: Loop | null): boolean {
  if (Math.abs(current - previous) <= JUMP_SECONDS) return false
  return loop === null || Math.abs(current - loop.start) > LOOP_START_TOLERANCE
}

/** Where to scroll so the playhead is a quarter of the way in, or null while it's in the
 * first three quarters of the visible part. */
export function followScrollLeft(
  playheadX: number,
  scrollLeft: number,
  visibleWidth: number,
): number | null {
  if (playheadX >= scrollLeft && playheadX <= scrollLeft + visibleWidth * 0.75) return null
  return playheadX - visibleWidth * 0.25
}
