// The real round-trip check already happened at compile time: every `sample*` const
// in generated-fixtures.ts is annotated with its matching interface from
// generated-types.ts, so `tsc -b` (run by `npm run typecheck`) fails this file to even
// compile if a real Python-dumped JSON payload ever disagrees with the generated TS
// shape. This test just exercises the fixtures at runtime too, as a second signal and
// as documentation of what the round trip actually proves.
import { describe, expect, it } from 'vitest'
import {
  sampleAnalysis,
  sampleAudioClip,
  sampleChordEvent,
  sampleCorrection,
  sampleFrameProbs,
  sampleSong,
} from './generated-fixtures'

describe('Python -> JSON -> TS contract round trip', () => {
  it('Song fixture has the shape pydantic produced', () => {
    expect(sampleSong.title).toBe('Autumn Leaves')
    expect(typeof sampleSong.id).toBe('string')
  })

  it('AudioClip fixture is mono, per ADR-0003', () => {
    expect(sampleAudioClip.channels).toBe(1)
  })

  it('FrameProbs fixture has one probability row per frame time', () => {
    expect(sampleFrameProbs.probabilities).toHaveLength(sampleFrameProbs.frame_times.length)
  })

  it('ChordEvent fixture stores a pitch class, not a note name', () => {
    expect(sampleChordEvent.root_pitch_class).toBeGreaterThanOrEqual(0)
    expect(sampleChordEvent.root_pitch_class).toBeLessThanOrEqual(11)
    expect(sampleChordEvent.is_passing).toBe(true)
  })

  it('Analysis fixture references its Song by id, not by embedding it', () => {
    expect(sampleAnalysis.song_id).toBe(sampleSong.id)
  })

  it('Correction fixture wraps an original and a corrected ChordEvent', () => {
    expect(sampleCorrection.original.quality).toBe(sampleCorrection.corrected.quality)
    expect(sampleCorrection.corrected.confidence).not.toBeNull()
  })
})
