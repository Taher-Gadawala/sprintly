# Sprintly test report: Sprint 3

Fill in the blanks (`____`) during testing week. Do not change the "measured" numbers by hand;
re-run the command shown and paste the result.

| | |
|---|---|
| Release candidate (commit on `dev`) | ____ |
| Tested by | ____ |
| Date | ____ |
| Live address tested | ____ |

## 1. Quality metrics against targets

Targets are from `TEST_PLAN.md` section 3.

| Metric | Target | Result | Met? |
|---|---|---|---|
| Statement coverage (application code) | 90% or more | ____ % | ____ |
| Automated tests passing | 100% | ____ of ____ | ____ |
| Open critical defects | 0 | ____ | ____ |
| Open high defects | 0 | ____ | ____ |
| Open medium or low defects | 5 or fewer | ____ | ____ |
| Defects found during Sprint 3 (total) | n/a | ____ | n/a |
| Defects fixed during Sprint 3 | n/a | ____ | n/a |
| Manual **M** cases passed | 100% | ____ of ____ | ____ |
| Manual **S** cases passed | 90% | ____ of ____ | ____ |

How the coverage figure is measured:

```
cd sprintly_app
pip install pytest-cov
pytest --cov=. --cov-report=term
```

The TOTAL line of `--cov-report=term` also counts the `tests/` folder, which inflates the figure.
For the honest number use the JSON report and leave `tests/` out:

```
pytest --cov=. --cov-report=json:cov.json
python -c "import json;d=json.load(open('cov.json'));f=[v['summary'] for k,v in d['files'].items() if not k.startswith('tests')];print(round(100*sum(s['covered_lines'] for s in f)/sum(s['num_statements'] for s in f),1))"
```

Reference run on the development machine before release testing: 881 tests passed; application code
96.6% statement coverage (97.8% without `seed.py`, which is a demo-data script that is run by hand).
Replace this line with your own run.

## 2. Automated test results

| Suite | Tests | Result |
|---|---|---|
| Whole suite (`pytest`) | ____ | ____ |
| CI pipeline on `dev` | n/a | green / red, link: ____ |
| CI pipeline on `main` | n/a | green / red, link: ____ |

## 3. Manual test results

Copy the IDs from `TEST_PLAN.md` section 5. Result is Pass, Fail or Blocked.

| ID | Result | Tester | Date | Bug ticket (if failed) | Notes |
|---|---|---|---|---|---|
| T01 | | | | | |
| T02 | | | | | |
| T03 | | | | | |
| T04 | | | | | |
| T05 | | | | | |
| T06 | | | | | |
| T07 | | | | | |
| T08 | | | | | |
| T09 | | | | | |
| T10 | | | | | |
| T11 | | | | | |
| T12 | | | | | |
| T13 | | | | | |
| T14 | | | | | |
| T15 | | | | | |
| T16 | | | | | |
| T17 | | | | | |
| T18 | | | | | |
| T19 | | | | | |
| T20 | | | | | |
| T21 | | | | | |
| T22 | | | | | |
| T23 | | | | | |
| T24 | | | | | |
| T25 | | | | | |
| T26 | | | | | |
| T27 | | | | | |
| T28 | | | | | |
| T29 | | | | | |
| T30 | | | | | |
| T31 | | | | | |
| T32 | | | | | |

Smoke test on the live site (`SMOKE_TEST.md`): ____ of 11 passed on ____ (date).
Accessibility checklist (`ACCESSIBILITY.md`): done by ____ on ____ (date).

## 4. Defect log

One row per `Bug:` ticket. Pull the list from Jira with the filter `project = FS2101 AND issuetype = Bug`.

| Ticket | Title | Severity | Found by | Status | Fixed in (commit or MR) | Regression test |
|---|---|---|---|---|---|---|
| | | | | | | |

Defects already found and fixed by the automated route tests in Sprint 3:

| Title | Severity | Fix |
|---|---|---|
| Typing text in Expected hours on a new task caused a server error | Medium | `validators.parse_estimate` used on create and edit |
| A very large number in a URL (for example `/boards/99999999999999999999`) caused a server error | Low | Shows the normal 404 page |

## 5. Known issues going into release

Open defects the client has been told about, each with a workaround.

| Ticket | Severity | Workaround |
|---|---|---|
| | | |

## 6. Conclusion

Release recommendation: **Go / No-go** (cross out one). Reason: ____

Signed: ____ (Chief Software Testing Manager)   ____ (Project Manager)
