import { expect, test } from 'vitest'
import { APP_NAME, APP_TAGLINE } from './app-info'

test('app identity is defined', () => {
  expect(APP_NAME).toBe('Chord Coach')
  expect(APP_TAGLINE).toMatch(/by ear/)
})
