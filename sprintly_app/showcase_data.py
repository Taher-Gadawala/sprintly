"""
Showcase data for the Team KODIT pitch and sprint review (FS2101-296).

Builds a FRESH Sprintly database that looks like a real software agency using
Sprintly for two client projects:
  * FreshCart Delivery App: a grocery delivery app. Two finished sprints, an
    active sprint (burndown, prediction, overdue tasks), a hotfix sprint running
    at the same time (sprint switcher tabs), a planning sprint and a backlog.
  * MediBook Clinic Portal: an appointment booking site built in weekly
    sprints, so its velocity chart has several bars.
Our six real accounts do the work, plus three spare accounts for the demo.

All dates are worked out from the day you run it, so the active sprint is always
part-way through (day 7 of 11) and the charts look right on demo day.

Usage, from the sprintly_app folder (VS Code terminal or a PythonAnywhere console):
    python showcase_data.py
        uses the database the app uses (SPRINTLY_DB in .env, otherwise instance/scrumboard.db)
    python showcase_data.py --db /home/YOURUSERNAME/sprintly-data/scrumboard.db
        for the live site
It asks for ONE password that every account gets (it must meet the password rules).
The password is never saved in this file or in the repository.

An existing database is NOT deleted: it is renamed to
<name>.before-showcase-<date-time>.db next to it, then a new one is built.
"""
import argparse
import datetime as dt
import getpass
import os
import random
import shutil
import sys
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
KL = ZoneInfo("Asia/Kuala_Lumpur")
UTC = dt.timezone.utc

# ---------------------------------------------------------------------------
# People. Change an email here if one is wrong, then run the script again.
# ---------------------------------------------------------------------------
PEOPLE = [
    # key        name                        email                                role       email notifications
    ("taher",    "Taher Yusufali Gadawala",  "tgad0002@student.monash.edu",       "admin",   1),
    ("chester",  "Chester Ng",               "cngg0112@student.monash.edu",       "manager", 1),
    ("hah",      "Hah Haw En",               "hhah0001@student.monash.edu",       "member",  1),
    ("jonathan", "Jonathan Che",             "jche0583@student.monash.edu",       "member",  1),
    ("aung",     "Aung Myo Sett",            "aung0014@student.monash.edu",       "member",  1),
    ("naing",    "Naing Bhone Htet",         "nain0003@student.monash.edu",       "member",  1),
    # Spare accounts for the demo (risk R16). Notifications OFF, so the demo never emails them.
    ("spare_admin",   "Spare Admin",   "sprintly.kodit+admin@gmail.com",   "admin",   0),
    ("spare_manager", "Spare Manager", "sprintly.kodit+manager@gmail.com", "manager", 0),
    ("spare_member",  "Spare Member",  "sprintly.kodit+member@gmail.com",  "member",  0),
]

# ---------------------------------------------------------------------------
# Time helpers. Day offsets are from today in Kuala Lumpur, e.g. -6 = six days ago.
# ---------------------------------------------------------------------------
NOW = dt.datetime.now(UTC)
TODAY = NOW.astimezone(KL).date()


def kl_day(offset):
    return TODAY + dt.timedelta(days=offset)


def at(offset, hour, minute=0):
    """A moment on a KL calendar day as the UTC 'YYYY-MM-DD HH:MM:SS' text SQLite uses.
    Nothing is ever in the future: a time later than 30 minutes ago is squeezed into the part of
    today that has already passed, keeping the order of events (so 21:00 stays after 10:00)."""
    local = dt.datetime.combine(kl_day(offset), dt.time(hour, minute), tzinfo=KL)
    limit = NOW - dt.timedelta(minutes=30)
    if local.astimezone(UTC) > limit:
        midnight = dt.datetime.combine(TODAY, dt.time(0, 0), tzinfo=KL).astimezone(UTC)
        share = min((hour * 60 + minute) / (24 * 60), 1.0)
        local = midnight + (limit - midnight) * share if limit > midnight else limit
    return local.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S")


def board_tag(name, rng):
    """Same rule as the app (boards.generate_tag): first 3 letters of the name, a dash, 3 random digits."""
    letters = "".join(ch for ch in name.upper() if ch.isalpha())[:3] or "TSK"
    return f"{letters}-{rng.randint(0, 999):03d}"


