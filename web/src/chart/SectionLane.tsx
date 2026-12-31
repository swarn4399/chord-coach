import { useRef, type MouseEvent } from 'react'
import type { Section } from '../api/generated-types'
import { isInLoop, type Loop } from '../player/loop'
import { spanAt } from './lookup'
import { useLane } from './useLane'

/** Letter colours repeat after this many letters (index.css has one class per colour). */
const SECTION_COLOURS = 6

type SectionLaneProps = {
  sections: readonly Section[]
  currentTime: number
  loop: Loop | null
  pxPerSecond: number
  /** A section range was picked as the loop: click picks one, shift-click extends it. */
  onSelectSections: (first: number, last: number) => void
  /** The user moved along the lane with the keyboard. */
  onMove: () => void
}

/**
 * The detected sections (ADR-0045) as a lane above the chord blocks, on the same scale
 * (ADR-0046). Each letter has its own colour, so repeats show at a glance; the letter is
 * always written too. The section under the playhead and those inside the loop are marked
 * like chord blocks.
 */
export function SectionLane({
  sections,
  currentTime,
  loop,
  pxPerSecond,
  onSelectSections,
  onMove,
}: SectionLaneProps) {
  const anchorRef = useRef<number | null>(null)
  const current = spanAt(sections, currentTime)
  const { lane, item } = useLane({
    label: 'Sections',
    spans: sections,
    currentTime,
    loop,
    onMove,
  })
  const colours = new Map<string, number>()
  for (const section of sections) {
    if (!colours.has(section.label)) colours.set(section.label, colours.size % SECTION_COLOURS)
  }

  const onClick = (index: number, click: MouseEvent) => {
    const anchor = click.shiftKey && anchorRef.current !== null ? anchorRef.current : index
    anchorRef.current = anchor
    onSelectSections(anchor, index)
  }

  return (
    <div {...lane}>
      {sections.map((section, index) => {
        const classes = ['section-block', `section-colour-${colours.get(section.label)}`]
        if (section === current) classes.push('current')
        if (isInLoop(section, loop)) classes.push('in-loop')
        return (
          <button
            {...item(index)}
            type="button"
            key={section.start_time}
            className={classes.join(' ')}
            aria-label={`Section ${section.label}`}
            onClick={(click) => onClick(index, click)}
            style={{
              left: section.start_time * pxPerSecond,
              width: (section.end_time - section.start_time) * pxPerSecond,
            }}
          >
            <span className="section-letter">{section.label}</span>
          </button>
        )
      })}
    </div>
  )
}
