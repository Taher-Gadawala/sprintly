# Sprintly technical guide

For developers who maintain or extend Sprintly. Setup and day-to-day running is in
`ADMIN_GUIDE.md`; hosting is in `DEPLOYMENT.md`; the hosting choice is in `HOSTING_DECISION.md`.

## 1. What it is

A server-rendered scrum board. Flask + Jinja templates + SQLite. No front-end framework and no ORM:
pages are HTML from the server, a little vanilla JavaScript adds drag and drop, charts and dialogs,
and every query is plain SQL with `?` placeholders.

| Layer | Choice | Why |
|---|---|---|
| Web | Flask (blueprints) | Small, one process, easy for a student team to read |
| Pages | Jinja2 templates | Auto-escaping on by default, so user text cannot become HTML |
| Data | SQLite (one file) | No database server to run or pay for. Fine for one team's board |
| Auth | Session cookie + `werkzeug` password hashes | No extra login library |
| Charts | Chart.js (`static/js/chart.umd.js`, vendored) | Works offline, no CDN to fail during a demo |
| Tests | pytest | Every test gets its own throw-away database |
| Prod server | gunicorn (`Procfile`, `wsgi.py`) | Standard WSGI server |

## 2. Folder map

```
sprintly_app/
  app.py            create_app(): config, blueprints, headers, /healthz, CLI commands
  wsgi.py           production entry point (gunicorn wsgi:app)
  database.py       connection, query()/execute(), history log, migration runner
  schema.sql        the ORIGINAL tables (Sprint 1). Never changed; changes go in migrations/
  migrations/       NNNN_name.py, one per schema change, run automatically on start
  auth.py           current_user(), decorators, EVERY permission rule (can_edit_task, ...)
  csrf.py           CSRF token + the before_request check
  errors.py         404/403/400/500 pages, rotating log file
  passwords.py      password rules (length, upper, lower, number, special)
  lockout.py        login lockout (5 failures in 15 min locks for 15 min), stored in the DB
  invites.py        one-time invite links (48 h, only the hash is stored)
  resets.py         one-time password reset links (hashed, single use)
  mailer.py         SMTP sending, prints the email when FLASK_DEBUG=1
  notifications.py  the three email notifications and the per-user switch
  accounts.py       deactivate / reactivate people and what that cleans up
  sprint_members.py a sprint's members are derived from its tasks (sync())
  reports.py        sprint report data, stage labels
  prediction.py     statistical burndown prediction
  velocity.py       planned vs finished hours for the last 6 sprints
  stats.py, timeutil.py, task_types.py, validators.py   small helpers
  blueprints/       one file per area (routes only, no SQL-heavy logic if avoidable)
  templates/        Jinja pages; files starting with _ are partials
  static/           css/style.css and js/*.js
  tests/            pytest suite (see section 8)
  docs/             all guides
```

Blueprints: `auth_routes` (login, logout, invite, reset, profile), `dashboard`, `groups`, `boards`
(board page, velocity JSON), `tasks` (create, edit, move, delete, log time), `sprints` (plan, start,
complete), `team` (people), `task_views` (task detail, my tasks), plus `reports` (sprint report).

## 3. Data model

```
groups_ 1──* boards 1──* sprints 1──* tasks *──1 users
   │                         │             └──* time_logs
   └──* group_managers *──1 users          sprints *──* users  (sprint_members)
history_log: one row for every create / update / delete / start / complete
```

| Table | Notes |
|---|---|
| `users` | `role` is `admin`, `manager` or `member`. `status` is `pending` (invited, no password yet), `active`, or `deactivated`. Also: hashed invite token, `deactivated_at`, `email_notifications` (1 = on) |
| `groups_` | The trailing underscore avoids the SQL word `GROUP` |
| `group_managers` | Which managers oversee which groups |
| `boards` | Belong to a group. Each has a short tag used in task tags |
| `sprints` | `status` is `planning`, `active` or `completed`; has a Scrum Master and planned hours |
| `sprint_members` | Derived from the sprint's tasks by `sprint_members.sync()`. Do not edit by hand |
| `tasks` | `stage`: `todo`, `in_progress`, `in_review`, `completed`; `task_type`: `bug`, `task`, `feature` or `us` (`task_types.py`); `deleted_at` is a soft delete |
| `time_logs` | Hours a person logged on a task |
| `sprint_carryover` | Which tasks were unfinished when a sprint closed, and their stage at that time |
| `board_permissions` | Extra per-board edit rights |
| `login_attempts`, `password_resets`, `password_reset_requests` | Lockout and reset state |
| `schema_migrations` | Names of migrations already applied |
| `history_log` | Audit trail shown on the group history page |

