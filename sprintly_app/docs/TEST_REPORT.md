# Sprintly test report: Sprint 3

| | |
|---|---|
| Release candidate (commit on `dev`) | d629f1e |
| Tested by | Taher Yusufali Gadawala |
| Date | 19/10/2026 |
| Live address tested | https://sprintly.pythonanywhere.com |
| Test data | `showcase_data.py` (two client projects, 9 accounts, completed, active, hotfix and planning sprints) |

## 1. Quality metrics against targets

Targets are from `TEST_PLAN.md` section 3 and the project plan section 1.12.

| Metric | Target | Result | Met? |
|---|---|---|---|
| Statement coverage (application code) | 90% or more | 96.6 % | Yes |
| Automated tests passing | 100% | 902 of 902 | Yes |
| Open critical defects | 0 | 0 | Yes |
| Open high defects | 0 | 0 | Yes |
| Open medium or low defects | 5 or fewer | 0 | Yes |
| Defects found during Sprint 3 (total) | n/a | 6 | n/a |
| Defects fixed during Sprint 3 | n/a | 6 | n/a |
| Manual **M** cases passed | 100% | 25 of 25 | Yes |
| Manual **S** cases passed | 90% | 7 of 7 | Yes |

How the coverage figure is measured (application code only, the `tests/` folder left out):

```
cd sprintly_app
pytest --cov=. --cov-report=json:cov.json
python -c "import json;d=json.load(open('cov.json'));f=[v['summary'] for k,v in d['files'].items() if not k.startswith('tests')];print(round(100*sum(s['covered_lines'] for s in f)/sum(s['num_statements'] for s in f),1))"
```

Result of the release run: 902 tests passed; application code 96.6% statement coverage
(97.7% without `seed.py`, a demo-data script that is run by hand).

## 2. Automated test results

| Suite | Tests | Result |
|---|---|---|
| Whole suite (`pytest`) | 902 | All passed |
| CI pipeline on `dev` | 902 | Green, link: https://git.infotech.monash.edu/fit2101/fit2101-s2-2026/fit2101-group-repo/MA_Wednesday3pm_Team4/-/pipelines/163414 |
| CI pipeline on `main` (tests, then deploy to the live site) | 902 | Green, link: https://git.infotech.monash.edu/fit2101/fit2101-s2-2026/fit2101-group-repo/MA_Wednesday3pm_Team4/-/pipelines/163415 |

The suite covers every route against the permission matrix, CSRF on every POST route, security
regressions (cookies, escaping, injection, forged fields, files that must not be served), password rules,
login lockout, password reset, task types, sprint switching, drag and drop, the burndown prediction,
reports, velocity, deactivation, email notifications, accessibility checks and database migrations.

## 3. Manual test results

Cases are from `TEST_PLAN.md` section 5. Result is Pass, Fail or Blocked.
Run locally on the release candidate with the showcase data; T27, T31 and T32 on the live site.

