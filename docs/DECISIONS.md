# Why it's built this way

Each choice, the reason for it and what it costs.

## DuckDB does the counting

It runs inside Python with nothing to set up, reads Parquet and CSV directly, and works through a file in pieces, so the rows never have to fit in memory. The 11.9 million app trips take about a minute on two processor cores.

**The cost:** it uses one machine. Data that needs many machines would need something like Spark.

## Some counts are estimates

Counting how many different values a column has means remembering every one of them. On a big table that needs a lot of memory. The profile uses estimates for that count and for ranges, which are close but not exact. Checked against exact counts on the taxi file, the worst was 5% off. Missing values, zeros, blanks, totals and duplicate rows are counted exactly. So are the values of any column with 20 or fewer.

## The profile looks for values that go empty together

For every column with a few categories, the profiler checks whether another column goes empty in just one of them. That's how it finds that tips are zero when `payment_type` is 2. "Empty" means missing, zero or only spaces.

**The cost:** it also reports patterns that are harmless, such as tolls being zero on standard-rate trips. That's where the false warnings come from.

## Matching reads profiles, never the data

`match.py` gets two profiles and nothing else. That's the setup AI will get in the next step, so the comparison is fair.

## There are two versions of the rules

One sees only names and the other also sees the profile. Comparing them shows what the profile adds. The same comparison will be run with AI.

## The answer key came first

It was written from the city's field definitions and committed before the matching code existed. The commit history shows the order. The matching code never reads it.

Two judgment calls are worth knowing about:

- `fare_amount` and `base_passenger_fare` count as the same. Both are the fare before tolls, tips and taxes, but a meter sets one and an app sets the other.
- `airport_fee` is marked "careful" even though the name is identical, because taxis charge it at two airports on pickup only and apps charge it at three in both directions.

## The settings were fixed before the first score

A match needs a score of at least 0.5, and names count for half. Those were chosen once and left alone. `results/scores.json` also shows every other cutoff from 0.2 to 0.9. At 0.55, the profile version would have scored 17 and not 16.

## A fix spotted later is reported separately

The rules didn't know that "tip" and "tips" are the same word. Fixing that takes the profile version to 17 of 19, finds all ten pairs and warns about both traps. It was noticed after seeing the first score, so it isn't in the main result. AI still has to beat it.

## What this doesn't prove

- It's one pair of files with 19 fields, so one mistake moves the score by about 5 points.
- The trap that the rules did warn about was partly luck. The airport fee is empty this month.
- One person wrote the answer key.
