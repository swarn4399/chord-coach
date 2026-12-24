import type { ChordEvent, Key } from '../api/generated-types'

// A copy of engine/analysis/vocab.py's _ROOT_NAME and _SYMBOL_SUFFIX (ADR-0033): keep
// the two in step when a quality is added there. Roots are always sharps; key-aware
// spelling is task 5.2.
export const ROOT_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']

const SYMBOL_SUFFIX: Record<string, string> = {
  maj: '',
  min: 'm',
  dim: 'dim',
  aug: 'aug',
  sus2: 'sus2',
  sus4: 'sus4',
  maj6: '6',
  min6: 'm6',
  '7': '7',
  maj7: 'maj7',
  min7: 'm7',
  minmaj7: 'm(maj7)',
  dim7: 'dim7',
  hdim7: 'm7b5',
  '9': '9',
  maj9: 'maj9',
  min9: 'm9',
  '11': '11',
  min11: 'm11',
  '13': '13',
  maj13: 'maj13',
  min13: 'm13',
}

/** A player-facing chord symbol such as "Am7" or "F#". */
export function chordSymbol(event: Pick<ChordEvent, 'root_pitch_class' | 'quality'>): string {
  return ROOT_NAMES[event.root_pitch_class] + (SYMBOL_SUFFIX[event.quality] ?? `:${event.quality}`)
}

/** A key's name, such as "A minor" (ADR-0057). Sharps, like the chords, until task 5.2. */
export function keyName(key: Key): string {
  return `${ROOT_NAMES[key.tonic_pitch_class]} ${key.mode}`
}
