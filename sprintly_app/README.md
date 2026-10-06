# Sprintly (the app)

The Flask + SQLite scrum board for FIT2101 Team KODIT. The team, the Git workflow and the documents are described in the README one folder up (the repository README).

## Run it

```bash
python -m venv .venv
source .venv/Scripts/activate        # Mac/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env                 # then fill in the values (see Configuration)
python app.py
```

Open http://127.0.0.1:5000

## Test it

```bash
python -m pytest
```

Every test uses its own temporary database, so tests never touch `instance/scrumboard.db`.

## Configuration

`.env` is git-ignored and must never be committed. Important settings: `SECRET_KEY`, `FLASK_DEBUG` (leave `0`), and the `SMTP_*` values used to send invite emails set `FLASK_DEBUG=1` on your own computer to also print invite links in the terminal.

## Useful commands

- Demo data (local use only): `python seed.py --demo`
- First real admin: `flask --app app create-admin`
- Reset the local database: `rm instance/scrumboard.db`