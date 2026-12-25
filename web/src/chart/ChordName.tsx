type ChordNameProps = {
  symbol: string
  /** The chord's Roman numeral in its key (ADR-0059); absent without keys. */
  numeral?: string
}

/** A chord's name, with its numeral as a second line when there is one. */
export function ChordName({ symbol, numeral }: ChordNameProps) {
  return (
    <>
      <span className="chord-name">{symbol}</span>
      {/* Takes no room between the two lines, but reads "Am7 i7", not "Am7i7". */}
      {numeral && <> <span className="numeral">{numeral}</span></>}
    </>
  )
}
