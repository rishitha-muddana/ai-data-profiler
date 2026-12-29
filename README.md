<div align="center">

<img src="site/public/icon.svg" width="88" alt="">

# AI Data Profiler

**Find out what your data really means before you trust it.**

[**Live site**](https://rishitha-muddana.github.io/ai-data-profiler/) · [Film](#demo) · [Results](#results) · [Getting started](#getting-started) · [How it works](#how-it-works) · [Documentation](#documentation)

<a href="https://github.com/rishitha-muddana/ai-data-profiler/actions/workflows/checks.yml"><img alt="Checks" src="https://github.com/rishitha-muddana/ai-data-profiler/actions/workflows/checks.yml/badge.svg"></a>
<img alt="Python 3" src="https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white">
<img alt="DuckDB" src="https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black">
<img alt="React 19" src="https://img.shields.io/badge/React-19-149ECA?logo=react&logoColor=white">
<img alt="TypeScript" src="https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white">

<a href="https://rishitha-muddana.github.io/ai-data-profiler/"><img src="docs/images/home.png" width="900" alt="The home page. A passenger pays a $12 fare and a $3 tip in cash. The data records a tip of zero."></a>

</div>

In New York's taxi data, cash riders almost never tip. That's because the tip field leaves out cash tips, and nothing in its name says so. Combine it with Uber's tip field and you get the wrong answer.

This project catches problems like that. It turns a table of any size into a short summary, called a profile, and gives AI the profile and never the rows. Then it tests whether that really helps.

**It does.** On ten made-up companies, AI with the profile caught 14 of 15 hidden traps. With field names alone, it caught 3.

## Demo

<a href="https://rishitha-muddana.github.io/ai-data-profiler/#film"><img src="docs/images/demo.gif" width="800" alt="Clip from the film. A rider tips $3 in cash and the data says $0. Then AI, given only a profile, works out that cash tips are missing."></a>

**[Watch the 54-second film](https://rishitha-muddana.github.io/ai-data-profiler/#film)** or [open it on its own](https://rishitha-muddana.github.io/ai-data-profiler/film/ai-data-profiler.mp4). It has music and no speech.

## What is data profiling?

Nobody can read 13 million rows. A profile describes them instead: what's missing, what's typical, what repeats and what looks odd. People use one before they move, combine or analyze data they didn't create.

A profile usually ends up as a report for a person to read. Here it's also evidence for AI.

## Features

- **Profiles tables of any size:** missing values, ranges, repeats, patterns and totals, from CSV or Parquet
- **Counts what's really missing:** cells that say "nan" or hold only spaces don't pass as values
- **Finds hidden conditions:** notices when one column goes empty because of another, such as tips on cash trips
- **Hides real values from AI:** no rows, no highest or lowest values, no exact dates and no rare categories. In a small table, it hides every value that fewer than 10 rows share
- **Matches fields between two systems:** gives a partner, a confidence score, a reason and a warning when combining isn't safe
- **Works with any AI model:** it writes the question and checks the answer, with no key or account needed
- **Shows its mistakes:** every match, right or wrong, is on the [live site](https://rishitha-muddana.github.io/ai-data-profiler/#matches)

## Results

A city keeps a ride log with 12 fields. Ten made-up companies record the same kind of trip in their own way. Some use kilometers or cents, some leave things out, and one calls its fields `f01` to `f12`. Each method had to match all 120 fields and warn about the 15 pairs that aren't safe to combine.

| | Fields right | Traps caught | False warnings |
| --- | ---: | ---: | ---: |
| Simple rules, names only | 35 of 120 | 0 of 15 | 0 |
| Simple rules, with profile | 80 of 120 | 3 of 15 | 0 |
| AI, names only | 105 of 120 | 3 of 15 | 0 |
| **AI, with profile** | **119 of 120** | **14 of 15** | **0** |

These are the first of two runs. In the second, AI with names only caught 4 traps, and AI with the profile got all 120 fields and caught 14 traps. [How the test was run](docs/TEST.md)

### On real data, AI was remembering

I also matched 1.4 million real taxi trips with 11.9 million from Uber, Lyft and Via. AI got 19 of 19 fields right, with or without the profile.

That looks perfect, but it's a warning sign. From names alone, AI explained that taxi tips leave out cash. The names don't say that. New York's trip data is famous, so the model had almost certainly seen it before. That's why the made-up companies matter more.

### It keeps up with big data

| Trips | File size | Time | Memory | Profile |
| ---: | ---: | ---: | ---: | ---: |
| 11.9 million | 0.3 GB | 56 seconds | 1.1 GB | 9 KB |
| 47.6 million | 1.2 GB | 1.9 minutes | 2.0 GB | 9 KB |
| 142.9 million | 3.7 GB | 5.7 minutes | 2.0 GB | 9 KB |

This used two processor cores. It read one real month 1, 4 and 12 times over, so it tests size and speed and not a real year.

### What else the profile found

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

### Try it with your own data

**1. Profile two files.** This happens on your computer.

```sh
python -m profiler profile first.csv --save first.json
python -m profiler profile second.csv --save second.json
```

**2. Match them with simple rules.**

```sh
python -m profiler match first.json second.json
```

**3. Or ask AI.** This prints a question with no rows in it. Read it, then paste it into any AI model.

```sh
python -m profiler ask first.json second.json
```

Save the reply as `reply.json`, then check it:

```sh
python -m profiler answer first.json second.json reply.json
```

To profile many files as one table, use a pattern: `python -m profiler profile "trips-2024-*.parquet"`.

> [!IMPORTANT]
> Field names and common categories are still sent to AI. Read the question before you share it, especially if your data is sensitive.

### Mark the test again

```sh
python scripts/exam.py mark
```

This needs no downloads. To rebuild everything from the raw trips, see [the data guide](data/README.md).

### Run the site

You need [Node.js](https://nodejs.org) 22 or later.

```sh
cd site
npm ci
npm run dev
```

## How it works

```mermaid
flowchart LR
  A[(First table)] --> B[Profile]
  C[(Second table)] --> D[Profile]
  B --> E[Hide real values]
  D --> E
  E --> F[AI matches the fields]
  F --> G[Code checks the answer]
  G --> H([Partner, reason and warning])
```

1. **Profile.** DuckDB counts everything about each column. Simple rules point out what's odd.
2. **Hide.** The highest values, exact dates and rare categories are removed.
3. **Match.** AI gets names and summaries, and says which fields mean the same thing and why.
4. **Check.** Code refuses invented fields, repeats and gaps.

For the cash tips, the profile holds one line that gives it away:

```text
tip_amount is missing, zero or blank on over 99.9% of rows where payment_type is 2, and on 9.4% of other rows.
```

[Why it's built this way](docs/DECISIONS.md) explains each choice and what it costs.

## Project structure

```text
profiler/     Profiling, hiding values, matching and scoring
scripts/      Makes the companies, runs the test, measures speed
answer_key/   The right answers, kept apart from the code that matches
results/      Profiles, the questions AI got, its answers and the scores
site/         The live site, in React and TypeScript
film/         The film and its music, as code
tests/        Tests, using made-up rides with planted problems
data/         Where to get the trips
docs/         The test record, design decisions and film notes
```

Start with `profiler/profile.py` for the counting and `profiler/safe.py` for what AI is allowed to see.

## Testing

```sh
python -m pytest
```

The tests plant problems in made-up rides and check that each one is found. They check that extreme values, exact dates and rare categories never reach AI, and that every published score can be recomputed. GitHub Actions runs them on every push.

## Limits

- **Made-up data is tidier than real data.** Expect lower scores on messy tables.
- **Claude helped write the companies and also took the test.** The sessions were separate and weren't shown the answers, but another model might do worse.
- **It's a small test:** one model, two runs and 15 traps.
- **AI still misses things.** It didn't notice that taxis and apps charge the airport fee differently.
- **Hiding values is careful trimming,** not a formal privacy guarantee.
- **It reads tables only,** not documents or images.

## Documentation

- [How the test was run](docs/TEST.md)
- [Why it's built this way](docs/DECISIONS.md)
- [Getting the data](data/README.md)
- [How the film is made](docs/FILM.md)

This is a personal project. It isn't connected to New York City or any ride company. Trip records come from the [NYC Taxi and Limousine Commission](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page).

## Author

**Rishitha Muddana**: [Portfolio](https://rishitha-muddana.github.io/) · [GitHub](https://github.com/rishitha-muddana)
