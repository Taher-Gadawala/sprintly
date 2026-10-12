# Deployment guide (FS2101-325)

Target: PythonAnywhere, free account. Live address: **https://YOURUSERNAME.pythonanywhere.com** (replace after deploying).
The same app also runs anywhere with `gunicorn wsgi:app` (see the Procfile).

## Settings the live server needs (environment)
| Name | Value | Notes |
|---|---|---|
| `SPRINTLY_ENV` | `production` | turns on secure cookies, HSTS, required secret key, refuses debug |
| `SECRET_KEY` | 64 random hex characters | `python -c "import secrets; print(secrets.token_hex(32))"`. The app refuses to start with anything shorter than 32 characters or `change-me` |
| `SPRINTLY_DB` | `/home/YOURUSERNAME/sprintly-data/scrumboard.db` | **outside** the git folder so a `git pull` can never touch it |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM` | your mail account | optional; see step 8. Never commit these |
| `FLASK_DEBUG` | unset or `0` | `1` makes the app refuse to start in production |

## First deployment (about 30 minutes)
1. Create a PythonAnywhere account and open a **Bash console**.
2. Clone the repo: `git clone <your GitLab URL> sprintly` then `cd sprintly && git checkout main` (before the final merge use `dev`).
3. Make a virtualenv and install: `mkvirtualenv sprintly --python=python3.12` then `pip install -r sprintly_app/requirements-prod.txt`.
4. Make the data folder: `mkdir -p ~/sprintly-data`.
5. **Web** tab, then **Add a new web app**, then **Manual configuration**, same Python version. Set **Virtualenv** to `sprintly`.
6. Click the **WSGI configuration file** link and replace everything with:
   ```python
   import os, sys
   os.environ["SPRINTLY_ENV"] = "production"
   os.environ["SECRET_KEY"] = "PASTE-YOUR-64-HEX-CHARACTERS"
   os.environ["SPRINTLY_DB"] = "/home/YOURUSERNAME/sprintly-data/scrumboard.db"
   # os.environ["SMTP_HOST"] = "..."   (see step 8)
   path = "/home/YOURUSERNAME/sprintly/sprintly_app"
   if path not in sys.path:
       sys.path.insert(0, path)
   from wsgi import application
   ```
   This file lives only on PythonAnywhere. It is never committed.
7. Create the first admin in the console (typed, never saved in a file):
   ```
   cd ~/sprintly/sprintly_app
   SPRINTLY_ENV=production SECRET_KEY=$(python -c "import secrets;print(secrets.token_hex(32))") \
   SPRINTLY_DB=~/sprintly-data/scrumboard.db flask --app app create-admin
   ```
   Press **Reload** on the Web tab.
8. **Email check.** In the console: `python -c "import smtplib; s=smtplib.SMTP('smtp.gmail.com',587,timeout=10); print(s.starttls())"`.
   If it prints `(220, ...)` email can work: add the `SMTP_*` lines to the WSGI file. If it hangs or says "unreachable", the free account blocks it: invites and password resets will report "could not be sent". Tell the team; do not retry for hours.
9. Run the smoke test (docs/SMOKE_TEST.md) on the live address.

## Updating the live site
```
cd ~/sprintly && git pull origin main      # or dev before the final merge
pip install -r sprintly_app/requirements-prod.txt
```
Then **Reload** on the Web tab. New database upgrades run by themselves on start.

## Demo data (optional, demo site only)
`cd ~/sprintly/sprintly_app && SPRINTLY_DB=~/sprintly-data/scrumboard.db python seed.py --demo`
creates accounts with the public password `password123`. Delete or change them after the demo.

## Backup
`cp ~/sprintly-data/scrumboard.db ~/sprintly-data/backup-$(date +%F).db` before every update.

## If it breaks
Web tab, **Error log** link: the Python traceback is there. Common causes: wrong path in the WSGI file, `SECRET_KEY` too short, forgot to Reload.
