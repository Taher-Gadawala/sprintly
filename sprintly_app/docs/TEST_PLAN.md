# Sprintly test plan

Owner: Chief Software Testing Manager. Reviewed at the start of Sprint 3.

## 1. Purpose and scope

Show that Sprint 3 is safe to release: the main journeys work, the non-functional requirements
(security, accessibility, reliability, usability) hold, and every defect found is recorded and
tracked. In scope: everything in the live product. Out of scope: load testing beyond one team,
browsers other than the ones listed below, and mobile apps.

## 2. Test levels

| Level | How | Where | When |
|---|---|---|---|
| Unit and route tests | pytest, automatic | `sprintly_app/tests/` | Every commit, and in CI on every merge request |
| Security regression | pytest (cookies, headers, XSS, SQL injection, CSRF, forged fields, junk input) | `test_security_regression.py`, `test_route_inventory.py` | Every merge request |
| Role matrix | pytest, every route as 6 kinds of visitor | `test_role_matrix.py` | Every merge request |
| Accessibility (automatic) | pytest HTML audit and CSS contrast check | `test_accessibility.py`, `test_contrast.py` | Every merge request |
| Accessibility (manual) | Keyboard and screen reader checklist | `ACCESSIBILITY.md` | Once before the demo |
| Manual system test | The cases in section 5 on the live site | this file | Once on the release candidate, again after any fix |
| Smoke test | 11 checks on the live site | `SMOKE_TEST.md` | After every deploy |
| Client acceptance | Product Owner walks the sprint's user stories | Sprint review | End of sprint |

## 3. Quality targets (agreed by the team)

| Metric | Target | How it is measured |
|---|---|---|
| Statement coverage of the application code | 90% or more | `pytest --cov=.` (tests folder excluded) |
| Open critical defects at release | 0 | Jira, type `Bug`, priority Highest |
| Open high defects at release | 0 | Jira, type `Bug`, priority High |
| Open medium or low defects at release | 5 or fewer, each with a ticket and a workaround | Jira |
| Automated tests passing | 100% | `pytest`, and the CI pipeline green on `dev` and `main` |
| Manual cases passing | 100% of cases marked **Must**; 90% of the rest | section 5 |

Severity scale: **Critical** = data loss, security hole, or the site cannot be used. **High** = a main
journey is blocked and there is no workaround. **Medium** = a feature misbehaves but there is a
workaround. **Low** = cosmetic or wording.

## 4. Environment and data

- Browsers: latest Chrome and Firefox on a laptop; Chrome on a phone for the responsive cases.
- Live site: the address in `DEPLOYMENT.md`. Do NOT run `seed.py --demo` there (it uses a publicly known password).
- Accounts: create these through the Team page so invites and roles are real: one admin, one manager,
  two members in the same group, one member in a different group.
- Local dry run: `python seed.py --demo` on a laptop gives `admin@demo.com`, `manager@demo.com`,
  `member1@demo.com` ... `member3@demo.com`, password `password123`.

## 5. Manual test cases

Priority: **M** = must pass for release, **S** = should pass.

