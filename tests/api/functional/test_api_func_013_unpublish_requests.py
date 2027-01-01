# tests/api/functional/test_api_func_013_unpublish_requests.py
#
# An editor cannot unpublish their organization's live item, but may ask an admin
# to: for every kind, request, decline, request again, withdraw and approve, with
# the item public and locked while a request waits. Then who and what may not be
# requested. Publish reviews are test_api_func_011/012; accounts: tests/api/review.py.
# Not `readonly`: it writes.

import pytest

from tests.api import review
from tests.api.review import (ORG, UNPUB_REVIEW, VIEWER_ORG, assert_refused, ok, parents,  # noqa: F401 (fixtures)
                              team_fixture)

pytestmark = [pytest.mark.api, pytest.mark.functional, review.needs_unpublish_api]

WHY = "zz-auto: the figures are out of date"
NO = "zz-auto: keep it up until the new ones are in"


def _refused_call(body, what):
    """A call refused for a reason other than rights."""
    assert_refused(body, what, permission=False, top_level=True)


def _latest(api, item):
    found = review.access(api, item, UNPUB_REVIEW)["review"]
    return found["state"], found["action"]


@pytest.mark.parametrize("kind", list(review.KINDS))
def test_api_func_013_unpublish_request_lifecycle(team, parents, anon_graphql_client, kind):
    editor, admin = team["editor"], team["admin"]
    parent = parents(admin, ORG, kind)
    with review.record(editor, admin, kind, ORG, parent) as item:
        what = f"{kind} {item.id}"
        ok(review.publish(admin, item), f"publishing {what}")

        def live(step):
            assert review.state(admin, item)[0] == "PUBLISHED", f"{what} was taken down by {step}"
            assert review.visible(anon_graphql_client, item), f"{what} left the public side after {step}"

        def request():
            return ok(review.request_unpublish(editor, item, WHY), f"requesting to unpublish {what}")

        _refused_call(review.request_unpublish(editor, item, "   "), f"a request for {what} with a blank reason")
        first = request()
        assert (first["state"], first["action"], first["requestNote"], first["note"]) == (
            "PENDING", "UNPUBLISH", WHY, ""), first
        live("the request")
        _refused_call(review.request_unpublish(editor, item, WHY), f"a second request for {what}")
        for step, body in (("unpublishing", review.publish(editor, item, on=False)),
                           ("deleting", review.delete(editor, item)),
                           ("approving", review.approve(editor, first["id"], ORG)),
                           ("declining", review.send_back(editor, first["id"], ORG, NO))):
            assert_refused(body, f"editor {step} {what} while the request waits")
        # The older "not in draft status" check may answer first for an edit.
        assert_refused(review.edit(editor, item, review.title()), f"editor editing requested {what}", permission=False)
        live("the editor's attempts")
        queue = {r["id"]: r for r in ok(review.reviews_body(admin, ORG, "PENDING", UNPUB_REVIEW), "publishReviews")}
        assert queue.get(first["id"], {}).get("action") == "UNPUBLISH", f"{what}: the admin's queue has {queue.get(first['id'])}"

        # Declined: it stays live, the editor reads why and may ask again.
        _refused_call(review.send_back(admin, first["id"], ORG, "   "), f"declining {what} with a blank note")
        ok(review.send_back(admin, first["id"], ORG, NO), f"declining {what}")
        shown = review.access(editor, item, UNPUB_REVIEW)["review"]
        assert (shown["state"], shown["action"], shown["note"], shown["requestNote"]) == (
            "CHANGES_REQUESTED", "UNPUBLISH", NO, WHY), f"{what}: the editor is shown {shown}"
        live("the decline")

        second = request()
        assert ok(review.withdraw(editor, item), f"withdrawing {what}")["state"] == "WITHDRAWN"
        _refused_call(review.approve(admin, second["id"], ORG), f"approving the withdrawn request for {what}")
        live("the withdrawn request")

        third = request()
        assert ok(review.approve(admin, third["id"], ORG), f"approving the request for {what}")["state"] == "APPROVED"
        assert review.state(admin, item)[0] == "DRAFT", f"{what} is still published after approval"
        assert not review.visible(anon_graphql_client, item), f"unpublished {what} is still public"

        # Publishing again is an ordinary review; then the admin unpublishes without answering a request.
        again = ok(review.submit(editor, item), f"submitting {what} again")
        assert _latest(editor, item) == ("PENDING", "PUBLISH")
        ok(review.approve(admin, again["id"], ORG), f"approving {what} again")
        fourth = request()
        ok(review.publish(admin, item, on=False), f"admin unpublishing requested {what}")
        assert _latest(editor, item) == ("APPROVED", "UNPUBLISH"), f"{what}: the request still reads {_latest(editor, item)}"
        _refused_call(review.approve(admin, fourth["id"], ORG), f"approving the closed request for {what}")


@pytest.mark.parametrize("kind", list(review.KINDS))
def test_api_func_013_unpublish_request_refusals(team, parents, kind):
    editor, admin, outsider = team["editor"], team["admin"], team["outsider"]
    parent = parents(admin, ORG, kind)
    with review.record(editor, admin, kind, ORG, parent) as item:
        what = f"{kind} {item.id}"
        _refused_call(review.request_unpublish(editor, item, WHY), f"requesting to unpublish draft {what}")
        ok(review.publish(admin, item), f"publishing {what}")
        assert_refused(review.request_unpublish(outsider, item, WHY), f"outsider requesting to unpublish {what}")
        review_id = ok(review.request_unpublish(editor, item, WHY), f"requesting to unpublish {what}")["id"]
        for step, body in (("approving", review.approve(outsider, review_id, ORG)),
                           ("approving as their own org's admin", review.approve(outsider, review_id, team["outsider_org"])),
                           ("declining", review.send_back(outsider, review_id, team["outsider_org"], NO)),
                           ("withdrawing", review.withdraw(outsider, item))):
            assert_refused(body, f"outsider {step} the request for {what}")
        assert _latest(admin, item) == ("PENDING", "UNPUBLISH")
        assert review.state(admin, item)[0] == "PUBLISHED"


def test_api_func_013_view_only_member_cannot_request(team):
    publisher, viewer = team["editor"], team["viewer"]  # account 4 administers this org, account 5 views it
    with review.record(publisher, publisher, "event", VIEWER_ORG) as item:
        ok(review.publish(publisher, item), f"publishing event {item.id}")
        assert_refused(review.request_unpublish(viewer, item, WHY), f"viewer requesting to unpublish event {item.id}")
        assert review.access(publisher, item)["review"] is None


def test_api_func_013_individual_item_has_no_request(team):
    person = team["editor"]
    with review.record(person, person, "event", None) as item:
        ok(review.publish(person, item), f"publishing individual event {item.id}")
        _refused_call(review.request_unpublish(person, item, WHY), f"requesting to unpublish individual event {item.id}")
        assert review.state(person, item)[0] == "PUBLISHED"
