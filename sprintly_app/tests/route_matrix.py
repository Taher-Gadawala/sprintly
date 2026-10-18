"""The permission rules of every route, written down once (FS2101-299).

Each entry says WHO may use the route. Everyone not listed must be refused:
  * not logged in      -> redirected to the login page
  * logged in, refused -> 403

The six roles are chosen so that one wrong rule shows up as one failing line:
  anonymous  not logged in
  teammate   a plain member of the group, with nothing to do with the sample task or sprint
  assignee   a plain member who is the assignee of the sample task and owns the sample time entry
  outsider   a manager of ANOTHER group
  manager    manager of the group
  admin      admin
(The Scrum Master of the sample sprints is a seventh person, Leo, so Scrum Master rights are not mixed up with the roles.)

When a route is added, test_route_inventory.py fails until it is listed here. That is on purpose.
"""
ROLES = ("anonymous", "teammate", "assignee", "outsider", "manager", "admin")
EMAILS = {
    "teammate": "member2@demo.com", "assignee": "member1@demo.com", "outsider": "manager2@demo.com",
    "manager": "manager@demo.com", "admin": "admin@demo.com",
}

EVERYONE = {"teammate", "assignee", "outsider", "manager", "admin"}          # any logged-in person
VIEWERS = {"teammate", "assignee", "manager", "admin"}                       # people who can see the group's data
MANAGERS = {"manager", "admin"}

# (endpoint, method, path, form data, roles allowed)
ROUTES = [
    ("main.index", "GET", "/", {}, EVERYONE),
    ("main.my_tasks", "GET", "/my-tasks", {}, EVERYONE),
    ("auth.profile", "GET", "/profile", {}, EVERYONE),
    ("auth.profile_notifications", "POST", "/profile/notifications", {}, EVERYONE),

    ("team.index", "GET", "/team", {}, {"outsider", "manager", "admin"}),
    ("team.create_user", "POST", "/team/create", {"group_id": "{group}"}, MANAGERS),
    ("team.deactivate_user", "POST", "/team/{target_user}/deactivate", {}, MANAGERS),
    ("team.reactivate_user", "POST", "/team/{target_user}/reactivate", {}, MANAGERS),
    ("team.resend_invite", "POST", "/team/{target_user}/resend", {}, MANAGERS),

    ("groups.create_group", "POST", "/groups", {"name": "New group"}, {"admin"}),
    ("groups.view_group", "GET", "/groups/{group}", {}, VIEWERS),
    ("boards.create_board", "POST", "/groups/{group}/boards", {"name": "Another board"}, VIEWERS),
    ("groups.group_history", "GET", "/groups/{group}/history", {}, MANAGERS),
    ("groups.purge_history", "POST", "/groups/{group}/history/purge", {}, MANAGERS),

    ("boards.view_board", "GET", "/boards/{board}", {}, VIEWERS),
    ("boards.velocity_json", "GET", "/boards/{board}/velocity.json", {}, VIEWERS),
    ("boards.edit_board", "POST", "/boards/{board}/edit", {"name": "Renamed"}, MANAGERS),
    ("boards.regenerate_tag", "POST", "/boards/{board}/regenerate_tag", {}, MANAGERS),
    ("boards.save_permissions", "POST", "/boards/{board}/permissions", {}, MANAGERS),
    ("boards.delete_board", "POST", "/boards/{board}/delete", {}, MANAGERS),
    ("sprints.create_sprint", "POST", "/boards/{board}/sprints", {"name": "Next sprint"}, MANAGERS),
    ("tasks.create_task", "POST", "/boards/{board}/tasks", {"title": "A new task"}, VIEWERS),

    ("sprints.view_sprint", "GET", "/sprints/{sprint_active}", {}, VIEWERS),
    ("sprints.burndown_json", "GET", "/sprints/{sprint_active}/burndown.json", {}, VIEWERS),
    ("sprints.effort_json", "GET", "/sprints/{sprint_active}/effort.json", {}, VIEWERS),
    ("sprints.member_effort_json", "GET", "/sprints/{sprint_active}/member_effort.json", {}, VIEWERS),
    ("reports.view_report", "GET", "/sprints/{sprint_active}/report", {}, VIEWERS),
    ("sprints.start_sprint", "POST", "/sprints/{sprint_planning}/start", {}, MANAGERS),
    ("sprints.complete_sprint", "POST", "/sprints/{sprint_active}/complete", {"carry": "backlog"}, MANAGERS),
    ("sprints.edit_sprint", "POST", "/sprints/{sprint_planning}/edit", {"name": "Renamed sprint"}, MANAGERS),

    ("task_views.view_task", "GET", "/tasks/{task}", {}, VIEWERS),
    ("tasks.edit_task", "POST", "/tasks/{task}/edit", {"title": "Changed"}, MANAGERS),
    ("tasks.delete_task", "POST", "/tasks/{task}/delete", {}, MANAGERS),
    ("tasks.assign_task_to_sprint", "POST", "/tasks/{backlog_task}/assign_sprint", {"sprint_id": "{sprint_planning}"}, MANAGERS),
    ("tasks.remove_from_sprint", "POST", "/tasks/{planned_task}/remove_from_sprint", {}, MANAGERS),
    ("tasks.move_task", "POST", "/tasks/{task}/move", {"to": "in_progress"}, {"assignee", "manager", "admin"}),
    ("tasks.log_time", "POST", "/tasks/{task}/log_time", {"hours": "1"}, {"assignee"}),
    ("tasks.edit_time_entry", "POST", "/time_logs/{log}/edit", {"hours": "2"}, {"assignee"}),
    ("tasks.delete_time_entry", "POST", "/time_logs/{log}/delete", {}, {"assignee"}),
]

# Routes anyone may open without logging in (each has its own protection: tokens, lockout, rate limit)
PUBLIC = {"auth.login", "auth.forgot_password", "auth.accept_invite", "auth.reset_password", "auth.logout", "healthz", "static"}


def fill(text, ids):
    return text.format(**ids) if isinstance(text, str) else text


def build_scene(world, make_sprint, make_task):
    """The sample objects the paths above refer to."""
    import database as db
    sprint_active = make_sprint(status="active", scrum_master=world["m3"], name="Running")
    sprint_planning = make_sprint(status="planning", scrum_master=world["m3"], name="Planned")
    task = make_task("Sample task", assignee=world["m1"], sprint_id=sprint_active, stage="todo")
    planned_task = make_task("Planned task", assignee=world["m2"], sprint_id=sprint_planning)
    backlog_task = make_task("Backlog task")
    log = db.execute("INSERT INTO time_logs (task_id, sprint_id, user_id, hours) VALUES (?,?,?,?)",
                     (task, sprint_active, world["m1"], 1))
    return dict(group=world["g1"], board=world["board"], sprint_active=sprint_active, sprint_planning=sprint_planning,
                task=task, planned_task=planned_task, backlog_task=backlog_task, log=log, target_user=world["m3"])