| ID | Pri | Area | Result | Tester | Date | Bug ticket (if failed) | Notes |
|---|---|---|---|---|---|---|---|
| T01 | M | Login | Pass | Taher | 19/10/2026 | | |
| T02 | M | Login | Pass | Taher | 19/10/2026 | | |
| T03 | M | Lockout | Pass | Taher | 19/10/2026 | | |
| T04 | M | Invite | Pass | Taher | 19/10/2026 | | |
| T05 | M | Passwords | Pass | Taher | 19/10/2026 | | |
| T06 | S | Reset | Pass | Taher | 19/10/2026 | | |
| T07 | M | Permissions | Pass | Taher | 19/10/2026 | | |
| T08 | M | Permissions | Pass | Taher | 19/10/2026 | | |
| T09 | M | Board | Pass | Taher | 19/10/2026 | | |
| T10 | M | Task | Pass | Taher | 19/10/2026 | | |
| T11 | M | Task | Pass | Taher | 19/10/2026 | | |
| T12 | M | Task | Pass | Taher | 19/10/2026 | | |
| T13 | M | Sprint | Pass | Taher | 19/10/2026 | | |
| T14 | M | Sprint | Pass | Taher | 19/10/2026 | | |
| T15 | M | Stages | Pass | Taher | 19/10/2026 | | |
| T16 | M | Stages | Pass | Taher | 19/10/2026 | | |
| T17 | S | Drag and drop | Pass | Taher | 19/10/2026 | | |
| T18 | M | Time | Pass | Taher | 19/10/2026 | | |
| T19 | M | Time | Pass | Taher | 19/10/2026 | | |
| T20 | M | Charts | Pass | Taher | 19/10/2026 | | |
| T21 | M | Report | Pass | Taher | 19/10/2026 | | |
| T22 | S | Velocity | Pass | Taher | 19/10/2026 | | |
| T23 | M | Deactivate | Pass | Taher | 19/10/2026 | | |
| T24 | S | Deactivate | Pass | Taher | 19/10/2026 | | |
| T25 | S | Notifications | Pass | Taher | 19/10/2026 | | |
| T26 | M | Errors | Pass | Taher | 19/10/2026 | | |
| T27 | M | Health | Pass | Taher | 19/10/2026 | | |
| T28 | M | Accessibility | Pass | Taher | 19/10/2026 | | |
| T29 | S | Accessibility | Pass | Taher | 19/10/2026 | | |
| T30 | S | Responsive | Pass | Taher | 19/10/2026 | | |
| T31 | M | Persistence | Pass | Taher | 19/10/2026 | | |
| T32 | M | Security | Pass | Taher | 19/10/2026 | | |

Smoke test on the live site (`SMOKE_TEST.md`): 11 of 11 passed on 19/10/2026.
Accessibility checklist (`ACCESSIBILITY.md`): done by Taher on 19/10/2026.

## 4. Defect log (Sprint 3)

| Ticket | Title | Severity | Found by | Status | Fixed in | Regression test |
|---|---|---|---|---|---|---|
| FS2101-335 | When two sprints are active, the board only shows the latest one | High | Taher (sprint planning) | Fixed | `feature/FS2101-335-sprint-switcher-and-drag-and-drop` | `tests/test_sprint_switcher.py` |
| FS2101-381 | Moving a card reloads the board and jumps back to the top of the page | Medium | Taher (manual testing) | Fixed | `feature/FS2101-376-381-story-label-and-keep-scroll`, `feature/FS2101-381-move-cards-without-reload` | `tests/test_keep_scroll.py` |
| FS2101-299 | Running the tests sends real emails when `.env` has the Gmail settings | Medium | Taher (bounced emails) | Fixed | `feature/FS2101-296-325-cd-readme-and-screenshots` | `tests/test_no_real_email.py` |
| FS2101-296 | The deploy job fails on the Monash shell runner (`apk` not found) | Medium | Taher (first CD run) | Fixed | `feature/FS2101-296-fix-deploy-runner` | The deploy job itself (green on `main`) |
| FS2101-299 | Typing text in Expected hours on a new task caused a server error | Medium | Automated route tests | Fixed | `validators.parse_estimate` used on create and edit | `tests/test_security_regression.py` |
| FS2101-299 | A very large number in a URL (for example `/boards/99999999999999999999`) caused a server error | Low | Automated route tests | Fixed | Shows the normal 404 page | `tests/test_security_regression.py` |

## 5. Known issues going into release

No open defects. Known limits the client has been told about:

| Area | Limit | Workaround |
|---|---|---|
| Hosting | The free PythonAnywhere plan stops the site unless it is renewed, and deploys go through the PythonAnywhere API (risk R14) | Renew the run period before the demo; if a deploy fails, re-run it with `DEPLOY_ALL=1` or upload the zip as in `DEPLOYMENT.md` |
| Sprint page | Moving a card on the sprint page (with the charts) still reloads the page so the charts redraw; it keeps the scroll position | Move cards on the board page, which updates without a reload |

## 6. Conclusion

Release recommendation: **Go**. Reason: every quality target in section 1 is met (96.6% coverage, all
902 automated tests pass, no critical, high, medium or low defects open), all Sprint 3 defects are fixed
with a regression test, and the manual must-pass cases passed on the release candidate and the live site.

Prepared by Taher Yusufali Gadawala (Scrum Master); accepted by Chester Ng (Project Manager) at the Sprint Review.