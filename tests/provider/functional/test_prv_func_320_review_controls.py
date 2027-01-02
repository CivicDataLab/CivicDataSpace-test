# tests/provider/functional/test_prv_func_320_review_controls.py
#
# What each role is offered around a review, on events of test_org_5: the
# editor's listing rows and read-only steps while one waits or is live, Withdraw,
# the admin's buttons and the Reviews page. The submit/send back/approve journey is
# test_prv_032; the rules themselves are test_api_func_011/012. Records are made
# through the API and removed by the admin.

import pytest
from selenium.common.exceptions import TimeoutException

from pages.provider.listing_table_page import ListingTablePage
from pages.provider.review_page import ReviewPage
from pages.provider.route_i_page import RouteIPage
from tests.api import review
from tests.api.review import ADMIN, EDITOR, ORG, ok, team_fixture  # noqa: F401 (fixture)

pytestmark = [pytest.mark.functional, review.needs_review_api, review.needs_review_ui]


def _listed(driver, base_url, slug, name):
    """The editor's Events listing narrowed to `name`."""
    driver.get(f"{base_url}/dashboard/organization/{slug}/events")
    table = ListingTablePage(driver)
    table.status_counts()
    table.search(name)
    table.wait_for_rows(lambda rows: [r["title"] for r in rows] == [name], f"{name!r} is not listed")
    return table


def _wait_for_row_buttons(table, name, expected):
    seen = []

    def matches(_):
        # "Request unpublish" arrives with its own pull request (test_prv_func_321).
        seen[:] = [b for b in table.row_buttons(name, wait=0) if not b.startswith("Request unpublish")]
        return seen == expected

    try:
        table.wait_with_timeout(30).until(matches)
    except TimeoutException:
        raise AssertionError(f"{name!r} offers {seen}, expected {expected}") from None


def test_prv_func_320a_editor_while_in_review_and_withdraw(driver, base_url, team):
    editor, admin = team["editor"], team["admin"]
    slug = admin.org_slug(ORG)
    with review.record(editor, admin, "event", ORG) as event:
        name = review.state(admin, event)[1]
        ok(review.submit(editor, event), f"submitting event {event.id}")
        RouteIPage(driver).sign_in_as(base_url, EDITOR)

        table = _listed(driver, base_url, slug, name)
        _wait_for_row_buttons(table, name, ["Withdraw"])
        assert "In review" in table.row_texts()[0], table.row_texts()

        page = ReviewPage(driver).open_event_review(base_url, slug, event.id)
        page.wait_for_button("Withdraw")
        page.wait_for_text("In review")
        assert page.publish_buttons() == [], page.publish_buttons()
        assert not page.has_button("Save Changes"), "A pending event can still be saved from the Review step"
        driver.get(driver.current_url.rsplit("/", 1)[0] + "/details")
        page.wait_for_text("is in review, so your edits will not be saved")

        page.open_event_review(base_url, slug, event.id).press("Withdraw")
        assert page.toast_shown("Withdrawn from review"), "No 'Withdrawn from review' toast"
        page.wait_for_button("Submit for review")
        assert review.access(admin, event)["review"]["state"] == "WITHDRAWN"


def test_prv_func_320b_editor_cannot_touch_a_live_item(driver, base_url, team):
    editor, admin = team["editor"], team["admin"]
    slug = admin.org_slug(ORG)
    with review.record(editor, admin, "event", ORG) as event:
        name = review.state(admin, event)[1]
        ok(review.publish(admin, event), f"publishing event {event.id}")
        RouteIPage(driver).sign_in_as(base_url, EDITOR)

        page = ReviewPage(driver).open_event_review(base_url, slug, event.id)
        page.wait_for_text("Only an organisation admin can change or unpublish it")
        assert page.publish_buttons() == [], page.publish_buttons()
        assert not page.has_button("Submit for review") and not page.has_button("Save Changes")

        # By the sidebar, so the row is not judged before the app knows who may publish here.
        page.follow_nav_link("events")
        table = ListingTablePage(driver)
        table.status_counts()
        table.search(name)
        table.wait_for_rows(lambda rows: [r["title"] for r in rows] == [name], f"{name!r} is not listed")
        _wait_for_row_buttons(table, name, [])


def test_prv_func_320c_admin_keeps_publish_and_gets_approve(driver, base_url, team):
    editor, admin = team["editor"], team["admin"]
    slug = admin.org_slug(ORG)
    with review.record(editor, admin, "event", ORG) as event:
        RouteIPage(driver).sign_in_as(base_url, ADMIN)
        page = ReviewPage(driver).open_event_review(base_url, slug, event.id)
        page.wait_for_button("Publish")
        assert page.publish_buttons() == ["Publish"], page.publish_buttons()
        assert not page.has_button("Submit for review")
        assert page.has_button("Save Changes"), "The admin cannot save a draft from the Review step"

        ok(review.submit(editor, event), f"submitting event {event.id}")
        driver.refresh()
        page.wait_for_button("Approve & publish")
        assert page.has_button("Send back")
        assert page.publish_buttons() == [], f"A pending event also offers {page.publish_buttons()}"


def test_prv_func_320d_reviews_page_is_for_admins(driver, base_url, team):
    editor, admin = team["editor"], team["admin"]
    slug = admin.org_slug(ORG)
    with review.record(editor, admin, "event", ORG) as event:
        name = review.state(admin, event)[1]
        ok(review.submit(editor, event), f"submitting event {event.id}")
        signer = RouteIPage(driver)
        signer.sign_in_as(base_url, ADMIN)

        page = ReviewPage(driver).open_reviews(base_url, slug)
        text, href = page.review_row(name)
        assert "Event" in text, f"The review row does not say what kind it is: {text!r}"
        assert href.endswith(f"/events/edit/{event.id}/preview"), f"The review row opens {href}"
        assert page.has_nav_link("reviews"), "The admin has no Reviews entry in the organisation menu"

        signer.sign_in_as(base_url, EDITOR)
        page.open_reviews(base_url, slug).wait_for_text("Only organisation admins can review submissions.")
        assert not page.has_nav_link("reviews"), "The editor is offered the Reviews menu entry"