## 4. Request lifecycle

1. **Proxy** (production only): `ProxyFix` trusts `X-Forwarded-*` so generated links use `https`.
2. **`check_csrf`** (`csrf.py`, `before_request`): every POST needs the session token as a hidden
   `csrf_token` field or an `X-CSRF-Token` header. `static/js/csrf.js` adds the field to every form on submit;
   code that calls `fetch` (drag and drop) sends the header from the `csrf-token` meta tag in `base.html`.
   Templates never handle the token themselves. Failure returns the 400 page.
3. **The view**: decorators `login_required` / `roles_required` first, then the object lookups
   (`get_board_or_404`, `get_task_or_404`, ...) which also check the person may see that group, then
   the specific rule (`can_edit_task`, `can_run_sprint`, ...).
4. **Template**: autoescaped. `inject_globals` supplies `current_user`, `nav`, `today`.
5. **`security_headers`** (`after_request`): `nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`,
   plus HSTS in production.
6. **Errors** (`errors.py`): 400/403/404/500 render `error.html`; unexpected exceptions are written
   to `logs/sprintly.log` with the user id and path, and the person sees a generic message.
   An absurdly large id in a URL is a 404, not a 500.

### Permission rules

All of them live in `auth.py`. Templates call the same functions (`can_edit_task` etc. are Jinja
globals), so a button is never shown that the route would refuse.

- **admin**: everything.
- **manager**: groups listed in `group_managers`.
- **member**: their own group only. Can edit or delete tasks they created, or any task in a sprint
  they are Scrum Master of (`can_edit_task`). A manager can override this per person per board
  (`board_permissions`). Only the assignee (or a manager) can move a task between stages
  (`can_change_status`). Only that sprint's Scrum Master or a manager can plan, start or complete it
  (`can_run_sprint`).
- A board, sprint or task in a group the person cannot see returns **403**; one that does not exist returns **404**.

## 5. Security measures

| Risk | Control | Where |
|---|---|---|
| Weak passwords | 10 to 128 characters, upper, lower, number, special | `passwords.py` |
| Password storage | salted hash from `werkzeug.security.generate_password_hash` | `auth_routes.py`, `app.py` |
| Brute force | 5 failures in 15 minutes locks the account for 15 minutes, kept in the DB so a restart does not reset it | `lockout.py` |
| CSRF | Session token on every POST | `csrf.py` |
| XSS | Jinja autoescape; JavaScript writes with `textContent` | templates, `static/js` |
| SQL injection | Parameterised queries only | everywhere |
| Session theft | `HttpOnly`, `SameSite=Lax`, `Secure` in production | `app.py` |
| Clickjacking / sniffing | `X-Frame-Options`, `nosniff` | `app.py` |
| Guessable secrets | Production refuses to start with a missing, default or short `SECRET_KEY` | `app.py` |
| Stolen links | Invite and reset tokens stored as hashes, expire, single use | `invites.py`, `resets.py` |
| Forged form fields | Assignee, stage and ids are validated on the server | `tasks.py`, `validators.py` |
| Leaving a person's access open | Deactivation logs them out on their next request | `auth.current_user()` |

## 6. Configuration

All through environment variables. A local `.env` is read if `python-dotenv` is installed.

