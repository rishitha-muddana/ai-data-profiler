import { app, column, count, percent, scores, taxi, tips, type Score } from './data'
import { Matches } from './Matches'
import { Ride } from './Ride'

const REPO = 'https://github.com/rishitha-muddana/ai-data-profiler'
const paid = (how: string) => tips.find((t) => t.paid === how)!
const zero = (how: string) => paid(how).zero_tips / paid(how).trips
const million = (n: number) => `${(n / 1e6).toFixed(1)} million`

export function App() {
  return (
    <>
      <header className="hero">
        <div className="wrap hero-grid">
          <div>
            <p className="name">AI Data Profiler</p>
            <h1>In New York’s taxi data, cash riders almost never tip.</h1>
            <p className="lead">
              Don’t believe it. The field leaves out cash tips, and nothing in its name says so. This project finds
              problems like that in tables too big to read.
            </p>
            <p className="links">
              <a className="button" href="#matches">See the matches</a>
              <a href={REPO}>Get the code</a>
            </p>
          </div>
          <Ride />
        </div>
        <div className="checker" aria-hidden="true" />
      </header>

      <main className="wrap">
        <section>
          <h2>You can’t see it in one trip. You can see it in {million(taxi.rows)}.</h2>
          <p>
            A profile is a short summary of a table: what’s missing, what’s typical and what’s odd. This one noticed
            that the tip goes to zero whenever the payment type is 2, which means cash.
          </p>
          <figure className="bars">
            <figcaption>Trips with a tip of exactly zero, January 2021</figcaption>
            {['Cash', 'Card'].map((how) => (
              <div className="bar-row" key={how}>
                <span>Paid by {how.toLowerCase()}</span>
                <span className="bar" title={`${count(paid(how).zero_tips)} of ${count(paid(how).trips)} trips`}>
                  <span style={{ width: `${zero(how) * 100}%` }} />
                </span>
                <strong>{(zero(how) * 100).toFixed(how === 'Cash' ? 2 : 1)}%</strong>
              </div>
            ))}
          </figure>
          <p>
            Uber, Lyft and Via have a <code>tips</code> field too, with nothing left out. Combine the two without
            checking, and taxi riders look less generous than they were.
          </p>
        </section>

        <section id="matches">
          <h2>Which fields mean the same thing?</h2>
          <p>
            Two files record the same kind of trip with different names. Simple rules tried to pair them up, and an
            answer key written beforehand marked every result. <strong>There’s no AI yet.</strong> This is the score it
            has to beat. Pick a field to see why.
          </p>
          <Matches />
        </section>

        <section>
          <h2>The profile helped, and it also caused mistakes</h2>
          <p>
            Both versions got {scores.names.right} of {scores.names.fields} right. With the profile, the rules found two
            more real pairs. They also made up two. A trap is a pair that belongs together but isn’t safe to combine as it is.
          </p>
          <div className="scroll">
            <table>
              <thead><tr><th scope="col">Result</th><th scope="col">Names only</th><th scope="col">Names and profile</th></tr></thead>
              <tbody>
                <Line label="Fields right" pick={(s) => `${s.right} of ${s.fields}`} />
                <Line label="Real pairs found" pick={(s) => `${s.partners_found} of ${s.partners_in_key}`} />
                <Line label="Made-up matches" pick={(s) => s.false_match} />
                <Line label="Traps it warned about" pick={(s) => `${s.traps_warned} of ${s.traps_in_key}`} />
                <Line label="False warnings" pick={(s) => s.false_warnings.length} />
              </tbody>
            </table>
          </div>
          <p>
            The one trap it warned about was partly luck. It warned because the airport fee is empty this month, not because
            it knew that taxis and apps charge it differently.
          </p>
          <p>
            <strong>AI has a tougher score to beat.</strong> The rules missed the tip pair partly because they didn’t
            know that “tip” and “tips” are the same word. I noticed that after seeing the score, so it isn’t counted
            above. With that fixed, the profile version gets {scores.with_plurals_added_later.profile.right} of{' '}
            {scores.with_plurals_added_later.profile.fields} and warns about both traps.
          </p>
        </section>

        <section>
          <h2>What else the profile found</h2>
          <ul className="finds">
            <li>
              <strong>A field that only looks full.</strong> <code>access_a_ride_flag</code> has nothing missing, but{' '}
              {percent(column(app, 'access_a_ride_flag').blank! / app.rows)} of it is just spaces. Every one is an Uber trip.
            </li>
            <li>
              <strong>A {count(Math.round(Number(column(taxi, 'trip_distance').max)))}-mile taxi ride.</strong> Ninety-nine
              percent of rides are under {Math.ceil(column(taxi, 'trip_distance').quantiles![6])} miles.
            </li>
            <li>
              <strong>Taxi trips from 2008.</strong> The file is supposed to hold January 2021.
            </li>
            <li>
              <strong>{count(taxi.backwards[0].rows)} taxi trips that end before they start.</strong>
            </li>
          </ul>
        </section>

        <section>
          <h2>The summary stays small when the data doesn’t</h2>
          <p>
            The app file has {million(app.rows)} trips, almost nine times as many as the taxi file. Both profiles are
            about 9 KB. That’s why a profile is useful for AI: it can read 9 KB, but not {million(app.rows)} rows. It also
            means the rows themselves never have to be sent.
          </p>
        </section>

        <section>
          <h2>What’s next</h2>
          <ol className="steps">
            <li><strong>Done:</strong> profile both files and match them with simple rules.</li>
            <li>Give AI the same names and profiles, and see if it beats the rules.</li>
            <li>Test both on made-up ride companies with planted traps.</li>
            <li>Run it on full years of trips.</li>
          </ol>
        </section>
      </main>

      <footer>
        <div className="wrap">
          <p>
            Trip records come from the <a href="https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page">NYC Taxi and
            Limousine Commission</a>, which doesn’t guarantee they’re accurate. This is a personal project and isn’t
            connected to the city or any ride company.
          </p>
          <p>
            Made by <a href="https://rishitha-muddana.github.io/">Rishitha Muddana</a>. <a href={REPO}>Code on GitHub</a>.
          </p>
        </div>
      </footer>
    </>
  )
}

function Line({ label, pick }: { label: string; pick: (s: Score) => string | number }) {
  return <tr><th scope="row">{label}</th><td>{pick(scores.names)}</td><td>{pick(scores.profile)}</td></tr>
}
