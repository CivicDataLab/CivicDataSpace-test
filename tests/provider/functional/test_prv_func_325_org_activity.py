# tests/provider/functional/test_prv_func_325_org_activity.py
#
# The Activity page of an organisation: the admin's menu entry, one member's log,
# the filters and the CSV download, on a phone too; an editor has neither the
# menu entry nor the page; and a member's download from the dataset page is
# logged under their name. What is recorded and who may read it through the API
# is test_api_func_015. Records are made through the API and removed by the admin.

import time

import pytest

from locators.consumer.dataset_detail_locators import DatasetDetailLocators
from locators.provider.activity_locators import ActivityLocators
from pages.consumer.dataset_detail_page import DatasetDetailPage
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


@pytest.mark.timeout(360)
def test_prv_func_325c_type_and_date_filters(driver, base_url, team, slug):
    editor, admin = team["editor"], team["admin"]
    with review.record(editor, admin, "event", ORG) as event:
        title = review.state(admin, event)[1]
        RouteIPage(driver).sign_in_as(base_url, ADMIN)
        page = ActivityPage(driver)

        def searched():
            page.open(base_url, slug, "?view=all").wait_for_download_button()
            page.search(title)
            return page.wait_for_rows(lambda r: r and all(title in t for t in r),
                                      "the log never narrowed to the record", page.row_texts)

        everything = len(searched())
        page.filter_by("type", "Event")
        page.wait_for_rows(lambda r: len(r) == everything and all("Event" in t for t in r),
                           "filtering on Event lost rows of an event", page.row_texts)
        searched()
        page.filter_by("type", "Dataset").wait_for_no_match()
        searched()
        page.filter_dates(page.today(1), page.today(1)).wait_for_no_match()
        # From empty back to the rows, so the old table cannot pass for the new one.
        page.filter_dates(page.today(), page.today())
        page.wait_for_rows(lambda r: len(r) == everything and all(title in t for t in r),
                           "From and To set to today left today's rows out", page.row_texts)


def test_prv_func_325b_editor_has_no_menu_and_no_page(driver, base_url, team, slug):
    RouteIPage(driver).sign_in_as(base_url, EDITOR)
    page = ActivityPage(driver).open(base_url, slug, "?view=all")
    # Shows only once the page knows who may publish, so the absences below are settled ones.
    ReviewPage(driver).wait_for_text(ActivityLocators.ADMINS_ONLY)
    assert not ReviewPage(driver).has_nav_link("activity"), "an editor is offered the Activity page"
    assert not driver.find_elements(*ActivityLocators.DOWNLOAD) and not page.row_texts(), "an editor sees the log"


@pytest.mark.timeout(360)
def test_prv_func_325d_member_download_click_adds_one_named_row(driver, base_url, team, slug):
    editor, admin = team["editor"], team["admin"]
    dataset, _ = review.published_parent(admin, ORG)
    try:
        editor_id = str(user_id(editor))
        RouteIPage(driver).sign_in_as(base_url, EDITOR)
        page = DatasetDetailPage(driver)
        page.open(base_url, dataset)
        link = page.find(DatasetDetailLocators.FILE_DOWNLOAD)
        # Before the session has loaded the link is a plain one, with no token.
        page.wait_with_timeout(30).until(lambda d: d.execute_script(
            "return performance.getEntriesByName(location.origin + '/api/auth/session')"
            ".some((e) => e.responseEnd > 0)"), message="The page never loaded its session")
        time.sleep(2)  # nothing on the page shows that React has taken the session in
        driver.execute_script(
            "window.__link = null; const ask = window.fetch.bind(window);"
            "window.fetch = (url, opts) => ask(url, opts).then((r) => {"
            " if (String(url).includes('link=1')) window.__link = r.status; return r; });")
        link.click()
        status = page.wait_with_timeout(30).until(lambda d: d.execute_script("return window.__link"),
                                                  message="The click never asked for the file with the token")
        assert status == 200, f"asking for the file's link answered {status}"
        rows = [r for r in log.rows_of(admin, slug, "dataset", dataset) if r["action"] == "DOWNLOAD"]
        name = next(m["name"] for m in log.members(admin, slug) if m["id"] == editor_id)
    finally:
        review.remove(admin, review.Record("dataset", dataset, ORG))
    assert [(r["memberId"], r["memberName"], r["count"]) for r in rows] == [(editor_id, name, 1)], rows