# ---------------------------------------------------------------------------
# The data. Hours follow our estimation scale: 2 points = 2h, 3 points = 4h, 5 points = 6h.
# Types: us = Story, bug, feature, task.  Stages: T to do, P in progress, R in review, C completed.
# Each task: (title, type, priority, assignee, hours, stage, day completed, due day, [(day, hours logged)])
# A task that was carried over keeps its title, so the next sprint picks up the SAME task.
# ---------------------------------------------------------------------------
STAGE = {"T": "todo", "P": "in_progress", "R": "in_review", "C": "completed"}

FRESHCART = {
    "name": "FreshCart Delivery App",
    "created": -50,
    "sprints": [
        {"name": "Sprint 1: Accounts and catalogue", "start": -48, "end": -35, "sm": "chester", "status": "completed",
         "tasks": [
             ("Sign up and log in with email", "us", "high", "naing", 4, "C", -44, None, [(-46, 2), (-45, 2.5)]),
             ("Browse products by category", "us", "high", "aung", 4, "C", -41, None, [(-43, 2), (-42, 1.5), (-41, 1)]),
             ("Product search", "feature", "medium", "hah", 4, "C", -40, None, [(-42, 2), (-40, 2)]),
             ("Product detail page with photos", "us", "medium", "jonathan", 4, "C", -38, None, [(-40, 2), (-38, 2)]),
             ("Set up the API, database and Git workflow", "task", "high", "chester", 4, "C", -46, None, [(-47, 3), (-46, 1)]),
             ("App colours, logo and fonts", "feature", "low", "naing", 2, "C", -39, None, [(-39, 2)]),
             ("Delivery address book", "us", "medium", "taher", 6, "C", -36, None, [(-40, 2), (-38, 3), (-36, 1.5)]),
             ("Shopping cart", "us", "urgent", "taher", 6, "P", None, None, [(-37, 2)]),
         ]},
        {"name": "Sprint 2: Cart and checkout", "start": -27, "end": -13, "sm": "hah", "status": "completed",
         "tasks": [
             ("Shopping cart", "us", "urgent", "taher", 6, "C", -23, None, [(-26, 2), (-24, 2)]),
             ("Checkout with a saved address", "us", "high", "aung", 6, "C", -19, None, [(-22, 2), (-20, 2.5), (-19, 1.5)]),
             ("Card payments in test mode", "us", "urgent", "jonathan", 6, "C", -17, None, [(-22, 2), (-19, 2), (-17, 2)]),
             ("Order confirmation email", "feature", "medium", "hah", 4, "C", -18, None, [(-21, 2), (-18, 2)]),
             ("Cart total is wrong when a quantity is set to 0", "bug", "high", "naing", 2, "C", -24, None, [(-25, 1), (-24, 1)]),
             ("Choose a delivery time slot", "us", "medium", "chester", 4, "C", -16, None, [(-19, 2), (-16, 2)]),
             ("Promo codes at checkout", "feature", "medium", "chester", 4, "P", None, None, [(-14, 1.5)]),
             ("Order history page", "us", "medium", "naing", 4, "R", None, None, [(-16, 2), (-14, 1)]),
         ]},
        {"name": "Sprint 3: Delivery tracking", "start": -6, "end": 4, "sm": "taher", "status": "active", "created": -7,
         "tasks": [
             # completed
             ("Rider app log in", "us", "high", "hah", 4, "C", -5, None, [(-6, 2), (-5, 2)]),
             ("Assign new orders to the nearest rider", "us", "urgent", "taher", 6, "C", -3, None, [(-6, 2), (-5, 2.5), (-3, 1.5)]),
             ("Live order status: packed, on the way, delivered", "us", "high", "aung", 6, "C", -2, None, [(-5, 2), (-4, 2), (-2, 2)]),
             ("Push notifications for order updates", "feature", "medium", "naing", 4, "C", -4, None, [(-6, 1.5), (-5, 2), (-4, 0.5)]),
             ("Promo codes at checkout", "feature", "medium", "chester", 4, "C", -3, None, [(-4, 2), (-3, 1.5)]),
             ("Payment fails for orders over RM 999", "bug", "urgent", "jonathan", 2, "C", -4, None, [(-5, 1), (-4, 1)]),
             ("Admin dashboard of today's orders", "us", "medium", "jonathan", 4, "C", -1, None, [(-3, 1.5), (-2, 1.5), (-1, 1)]),
             ("Order history page", "us", "medium", "naing", 4, "C", -2, None, [(-3, 1)]),
             # in review
             ("Rate your rider after delivery", "us", "low", "hah", 4, "R", None, None, [(-2, 2), (-1, 1.5)]),
             ("Rider earnings page", "us", "medium", "aung", 4, "R", None, None, [(-3, 1.5), (-1, 2)]),
             # in progress
             ("Live map of the rider", "us", "high", "taher", 6, "P", None, None, [(-2, 2), (0, 1.5)]),
             ("Refunds for cancelled orders", "us", "high", "chester", 4, "P", None, -1, [(-1, 1.5)]),
             ("Sync stock levels from the warehouse", "task", "medium", "aung", 4, "P", None, None, [(0, 1)]),
             ("Accessibility check of the checkout", "task", "medium", "jonathan", 4, "P", None, -1, [(-2, 1.5), (0, 1)]),
             # to do
             ("Out-of-stock alerts", "us", "high", "naing", 4, "T", None, -2, []),
             ("Store opening hours", "feature", "low", "hah", 2, "T", None, 2, []),
             ("Load test before launch", "task", "high", "taher", 4, "T", None, 3, []),
         ]},
        {"name": "Hotfix: launch week bugs", "start": -2, "end": 2, "sm": "taher", "status": "active", "created": -8,
         "tasks": [
             ("Map does not load on older Android phones", "bug", "high", "naing", 2, "C", -1, None, [(-2, 1), (-1, 1)]),
             ("Wrong delivery fee for long distances", "bug", "high", "aung", 2, "C", 0, None, [(-1, 1), (0, 0.5)]),
             ("App crashes when the cart is empty", "bug", "medium", "hah", 2, "R", None, None, [(0, 1)]),
             ("Push notifications are sent twice", "bug", "urgent", "jonathan", 2, "P", None, 0, [(0, 0.5)]),
         ]},
        {"name": "Sprint 4: Loyalty and growth", "start": 5, "end": 18, "sm": "hah", "status": "planning",
         "tasks": [
             ("Loyalty points on every order", "us", "medium", "chester", 6, "T", None, None, []),
             ("Refer a friend", "us", "medium", "jonathan", 4, "T", None, None, []),
             ("Weekly deals banner", "feature", "low", "naing", 2, "T", None, None, []),
         ]},
    ],
    "backlog": [
        ("Multiple delivery addresses per order", "us", "high", "aung", 6, -3),
        ("Chat with the rider", "feature", "medium", None, 6, None),
        ("Scheduled weekly orders", "us", "medium", "taher", 6, None),
        ("Halal and vegetarian filters", "feature", "medium", "hah", 2, None),
        ("Reorder a past order in one tap", "us", "low", None, 2, None),
        ("Dark mode", "feature", "low", None, 4, None),
    ],
    # A task deleted over a month ago, so the history log has a deletion that Purge can remove.
    "deleted": ("Old prototype screens (replaced)", "task", -45, -40),
}

