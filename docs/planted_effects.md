# Effects planted in the data

The data is simulated, and that has one advantage: the right answer is known. These effects were
built into the simulation. The analysis only sees the messy source files and has to find them.

| Effect | True value | Found by the analysis |
|---|---|---|
| Waiting raises acidity | +0.13 points for every 10 more hours, after a day of waiting | +0.14 points |
| A warmer paste gives more oil | +0.22 points of yield per °C | +0.22 points |
| A warmer paste costs polyphenols | −14 mg/kg per °C | −13 mg/kg |
| Slot booking from October 2025 shortens the wait | typical wait falls from 21.5 to 8.5 hours, before travel and queue | median from pick to press falls from 28 to 14 hours |
| Freight has a minimum charge | €195 to €410 per order for four far markets | orders under €500 lose money there |
| Shops buy less after the price increase of February 2024 | −7% | −4%, with a margin of error of ±3 points. Shops order whole cartons, which hides part of it |

`tests/test_planted_effects.py` repeats the first three on every change. The true values are the
constants in `src/olive_analytics/simulate/`.

The source files also contain planted mistakes, such as weights typed in tonnes. Their exact
number is in `tests/answer_key.json`, and the tests check that the pipeline finds all of them.
