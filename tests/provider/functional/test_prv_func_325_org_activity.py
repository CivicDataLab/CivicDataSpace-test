# tests/provider/functional/test_prv_func_325_org_activity.py
#
# The Activity page of an organisation: the admin's menu entry, one member's log,
# the filters and the CSV download, on a phone too; an editor has neither the
# menu entry nor the page. What is recorded and who may read it through the API
# is test_api_func_015. The record is made through the API and removed by the admin.

import pytest

from locators.provider.activity_locators import ActivityLocators
from pages.provider.activity_page import ActivityPage
from pages.provider.review_page import ReviewPage
from pages.provider.route_i_page import RouteIPage
from tests.api import org_activity as log
from tests.api import review
from tests.api.collaborative_links import user_id
from tests.api.review import ADMIN, EDITOR, ORG, ok, team_fixture  # noqa: F401 (fixture)

pytestmark = [pytest.mark.functional, log.needs_activity_api, log.needs_activity_ui]


@pytest.fixture(scope="module")
def slug(team):
    """ORG's slug; skips when this backend has the log switched off."""
    found = team["admin"].org_slug(ORG)
    if log.enabled(team["admin"], found) is False:
        pytest.skip("the activity log is off on this backend (ORG_ACTIVITY_LOG_ENABLED)")
    return found


@pytest.mark.timeout(360)
def test_prv_func_325a_admin_reads_filters_and_downloads(driver, base_url, team, slug):
    editor, admin = team["editor"], team["admin"]
    with review.record(editor, admin, "event", ORG) as event:
        title = review.state(admin, event)[1]
        pending = ok(review.submit(editor, event), f"submitting event {event.id}")
        ok(review.approve(admin, pending["id"], ORG), f"approving event {event.id}")
        editor_id = str(user_id(editor))
        editor_name = next(m["name"] for m in log.members(admin, slug) if m["id"] == editor_id)
        RouteIPage(driver).sign_in_as(base_url, ADMIN)

        page = ActivityPage(driver).open(base_url, slug)
        page.open_member(editor_id, editor_name)
        assert ReviewPage(driver).has_nav_link("activity"), "the admin has no Activity menu entry"
        page.search(title)
        rows = page.wait_for_rows(lambda r: r and all(title in t for t in r),
                                  "the member's log never narrowed to the record", page.row_texts)
        assert any("Submitted for review" in t for t in rows), rows
        assert not any("Approved" in t for t in rows), f"the editor's log shows the admin's approval: {rows}"
        assert "Member" not in page.headers(), page.headers()

        page.open(base_url, slug).open_all_members()
        page.wait_for_download_button()
        page.search(title)
        page.wait_for_rows(lambda r: any("Approved" in t for t in r) and all(title in t for t in r),
                           "the log of everyone never narrowed to the record", page.row_texts)
        assert "Member" in page.headers(), page.headers()

        page.filter_by("action", "Submitted for review")
        rows = page.wait_for_rows(lambda r: len(r) == 1 and "Submitted for review" in r[0],
                                  "the action filter never left only the submission", page.row_texts)
        assert editor_name in rows[0] and "Event" in rows[0] and title in rows[0], rows

        content = page.download_csv()
        lines = content.lstrip("\ufeff").strip().splitlines()
        assert len(lines) == 2 and title in lines[1], f"the file does not hold the filtered row: {content}"

        # Emulated: a Chrome window cannot be made this narrow.
        driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride",
                               {"width": 360, "height": 800, "deviceScaleFactor": 1, "mobile": False})
        try:
            page.wait.until(lambda d: d.execute_script("return window.innerWidth") == 360,
                            message="The page never became 360px wide")
            for query in ("", "?view=all", f"?member={editor_id}"):
                page.open(base_url, slug, query)
                page.wait_for_rows(lambda r: any(t.strip() for t in r), f"no rows on {query or 'the members view'}", page.row_texts)
                assert page.sideways_overflow() <= 0, (
                    f"{query or 'the members view'} scrolls sideways on a phone by {page.sideways_overflow()}px")
        finally:
            driver.execute_cdp_cmd("Emulation.clearDeviceMetricsOverride", {})


def test_prv_func_325b_editor_has_no_menu_and_no_page(driver, base_url, team, slug):
    RouteIPage(driver).sign_in_as(base_url, EDITOR)
    page = ActivityPage(driver).open(base_url, slug, "?view=all")
    # Shows only once the page knows who may publish, so the absences below are settled ones.
    ReviewPage(driver).wait_for_text(ActivityLocators.ADMINS_ONLY)
    assert not ReviewPage(driver).has_nav_link("activity"), "an editor is offered the Activity page"
    assert not driver.find_elements(*ActivityLocators.DOWNLOAD) and not page.row_texts(), "an editor sees the log"