MEDIBOOK = {
    "name": "MediBook Clinic Portal",
    "created": -36,
    "sprints": [
        {"name": "Week 1: Booking basics", "start": -34, "end": -28, "sm": "chester", "status": "completed",
         "tasks": [
             ("Book an appointment online", "us", "urgent", "taher", 4, "C", -31, None, [(-33, 2), (-31, 2)]),
             ("Doctor profiles", "us", "medium", "naing", 2, "C", -30, None, [(-30, 2)]),
             ("Clinic opening hours", "feature", "low", "aung", 2, "C", -29, None, [(-29, 1.5)]),
             ("SMS reminder the day before", "feature", "medium", "hah", 4, "P", None, None, [(-28, 1)]),
         ]},
        {"name": "Week 2: Changes and reminders", "start": -27, "end": -21, "sm": "chester", "status": "completed",
         "tasks": [
             ("SMS reminder the day before", "feature", "medium", "hah", 4, "C", -25, None, [(-26, 2)]),
             ("Cancel or reschedule a booking", "us", "high", "jonathan", 4, "C", -23, None, [(-25, 2), (-23, 2)]),
             ("Two patients can book the same slot", "bug", "urgent", "taher", 2, "C", -26, None, [(-26, 2)]),
             ("Clinic admin calendar view", "us", "medium", "aung", 4, "C", -22, None, [(-24, 2), (-22, 2)]),
         ]},
        {"name": "Week 3: Patient records", "start": -20, "end": -14, "sm": "chester", "status": "completed",
         "tasks": [
             ("Upload lab results to a patient record", "us", "high", "naing", 4, "C", -17, None, [(-19, 2), (-17, 2)]),
             ("Reminder times shown in the wrong time zone", "bug", "high", "jonathan", 2, "C", -18, None, [(-18, 1.5)]),
             ("Waiting list when a day is full", "us", "medium", "hah", 4, "C", -15, None, [(-17, 2), (-15, 2)]),
             ("Privacy notice and consent checkbox", "task", "high", "chester", 2, "C", -16, None, [(-16, 2)]),
             ("Export a patient's visit history", "us", "low", "aung", 4, "P", None, None, [(-14, 1)]),
         ]},
        {"name": "Week 4: Launch prep", "start": -13, "end": -7, "sm": "chester", "status": "completed",
         "tasks": [
             ("Export a patient's visit history", "us", "low", "aung", 4, "C", -11, None, [(-12, 2), (-11, 2)]),
             ("Fix broken links found in testing", "bug", "medium", "naing", 2, "C", -12, None, [(-12, 1.5)]),
             ("Faster loading on slow connections", "task", "medium", "taher", 4, "C", -10, None, [(-11, 2), (-10, 2)]),
             ("Accessibility check of every page", "task", "medium", "jonathan", 4, "C", -9, None, [(-10, 2), (-9, 2)]),
         ]},
    ],
    "backlog": [
        ("Video consultations", "us", "medium", None, 6, None),
        ("Malay language version", "us", "medium", "hah", 6, None),
        ("Insurance details at booking", "feature", "low", "chester", 2, -5),
    ],
}

