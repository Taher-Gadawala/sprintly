# Sprintly

Flask + SQLite scrum board (FIT2101, Team KODIT).

## Run it
```
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\\Scripts\\activate
pip install -r requirements-dev.txt
cp .env.example .env                                    # then set SECRET_KEY
python app.py
```

## Test it
```
pytest
```
Every test uses its own temporary database, so it never touches `instance/scrumboard.db`.

## Team workflow (FIT2101 git policy)

- Branches: `main` (releases) <- `dev` (integration) <- `feature/FS2101-<number>-<short-name>`.
- Never commit to `main` or `dev` directly. Open a merge request from your feature branch into `dev`.
- Every commit message is `type: what changed (FS2101-<number>)`, where type is one of
  `feat`, `fix`, `refactor`, `test`, `docs`, `style`, `chore`.
- A merge request needs a review (the Testing Manager or another developer) and a green `pytest` run.
- Before you push: `pytest`. Log time on the Jira ticket. Log every AI interaction in the AI Usage Log.
- Never commit `.env`, anything under `instance/`, or any `*.db` file (the `.gitignore` and
  `tests/test_repo_hygiene.py` protect you, but check `git status` anyway).

## Configuration

Copy `.env.example` to `.env`. Important settings: `SECRET_KEY`, `FLASK_DEBUG` (leave `0`), and the `SMTP_*`
values used to send invite emails. First admin: `flask --app app create-admin`. Demo data only: `python seed.py --demo`.
