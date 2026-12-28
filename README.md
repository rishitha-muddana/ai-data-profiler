<div align="center">

<img src="site/public/icon.svg" width="88" alt="">

# AI Data Profiler

**Find out what your data really means before you trust it.**

[**Live site**](https://rishitha-muddana.github.io/ai-data-profiler/) · [Results](#results-so-far) · [Getting started](#getting-started) · [How it works](#how-it-works) · [Decisions](docs/DECISIONS.md)

<a href="https://github.com/rishitha-muddana/ai-data-profiler/actions/workflows/checks.yml"><img alt="Checks" src="https://github.com/rishitha-muddana/ai-data-profiler/actions/workflows/checks.yml/badge.svg"></a>
<img alt="Python 3" src="https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white">
<img alt="DuckDB" src="https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black">
<img alt="React 19" src="https://img.shields.io/badge/React-19-149ECA?logo=react&logoColor=white">
<img alt="TypeScript" src="https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white">

<a href="https://rishitha-muddana.github.io/ai-data-profiler/"><img src="docs/images/home.png" width="900" alt="The home page. A passenger pays a $12 fare and a $3 tip in cash. The data records a tip of zero."></a>

</div>

In New York's taxi data, cash riders almost never tip. That's because the tip field leaves out cash tips, and nothing in its name says so. Combine it with Uber's tip field and you'd get the wrong answer.

This project finds problems like that. It turns a table of any size into a short summary, called a profile, and uses it to work out which fields in two different systems mean the same thing.

> [!NOTE]
> **This is step 1 of 4, and there's no AI in it yet.** It sets the score AI has to beat. Step 2 gives AI the same names and profiles.

## What is data profiling?

Nobody can read 12 million rows. A profile describes them instead: what's missing, what's typical, what repeats and what looks odd. People use one before they move, combine or analyze data they didn't create.

## Results so far

The test uses 1.4 million yellow taxi trips and 11.9 million Uber, Lyft and Via trips from January 2021. Simple rules matched the fields, and an [answer key](answer_key/nyc_trips.json) written beforehand marked every result.

| | Names only | Names and profile |
| --- | ---: | ---: |
| **Fields right** | **16 of 19** | **16 of 19** |
| Real pairs found | 7 of 10 | 9 of 10 |
| Made-up matches | 0 | 2 |
| Traps it warned about | 0 of 2 | 1 of 2 |
| False warnings | 0 | 3 |

**The profile helped and hurt equally.** It found two more real pairs, such as `trip_distance` and `trip_miles`. It also made up two, such as `mta_tax` and `sales_tax`, which are different taxes.

A trap is a pair that belongs together but isn't safe to combine as it is. The tip fields are one.

**The real bar for AI is 17.** The rules didn't know that "tip" and "tips" are the same word. With that fixed, the profile version gets 17 of 19 and warns about both traps. I noticed it after seeing the first score, so it's reported separately.

### What the profile found on its own

- Tips are zero on 99.99% of cash trips, and on 4.7% of card trips.
- `access_a_ride_flag` looks complete, but 73.1% of it is just spaces. Every one is an Uber trip.
- One taxi trip is 263,163 miles long.
- 5,642 taxi trips end before they start.

## Getting started

You need [Python](https://www.python.org) 3.10 or later.

```sh
git clone https://github.com/rishitha-muddana/ai-data-profiler.git
cd ai-data-profiler
pip install -r requirements.txt
```

See the results without downloading any trips:

```sh
python -m profiler score results/yellow_taxi.json results/uber_lyft_via.json answer_key/nyc_trips.json
```

### Try it with your own data

It reads CSV and Parquet files. Nothing leaves your computer.

```sh
python -m profiler profile first.csv --save first.json
python -m profiler profile second.csv --save second.json
python -m profiler match first.json second.json
```

### Run the whole test

[Download the trip files](data/README.md), then:

```sh
python -m profiler profile data/raw/yellow_tripdata_2021-01.parquet --name "Yellow taxi" --save results/yellow_taxi.json
python -m profiler profile data/raw/fhvhv_tripdata_2021-01.parquet --name "Uber, Lyft and Via" --save results/uber_lyft_via.json
python -m profiler match results/yellow_taxi.json results/uber_lyft_via.json --save results/matches.json
python -m profiler score results/yellow_taxi.json results/uber_lyft_via.json answer_key/nyc_trips.json --save results/scores.json
python scripts/tips.py
```

### Run the site

```sh
cd site
npm ci
npm run dev
```

## How it works

```mermaid
flowchart LR
  A[(Taxi trips)] --> B[Profile]
  C[(App trips)] --> D[Profile]
  B --> E[Match fields]
  D --> E
  E --> F[Score]
  G[Answer key] --> F
```

1. **Profile.** DuckDB counts everything about each column, then simple rules point out what's odd.
2. **Match.** Each pair of fields gets a score for how alike the names and the values look. The best pairs win. This step sees only the profiles, never the trips.
3. **Score.** The matches are marked against the answer key.

[Why it's built this way](docs/DECISIONS.md) explains each choice and what it costs.

## Project structure

```text
profiler/     Profiling, matching and scoring
answer_key/   Which fields really mean the same thing, and why
results/      Saved profiles, matches and scores
scripts/      Tip counts for the chart
site/         The live site, in React and TypeScript
tests/        Tests, using made-up rides with planted problems
data/         Where to download the trips
docs/         Decisions
```

## Testing

```sh
python -m pytest
```

The tests plant problems in made-up rides and check that each one is found. They also recompute the published scores from the saved profiles. GitHub Actions runs them on every push.

## Limits

- One pair of files with 19 fields is a small test. Step 3 adds made-up companies with planted traps.
- Profiles hold statistics, but a lowest or highest value can still be a real one. Before anything goes to AI, those will be hidden.
- It reads tables only, not documents or images.

## What's next

1. ~~Profile both files and match them with simple rules.~~
2. Give AI the same names and profiles, and see if it beats the rules.
3. Test both on made-up ride companies with planted traps.
4. Run it on full years of trips.

This is a personal project. It isn't connected to New York City or any ride company.

## Author

**Rishitha Muddana**: [Portfolio](https://rishitha-muddana.github.io/) · [GitHub](https://github.com/rishitha-muddana)