DESCRIPTIONS = {
    "us": "Acceptance criteria agreed with the client are on the Jira ticket.",
    "bug": "Reported during testing. Steps to reproduce are on the Jira ticket.",
    "feature": "A small improvement agreed with the client.",
    "task": "Supporting work for the release.",
}


def default_db_path():
    try:
        from dotenv import load_dotenv           # same .env the app reads, if python-dotenv is installed
        load_dotenv(os.path.join(HERE, ".env"))
    except ImportError:
        pass
    return os.environ.get("SPRINTLY_DB") or os.path.join(HERE, "instance", "scrumboard.db")


def ask_password(passwords):
    print("Choose ONE password for every showcase account (at least 10 characters, with an")
    print("uppercase letter, a lowercase letter, a number and a symbol, e.g. Sprint123!).")
    while True:
        pw = getpass.getpass("Password: ")
        problem = passwords.error_message(pw)
        if problem:
            print(" ", problem)
            continue
        if getpass.getpass("Type it again: ") == pw:
            return pw
        print("  The two passwords were different. Try again.")


def build(path, password):
    """Back up any existing database at `path`, then build the showcase database there."""
    sys.path.insert(0, HERE)
    import database as db                       # noqa: E402
    import passwords                            # noqa: E402
    import sprint_members                       # noqa: E402
    from werkzeug.security import generate_password_hash  # noqa: E402

    for _, name, email, _, _ in PEOPLE:          # the one shared password must suit every account
        problem = passwords.error_message(password, email, name)
        if problem:
            raise SystemExit(f"That password does not work for {email}: {problem}")

    backup = None
    if os.path.exists(path):
        backup = os.path.splitext(path)[0] + f".before-showcase-{dt.datetime.now():%Y%m%d-%H%M%S}.db"
        shutil.move(path, backup)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)

    old_path = db.DB_PATH
    db.DB_PATH = path                            # every database call below goes to the new file
    try:
        db.init_db()
        _fill(db, sprint_members, generate_password_hash(password))
    finally:
        db.DB_PATH = old_path
    return backup


