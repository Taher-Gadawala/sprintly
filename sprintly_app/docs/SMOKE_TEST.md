# Smoke test on the live site (run after every deploy)

Tick each line. Anything that fails is logged in Jira as `Bug:`.

| # | Check | Expected | Pass |
|---|---|---|---|
| 1 | Open `https://YOURUSERNAME.pythonanywhere.com/healthz` | `{"status":"ok"}` | [ ] |
| 2 | Open the address with `http://` | goes to https or refuses | [ ] |
| 3 | Browser padlock on the login page | valid certificate | [ ] |
| 4 | Log in with the first admin | lands on Overview | [ ] |
| 5 | Wrong password | clear error, no crash | [ ] |
| 6 | Dev tools, Application, Cookies | session cookie has Secure + HttpOnly + SameSite=Lax | [ ] |
| 7 | Create a group, a board, a task | all saved | [ ] |
| 8 | Reload the page / Web tab Reload, then check | data is still there (the database survives) | [ ] |
| 9 | Open `/does-not-exist` | friendly 404 page, no stack trace | [ ] |
| 10 | Invite a teammate | email arrives, or a clear "could not be sent" message | [ ] |
| 11 | Log out and back in | works | [ ] |
