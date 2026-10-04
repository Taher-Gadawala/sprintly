"""FS2101-171 follow-up: product owner email goes through the same validation as invites."""
import pytest

import database as db
from tests.conftest import future, sprint_row


@pytest.mark.parametrize("bad", ["abc", "a@b", "two words@x.com", "@x.com"])
def test_invalid_email_is_rejected_on_create(world, login, bad):
    login("manager@demo.com").post(f"/boards/{world['board']}/sprints",
                                   data={"name": "Bad", "end_date": future(7), "product_owner_email": bad})
    assert db.query("SELECT id FROM sprints WHERE name='Bad'") == []


def test_valid_email_is_saved_lowercase_and_empty_is_allowed(world, login):
    client = login("manager@demo.com")
    client.post(f"/boards/{world['board']}/sprints", data={"name": "A", "end_date": future(7), "product_owner_email": "Rayana@Client.COM"})
    client.post(f"/boards/{world['board']}/sprints", data={"name": "B", "end_date": future(7), "product_owner_email": ""})
    assert db.query("SELECT product_owner_email FROM sprints WHERE name='A'", one=True)[0] == "rayana@client.com"
    assert db.query("SELECT product_owner_email FROM sprints WHERE name='B'", one=True)[0] is None


def test_invalid_email_is_rejected_on_edit(world, login, make_sprint):
    sprint = make_sprint(status="planning")
    login("manager@demo.com").post(f"/sprints/{sprint}/edit", data={"name": "S", "product_owner_email": "nope"})
    assert sprint_row(sprint)["product_owner_email"] is None
    login("manager@demo.com").post(f"/sprints/{sprint}/edit", data={"name": "S", "product_owner_email": "ok@client.com"})
    assert sprint_row(sprint)["product_owner_email"] == "ok@client.com"
