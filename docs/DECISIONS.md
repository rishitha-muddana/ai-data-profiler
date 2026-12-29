# Why it's built this way

Each choice, the reason for it and what it costs.

## DuckDB does the counting

It runs inside Python with nothing to set up, reads Parquet and CSV directly, and works through a file in pieces, so the rows never have to fit in memory.

**The cost:** it uses one machine. Data that needs many machines would need something like Spark.

## Some counts are estimates

Counting how many different values a column has means remembering every one of them, which takes a lot of memory on a big table. The profile uses estimates for that count and for ranges. Checked against exact counts on the taxi file, the worst was 5% off. Missing values, zeros, blanks, totals and duplicate rows are counted exactly, and so are columns with 20 or fewer different values.

## The profile looks for values that go empty together

For every column with a few categories, the profiler checks whether another column goes empty in just one of them. That's how it finds that tips are zero when `payment_type` is 2. "Empty" means missing, zero or only spaces.

**The cost:** it also reports patterns that are harmless, such as tolls being zero on standard-rate trips. That's where the rules' false warnings come from.

## AI gets a trimmed copy

A profile has no rows, but its highest value is still somebody's. `profiler/safe.py` drops the lowest and highest values, rounds numbers to two digits, cuts dates to the month and hides any category on fewer than 1% of rows or fewer than 10 rows. A column with fewer than 100 values gets no range either, because its middle 90% would almost be its lowest and highest value. Tests check that planted extremes, dates and rare categories don't get through.

**The cost:** AI can't see everything. It's also careful trimming, not a formal privacy guarantee. Field names and common categories are still sent, so check those before using it on sensitive data.

## AI suggests, code measures

AI decides what fields mean. Ordinary code does all the counting, checks that every answer follows the rules and refuses invented or repeated fields.

## No AI service is built in

`ask` prints a question and `answer` reads a reply. That works with any model, needs no key or account, and lets you read exactly what you're about to send.

**The cost:** you copy and paste. Calling a model directly would be a small addition.

## The rules are a real opponent

There are two sets. The first scored 16 of 19 on the real trips. It didn't know that "tip" and "tips" are the same word, and it couldn't spot different units. Both were fixed before the made-up companies existed, which raised it to 17. AI is compared with the stronger set. The first scores are kept in `results/nyc/first_rules_scores.json`, along with what every other cutoff would have scored.

## The answer key came first

It was written from the city's field definitions and committed before the matching code. Two judgment calls are worth knowing about:

- `fare_amount` and `base_passenger_fare` count as the same. Both are the fare before tolls, tips and taxes, but a meter sets one and an app sets the other.
- `airport_fee` is a trap even though the names are identical. Taxis charge it at two airports, on pickup only. Apps charge it at three, in both directions.
