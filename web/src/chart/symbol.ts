import type { ChordEvent, KeyStretch } from '../api/generated-types'
import { lastStartingAtOrBefore } from './lookup'

// A copy of engine/analysis/vocab.py's _ROOT_NAME and _SYMBOL_SUFFIX (ADR-0033): keep
// the two in step when a quality is added there. These sharp names are only the fallback
// for a chart without keys (a live recording); otherwise the server spells roots for the
// key (ADR-0059).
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

/** A player-facing chord symbol such as "Am7" or "Db", its root spelled as given. */
export function chordSymbol(
  event: Pick<ChordEvent, 'root_pitch_class' | 'quality'>,
  rootName: string = ROOT_NAMES[event.root_pitch_class],
): string {
  return rootName + (SYMBOL_SUFFIX[event.quality] ?? `:${event.quality}`)
}

/** A key stretch's key, such as "Db major", spelled for the key (ADR-0059). */
export function keyName(stretch: KeyStretch): string {
  return `${stretch.root_names[stretch.key.tonic_pitch_class]} ${stretch.key.mode}`
}

/**
 * How each root is usually spelled at time `t`: the key stretch's spellings (the first
 * stretch's before it starts), or sharps without keys.
 */
export function rootNamesAt(keys: readonly KeyStretch[], t: number): readonly string[] {
  if (keys.length === 0) return ROOT_NAMES
  return keys[Math.max(lastStartingAtOrBefore(keys, t), 0)].root_names
}
