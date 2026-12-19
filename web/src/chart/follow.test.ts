import { describe, expect, it } from 'vitest'
import { followScrollLeft, isUserSeek } from './follow'

describe('isUserSeek (ADR-0047)', () => {
  const loop = { start: 13.4, end: 25.7 }

  it('ignores normal playback', () => {
    expect(isUserSeek(20, 20.02, null)).toBe(false)
    expect(isUserSeek(20, 20.02, loop)).toBe(false)
  })

  it('counts a jump, forwards or back', () => {
    expect(isUserSeek(20, 95, null)).toBe(true)
    expect(isUserSeek(95, 20, loop)).toBe(true)
  })

  it('ignores the loop restarting', () => {
    expect(isUserSeek(25.69, 13.4, loop)).toBe(false)
    expect(isUserSeek(25.69, 13.41, loop)).toBe(false)
  })
})

describe('followScrollLeft', () => {
  it('stays put while the playhead is in the first three quarters', () => {
    expect(followScrollLeft(100, 0, 400)).toBeNull()
    expect(followScrollLeft(300, 0, 400)).toBeNull()
  })

  it('puts the playhead a quarter of the way in once it leaves that part', () => {
    expect(followScrollLeft(301, 0, 400)).toBe(201)
    expect(followScrollLeft(100, 500, 400)).toBe(0)
  })
})
