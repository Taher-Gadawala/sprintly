# Hosting decision (FS2101-322)

**Chosen host: PythonAnywhere (free "Beginner" account), manual Flask web app.**
Facts below were read from PythonAnywhere's help pages on 11 Oct 2026. Re-check them before you deploy.

## What Sprintly needs
| Need | Why |
|---|---|
| https address | login cookies are `Secure`; passwords must not travel in plain text |
| A disk that survives restarts | the database is one SQLite file |
| Python/Flask with no Docker | the team has no container experience and 4 days |
| Free | student project |

## Options compared
| Host | https | SQLite survives restarts? | Cost | Verdict |
|---|---|---|---|---|
| **PythonAnywhere free** | yes, `<username>.pythonanywhere.com` | **yes** (normal disk, 512 MiB) | $0 | **Chosen** |
| Render free web service | yes | **no**: the disk is wiped on every deploy/restart; a persistent disk is paid | $0 / paid disk | Rejected: users and tasks would vanish |
| Railway / Fly.io | yes | only with a paid/attached volume | paid | Rejected: cost and set-up time |
| University-hosted VM | depends | yes | $0 | Not available to us in time |

## Known limits of the free account (say these in the pitch if asked)
- **One web app, one worker.** Fine for a class demo, not for real load.
- **The app expires after 1 month** unless you press "Run until 1 month from today" on the Web tab. Put it in the calendar; do it on demo day.
- **Outgoing internet is whitelist-only.** Email (SMTP) may be blocked, so invite and reset emails may not send. Test this on day one (see DEPLOYMENT.md step 8). If it is blocked, the first admin and demo accounts are created from the console, and email features are shown with the terminal copy on a laptop.
- **CPU seconds are limited per day.** Do not run load tests against the live site.

## Why not leave it on a laptop?
The assignment says source code alone is not deployment. A public https address is the evidence.
