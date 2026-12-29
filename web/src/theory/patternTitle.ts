import type { Pattern } from '../api/generated-types'

const TITLES: Record<Pattern['name'], string> = {
  'ii-V-I': 'ii–V–I',
  'II-V-I': 'II–V–I (major II)',
  'IV-V-I': 'IV–V–I',
  'V-IV-I': 'V–IV–I',
  'four-chord loop': 'Four-chord loop',
  'doo-wop': 'Doo-wop',
  'Andalusian cadence': 'Andalusian cadence',
  'double plagal': 'Double plagal',
  'minor plagal': 'Minor plagal',
}

/** A pattern's name as the page writes it. */
export const patternTitle = (pattern: Pattern): string => TITLES[pattern.name]
