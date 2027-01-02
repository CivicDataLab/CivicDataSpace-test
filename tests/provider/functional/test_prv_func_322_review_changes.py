# tests/provider/functional/test_prv_func_322_review_changes.py
#
# The admin's "Changes since the version submitted on ..." section on an event's
# Review & Publish step: absent on a first submission, and on a resubmission the
# removed words are struck through and the added ones marked, on a phone too.
# What is compared is test_api_func_014. Records are made through the API and
# removed by the admin.

import pytest
from selenium.webdriver.common.by import By

from pages.provider.review_page import ReviewPage
from pages.provider.route_i_page import RouteIPage
from tests.api import review
from tests.api.review import ADMIN, EDITOR, ORG, ok, team_fixture  # noqa: F401 (fixture)

pytestmark = [pytest.mark.functional, review.needs_changes_api, review.needs_changes_ui]

SECTION = (By.CSS_SELECTOR, "section[aria-label='Changes since the last review']")


def test_prv_func_322a_admin_sees_what_changed(driver, base_url, team):
    editor, admin = team["editor"], team["admin"]
    slug = admin.org_slug(ORG)
    with review.record(editor, admin, "event", ORG) as event:
        old = review.state(admin, event)[1]
        first = ok(review.submit(editor, event), f"submitting event {event.id}")
        RouteIPage(driver).sign_in_as(base_url, ADMIN)

        page = ReviewPage(driver).open_event_review(base_url, slug, event.id)
        page.wait_for_button("Approve & publish")
        assert not driver.find_elements(*SECTION), "A first submission shows a changes section"

        ok(review.send_back(admin, first["id"], ORG, "zz-auto: rename it"), "sending it back")
        new = review.title()
        ok(review.edit(editor, event, new), f"renaming event {event.id}")
        ok(review.submit(editor, event), f"resubmitting event {event.id}")

        page.open_event_review(base_url, slug, event.id)
        page.wait_for_text("Changes since the version submitted on")
        section = driver.find_element(*SECTION)
        assert [e.text for e in section.find_elements(By.TAG_NAME, "del")] == [old], section.text
        assert [e.text for e in section.find_elements(By.TAG_NAME, "ins")] == [new], section.text
        page.wait_for_button("Approve & publish")

        # Emulated: a Chrome window cannot be made this narrow.
        driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride",
                               {"width": 360, "height": 800, "deviceScaleFactor": 1, "mobile": False})
        try:
            page.wait.until(lambda d: d.execute_script("return window.innerWidth") == 360,
                            message="The page never became 360px wide")
            section = driver.find_element(*SECTION)
            driver.execute_script("arguments[0].scrollIntoView()", section)
            overflow = driver.execute_script(
                "return [arguments[0].scrollWidth - arguments[0].clientWidth,"
                " document.documentElement.scrollWidth - window.innerWidth]", section)
            assert overflow[0] <= 0 and overflow[1] <= 0, f"the page scrolls sideways on a phone: {overflow}"
        finally:
            driver.execute_cdp_cmd("Emulation.clearDeviceMetricsOverride", {})