def _fill(db, sprint_members, password_hash):
    rng = random.Random(2101)                    # same tasks, times and tags on every run
    conn = db.get_db()
    q = conn.execute
    history = []                                 # (timestamp, entity type, id, name, action, who)

    group_id = q("INSERT INTO groups_ (name, created_at) VALUES (?, ?)", ("Team KODIT", at(-52, 9))).lastrowid
    history.append((at(-52, 9), "group", group_id, "Team KODIT", "created", "taher"))
    users = {}
    for key, name, email, role, notify in PEOPLE:
        users[key] = q(
            """INSERT INTO users (name, email, password_hash, role, group_id, status, email_notifications, created_at)
               VALUES (?, ?, ?, ?, ?, 'active', ?, ?)""",
            (name, email, password_hash, role, group_id if role == "member" else None, notify, at(-52, 9, 30)),
        ).lastrowid
        if role == "manager":
            q("INSERT INTO group_managers (group_id, user_id) VALUES (?, ?)", (group_id, users[key]))

    def add_task(board_id, tag, sprint_id, title, ttype, priority, who, hours, stage, done, due, created):
        completed_at = at(done, rng.randint(15, 21), rng.choice([5, 20, 35, 50])) if stage == "C" else None
        tid = q(
            """INSERT INTO tasks (board_id, sprint_id, title, description, priority, stage, tag, assignee_id,
                                  expected_hours, expected_delivery_date, created_by, created_at, completed_at, type)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (board_id, sprint_id, title, DESCRIPTIONS[ttype], priority, STAGE[stage], tag,
             users[who] if who else None, hours, kl_day(due).isoformat() if due is not None else None,
             users["chester"], created, completed_at, ttype),
        ).lastrowid
        history.append((created, "task", tid, title, "created", "chester"))
        if completed_at:
            history.append((completed_at, "task", tid, title, "moved from in review to completed", who))
        return tid

    def add_logs(task_id, sprint_id, title, who, logs):
        for day, hours in logs:
            stamp = at(day, rng.randint(10, 21), rng.choice([0, 10, 25, 40, 55]))
            q("""INSERT INTO time_logs (task_id, user_id, hours, log_date, note, sprint_id, created_at)
                 VALUES (?, ?, ?, ?, '', ?, ?)""", (task_id, users[who], hours, stamp[:10], sprint_id, stamp))
            history.append((stamp, "task", task_id, title, f"logged {hours:g}h", who))

    def add_project(project):
        name = project["name"]
        tag = board_tag(name, rng)
        board_id = q("INSERT INTO boards (group_id, name, tag, created_by, created_at) VALUES (?, ?, ?, ?, ?)",
                     (group_id, name, tag, users["chester"], at(project["created"], 10))).lastrowid
        history.append((at(project["created"], 10), "board", board_id, name, "created", "chester"))
        waiting = {}                              # title -> id of a task carried back to the backlog
        for sp in project["sprints"]:
            created = at(sp.get("created", min(sp["start"], 0) - 2), 20)
            started = at(sp["start"], 10) if sp["status"] != "planning" else None
            completed = at(sp["end"], 18) if sp["status"] == "completed" else None
            sid = q("""INSERT INTO sprints (board_id, name, scrum_master_id, product_owner_email, status, start_date,
                                            end_date, created_at, started_at, completed_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (board_id, sp["name"], users[sp["sm"]], "rayana.sanzana@monash.edu", sp["status"],
                     kl_day(sp["start"]).isoformat(), kl_day(sp["end"]).isoformat(), created, started, completed)).lastrowid
            history.append((created, "sprint", sid, sp["name"], "created", sp["sm"]))
            if started:
                history.append((started, "sprint", sid, sp["name"], "started", sp["sm"]))
            for (title, ttype, prio, who, hours, stage, done, due, logs) in sp["tasks"]:
                if title in waiting:              # the same task, picked up again from the backlog
                    tid = waiting.pop(title)
                    q("UPDATE tasks SET sprint_id=?, stage=?, completed_at=?, expected_delivery_date=? WHERE id=?",
                      (sid, STAGE[stage], at(done, 17) if stage == "C" else None,
                       kl_day(due).isoformat() if due is not None else None, tid))
                    history.append((at(sp["start"], 10, 5), "task", tid, title, f"added to {sp['name']}", sp["sm"]))
                else:
                    tid = add_task(board_id, tag, sid, title, ttype, prio, who, hours, stage, done, due,
                                   at(min(sp["start"], 0) - 3, 14))
                add_logs(tid, sid, title, who, logs)
            if completed:                         # exactly what the app's Complete sprint does
                history.append((completed, "sprint", sid, sp["name"], "completed", sp["sm"]))
                for tid, title, stage in q("SELECT id, title, stage FROM tasks WHERE sprint_id=? AND stage != 'completed'",
                                           (sid,)).fetchall():
                    q("UPDATE tasks SET sprint_id=NULL, stage='todo', completed_at=NULL WHERE id=?", (tid,))
                    q("""INSERT INTO sprint_carryover (task_id, from_sprint_id, to_sprint_id, carried_at, stage_at_completion)
                         VALUES (?, ?, NULL, ?, ?)""", (tid, sid, completed, stage))
                    history.append((at(sp["end"], 18, 1), "task", tid, title,
                                    f"carried over from {sp['name']} to the backlog", sp["sm"]))
                    waiting[title] = tid
        for (title, ttype, prio, who, hours, due) in project["backlog"]:
            add_task(board_id, tag, None, title, ttype, prio, who, hours, "T", None, due, at(-20, 11))
        if project.get("deleted"):
            title, ttype, made, gone = project["deleted"]
            tid = add_task(board_id, tag, None, title, ttype, "low", None, 2, "T", None, None, at(made, 10))
            q("UPDATE tasks SET deleted_at=? WHERE id=?", (at(gone, 16), tid))
            history.append((at(gone, 16), "task", tid, title, "deleted", "chester"))

    add_project(FRESHCART)
    add_project(MEDIBOOK)

    # Planned-hours snapshot, the way Start sprint takes it.
    for (sid,) in q("SELECT id FROM sprints WHERE status != 'planning'").fetchall():
        total = q("""SELECT COALESCE(SUM(expected_hours), 0) FROM tasks WHERE deleted_at IS NULL
                     AND (sprint_id=? OR id IN (SELECT task_id FROM sprint_carryover WHERE from_sprint_id=?))""",
                  (sid, sid)).fetchone()[0]
        q("UPDATE sprints SET planned_hours=? WHERE id=?", (total, sid))

    for stamp, etype, eid, name, action, who in history:
        q("""INSERT INTO history_log (entity_type, entity_id, entity_name, action, user_id, group_id, timestamp)
             VALUES (?, ?, ?, ?, ?, ?, ?)""", (etype, eid, name, action, users[who], group_id, stamp))
    conn.commit()
    conn.close()

    # Sprint members by the app's own rules. Completed sprints also keep the people whose
    # unfinished tasks were carried out of them, as they were on the sprint when it closed.
    for row in db.query("SELECT id FROM sprints WHERE status != 'completed'"):
        sprint_members.sync(row["id"])
    for row in db.query("SELECT id, scrum_master_id FROM sprints WHERE status = 'completed'"):
        people = {row["scrum_master_id"]}
        people |= {r["assignee_id"] for r in db.query(
            """SELECT assignee_id FROM tasks WHERE assignee_id IS NOT NULL AND deleted_at IS NULL
               AND (sprint_id=? OR id IN (SELECT task_id FROM sprint_carryover WHERE from_sprint_id=?))""",
            (row["id"], row["id"]))}
        people |= {r["user_id"] for r in db.query("SELECT user_id FROM time_logs WHERE sprint_id=?", (row["id"],))}
        for uid in people - {None}:
            db.execute("INSERT OR IGNORE INTO sprint_members (sprint_id, user_id) VALUES (?, ?)", (row["id"], uid))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build the Team KODIT showcase database.")
    parser.add_argument("--db", help="database file to build (default: the one the app uses)")
    parser.add_argument("--password", help="password for every account (if left out, you are asked for it)")
    args = parser.parse_args(argv)
    path = os.path.abspath(os.path.expanduser(args.db or default_db_path()))
    sys.path.insert(0, HERE)
    import passwords                            # noqa: E402
    password = args.password or ask_password(passwords)

    backup = build(path, password)
    if backup:
        print(f"Kept your old database as {backup}")
    print(f"Showcase data is ready: {path}")
    print("Restart the app (VS Code: stop and run python app.py again; PythonAnywhere: Reload on the Web tab).")
    print()
    print("Every account below uses the password you chose:")
    for _, name, email, role, notify in PEOPLE:
        print(f"  {role:<8} {email:<34} {name}{'' if notify else '  (email notifications off)'}")


if __name__ == "__main__":
    main()
