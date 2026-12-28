# How the test was run

The question: **does a profile help AI understand data it can't see?**

## Who took it

| | What it sees |
| --- | --- |
| Rules, names only | Field names |
| Rules, with profile | Field names and the profile |
| AI, names only | Field names |
| AI, with profile | Field names and a trimmed profile |

The rules are plain code in `profiler/match.py`. The AI was Claude Opus 5.6, on December 28, 2026.

## Real trips

Yellow taxi fields against Uber, Lyft and Via fields. The [answer key](../answer_key/nyc_trips.json) comes from the city's published field definitions and was written before any matching code.

## Made-up companies

`scripts/make_companies.py` creates a city ride log and ten companies with 20,000 trips each. Each company has its own field names, and its fields are shuffled so position gives nothing away.

**Traps** are pairs that belong together but aren't safe to combine as they are. There are 15:

| Trap | Where |
| --- | --- |
| Cash tips left out | Comet Rides, Dovetail, Juniper |
| Kilometers, not miles | Amber Cabs, Foxglove |
| Seconds, not minutes | Blue Line, Juniper |
| Cents, not dollars | Evergreen, on four fields |
| Total leaves out the tip | Granite, Harbor |
| Passenger count is always 1 | Granite |
| One office never records tolls | Harbor |

**Lookalikes** have a tempting name and hold something else. In Comet Rides, `trip_distance` is the car's odometer, `end_time` is when the record was uploaded, and `fare` is what the driver was paid.

One company, Dovetail, calls its fields `f01` to `f12`. Names are no help there.

## Keeping it fair

1. The rules, the AI question and the answer keys were all committed before any AI answered. The commit history shows the order.
2. The rules were made stronger first. After the first score on the real trips, they learned plurals and got a check for different units.
3. Each AI run was a new session. It was told to read one question file, write one answer file and open nothing else. Each run used exactly two tools, which fits.
4. The exact questions are in `results/*/questions` and the untouched answers are in `results/*/answers`.
5. The question tells both versions of AI that units and left-out values can be a problem.

## Results

### Ten made-up companies

| | Right | Wrong partner | Made-up match | Missed | Traps caught | False warnings |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Rules, names only | 35 of 120 | 4 | 1 | 80 | 0 of 15 | 0 |
| Rules, with profile | 80 of 120 | 26 | 2 | 12 | 3 of 15 | 0 |
| AI, names only, run 1 | 105 of 120 | 4 | 0 | 11 | 3 of 15 | 0 |
| AI, names only, run 2 | 105 of 120 | 4 | 0 | 11 | 4 of 15 | 0 |
| **AI, with profile, run 1** | **119 of 120** | 0 | 0 | 1 | **14 of 15** | 0 |
| **AI, with profile, run 2** | **120 of 120** | 0 | 0 | 0 | **14 of 15** | 0 |

Every caught trap was also read by hand to check that the warning gives the right reason. They all do. That check isn't automated, so a warning with a wrong reason would still count in the scores.

### Real trips

| | Right | Traps caught | False warnings |
| --- | ---: | ---: | ---: |
| Rules, names only | 15 of 19 | 0 of 2 | 0 |
| Rules, with profile | 17 of 19 | 2 of 2 | 3 |
| AI, names only | 19 of 19 | 1 of 2 | 0 |
| AI, with profile | 19 of 19 | 1 of 2 | 0 |

## What AI got wrong

- **Granite's passenger count, run 1.** It's always 1. AI decided the field had no partner. In run 2 it matched it and explained that 1 looks like a default.
- **Harbor's total, run 2.** AI matched it but didn't warn that it leaves out the tip. In run 1 it did.
- **The airport fee, real trips.** Taxis and apps charge it differently. AI didn't say so in either version. The column is almost empty that month, so the profile had nothing to show.

## The real trips prove less than they seem to

From names alone, AI said that taxi tips leave out cash. The names don't say that. New York's trip data is widely used, so the model had almost certainly seen its documentation. The same goes for its 19 of 19.

The made-up companies didn't exist before the test, so that score is the one to look at.

## Limits

- Made-up trips are tidier than real ones, and the city log and the companies were made by the same code. Comparing "28% of tips are zero here, 47% there" is easier than it would be with real cities.
- Claude helped write the companies and also took the test. The sessions were separate, but the same kind of model may find its own traps easier.
- It's one model, two runs and 15 traps.

## Run it again

```sh
python scripts/make_companies.py     # the same ten companies every time
python scripts/exam.py questions     # writes results/*/questions
python scripts/exam.py mark          # marks everything in results/*/answers
```

To test another model, give it a question file, save its JSON as `results/made_up/answers/profile_3.json` or similar, and run `mark`.
