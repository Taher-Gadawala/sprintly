# Sprintly user guide

Sprintly is a scrum board for a team. You plan a **sprint**, put **tasks** in it, move them across the board, log the hours you work, and the charts tell you whether you will finish on time.

This guide is for the people who use it every day. Setting up the server is in `ADMIN_GUIDE.md`. How the code works is in `TECH_GUIDE.md`.

## 1. Who can do what

| Role | What you see | What you can do |
|------|--------------|-----------------|
| **Member** | *My tasks*, and the boards of your own group | Create tasks, edit the tasks you created, move and log time on the tasks assigned **to you** |
| **Manager** | Everything in the groups you manage | Everything a member can, plus plan, start and complete sprints, edit or delete any task, manage boards, add and deactivate people, see the history log |
| **Admin** | Everything in every group | Everything a manager can, plus create groups and managers |

The **Scrum Master** of a sprint is one person you choose when you plan it. They can start, edit and complete that sprint even if they are an ordinary member.

## 2. Logging in

![The Sprintly login page](img/login.png)

1. Open the Sprintly address your admin gave you.
2. Enter your email and password and press **Log in**.
3. Your first time: open the email invite and choose a password (the link works once and lasts 48 hours).

**Password rules:** 10 to 128 characters, with an upper-case letter, a lower-case letter, a number and a special character. Easy passwords such as `Password123!` and passwords containing your name or email are refused. While you type, a bar shows weak, okay or strong.

**Forgot it?** Press **Forgot your password?** on the login page, enter your email, and open the link we send. The link works once and lasts 60 minutes. You can ask for 3 links per hour. The page gives the same answer for every email, so nobody can use it to find out who has an account.

**Too many wrong tries:** after 5 wrong passwords for one email in 15 minutes, that email is locked for 15 minutes. Wait, or reset your password.

## 3. Finding your way around

* The dark bar on the left lists your groups and boards. **Account & password** and **Log out** are at the bottom.
* Members start on **My tasks**: everything assigned to you, grouped into the running sprint, the backlog and other sprints.
* Managers and admins start on **Overview**.
* Press **Tab** once on any page to get **Skip to main content**. Everything can be done with the keyboard.

## 4. The board

![A board with the backlog and the sprint columns](img/board.png)

Open a board from the left bar. Left to right you see:

1. **Product backlog**: tasks nobody has scheduled yet.
2. **The planning sprint** (if one exists): the next sprint, being filled up.
3. **The running sprint**: four columns, **To Do**, **In progress**, **In review**, **Completed**.

If two sprints run at once you get a tab for each at the top. Pick the tab you want.

**Filters:** search by words, or narrow by assignee, priority or type. The filter only changes what you *see*. The totals and charts are still about the whole sprint. The address in your browser holds the filter, so you can bookmark or share it.

Below the sprint columns: the **Velocity** chart (section 9) and **Other sprints** (finished ones).

## 5. Tasks

### Create a task
In **Product backlog** press **+ Add task**, fill in the form and press **Add to backlog**.

| Field | Meaning |
|-------|---------|
| Title | Required. What needs doing |
| Description | Optional detail |
| Type | **Bug** (something broken), **Task** (a piece of work), **Feature** (new capability), **Story** (a user story). Left blank means Task |
| Priority | Low, medium, high, urgent |
| Expected hours | Your estimate, from 0 to 999. The charts are built from this |
| Expected delivery date | Today or later |
| Assignee | Who does it. They get an email if somebody else assigns it |

### Change a task
Press **Edit** on the card. You can edit tasks you created. Managers and admins can edit any task, and a manager can give individual people **Can edit** or **View only** on a board (section 10).
Press the task title to open its page: description, time entries and history.

### Colours and badges
The coloured word on a card is its priority. **Overdue** appears when the delivery date has passed. The grey pill is the type.

## 6. Running a sprint

### Plan it (manager or admin)
1. Press **+ Plan a sprint**. Give it a name, a **Scrum Master**, a **target end date** and, if you want, the client's email.
2. In the backlog press **Add to sprint →** on each task you want in it. **← Backlog** takes a task back out.
3. Nobody adds team members by hand. A person joins the sprint when a task is assigned to them or when they log time. The Scrum Master is always in.

### Start it (Scrum Master, manager or admin)
Press **Start sprint →**. It refuses unless the sprint has a Scrum Master, at least one task, and an end date after today. Everyone on the sprint gets an email with their tasks.

### Work in it (assignees)
Only the person a task is assigned to (or a manager) can move it.

