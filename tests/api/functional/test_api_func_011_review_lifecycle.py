# tests/api/functional/test_api_func_011_review_lifecycle.py
#
# An organization's item from draft to live under the review rule, for every
# kind, once on a draft the editor made and once on the admin's: the editor can
# never publish or unpublish it, submits it, loses edit rights while it waits,
# gets it back with a note, resubmits, withdraws, and the admin's approval is
# what makes it public. One walk per (kind, author) because each step starts
# where the last one ended, and dev allows 1000 POSTs an hour per address.
# Role cases and side doors are in test_api_func_012. Accounts: tests/api/review.py.
# Not `readonly`: it writes.

import pytest

from tests.api import review
from tests.api.review import ORG, VIEWER_ORG, assert_refused, ok, parents, team_fixture  # noqa: F401 (fixtures)

pytestmark = [pytest.mark.api, pytest.mark.functional, review.needs_review_api]

NOTE = "zz-auto: please add the source"


def _refused_call(body, what):
    """A review call the contract refuses for a reason other than rights."""
    assert_refused(body, what, permission=False, top_level=True)


@pytest.mark.parametrize("author", ["editor", "admin"])
@pytest.mark.parametrize("kind", list(review.KINDS))
def test_api_func_011_review_lifecycle(team, parents, anon_graphql_client, kind, author):
    editor, admin = team["editor"], team["admin"]
    parent = parents(admin, ORG, kind)
    with review.record(team[author], admin, kind, ORG, parent) as item:
        what = f"{kind} {item.id} (made by the {author})"
        name = review.state(admin, item)[1]

        def still(status, step):
            assert review.state(admin, item) == (status, name), (
                f"{what}: after {step} it reads {review.state(admin, item)}, expected {(status, name)}")

        # A draft: the editor may neither publish nor unpublish it.
        assert_refused(review.publish(editor, item), f"editor publishing {what}")
        if kind != "aimodel":  # its unpublish is a plain update, which an editor may send for a draft
            assert_refused(review.publish(editor, item, on=False), f"editor unpublishing draft {what}")
        still("DRAFT", "the editor's direct publish and unpublish")

        # Submitted: pending, private and frozen for the editor.
        first = ok(review.submit(editor, item), f"submitting {what}")
        assert (first["state"], first["itemType"], first["itemId"]) == ("PENDING", review.KINDS[kind][0], str(item.id)), first
        assert first["datasetId"] == item.parent, f"{what}: the review names dataset {first['datasetId']}, not {item.parent}"
        assert first["itemTitle"] == name and first["submittedByName"] and first["reviewedByName"] is None, first
        still("DRAFT", "submitting")
        assert not review.visible(anon_graphql_client, item), f"{what} is public while it waits for review"
        _refused_call(review.submit(editor, item), f"a second submit of {what}")
        for step, body in (("publishing", review.publish(editor, item)),
                           ("unpublishing", review.publish(editor, item, on=False)),
                           ("editing", review.edit(editor, item, review.title())),
                           ("deleting", review.delete(editor, item))):
            assert_refused(body, f"editor {step} pending {what}")
        still("DRAFT", "the editor's attempts on a pending item")
        for step, body in (("approving", review.approve(editor, first["id"], ORG)),
                           ("approving with the header of the org they administer",
                            review.approve(editor, first["id"], VIEWER_ORG)),
                           ("sending back", review.send_back(editor, first["id"], ORG, NOTE))):
            assert_refused(body, f"editor {step} {what}", top_level=True)
        seen = review.access(editor, item)
        assert (seen["canPublish"], seen["review"]["id"], seen["review"]["state"]) == (False, first["id"], "PENDING"), seen
        assert review.access(admin, item)["canPublish"] is True, f"the admin cannot publish {what}"
        queue = ok(review.reviews_body(admin, ORG, "PENDING"), "publishReviews")
        assert first["id"] in [r["id"] for r in queue], f"{what} is not in the organization's pending reviews"

        # Sent back with a note: the editor may work on it again.
        _refused_call(review.send_back(admin, first["id"], ORG, "   "), f"sending back {what} with a blank note")
        back = ok(review.send_back(admin, first["id"], ORG, NOTE), f"sending back {what}")
        assert (back["state"], back["note"]) == ("CHANGES_REQUESTED", NOTE) and back["reviewedByName"], back
        shown = review.access(editor, item)["review"]
        assert (shown["state"], shown["note"]) == ("CHANGES_REQUESTED", NOTE), f"{what}: the editor is shown {shown}"
        _refused_call(review.approve(admin, first["id"], ORG), f"approving the closed review of {what}")
        renamed = review.title()
        ok(review.edit(editor, item, renamed), f"editor editing {what} after it was sent back")
        name = renamed
        still("DRAFT", "the editor's edit")

        # Resubmitted, withdrawn, and submitted once more.
        second = ok(review.submit(editor, item), f"resubmitting {what}")
        assert second["state"] == "PENDING", second
        assert ok(review.withdraw(editor, item), f"withdrawing {what}")["state"] == "WITHDRAWN"
        _refused_call(review.approve(admin, second["id"], ORG), f"approving the withdrawn review of {what}")
        still("DRAFT", "withdrawing")
        third = ok(review.submit(editor, item), f"submitting {what} again")

        # Approval publishes it.
        done = ok(review.approve(admin, third["id"], ORG), f"approving {what}")
        assert done["state"] == "APPROVED" and done["reviewedByName"], done
        still("PUBLISHED", "approval")
        # The same read that showed nothing while it waited.
        assert review.visible(anon_graphql_client, item), f"approved {what} is not public"

        # Live: only the admin may take it down or change it.
        assert_refused(review.publish(editor, item, on=False), f"editor unpublishing live {what}")
        assert_refused(review.delete(editor, item), f"editor deleting live {what}")
        # The older "not in draft status" check may answer first for an edit.
        assert_refused(review.edit(editor, item, review.title()), f"editor editing live {what}", permission=False)
        _refused_call(review.submit(editor, item), f"submitting live {what}")
        still("PUBLISHED", "the editor's attempts on a live item")
        ok(review.publish(admin, item, on=False), f"admin unpublishing {what}")
        still("DRAFT", "the admin's unpublish")
