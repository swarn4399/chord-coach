import { expect, it } from 'vitest'
import { clock } from './clock'

it.each([
  [0, '0:00'],
  [9.9, '0:09'],
  [42, '0:42'],
  [151.4, '2:31'],
])('shows %s s as %s', (seconds, shown) => {
  expect(clock(seconds)).toBe(shown)
})
