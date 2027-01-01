# tests/provider/functional/test_prv_func_321_unpublish_requests.py
#
# Unpublish requests in the browser, on events of test_org_5: the editor asks from
# the publish step, the admin declines with a note, the editor asks again from the
# listing row, the admin approves. The rules are test_api_func_013. Records are
# made through the API and removed by the admin.

import pytest

from pages.provider.listing_table_page import ListingTablePage
from pages.provider.review_page import ReviewPage
from pages.provider.route_i_page import RouteIPage
from tests.api import review
from tests.api.review import ADMIN, EDITOR, ORG, ok, team_fixture  # noqa: F401 (fixture)

pytestmark = [pytest.mark.functional, review.needs_unpublish_api, review.needs_unpublish_ui]

WHY = "zz-auto: the dates have changed"
NO = "zz-auto: keep it until the new dates are confirmed"


def test_prv_func_321a_request_decline_request_again_approve(driver, base_url, team):
    editor, admin = team["editor"], team["admin"]
    slug = admin.org_slug(ORG)
    with review.record(editor, admin, "event", ORG) as event:
        name = review.state(admin, event)[1]
        ok(review.publish(admin, event), f"publishing event {event.id}")
        session, page = RouteIPage(driver), ReviewPage(driver)

        def open_as(account):
            session.sign_in_as(base_url, account)
            page.open_event_review(base_url, slug, event.id)

        open_as(EDITOR)
        page.press_with_note("Request unpublish", WHY)
        assert page.toast_shown("Unpublish requested"), "No 'Unpublish requested' toast"
        page.wait_for_button("Withdraw request")
        page.wait_for_text("Unpublish requested")
        assert page.publish_buttons() == [], page.publish_buttons()

        session.sign_in_as(base_url, ADMIN)
        text, _ = page.open_reviews(base_url, slug).review_row(name)
        assert "Unpublish" in text, f"The review row does not say it asks to unpublish: {text!r}"
        page.open_event_review(base_url, slug, event.id)
        page.wait_for_text(WHY)
        page.wait_for_button("Approve unpublish")
        page.press_with_note("Decline", NO)
        assert page.toast_shown("Request declined"), "No 'Request declined' toast"
        assert review.state(admin, event)[0] == "PUBLISHED", "Declining took the event down"

        open_as(EDITOR)
        page.wait_for_text(NO)
        page.wait_for_button("Request unpublish")
        page.follow_nav_link("events")
        table = ListingTablePage(driver)
        table.status_counts()
        table.search(name)
        table.wait_for_rows(lambda rows: [r["title"] for r in rows] == [name], f"{name!r} is not listed")
        table.row_action(name, "Request unpublish")
        page.fill_note(WHY)
        assert page.toast_shown("Unpublish requested"), "No 'Unpublish requested' toast from the listing"

        open_as(ADMIN)
        page.press("Approve unpublish")
        assert page.toast_shown("Unpublished"), "No 'Unpublished' toast"
        assert review.state(admin, event)[0] == "DRAFT"

        open_as(EDITOR)
        page.wait_for_button("Submit for review")
        assert not page.has_button("Request unpublish")


def test_prv_func_321b_a_declined_request_does_not_follow_the_draft(driver, base_url, team):
    editor, admin = team["editor"], team["admin"]
    slug = admin.org_slug(ORG)
    with review.record(editor, admin, "event", ORG) as event:
        ok(review.publish(admin, event), f"publishing event {event.id}")
        asked = ok(review.request_unpublish(editor, event, WHY), f"requesting to unpublish event {event.id}")
        ok(review.send_back(admin, asked["id"], ORG, NO), "declining the request")
        ok(review.publish(admin, event, on=False), f"unpublishing event {event.id}")
        RouteIPage(driver).sign_in_as(base_url, EDITOR)

        page = ReviewPage(driver).open_event_review(base_url, slug, event.id)
        page.wait_for_button("Submit for review")
        body = driver.find_element("tag name", "main").text
        assert NO not in body and "Changes requested" not in body, f"The draft still shows the declined request: {body}"
