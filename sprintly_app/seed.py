"""
Run once with `python seed.py` to populate the (freshly created) database
with a demo admin, manager, group, members, a board, and some backlog
tasks -- so you have something to click around immediately instead of
starting from a totally empty app.

All demo accounts use the password: password123
"""
import sys

from werkzeug.security import generate_password_hash
import database as db

if "--demo" not in sys.argv:
    sys.exit(
        "seed.py creates accounts with a publicly known password, so it only runs on request.\n"
        "  Local demo data:   python seed.py --demo\n"
        "  A real first admin: flask --app app create-admin"
    )

db.init_db()
pw = generate_password_hash("password123")

admin_id = db.execute(
    "INSERT INTO users (name,email,password_hash,role) VALUES (?,?,?,?)",
    ("Ada Admin", "admin@demo.com", pw, "admin"),
)

group_id = db.execute("INSERT INTO groups_ (name) VALUES (?)", ("Product Team",))

manager_id = db.execute(
    "INSERT INTO users (name,email,password_hash,role) VALUES (?,?,?,?)",
    ("Mona Manager", "manager@demo.com", pw, "manager"),
)
db.execute("INSERT INTO group_managers (group_id,user_id) VALUES (?,?)", (group_id, manager_id))

member_names = ["Sam Developer", "Priya Designer", "Leo Engineer"]
member_ids = []
for i, name in enumerate(member_names):
    uid = db.execute(
        "INSERT INTO users (name,email,password_hash,role,group_id) VALUES (?,?,?,?,?)",
        (name, f"member{i+1}@demo.com", pw, "member", group_id),
    )
    member_ids.append(uid)

board_id = db.execute(
    "INSERT INTO boards (group_id,name,tag,created_by) VALUES (?,?,?,?)",
    (group_id, "Website Relaunch", "WEB-104", manager_id),
)

sample_tasks = [
    ("Redesign homepage hero", "urgent", 8, member_ids[1]),
    ("Set up CI pipeline", "high", 5, member_ids[2]),
    ("Write onboarding copy", "medium", 3, member_ids[0]),
    ("Audit page load speed", "low", 4, member_ids[2]),
]
for title, priority, hours, assignee in sample_tasks:
    db.execute(
        """INSERT INTO tasks (board_id,title,priority,tag,expected_hours,assignee_id,created_by)
           VALUES (?,?,?,?,?,?,?)""",
        (board_id, title, priority, "WEB-104", hours, assignee, manager_id),
    )

print("Demo data created.")
print("  Admin:    admin@demo.com    / password123")
print("  Manager:  manager@demo.com  / password123")
print("  Members:  member1@demo.com, member2@demo.com, member3@demo.com / password123")
