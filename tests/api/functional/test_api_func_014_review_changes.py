# tests/api/functional/test_api_func_014_review_changes.py
#
# When an item comes back to the admin, reviewChanges names what differs from
# the version they judged before: after a send back, and after an approved
# unpublish request. A first submission has nothing to compare with, and only
# whoever can decide the review may read it. Accounts: tests/api/review.py.
# Not `readonly`: it writes.

import pytest

from tests.api import publish_ready, review
from tests.api.review import ORG, VIEWER_ORG, assert_refused, ok, parents, team_fixture  # noqa: F401 (fixtures)

pytestmark = [pytest.mark.api, pytest.mark.functional, review.needs_changes_api]


def _changes(admin, review_id, what):
    return ok(review.changes_body(admin, review_id, ORG), f"reviewChanges of {what}")


def _assert_renamed(found, old, new, what):
    assert found["baselineAt"], f"{what}: no earlier version was compared: {found}"
    assert [(c["before"], c["after"]) for c in found["changes"]] == [(old, new)], (
        f"{what}: expected only the rename from {old!r} to {new!r}, got {found['changes']}")


@pytest.mark.parametrize("kind", list(review.KINDS))
def test_api_func_014_review_changes(team, parents, kind):
    editor, admin = team["editor"], team["admin"]
    parent = parents(admin, ORG, kind)
    with review.record(editor, admin, kind, ORG, parent) as item:
        what = f"{kind} {item.id}"
        name = review.state(admin, item)[1]

        first = ok(review.submit(editor, item), f"submitting {what}")
        assert _changes(admin, first["id"], what) == {"baselineAt": None, "changes": []}
        for who, org in ((editor, ORG), (editor, VIEWER_ORG), (team["outsider"], team["outsider_org"])):
            assert_refused(review.changes_body(who, first["id"], org), f"reading the changes of {what}", top_level=True)

        # Sent back, renamed and resubmitted.
        ok(review.send_back(admin, first["id"], ORG, "zz-auto: rename it"), f"sending back {what}")
        renamed = review.title()
        ok(review.edit(editor, item, renamed), f"renaming {what}")
        second = ok(review.submit(editor, item), f"resubmitting {what}")
        _assert_renamed(_changes(admin, second["id"], what), name, renamed, f"{what} after a send back")

        # Published, unpublished on request, renamed and submitted once more.
        ok(review.approve(admin, second["id"], ORG), f"approving {what}")
        request = ok(review.request_unpublish(editor, item, "zz-auto: a typo"), f"requesting to unpublish {what}")
        ok(review.approve(admin, request["id"], ORG), f"unpublishing {what}")
        again = review.title()
        ok(review.edit(editor, item, again), f"renaming {what} after it was unpublished")
        third = ok(review.submit(editor, item), f"submitting {what} again")
        _assert_renamed(_changes(admin, third["id"], what), renamed, again, f"{what} after an unpublish request")


@review.needs_file_changes_api
def test_api_func_014_review_changes_one_per_file(team, parents):
    """A file added after a send back is one change, not one per setting and column."""
    editor, admin = team["editor"], team["admin"]
    with review.record(editor, admin, "dataset", ORG, None) as item:
        first = ok(review.submit(editor, item), f"submitting dataset {item.id}")
        ok(review.send_back(admin, first["id"], ORG, "zz-auto: add a file"), "sending back")
        publish_ready.add_resource(editor.client, item.id, "zz-auto-second.csv", b"city,total\nPune,1\n")
        second = ok(review.submit(editor, item), f"resubmitting dataset {item.id}")
        found = _changes(admin, second["id"], f"dataset {item.id}")["changes"]
        assert [c["label"] for c in found] == ["File zz-auto-second.csv"], found
        lines = found[0]["after"].split("\n")
        assert found[0]["before"] == "" and {"Column city: Format: String", "Column total: Format: Integer"} <= set(lines), found
