# Sprintly

A scrum board web app built by Team KODIT (6 students) for FIT2101 at Monash University Malaysia, Semester 2 2026.

Sprintly is a scrum board for software teams, built with Flask, Jinja and SQLite. It has boards with a backlog and sprint columns (To Do, In Progress, In Review, Completed), sprint planning, drag and drop, time logging, burndown and effort charts with a statistical prediction, a velocity chart, sprint reports, task types, role-based permissions, invitations, password reset and notifications by email.

**Live site:** https://sprintly.pythonanywhere.com

## My role

I was **Project Manager** in Sprint 1 and Sprint 2 and **Scrum Master** in Sprint 3, and one of the main developers. My work included:

- Task filtering on the sprint board
- The burndown and effort charts, including the completion prediction ([how it works](sprintly_app/docs/PREDICTION.md))
- The CI/CD pipeline: GitLab CI runs the tests on every merge request, and CD deploys `main` to PythonAnywhere
- Deploying the live site
- UI customisation
- Automated tests and bug reporting

## Team

| Role | Sprint 2 | Sprint 3 |
|---|---|---|
| Scrum Master | Hah Haw En | Taher Yusufali Gadawala |
| Deputy Scrum Master | Chester Ng | Hah Haw En |
| Project Manager | Taher Yusufali Gadawala | Chester Ng |
| Chief Software Testing Manager | Aung Myo Sett | Jonathan Che |
| Chief Backend Developer | Jonathan Che | Aung Myo Sett |
| Chief Frontend Developer | Naing Bhone Htet | Naing Bhone Htet |

## Run the app

The app is in the `sprintly_app` folder.

```bash
cd sprintly_app
python -m venv .venv
source .venv/Scripts/activate        # Mac/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env                 # then fill in the values (see Settings below)
python app.py
```

Open http://127.0.0.1:5000

- **Reset database:** inside the sprintly_app folder, run `rm instance/scrumboard.db` (this deletes all local data), then seed again with the next line.
- **Demo data:** `python seed.py --demo` creates demo accounts (admin@demo.com, manager@demo.com, member1@demo.com to member3@demo.com, all with the password `password123`). Use these on your own computer only.
- **First real admin:** `flask --app app create-admin`

## Settings (`sprintly_app/.env`)

Copy `.env.example` to `.env`. It is git-ignored and must never be committed.

- `SECRET_KEY`: a long random text.
- `FLASK_DEBUG`: leave at `0`. Set `1` on your own computer to ALSO print each invite email (and its link) in the terminal. It is still sent if the SMTP settings are filled in.
- `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM`: email settings used to send invite links (for example Gmail with an App Password).

## Run the tests

```bash
cd sprintly_app
python -m pytest
```

## Repository structure

- `sprintly_app/`: the application
  - `app.py`, `auth.py`, `database.py`, `stats.py`, `reports.py`: app setup, permissions, database and chart/report calculations
  - `blueprints/`: the page routes (boards, tasks, sprints, team, groups)
  - `templates/`, `static/`: pages, styles and scripts
  - `migrations/`: numbered database upgrades that run when the app starts
  - `tests/`: the automated tests
- `.gitlab-ci.yml`: CI runs the tests (with coverage) on every merge request and on `dev` and `main`; CD deploys `main` to the live site
- `deploy/pythonanywhere.sh`: the deployment script used by CD

## Git workflow

- Branches: `main` (stable) and `dev` (integration). Work happens on `feature/FS2101-<number>-<short-name>`.
- Nobody commits directly to `main` or `dev`. Every branch is merged into `dev` with a merge request that a different team member reviews.
- Commit messages look like `type: what changed (FS2101-123)`, where type is feat, fix, refactor, test, docs, style or chore.
- At the end of a sprint `dev` is merged into `main` and tagged (`Sprint-02`, `Sprint-03`).

## Documents

Guides in `sprintly_app/docs/`:

- [User guide](sprintly_app/docs/USER_GUIDE.md): using Sprintly as a member, manager or admin
- [Admin guide](sprintly_app/docs/ADMIN_GUIDE.md): installing, settings, email, backups and updates
- [Technical guide](sprintly_app/docs/TECH_GUIDE.md): how the code is organised
- [Deployment guide](sprintly_app/docs/DEPLOYMENT.md) and [hosting decision](sprintly_app/docs/HOSTING_DECISION.md)
- [Smoke test](sprintly_app/docs/SMOKE_TEST.md), [test plan](sprintly_app/docs/TEST_PLAN.md) and [test report](sprintly_app/docs/TEST_REPORT.md)
- [Accessibility](sprintly_app/docs/ACCESSIBILITY.md) and [burndown prediction](sprintly_app/docs/PREDICTION.md)

The project plan, risk register and AI usage log are in the team Google Drive folder. The product and sprint backlogs are in the Jira project FS2101.

## Notes

This repository is a copy of the team's university GitLab repository, shared as part of my portfolio with the team's agreement.