# Sprint completion prediction (FS2101-300)

The burndown chart predicts whether the sprint will finish by its target end date, and says so in one sentence:
**On track**, **At risk**, **Too early to predict** or **Done**.

## The method in plain words
1. For every calendar day (Kuala Lumpur time) from the sprint start until today, take the **hours of work still remaining at the end of that day**. This is the same "remaining work" the burndown chart already draws: each task's estimate minus the hours logged on it, and zero once the task is completed.
2. Draw the best straight line through those daily numbers (ordinary least squares). Its slope is the **burn rate**: hours of work finished per day.
3. Start from where the sprint stands **now** (not from the line's own starting point, so the forecast joins the real chart) and keep burning at that rate.
4. `days of work left = remaining now / burn rate`. Add that to today to get the **predicted finish date**.
5. Compare with the target end date. If the hours still open on the end date are 0.5h or less, the sprint is **on track**. Otherwise it is **at risk**, and the message says how many hours would be left.

## Why this method
- It uses only the numbers Sprintly already has. No extra data, no training step, no library.
- A straight line through daily totals is easy to explain in the pitch and easy to check by hand.
- It reacts to the real pace of the team: a fast first week raises the burn rate, a stalled week lowers it.
- Honest limits are built in (below), and the page says it is a statistical projection, not machine learning.

## Fallback: fewer than 3 days of data
A line through one or two points is meaningless. With fewer than 3 daily values, no prediction is made. The dashed forecast line follows the **ideal pace** and the message says "Too early to predict".

## Other cases
| Situation | Result |
|---|---|
| Nothing remaining | **Done**: "All planned work is complete." |
| Remaining work is flat or growing (burn rate under 0.05h/day) | **At risk**: "remaining work is not going down", no finish date |
| Sprint already past its target end date | Compared the same way; the finish date is after the end date, so **At risk** |

## Worked example
Sprint planned at **40h**, started Monday 12 Oct, target end Tuesday 20 Oct. Today is Thursday 15 Oct.
Remaining hours at the end of each day: Mon 40, Tue 36, Wed 31, Thu 27 (4 days of data).

| | |
|---|---|
| Mean of days (0,1,2,3) | 1.5 |
| Mean remaining | (40+36+31+27) / 4 = 33.5 |
| Sum of (x - 1.5)² | 2.25 + 0.25 + 0.25 + 2.25 = 5 |
| Sum of (x - 1.5)(y - 33.5) | -9.75 - 1.25 - 1.25 - 9.75 = -22 |
| Slope | -22 / 5 = -4.4, so **burn rate = 4.4 h/day** |
| Days of work left | 27 / 4.4 = 6.14, rounded up to 7 days |
| Predicted finish | Thu 15 Oct + 7 days = **Thu 22 Oct** |
| Days until the target end | 20 Oct - 15 Oct = 5 |
| Open on the end date | 27 - 4.4 x 5 = **5h** |
| Verdict | 5h > 0.5h, so **At risk**: "around 5h would still be open on Tue 20 Oct; the work would finish around Thu 22 Oct" |

The same numbers are checked by an automated test (`tests/test_prediction.py`), so this table cannot drift from the code.

## How good is it?
`flask --app app prediction-report` replays every completed sprint in your database. For each day from day 3 on it predicts the **next day's** remaining hours from the days so far and prints the average error in hours (MAE). It prints the error of a naive guess ("tomorrow = today") beside it, so you can see whether the model adds anything.

Record your real numbers here after running it on Sprint 1 and Sprint 2:

| Sprint | Days | Predictions | Model error (h) | Naive error (h) |
|---|---|---|---|---|
| Sprint 1 | | | | |
| Sprint 2 | | | | |

Example output on made-up data `[40, 36, 31, 27, 22, 20, 15]`: model error 1.11h, naive 4.0h.

## Limits (say them out loud in the pitch)
- It assumes the pace stays roughly constant. A big task finishing late makes the line jump.
- Estimates are the team's own guesses; if they are wrong the forecast is wrong.
- Weekends count as days with no work, which lowers the burn rate a little.
- It is a projection, not a promise.
