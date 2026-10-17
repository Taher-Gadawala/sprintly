# Sprintly setup and administration guide

For the person who installs, runs and looks after Sprintly. The first deployment, step by step, is in `DEPLOYMENT.md`; why we chose that host is in `HOSTING_DECISION.md`; the checks after a deploy are in `SMOKE_TEST.md`. This guide covers everything around them.

## 1. What you need
* Python 3.11 or newer (tested on 3.12 and 3.13), `pip`, `git`.
* Nothing else. The database is one SQLite file, so there is no database server to install.
* To send emails: a mail account with SMTP (Gmail app password, Mailtrap, your company relay).

## 2. Run it on your own computer
```
git clone <repo URL> sprintly && cd sprintly/sprintly_app
python -m venv .venv
source .venv/bin/activate              # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                   # Windows: copy .env.example .env
```
Edit `.env`: set `SECRET_KEY` to a long random value (`python -c "import secrets; print(secrets.token_hex(32))"`). Then:
```
flask --app app create-admin           # asks for name, email, password
python app.py                          # http://127.0.0.1:5000
```
Just want something to click around in? `python seed.py --demo` adds demo accounts with the public password `password123`. **Never run it on a real server.**

The database is created on first start at `instance/scrumboard.db`. It is ignored by git. Never commit it, `.env`, or anything in `instance/`.

