# tests/provider/smoke/test_prv_032_editor_review_journey.py
#
# The review rule in the browser, on an event of test_org_5: its editor
# (account 4) sees Submit for review where Publish stood, the admin (account 5)
# sends it back with a note, the editor resubmits, the admin approves, and it is
# on the public /events page. The draft is made through the API by the editor and
# unpublished and deleted by the admin. Other review cases: test_prv_func_320
# and the API files test_api_func_011/012.

import uuid

import pytest

from pages.consumer.events_page import EventsPage
from pages.provider.event_editor_page import EventEditorPage
from pages.provider.review_page import ReviewPage
from pages.provider.route_i_page import RouteIPage
from tests.api import review
from tests.api.review import ADMIN, EDITOR, ORG, team_fixture  # noqa: F401 (fixture)

pytestmark = [pytest.mark.smoke, review.needs_review_api, review.needs_review_ui]


def test_prv_032_editor_submits_admin_sends_back_then_approves(driver, base_url, team):
    """
    Test Case ID: test_prv_032_editor_submits_admin_sends_back_then_approves
    Steps:
      1. Editor opens the Review step: no Publish or Unpublish; Submit for review -> "Sent for review", "In review"
      2. Admin: Approve & publish and Send back are offered; sends it back with a note
      3. Editor sees "Changes requested" and the note, and submits again
      4. Admin approves; the event is published and shows on the public /events page
    """
    editor, admin = team["editor"], team["admin"]
    slug = admin.org_slug(ORG)
    note = f"zz-auto: add the venue {uuid.uuid4().hex[:6]}"
    session, page = RouteIPage(driver), ReviewPage(driver)

    with review.record(editor, admin, "event", ORG) as event:
        name = review.state(admin, event)[1]

        def open_as(account):
            session.sign_in_as(base_url, account)
            page.open_event_review(base_url, slug, event.id)

        open_as(EDITOR)
        page.wait_for_button("Submit for review")
        assert page.publish_buttons() == [], f"The editor is offered {page.publish_buttons()}"
        public_slug = EventEditorPage(driver).preview_value("PUBLIC LINK")
        page.press("Submit for review")
        assert page.toast_shown("Sent for review"), "No 'Sent for review' toast"
        page.wait_for_text("In review")
        page.wait_for_button("Withdraw")
        assert page.publish_buttons() == [], f"The editor is offered {page.publish_buttons()} while it is in review"

        open_as(ADMIN)
        page.wait_for_button("Approve & publish")
        page.send_back(note)
        assert page.toast_shown("Sent back for changes"), "No 'Sent back for changes' toast"
        assert review.access(admin, event)["review"]["state"] == "CHANGES_REQUESTED"

        open_as(EDITOR)
        page.wait_for_text("Changes requested")
        page.wait_for_text(note)
        page.press("Submit for review")
        assert page.toast_shown("Sent for review"), "No 'Sent for review' toast on resubmitting"
        page.wait_for_button("Withdraw")

        open_as(ADMIN)
        page.press("Approve & publish")
        assert page.toast_shown("Approved and published"), "No 'Approved and published' toast"
        page.wait_with_timeout(30).until(lambda d: page.has_button("Published"), message="The step never showed Published")
        assert review.state(admin, event)[0] == "PUBLISHED"

        driver.delete_all_cookies()  # the public page, signed out
        public = EventsPage(driver).open_event(public_slug, base_url)
        assert name in public.detail_header_text(), f"/events/{public_slug} does not show {name!r}"
