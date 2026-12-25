import { describe, expect, it } from 'vitest'
import type { KeyStretch } from '../api/generated-types'
import { chordSymbol, keyName, rootNamesAt } from './symbol'

// The same examples as tests/analysis/test_vocab.py's test_chord_symbol.
describe('chordSymbol', () => {
  it.each([
    [0, 'maj', 'C'],
    [9, 'min7', 'Am7'],
    [6, 'maj', 'F#'],
    [11, 'hdim7', 'Bm7b5'],
    [7, '7', 'G7'],
    [5, 'maj7', 'Fmaj7'],
  ])('root %s, %s -> %s', (root_pitch_class, quality, expected) => {
    expect(chordSymbol({ root_pitch_class, quality })).toBe(expected)
  })

  it('spells the root as given', () => {
    expect(chordSymbol({ root_pitch_class: 1, quality: 'min7' }, 'Db')).toBe('Dbm7')
  })
})

const FLATS: KeyStretch['root_names'] = ['C', 'Db', 'D', 'Eb', 'E', 'F', 'Gb', 'G', 'Ab', 'A', 'Bb', 'B']
const stretch = (
  start_time: number,
  tonic_pitch_class: number,
  mode: 'major' | 'minor',
): KeyStretch => ({
  start_time,
  end_time: start_time + 10,
  key: { tonic_pitch_class, mode },
  root_names: FLATS,
})

describe('keyName', () => {
  it.each([
    [stretch(0, 9, 'minor'), 'A minor'],
    [stretch(0, 1, 'major'), 'Db major'],
  ])('names %o "%s"', (key, name) => {
    expect(keyName(key)).toBe(name)
  })
})

describe('rootNamesAt', () => {
  const keys = [stretch(5, 0, 'major'), stretch(15, 7, 'major')]

  it('gives the spellings of the stretch at the time, the first before it starts', () => {
    expect(rootNamesAt(keys, 0)).toBe(keys[0].root_names)
    expect(rootNamesAt(keys, 20)).toBe(keys[1].root_names)
  })

  it('falls back to sharps without keys', () => {
    expect(rootNamesAt([], 0)[1]).toBe('C#')
  })
})
