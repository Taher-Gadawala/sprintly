"""Velocity: how much work the team really finished in each completed sprint.

  planned    estimated hours of every task the sprint held (same number as the sprint report)
  completed  estimated hours of the tasks that ended in the Completed stage
  tasks_done how many tasks that was

Only COMPLETED sprints count, because a running sprint has no final number yet.
The newest LIMIT sprints are returned, oldest first, so the chart reads left to right.
The average is the mean of 'completed' over the sprints shown.
"""
import database as db
import stats

LIMIT = 6


def sprint_velocity(sprint):
    """One chart point for one completed sprint."""
    done = db.query(
        """SELECT expected_hours FROM tasks
           WHERE sprint_id = ? AND stage = 'completed' AND deleted_at IS NULL""",
        (sprint["id"],),
    )
    return {
        "sprint_id": sprint["id"],
        "name": sprint["name"],
        "planned": stats.sprint_planned_hours(sprint["id"]),
        "completed": round(sum(t["expected_hours"] or 0 for t in done), 2),
        "tasks_done": len(done),
    }


def board_velocity(board_id, limit=LIMIT):
    """{'sprints': [...oldest first...], 'average': hours or None when there are no completed sprints}"""
    newest_first = db.query(
        """SELECT * FROM sprints WHERE board_id = ? AND status = 'completed'
           ORDER BY COALESCE(completed_at, created_at) DESC, id DESC LIMIT ?""",
        (board_id, limit),
    )
    points = [sprint_velocity(s) for s in reversed(newest_first)]
    average = round(sum(p["completed"] for p in points) / len(points), 1) if points else None
    return {"sprints": points, "average": average}