| ID | Pri | Area | Steps | Expected |
|---|---|---|---|---|
| T01 | M | Login | Log in as a member with the right password | Lands on Overview |
| T02 | M | Login | Log in with a wrong password | Clear error, no stack trace |
| T03 | M | Lockout | Enter a wrong password 5 times for one email, then the right one | Account locked; message says to wait; the right password is refused until the lock ends |
| T04 | M | Invite | Manager adds a teammate on the Team page | Invite email arrives (or a clear "could not be sent"); link sets a password once; second use of the link is refused |
| T05 | M | Passwords | Choose `password` as a new password | Refused with the rules shown; strength bar visible while typing |
| T06 | S | Reset | Use **Forgot your password?** with a real and a made-up email | Same message for both; the real one receives a link that works once |
| T07 | M | Permissions | Member opens another group's board URL | 403 page, no data shown |
| T08 | M | Permissions | Member tries the Team page | 403 page |
| T09 | M | Board | Manager creates a board, adds a task of each type (Bug, Task, Feature, Story) | All four appear with the right pill; the Type filter finds each |
| T10 | M | Task | Create a task with 0 hours, 999 hours, 1000 hours, and text in the hours box | 0 and 999 save; 1000 and text are refused with a message |
| T11 | M | Task | Create a task with a delivery date in the past | Refused with a message |
| T12 | M | Task | Edit and delete a task you created; try on a task someone else created | Own task works; the other is refused for a plain member |
| T13 | M | Sprint | Plan a sprint with a Scrum Master, 3 tasks and an end date; start it | Starts; members get an email; sprint tab shows Active |
| T14 | M | Sprint | Try to start a sprint with no tasks | Refused with a message |
| T15 | M | Stages | As the assignee press Start, Send to review, Mark completed | Card moves through the columns each time |
| T16 | M | Stages | As a non-assignee try to move the card | Refused |
| T17 | S | Drag and drop | Drag a card one column forward, then try to skip a column | One step works; the skip jumps back with a message |
| T18 | M | Time | Log 2.5 hours on your task; edit it; delete it | Totals on the board and charts change each time |
| T19 | M | Time | Log 0 and 25 hours | Both refused |
| T20 | M | Charts | Open Burndown & forecast on a sprint with at least 3 days of data | Ideal, remaining and forecast lines drawn; a sentence says On track, At risk or Too early to predict (with fewer than 3 days of data it must say Too early) |
| T21 | M | Report | Complete the sprint, sending unfinished tasks to the backlog | Report shows tasks by stage and type; unfinished tasks are listed with where they went |
| T22 | S | Velocity | Open a board with at least one completed sprint | Bars for planned and finished; table button shows the same numbers |
| T23 | M | Deactivate | Manager deactivates a member with open tasks | Confirm box shows the task count; member is logged out on the next click; cannot log in; tasks are unassigned |
| T24 | S | Deactivate | Reactivate that member | Can log in again; old tasks stay unassigned |
| T25 | S | Notifications | Switch email notifications off on the Profile page, then get a task assigned | No email arrives; switching back on restores it |
| T26 | M | Errors | While logged in, open `/does-not-exist` and `/boards/99999999999999999999` | Friendly 404 page both times |
| T27 | M | Health | Open `/healthz` | `{"status":"ok"}` |
| T28 | M | Accessibility | Use only the keyboard: Tab to the skip link and press Enter; open and close a dialog with Esc | Focus goes to the main content; dialog traps Tab and Esc returns focus to its button |
| T29 | S | Accessibility | Zoom the browser to 200% on the board and the sprint page | Nothing overlaps or is cut off; no sideways scrolling on the main content |
| T30 | S | Responsive | Open the board on a phone | Columns stack; every button is reachable |
| T31 | M | Persistence | Restart or reload the web app from the host dashboard | Data created earlier is still there |
| T32 | M | Security | Open the site over `http://` | Redirects to https or refuses |

## 6. Defect handling

1. Anyone who finds a defect creates a Jira ticket of type **Bug** with the title `Bug: <what is wrong>`.
2. The ticket has: steps to reproduce, expected result, actual result, severity from section 3,
   browser, and a screenshot if useful.
3. The Project Manager sets priority and assigns it. Critical and High are fixed before any new feature.
4. The fix goes on a branch `feature/FS2101-<bug number>-...` with a test that fails without the fix.
5. The Chief Software Testing Manager re-runs the case that found it and closes the ticket.

## 7. Entry and exit criteria

**Start testing the release candidate when:** all Sprint 3 branches are merged to `dev`, the CI pipeline
on `dev` is green, and the site is deployed from `dev`.

**Release (merge `dev` to `main`, tag `Sprint-03`) when:** every target in section 3 is met, all **M**
cases pass, `SMOKE_TEST.md` is ticked on the live site, and `TEST_REPORT.md` is filled in.
