#!/bin/sh
# Continuous deployment to PythonAnywhere (FS2101-296).
#
# GitLab CI runs this after the tests pass on main. It:
#   1. backs up the live database on PythonAnywhere (the copy stays on PythonAnywhere),
#   2. uploads the app files that changed since the last deployment (all of them the first time),
#   3. reloads the web app, so the database upgrades run,
#   4. checks /healthz, and fails the pipeline if the live site does not answer "ok".
#
# The free PythonAnywhere plan cannot pull from the Monash GitLab, so GitLab pushes the files
# through the PythonAnywhere API instead. Settings come from GitLab CI/CD variables (masked):
#   PA_USERNAME   your PythonAnywhere username
#   PA_API_TOKEN  Account page > API token (never commit it)
#   PA_DOMAIN     the web app address without https://, for example yourname.pythonanywhere.com
# Optional: PA_HOST (eu.pythonanywhere.com for EU accounts), PA_APP_DIR, PA_DB_PATH, DEPLOY_ALL=1.
set -eu

: "${PA_USERNAME:?Set PA_USERNAME in Settings > CI/CD > Variables}"
: "${PA_API_TOKEN:?Set PA_API_TOKEN in Settings > CI/CD > Variables}"
: "${PA_DOMAIN:?Set PA_DOMAIN in Settings > CI/CD > Variables}"
PA_HOST="${PA_HOST:-www.pythonanywhere.com}"
APP_DIR="${PA_APP_DIR:-/home/$PA_USERNAME/sprintly}"                 # the folder that holds sprintly_app
DB_PATH="${PA_DB_PATH:-/home/$PA_USERNAME/sprintly-data/scrumboard.db}"
API="${PA_API_URL:-https://$PA_HOST/api/v0/user/$PA_USERNAME}"
SITE="${PA_SITE_URL:-https://$PA_DOMAIN}"
PAUSE="${PA_PAUSE:-2}"                                                # the API allows a limited number of calls a minute

api() {  # api METHOD PATH [curl options...]
  method=$1; path=$2; shift 2
  curl -sS -o /dev/null -w '%{http_code}' -X "$method" -H "Authorization: Token $PA_API_TOKEN" "$@" "$API$path"
}

# 1. Back up the live database next to it, before anything changes.
stamp=$(date -u +%Y%m%d-%H%M%S)
backup="$(dirname "$DB_PATH")/backup-$stamp-${CI_COMMIT_SHORT_SHA:-manual}.db"
tmp_db=$(mktemp)
code=$(curl -sS -o "$tmp_db" -w '%{http_code}' -H "Authorization: Token $PA_API_TOKEN" "$API/files/path$DB_PATH")
if [ "$code" = "401" ] || [ "$code" = "403" ]; then
  echo "PythonAnywhere refused the API token (HTTP $code). Check PA_API_TOKEN and PA_USERNAME."; rm -f "$tmp_db"; exit 1
elif [ "$code" = "200" ]; then
  code=$(api POST "/files/path$backup" -F "content=@$tmp_db")
  case "$code" in 200|201) echo "Backed up the database to $backup" ;; *) echo "Database backup failed (HTTP $code). Stopping."; rm -f "$tmp_db"; exit 1 ;; esac
else
  echo "No live database found at $DB_PATH (HTTP $code), so there is nothing to back up."
fi
rm -f "$tmp_db"

# 2. Work out which files to send. Tests, docs and local-only files are not needed on the server.
zero=0000000000000000000000000000000000000000
before="${CI_COMMIT_BEFORE_SHA:-$zero}"
if [ "${DEPLOY_ALL:-0}" != "1" ] && [ "$before" != "$zero" ] && git cat-file -e "$before^{commit}" 2>/dev/null; then
  files=$(git diff --name-only --diff-filter=ACMRT "$before" HEAD -- sprintly_app)
  removed=$(git diff --name-only --diff-filter=D "$before" HEAD -- sprintly_app)
  echo "Sending the files changed since $before."
else
  files=$(git ls-files sprintly_app)
  removed=""
  echo "Sending every app file (first deployment or DEPLOY_ALL=1)."
fi
files=$(printf '%s\n' "$files" | grep -vE '^sprintly_app/(tests|docs|instance)/|/\.env$|\.db$|^$' || true)

count=0
for f in $files; do
  code=$(api POST "/files/path$APP_DIR/$f" -F "content=@$f")
  case "$code" in
    200|201) count=$((count + 1)); echo "  uploaded $f" ;;
    *) echo "Upload failed for $f (HTTP $code). The live site was not reloaded."; exit 1 ;;
  esac
  sleep "$PAUSE"
done
echo "Uploaded $count file(s)."
if [ -n "$removed" ]; then
  echo "These files were deleted in git but are left on the server (harmless, remove them by hand if you like):"
  printf '  %s\n' $removed
fi
if printf '%s\n' "$files" | grep -q 'requirements'; then
  echo "NOTE: a requirements file changed. Run 'pip install -r sprintly_app/requirements-prod.txt' in a PythonAnywhere Bash console."
fi

# 3. Reload the web app. The app runs any new database upgrades when it starts.
code=$(api POST "/webapps/$PA_DOMAIN/reload/")
case "$code" in 200) echo "Reloaded $PA_DOMAIN." ;; *) echo "Reload failed (HTTP $code)."; exit 1 ;; esac

# 4. The smoke check: the live site must answer {"status":"ok"}.
i=1
while [ "$i" -le 10 ]; do
  if curl -fsS --max-time 10 "$SITE/healthz" | grep -q '"ok"'; then
    echo "Live site is healthy: $SITE/healthz"
    exit 0
  fi
  echo "Waiting for the live site ($i/10)..."
  i=$((i + 1)); sleep 6
done
echo "The live site did not answer ok at $SITE/healthz. Check the Error log on the PythonAnywhere Web tab."
exit 1
