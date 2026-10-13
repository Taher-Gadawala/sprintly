"""The four task types (FS2101-377). One list, used by the forms, the filter, the badges and the report."""

DEFAULT = "task"

# (value stored in the database, label people see, one-line help shown as a tooltip)
TYPES = (
    ("bug", "Bug", "Something that is broken and needs fixing."),
    ("task", "Task", "A piece of work that is not a new feature: set-up, docs, tests, clean-up."),
    ("feature", "Feature", "New behaviour that users can see or use."),
    ("us", "US", "A user story: As a <role>, I want <goal>, so that <reason>."),
)
VALUES = tuple(t[0] for t in TYPES)
LABELS = {value: label for value, label, _ in TYPES}
HELP = {value: text for value, _, text in TYPES}


def parse(raw):
    """Form value -> a valid type. Blank means the default; anything unknown is an error."""
    value = (raw or "").strip().lower()
    if not value:
        return DEFAULT
    if value not in VALUES:
        raise ValueError("Choose a valid task type: Bug, Task, Feature or US.")
    return value
