import { useState } from 'react'

/** One made-up ride, and what the taxi record keeps of it. */
export function Ride() {
  const [paid, setPaid] = useState<'cash' | 'card'>('cash')
  const cash = paid === 'cash'
  return (
    <div className="ride">
      <fieldset className="switch">
        <legend>The passenger pays by</legend>
        {(['cash', 'card'] as const).map((p) => (
          <label key={p}>
            <input type="radio" name="paid" checked={paid === p} onChange={() => setPaid(p)} />
            <span>{p === 'cash' ? 'Cash' : 'Card'}</span>
          </label>
        ))}
      </fieldset>
      <div className="slips" aria-live="polite">
        <div className="slip">
          <div className="slip-title">What happened</div>
          <dl>
            <div><dt>Fare</dt><dd>$12.00</dd></div>
            <div><dt>Tip</dt><dd>$3.00</dd></div>
            <div><dt>Paid by</dt><dd>{cash ? 'cash' : 'card'}</dd></div>
          </dl>
        </div>
        <div className="slip slip-data">
          <div className="slip-title">What the data says</div>
          <dl>
            <div><dt>fare_amount</dt><dd>12.00</dd></div>
            <div className={cash ? 'lost' : undefined}><dt>tip_amount</dt><dd>{cash ? '0.00' : '3.00'}</dd></div>
            <div><dt>payment_type</dt><dd>{cash ? '2' : '1'}</dd></div>
          </dl>
        </div>
      </div>
      <p className="ride-note">A made-up ride, recorded by the city’s rules.</p>
    </div>
  )
}
