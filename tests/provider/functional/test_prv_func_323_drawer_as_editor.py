# tests/provider/functional/test_prv_func_323_drawer_as_editor.py
#
# An editor adds an event from a Collaborative's Add Resource drawer: the drawer's
# event editor offers Submit for review, never Publish, and on closing the event is
# connected as a draft that waits for the admin. Accounts: tests/api/review.py.

import pytest
from selenium.webdriver.common.by import By

from pages.provider.create_collaborative_page import CreateCollaborativePage
from pages.provider.event_editor_page import EventEditorPage
from pages.provider.review_page import ReviewPage
from pages.provider.route_i_page import RouteIPage
from tests.api import collaborative_links as links
from tests.api import review
from tests.api.review import EDITOR, ORG, team_fixture  # noqa: F401 (fixture)

pytestmark = [pytest.mark.functional, review.needs_review_ui,
              pytest.mark.deployed_pr("DataSpaceFrontend#616", site="HOME_URL_DEV")]


def test_prv_func_323a_editor_submits_an_event_from_the_drawer(driver, base_url, team):
    editor, admin = team["editor"], team["admin"]
    slug = admin.org_slug(ORG)
    with review.record(editor, admin, "collaborative", ORG, complete=False) as collab:
        name = review.title()
        made = []
        try:
            RouteIPage(driver).sign_in_as(base_url, EDITOR)
            driver.get(f"{base_url}/dashboard/organization/{slug}/collaboratives/edit/{collab.id}/content")
            page = CreateCollaborativePage(driver)
            assert page.has_resources_card()
            page.open_new("Add Event")
            with page.in_editor():
                form = EventEditorPage(driver)
                form.fill(name, "zz-auto Hall", "2030-01-01", "2030-01-02", "https://lu.ma/embed/event/evt-zzauto/simple")
                form.press_continue()
                inner = ReviewPage(driver)
                inner.wait_for_button("Submit for review")
                assert inner.publish_buttons() == [], inner.publish_buttons()
                inner.press("Submit for review")
                inner.wait_for_button("Withdraw")
                page.js_click((By.CSS_SELECTOR, "a[aria-label='Close editor']"))
            page.wait_for_no_drawer(60)
            assert page.is_connected("Events", name, timeout=30), f"{name!r} is not listed under Events"

            made = links.read(admin, collab.id, "events { id status name }")["events"]
            assert [(e["name"], e["status"]) for e in made] == [(name, "DRAFT")], made
            event = review.Record("event", made[0]["id"], ORG)
            assert review.access(admin, event)["review"]["state"] == "PENDING"
        finally:
            for row in made:
                event = review.Record("event", row["id"], ORG)
                review.withdraw(admin, event)
                review.remove(admin, event)
