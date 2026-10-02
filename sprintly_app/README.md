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