| Task is in | Buttons on the card |
|------------|--------------------|
| To Do | **Start** |
| In progress | **Send to review**, **Back to To Do** |
| In review | **Mark completed**, **Back to In progress** |
| Completed | **Reopen** |

**Drag and drop** works too: drag a card to the **next or previous** column. If the move is not allowed, the card jumps back and a message says why. On a phone or with the keyboard use the buttons.

**Log your hours.** On your own task press **Log time**, enter hours (0.25 to 24 per entry) and an optional note. You see your entries below the form and can **Edit** or delete them while the sprint is running. After the sprint ends, entries are frozen so reports cannot change.

### Finish it (Scrum Master, manager or admin)
Press **Complete sprint**. If tasks are unfinished choose where they go:
* **Return to the backlog**, or
* **Move to the next sprint** (needs a planning sprint to exist).

Unfinished tasks go back to To Do. Sprintly remembers which stage each one reached, and emails the people who own them.

## 7. Charts and reports

![The sprint page with the burndown chart and the forecast](img/sprint.png)

**Burndown & forecast** (on the sprint page, press **View burndown & forecast →** on the board):
* grey dashed line = the ideal pace, orange = hours still to do, blue dashed = the forecast.
* The sentence above the chart tells you in words: **On track**, **At risk**, **Too early to predict**, or **All planned work is complete**. The forecast needs at least 3 days of data before it predicts anything.
* The method and a worked example are in `PREDICTION.md`.

**Accumulated effort** and **Effort by team member** show hours logged.

**Sprint report** (button on the sprint page): planned against actual hours, **Tasks by stage**, **Tasks by type**, finished tasks, tasks not finished (and where each one went), hours by team member. Anyone who can see the board can open it.

## 8. Emails

You get an email when:
* someone else assigns a task to you,
* a sprint you are on starts,
* a sprint ends with tasks of yours unfinished.

You are never emailed about something you did yourself. Switch them off under **Account & password → Email notifications**.

## 9. Velocity

At the bottom of the board, **Velocity** compares hours **planned** against hours **finished** for the last 6 completed sprints, with a line for your average. Use it to plan the next sprint: if you usually finish 30 hours, do not plan 60. Press **Show the numbers as a table** for the figures.

## 10. For managers and admins

### The team
Open **Team**.

![The Team page](img/team.png)

* **+ Add teammate**: enter name, email (and group). They get an invite email. You never see or set their password.
* **Resend invite** if the 48 hours ran out. The older link stops working.
* **Deactivate** when someone leaves. The confirm box tells you how many of their open tasks will be unassigned. They are logged out on their next click, cannot log in, and disappear from assignee lists. Their finished work, hours and history stay. **Reactivate** gives access back (their old tasks stay unassigned).
* You cannot deactivate yourself.

### Boards and people on a board
On a board page: **Edit board**, **Regenerate tag**, **Delete board**, and **Permissions**: *Default* (people edit what they created), *Can edit* (edit any task), *View only* (cannot create, edit or delete, but can still move and log time on their own tasks).

### Groups (admin)
On **Overview** press **+ New group**. On the group page press **+ New board**.

### History log
The small circular arrow beside a group name opens its **History log**: who created, changed, moved, deleted what, and when. Filter by type. **Purge** removes deletion records older than a month.

## 11. Problems and answers

| What you see | What to do |
|--------------|-----------|
| "Too many failed log-in attempts" | Wait the minutes it says, or use **Forgot your password?** |
| "This account has been deactivated" | Ask your manager or an admin to reactivate you |
| Invite link "invalid, already used, or expired" | Ask your manager to press **Resend invite** |
| "Your session expired or the form was invalid" | Refresh the page and try again |
| Buttons on a card say **Assignee only** | Only the assignee or a manager can move it. Ask them |
| No **Log time** button | It is only on your own tasks while the sprint is running |
| **Start sprint** refuses | Add a Scrum Master, a task, and an end date after today |
| Forecast says "Too early to predict" | It needs 3 days of data (logged hours or finished tasks) |
| Velocity says "No completed sprints yet" | It fills in after your first sprint is completed |
| No emails arrive | Check the switch on your account page and your spam folder. The server needs mail set up (`ADMIN_GUIDE.md`) |
| A task you expected is missing | Check the filters above the board and press **Clear** |
| Something looks wrong | Note the reference code on the error page and send it to your admin |

Send feedback or bugs to your Scrum Master. They log them in Jira as `Bug:` tickets.
