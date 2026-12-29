import { app, column, count, madeUp, nyc, percent, scale, taxi, tips, type Total } from './data'
import { Matches } from './Matches'
import { Ride } from './Ride'

const REPO = 'https://github.com/rishitha-muddana/ai-data-profiler'
const FILM = `${import.meta.env.BASE_URL}film/ai-data-profiler`
const paid = (how: string) => tips.find((t) => t.paid === how)!
const zero = (how: string) => paid(how).zero_tips / paid(how).trips
const million = (n: number) => `${(n / 1e6).toFixed(1)} million`
const rules = { names: madeUp.rules_names.total, profile: madeUp.rules_profile.total }
const ai = { names: madeUp.ai_names_1.total, profile: madeUp.ai_profile_1.total } // The first run. The second did the same or slightly better.
const biggest = scale.runs[scale.runs.length - 1]

export function App() {
  return (
    <>
      <header className="hero">
        <div className="wrap hero-grid">
          <div>
            <p className="name">AI Data Profiler</p>
            <h1>In New York’s taxi data, cash riders almost never tip.</h1>
            <p className="lead">
              Don’t believe it. The field leaves out cash tips, and nothing in its name says so. This project helps AI catch
              problems like that without showing it a single row.
            </p>
            <p className="links">
              <a className="button" href="#film">Watch the film</a>
              <a href="#matches">Try the matches</a>
              <a href={REPO}>Get the code</a>
            </p>
          </div>
          <Ride />
        </div>
        <div className="checker" aria-hidden="true" />
      </header>

      <main className="wrap">
        <section id="film">
          <h2>The whole idea in under a minute</h2>
          <video controls preload="none" playsInline poster={`${FILM}.jpg`} width={1920} height={1080}>
            <source src={`${FILM}.mp4`} type="video/mp4" />
            <a href={`${FILM}.mp4`}>Download the film</a>
          </video>
          <p className="small">It has music and no speech. Everything it says is on screen.</p>
        </section>

        <section>
          <h2>You can’t see it in one trip. You can see it in {million(taxi.rows)}.</h2>
          <p>
            Nobody can read a table that big. A profile describes it: what’s missing, what’s typical and what’s odd. This one
            noticed that the tip goes to zero whenever the payment type is 2, which means cash.
          </p>
          <figure className="bars">
            <figcaption>Trips with a tip of exactly zero, January 2021</figcaption>
            <Bar label="Paid by cash" share={zero('Cash')} value={`${(zero('Cash') * 100).toFixed(2)}%`} note={`${count(paid('Cash').zero_tips)} of ${count(paid('Cash').trips)} trips`} yellow />
            <Bar label="Paid by card" share={zero('Card')} value={`${(zero('Card') * 100).toFixed(1)}%`} note={`${count(paid('Card').zero_tips)} of ${count(paid('Card').trips)} trips`} />
          </figure>
          <p>
            Uber, Lyft and Via have a <code>tips</code> field too, with nothing left out. Combine the two without checking, and
            taxi riders look less generous than they were.
          </p>
        </section>

        <section>
          <h2>Give AI the profile, and it stops guessing</h2>
          <p>
            Ten made-up ride companies each record the same kind of trip with their own names and habits. Some use kilometers or
            cents. Some leave things out. AI had to match a city’s {ai.names.fields / 10} fields to each company’s, and
            catch the traps: pairs that belong together but aren’t safe to combine as they are.
          </p>
          <div className="charts">
            <Chart title="Fields matched correctly" of={(t) => t.right} total={ai.names.fields} />
            <Chart title="Traps caught" of={(t) => t.traps_warned} total={ai.names.traps_in_key} />
          </div>
          <p>
            Neither version of AI raised a false alarm. With the profile, it missed one trap in each of two runs, and got one
            field wrong in the first. The other run with names only caught {madeUp.ai_names_2.total.traps_warned} traps.
          </p>
        </section>

        <section id="matches">
          <h2>See every match</h2>
          <p>
            Pick a company, then switch what AI can see. Comet Rides is a good one: its <code>trip_distance</code> is really the
            car’s odometer. Choose any field to see why.
          </p>
          <Matches />
        </section>

        <section>
          <h2>On the real trips, AI was remembering</h2>
          <p>
            With New York’s data, AI got {nyc.ai_names_1.right} of {nyc.ai_names_1.fields} fields right with or without the
            profile. That looks perfect, but it’s a warning sign. From names alone it explained that taxi tips leave out cash.
            The names don’t say that. New York’s trip data is famous, so the model had almost certainly seen it in training.
          </p>
          <p>
            That’s why the made-up companies matter. Nothing about them was online, so AI had to work it out from what it was given.
          </p>
        </section>

        <section>
          <h2>What AI is never shown</h2>
          <p>A profile has no rows in it, but the highest salary in a column is still somebody’s salary. So AI gets a trimmed copy.</p>
          <div className="scroll">
            <table>
              <thead><tr><th scope="col">In the full profile</th><th scope="col">What AI gets</th></tr></thead>
              <tbody>
                <tr>
                  <td>Longest trip: {count(Math.round(Number(column(taxi, 'trip_distance').max)))} miles</td>
                  <td>The middle 90% of trips are 0.47 to 10 miles</td>
                </tr>
                <tr><td>First pickup: {String(column(taxi, 'tpep_pickup_datetime').min).slice(0, 16)}</td><td>Pickups are from 2021-01</td></tr>
                <tr><td>Every category, however rare</td><td>Only those on at least 1% of rows, and at least 10 rows</td></tr>
              </tbody>
            </table>
          </div>
        </section>

        <section>
          <h2>The profile stays small when the data doesn’t</h2>
          <p>
            Reading {million(biggest.rows)} trips took {(biggest.seconds / 60).toFixed(1)} minutes on {scale.processor_cores}{' '}
            processor cores, and the profile was still {Math.round(biggest.profile_kb)} KB. That’s why this works for data that’s
            far too big to give to AI. The test read one real month {biggest.copies} times over, so it shows size and speed only.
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
              <strong>A {count(Math.round(Number(column(taxi, 'trip_distance').max)))}-mile taxi ride.</strong> Ninety-nine percent
              of rides are under {Math.ceil(column(taxi, 'trip_distance').quantiles![6])} miles.
            </li>
            <li><strong>Taxi trips from 2008.</strong> The file is supposed to hold January 2021.</li>
            <li><strong>{count(taxi.order[0].rows_out_of_order)} taxi trips that end before they start.</strong> Their times are the wrong way round.</li>
          </ul>
        </section>

        <section>
          <h2>What this doesn’t prove</h2>
          <ul className="limits">
            <li>The made-up companies are tidier than real ones. Expect lower scores on messy data.</li>
            <li>Claude helped write the companies and also took the test, in separate sessions that weren’t shown the answers. A different model might do worse.</li>
            <li>It’s one model, two runs and 15 traps. Treat it as a good sign, not a guarantee.</li>
            <li>AI still missed things. On the real trips it didn’t notice that taxis and apps charge the airport fee differently.</li>
          </ul>
        </section>
      </main>

      <footer>
        <div className="wrap">
          <p>
            Trip records come from the <a href="https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page">NYC Taxi and
            Limousine Commission</a>, which doesn’t guarantee they’re accurate. This is a personal project and isn’t connected to
            the city or any ride company.
          </p>
          <p>Made by <a href="https://rishitha-muddana.github.io/">Rishitha Muddana</a>. <a href={REPO}>Code on GitHub</a>.</p>
        </div>
      </footer>
    </>
  )
}

function Bar({ label, share, value, note, yellow }: { label: string; share: number; value: string; note: string; yellow?: boolean }) {
  return (
    <div className="bar-row">
      <span>{label}</span>
      <span className="bar" title={note}><span className={yellow ? 'yellow' : undefined} style={{ width: `${share * 100}%` }} /></span>
      <strong>{value}</strong>
    </div>
  )
}

/** Yellow bars could see the profile. Black bars saw names only. */
function Chart({ title, of, total }: { title: string; of: (t: Total) => number; total: number }) {
  const bars: [string, Total, boolean][] = [
    ['Rules, names only', rules.names, false],
    ['Rules, with profile', rules.profile, true],
    ['AI, names only', ai.names, false],
    ['AI, with profile', ai.profile, true],
  ]
  return (
    <figure className="bars">
      <figcaption>{title}, out of {total}</figcaption>
      {bars.map(([label, t, yellow]) => (
        <Bar key={label} label={label} share={of(t) / total} value={String(of(t))} note={`${of(t)} of ${total}`} yellow={yellow} />
      ))}
    </figure>
  )
}