| Variable | Meaning |
|---|---|
| `SPRINTLY_ENV` | `production` turns on strict mode (Secure cookie, HSTS, key checks) |
| `SECRET_KEY` | Required in production, 32 or more characters |
| `SPRINTLY_DB` | Path of the SQLite file (default `instance/scrumboard.db`) |
| `SPRINTLY_LOG_DIR` | Where `sprintly.log` goes (default next to the database) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM` | Outgoing email. Without `SMTP_HOST` nothing is sent |
| `FLASK_DEBUG` | `1` on a laptop only. Production refuses to start with it on |

## 7. How to add a feature (follow this order)

Example: "add a due-date reminder column".

1. **Branch** from the latest `dev`: `feature/FS2101-<n>-<short-name>`.
2. **Migration** (if the database changes): copy the newest file in `migrations/`, take the next
   number, write `upgrade(conn)`. Make it safe to run twice (check `PRAGMA table_info` first).
   Never edit a migration that is already merged.
3. **Logic** in a small module (like `velocity.py`) so it can be tested without HTTP.
4. **Route** in the right blueprint. Use the existing decorators and `get_*_or_404` helpers. Write a
   `log_history(...)` call for anything that creates, changes or deletes data.
5. **Template** in `templates/`. Wrap every input in a `<label>`, keep heading levels in order,
   and use only the colour variables in `style.css` (the contrast test fails on weak colours).
6. **Tests** in `tests/test_<feature>.py` using the fixtures below.
7. **Route matrix**: add the new route to `ROUTES` in `tests/route_matrix.py` with the roles that
   may use it. `test_route_inventory.py` fails if a route is missing, on purpose.
8. **Docs**: user-visible change goes in `USER_GUIDE.md`; a new setting goes in `ADMIN_GUIDE.md`.
9. Run the whole suite, push, open a merge request into `dev`, ask a teammate to review.

## 8. Testing

Run from `sprintly_app/`:

```
pip install -r requirements-dev.txt
pytest                    # whole suite, around 3 minutes (the role matrix is the slow part)
pytest tests/test_velocity.py -x      # one file, stop at first failure
pip install pytest-cov && pytest --cov=. --cov-report=term-missing    # coverage
```

| Fixture (`tests/conftest.py`) | Gives you |
|---|---|
| `app` | A fresh app on its own temp database, CSRF off |
| `csrf_app` | Same with CSRF on, for the security tests |
| `world` | Ids for a demo group, board, admin, manager and members |
| `login(email)` | A test client already logged in (password in `PASSWORD`) |
| `make_sprint(status=...)`, `make_task(title, ...)` | Create rows quickly |

### The safety nets

- **`test_role_matrix.py`** runs every route as six kinds of visitor (anonymous, teammate, assignee,
  outsider, manager, admin) and checks the response against the table in `route_matrix.py`.
  A loosened permission function makes it fail.
- **`test_route_inventory.py`** fails when a route exists that is not in the table, proves GET
  requests never write to the database, and sends every POST without a CSRF token.
- **`test_security_regression.py`** cookies, headers, XSS, SQL injection, forged fields, junk input,
  source files not downloadable, no secrets in pages.
- **`test_accessibility.py`** parses every rendered page for labels, heading order, landmarks, alt text.
- **`test_contrast.py`** reads `style.css` and checks colour pairs meet 4.5:1.
- **`test_migrations.py`** applies migrations to an old-style database.
- **`test_repo_hygiene.py`** no secrets, databases or `.env` files tracked in git.

Manual checks that cannot be automated: `docs/SMOKE_TEST.md` (after each deploy) and
`docs/ACCESSIBILITY.md` (keyboard and screen-reader pass).

## 9. Continuous integration

`.gitlab-ci.yml` runs `pytest` on Python 3.12 for every merge request and on `dev` and `main`.
A red pipeline means do not merge.

## 10. Git workflow

- Branches: `feature/FS2101-<n>-<name>`. Nobody commits directly to `dev` or `main`.
- Commits: `type: what changed (FS2101-123)`, type is one of `feat fix refactor test docs style chore`.
- Merge requests go into `dev`, reviewed by someone other than the author, merged without squashing
  so every person's commits stay in the history.
- At the end of the sprint `dev` is merged into `main` and tagged `Sprint-03`.

## 11. Known limitations and ideas for later

- SQLite allows one writer at a time. Fine for one team; a second site would want PostgreSQL.
- Email is sent from a background thread inside the web process. A queue (Celery or RQ) would give
  retries and a record of failures.
- No two-factor login and no single sign-on.
- English only. Dates are shown in Kuala Lumpur time.
- Files cannot be attached to tasks.
- The sprint report is on screen only; PDF or CSV export is not built.
