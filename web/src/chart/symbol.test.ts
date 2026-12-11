import { describe, expect, it } from 'vitest'
import { chordSymbol } from './symbol'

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
})
