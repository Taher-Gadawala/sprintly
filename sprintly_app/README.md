# Sprintly — Scrum board prototype

A working prototype built with Flask + SQLite (no external database server
needed). Groups with private boards, role-based permissions and
interfaces, a single-page Trello-style scrumboard (backlog → sprint
planning → in progress → completed, all as columns on one page), time
logging, and auto-generated burndown/effort charts with a live trend
projection.

## 1. First-time setup

Open this folder in VSCode, then in the terminal (`` Ctrl+` ``):

```
python -m venv venv
```

Activate it:
- Windows (PowerShell): `venv\Scripts\activate`
- Windows (cmd): `venv\Scripts\activate.bat`
- Mac/Linux: `source venv/bin/activate`

Install dependencies:

```
pip install -r requirements.txt
```

Create the database with some demo data to click around:

```
python seed.py
```

This creates:
| Role    | Email              | Password    |
|---------|--------------------|-------------|
| Admin   | admin@demo.com     | password123 |
| Manager | manager@demo.com   | password123 |
| Member  | member1@demo.com   | password123 |
| Member  | member2@demo.com   | password123 |
| Member  | member3@demo.com   | password123 |

All in one demo group ("Product Team") with one board ("Website Relaunch")
and four backlog tasks already loaded.

## 2. Run it (every time)

```
python app.py
```

Then open **http://127.0.0.1:5000** in your browser. Stop the server with `Ctrl+C`.

## 3. There's no public sign-up

Since this is an internal company tool, there's no self-registration page.
The first admin account is created by `seed.py` (or, for a real
deployment, a one-off database insert) — after that, every other account
is added from inside the app:

- **Admins** can add anyone (admin, manager, or member) from the **Team**
  page, and assign managers to the groups they'll oversee.
- **Managers** can add members to groups they manage, from the same page.
- **Members** don't see the Team page at all.

New accounts get a temporary password set by whoever added them; there's
no forced reset flow yet, so pass it along out-of-band.

## 4. See the role-based interfaces

Log in as each demo account to see how the interface actually changes,
not just which buttons are hidden:

- **admin@demo.com** — sidebar shows every group, dashboard shows
  workspace-wide stats, can create groups and add any role from Team.
- **manager@demo.com** — sidebar shows only the groups they manage, same
  stats dashboard scoped to those groups, can delete boards, view the
  history log, and add members to their own groups from Team.
- **member1@demo.com** — no group browser, no Team page. Logging in
  lands straight on **My Tasks**, a personal view of everything assigned
  to them across active sprints and the backlog.

## 5. The board is task columns; the sprint page is the report

Opening a board shows task management as columns, left to right, the way
Trello lays out lists:

1. **Product backlog** — always visible.
2. **Sprint planning** — appears once a sprint is being planned; pull
   tasks in from the backlog or send them back with one click. If no
   sprint is being planned, a **+ Plan a sprint** column sits here instead.
3. **In progress / Completed** — appear once that sprint is started.

The board deliberately stays chart-free — it's for moving cards around,
not for reading reports. Once a sprint is active, a slim summary bar
below the columns shows quick numbers (% complete, hours logged, target
date) with a **View burndown & forecast →** link. Click that (or any
sprint tile under "Other sprints") to open the sprint's own page, which
is where the burndown chart, effort chart, and forecast live full-size.

Try it: as manager, click **+ Plan a sprint**, add an end date and pull a
task in, then **Start sprint**. The board swaps the planning column for
the two live columns and the summary bar appears. Click **View burndown
& forecast** to see the actual chart — notice the forecast line is there
from the very first moment, tracking the planned pace until real
progress data comes in, then bending to reflect actual velocity.

A board only ever features its *most recent* planning sprint and *most
recent* active sprint as columns. If you plan a second sprint while one's
still running (or keep an old one open longer than usual), the extra one
doesn't get lost — it shows up under **Other sprints** below the board
with its own full page, same as any completed sprint you want to look
back at.

## Where to edit things

A few common changes and exactly where they live:

| Want to change... | Edit... |
|---|---|
| A popup/modal's fields (edit task, plan a sprint, add teammate, etc.) | The relevant `templates/*.html` file — search for `modal-backdrop` to find each one. The wrapping markup is boilerplate; the `<form>` inside it is what to edit. |
| The modal's look (size, backdrop, close button) | `.modal-backdrop` / `.modal-box` / `.modal-close` in `static/css/style.css` — one shared style for every popup in the app. |
| What appears on the board page vs. the sprint page | `templates/board.html` (columns + summary bar) vs. `templates/sprint_active.html` (the full report). `blueprints/boards.py`'s `_current_sprint_context()` supplies the board page's data; `blueprints/sprints.py`'s `view_sprint()` supplies the sprint page's data. |
| Where an action redirects to afterward | Each route in `blueprints/tasks.py` / `blueprints/sprints.py` ends with a `redirect(...)`. Most now use `request.referrer` so the action returns you to whichever page you triggered it from. |
| Sprint details (name, scrum master, end date, product owner email) after closing the planning form | `blueprints/sprints.py`'s `edit_sprint()` route (only while a sprint's still in planning), triggered from the "Edit sprint details" modal in `templates/board.html` and `templates/sprint_planning.html`. |
| The forecast math | `stats.py` — `burndown_series()` builds the data points, `_predict()` is the regression (about 20 lines), with comments explaining the logic. Points are plotted by real timestamp (hours since sprint start), not by calendar day, so the chart is meaningful from the first log entry rather than needing several real days to pass. |
| The forecast's wording/labels | The `chart-note` and legend text in `templates/sprint_active.html`, plus the dataset `label`s in `static/js/charts.js`. |
| The "sprintly.com" link | `templates/base.html` (sidebar) and `templates/login.html` — both use the `.brand-url` class, styled in `static/css/style.css`. |
| Colors, fonts, spacing | CSS custom properties at the top of `static/css/style.css` (`:root { ... }`) — priority/stage colors, the orange theme, etc. |

## What's simplified vs. the full spec


- **The forecast** is a genuine, live-updating statistical projection
  (least-squares trend line, not a trained ML model) plotted by real
  timestamp rather than calendar day, so it's meaningful from the first
  logged hour — no need to wait for multiple real days to pass. With
  nothing logged yet it mirrors the ideal pace (the only honest guess
  before any evidence exists); once time is logged, it bends to reflect
  real velocity. It lives on the sprint's own page, not the board.
- **The "sprintly.com" link** in the sidebar and login page is branding
  text/a link, not an actual deployment — this app still runs locally at
  `127.0.0.1:5000`. If you want it live at a real custom domain, that's a
  separate hosting/DNS step, not a code change; happy to help with that
  when you're ready to deploy.
- **Product owner/client "invite by email"** stores the email as a contact
  field on the sprint. No email is actually sent (that needs a mail
  service like SendGrid/SES — happy to wire one in if you want to go
  further).
- **Task stage movement** uses a "Mark completed / Reopen" button rather
  than literal drag-and-drop, same for moving backlog tasks into a sprint.
  Real drag-and-drop is a natural next step if you want it.
- **History retention** is enforced by a manual "Purge deletions older
  than 1 month" button on the history page rather than an automatic
  background job (Flask's dev server doesn't run scheduled tasks; a real
  deployment would use something like `APScheduler` or a cron job).
- **One featured planning + one featured active sprint per board** at a
  time, as above — a deliberate simplification so the main board page
  stays readable instead of accumulating unlimited columns.
- Passwords are hashed properly, but there's no forced reset or email
  verification flow.

## Project structure

```
app.py                       Slim application factory; registers blueprints
auth.py                      Login/permission decorators, role checks,
                              fetch-and-authorize helpers, sidebar/dashboard
                              data (this is where role-based logic lives)
database.py                  SQLite connection + query helpers
stats.py                     Burndown/effort/prediction calculations
schema.sql                   Database tables
seed.py                      Demo data generator (creates the first admin)
blueprints/
  auth_routes.py             Login, logout (no self-registration)
  team.py                    Admin/manager-driven account creation
  dashboard.py               Admin/manager overview + employee "My Tasks"
  groups.py                  Group CRUD, history log
  boards.py                  Board CRUD + gathers the unified scrumboard data
  tasks.py                   Task CRUD, sprint assignment, time logging
  sprints.py                 Sprint lifecycle, chart JSON endpoints
templates/                   Jinja2 HTML templates
  board.html                 The unified scrumboard (main page of the app)
  sprint_planning.html /
  sprint_active.html         Standalone pages for non-featured/historical sprints
static/css/style.css         Orange theme, sidebar, scrumboard columns,
                              progress ring, color-coded priority/stage
static/js/charts.js          Chart.js rendering for burndown/effort
instance/scrumboard.db       SQLite database file (created on first run)
```

### Why the blueprint split

The original single `app.py` had ~30 routes and a lot of repeated
"look up this row, 404 if missing, 403 if not permitted" boilerplate.
Routes are grouped by resource (auth/team/groups/boards/tasks/sprints)
into separate files, and the repeated lookup-and-permission-check logic
is centralized in `auth.py` as `get_board_or_404()`, `get_sprint_or_404()`,
and `get_task_or_404()` — so each route gets a permitted, guaranteed-to-exist
row in one line instead of four.
