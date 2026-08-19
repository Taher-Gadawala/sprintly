# Sprintly — Scrum board prototype

A working prototype built with Flask + SQLite (no external database server
needed). Covers the backlog items you listed: groups with private boards,
role-based permissions, tagged boards, priority sorting, sprints with
planning/active/completed states, time logging, and auto-generated
burndown/effort charts with a simple trend projection.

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

## 3. Try the core flow

1. Log in as **manager@demo.com** → open the group → open the board.
2. Create a sprint, set an end date, add team members and a scrum master.
3. From the board's backlog, add a couple of tasks into the sprint (must be
   in "planning" status).
4. Click **Start sprint** — this locks in the planned hours and switches to
   the active kanban view (In progress / Completed).
5. Log some time against a task, drag it to Completed (button, not literal
   drag-and-drop in this prototype), and watch the burndown/effort charts
   update.
6. Click **Complete sprint** when done.
7. Log in as **admin@demo.com** to see cross-group visibility, or as
   **member1@demo.com** to see the restricted view (their group only, no
   delete permissions).

## What's simplified vs. the full spec

- **"AI prediction"** is a genuine but simple linear-regression trend line
  fit to actual sprint progress — not a trained ML model. It needs at
  least 2 days of logged time before it draws anything.
- **Product owner/client "invite by email"** stores the email as a contact
  field on the sprint. No email is actually sent (that needs a mail
  service like SendGrid/SES — happy to wire one in if you want to go
  further).
- **Task stage movement** uses a "Mark completed / Reopen" button rather
  than literal drag-and-drop. Real drag-and-drop is a natural next step
  if you want it.
- **History retention** is enforced by a manual "Purge deletions older
  than 1 month" button on the history page rather than an automatic
  background job (Flask's dev server doesn't run scheduled tasks; a real
  deployment would use something like `APScheduler` or a cron job).
- Passwords are hashed properly, but there's no email verification or
  password reset flow.

## Project structure

```
app.py                    Routes (auth, groups, boards, tasks, sprints)
stats.py                  Burndown/effort/prediction calculations
database.py               SQLite connection + query helpers
auth.py                   Login/permission decorators and role checks
schema.sql                Database tables
seed.py                   Demo data generator
templates/                Jinja2 HTML templates
static/css/style.css      Orange theme, color-coded priority/stage badges
static/js/charts.js       Chart.js rendering for burndown/effort
instance/scrumboard.db    SQLite database file (created on first run)
```