## 3. Settings
All settings are environment variables (in `.env` on your laptop, in the host's settings or WSGI file on a server).

| Name | Meaning | Default |
|------|---------|---------|
| `SPRINTLY_ENV` | `production` turns on the live-site safety rules below. Anything else is development | development |
| `SECRET_KEY` | Signs login cookies. In production it must be 32+ characters and not `change-me`, or the app refuses to start | random per start (everyone is logged out on every restart) |
| `SPRINTLY_DB` | Full path of the database file. Keep it **outside** the git folder | `instance/scrumboard.db` |
| `SPRINTLY_LOG_DIR` | Folder for the log file | a `logs` folder next to the database |
| `FLASK_DEBUG` | `1` only on your own laptop. Production refuses to start with it on | `0` |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM` | Outgoing email | none (port 587) |

**Production mode** adds: login cookies only travel over https, `Strict-Transport-Security` header, and the app trusts the host's proxy for the real address and scheme.
Always sent: `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`.

## 4. Email
Sprintly sends: invites, password-reset links, and the notifications described in `USER_GUIDE.md`.

* Set the five `SMTP_*` / `MAIL_FROM` values and restart.
* **Test it:** add a teammate with your own second address. The invite should arrive within a minute.
* On your laptop with `FLASK_DEBUG=1`, every email is also printed in the terminal, so you can copy an invite link even with no mail server.
* If mail is down or not set up, nothing breaks: the page still works, the problem is written to the log, and the Team page says the invite could not be sent so you can press **Resend invite** later.
* **PythonAnywhere free accounts can only reach a short list of mail servers** (Gmail's is on it). If yours is not reachable, say so in your pitch as a known limit and use the printed-link route for the demo. See `DEPLOYMENT.md`.
* Notification emails are sent in the background, so a slow mail server never slows a page.

## 5. People
* **First admin:** `flask --app app create-admin`. Passwords are typed, never stored in a file.
* **Everyone else:** an admin or manager adds them on the **Team** page. They choose their own password from the invite link (valid 48 hours).
* **Someone leaves:** **Deactivate** them on the Team page. They are logged out on their next click, their open tasks become unassigned, their finished work and history stay. **Reactivate** reverses it.
* **Someone forgot their password:** they use **Forgot your password?** on the login page. It needs working email.
* **Emergency: the only admin is locked out and email does not work.** On the server, in `sprintly_app`, with the same environment settings as the live app:
  ```
  python - <<'PY'
  import getpass
  from werkzeug.security import generate_password_hash
  import database as db, passwords
  email = input("Admin email: ").strip().lower()
  new = getpass.getpass("New password: ")
  problem = passwords.error_message(new, email, "")
  if problem:
      raise SystemExit(problem)
  db.execute("UPDATE users SET password_hash=?, status='active' WHERE lower(email)=?", (generate_password_hash(new), email))
  db.execute("DELETE FROM login_attempts WHERE email=?", (email,))
  print("Done.")
  PY
  ```
  This also clears a login lock.

## 6. The database
* One file, `SPRINTLY_DB`. Changes to its shape are numbered files in `migrations/` that run by themselves when the app starts and are recorded in the `schema_migrations` table. You never run SQL to upgrade.
* **Back it up** before every update and at least daily on a live site. SQLite's own command is safe while the app runs:
  ```
  sqlite3 /path/to/scrumboard.db ".backup '/path/to/backups/scrumboard-$(date +%F).db'"
  ```
  No `sqlite3` command? Stop the app (or use the host's Reload after copying) and copy the file.
* **Restore:** stop the app, put the backup file at the `SPRINTLY_DB` path, start the app.
* **Keep backups out of git** (`*.db` is already ignored).

## 7. Updating the live site
Updates are deployed by GitLab CD when `main` changes: the `deploy` job backs up the database, uploads the changed files, reloads the app and checks `/healthz` (details and the one-time set-up are in `DEPLOYMENT.md`). After each deployment:
1. Check the `deploy` job is green on the pipeline page.
2. If the job log says a requirements file changed: `pip install -r sprintly_app/requirements-prod.txt` in a Bash console, then **Reload**.
3. Walk through `SMOKE_TEST.md`.
4. If something is wrong: restore the backup the job made (section 6) if the database shape changed, then put the previous release back by hand: `git archive --format=zip -o ../sprintly.zip <previous tag> sprintly_app`, upload and unzip it as in `DEPLOYMENT.md` step 2, and Reload.

## 8. Looking after it
* **Health check:** `GET /healthz` answers `ok` with status 200 when the app and database are fine. Point an uptime monitor at it.
* **Logs:** `sprintly.log` in the log folder (1 MB per file, 3 old files kept). Each line says time, level, what happened. Denied requests (403) and unexpected errors (500) are logged.
* **Finding a bug a user reports:** they quote the 8-character **reference** from the error page. Search the log for it: `grep ABCD1234 sprintly.log` shows the full error. Users never see the technical detail.
* **Time zone:** sprint dates and the charts use Kuala Lumpur time (UTC+8). Timestamps are stored in UTC.
* **Charts say "forecast too early"**: normal in the first 3 days of a sprint.
* **History log:** managers can purge deletion records older than a month. Nothing else is deleted automatically.

## 9. Security checklist for a release
- [ ] `SPRINTLY_ENV=production` and a 64-character `SECRET_KEY`
- [ ] Site is on https (the padlock) and cookies are marked Secure (browser dev tools → Application → Cookies)
- [ ] `FLASK_DEBUG` is not set
- [ ] No `.env`, database or `instance/` folder in git (`pytest tests/test_repo_hygiene.py`)
- [ ] The demo seed was never run on the server
- [ ] There are at least two active admins, so one lost password does not lock everyone out
- [ ] Backups are being taken and one has been restored once as a test
- [ ] `pytest` is green on the commit you deployed

## 10. If you are stuck
| Problem | Likely cause |
|---------|--------------|
| App refuses to start: "SECRET_KEY" | Production needs a key of 32+ characters that is not `change-me` |
| App refuses to start: "FLASK_DEBUG" | Unset `FLASK_DEBUG` on the server |
| Everyone is logged out after every restart | `SECRET_KEY` is not set, so a new random one is made each start |
| "database is locked" | Two copies of the app writing at once, or a backup tool holding the file. Close the other one |
| Page loads without styles | Hard-refresh the browser (Ctrl+F5) to drop a cached old stylesheet. If it persists, check that the `static/` folder was uploaded with the app and that the browser can open `/static/css/style.css` directly |
| Invite emails do not arrive | SMTP settings, free-account mail limits, or spam. Check the log for `Could not send email` |
| `ModuleNotFoundError` after an update | Run the `pip install` line again in the right virtualenv |
