# tests/provider/functional/test_prv_func_215_usecase_dashboard.py
#
# Use case Builder, Embedded Dashboard: Save Dashboard stores the pasted link
# as the use case's one dashboard (named after the use case), a second save
# replaces that link in place instead of adding another, and a refused host
# saves nothing. Read back through usecaseDashboards (test_api_090 covers the
# mutations). The draft is made through the API in the account's own org and
# deleted at teardown, which removes its dashboard.

import uuid

import pytest

from pages.provider.create_usecase_page import CreateUsecasePage

pytestmark = pytest.mark.functional

ALLOWED = "https://public.tableau.com/views/zz-auto-{}"
REFUSED = "https://zz-auto-not-allowed.example.com/{}"
LIST = "query($u: Int!){ usecaseDashboards(usecaseId:$u){ id name link } }"


def _dashboards(provider_api, uc_id):
    body = provider_api.gql(LIST, {"u": int(uc_id)})
    assert not body.get("errors"), f"usecaseDashboards({uc_id}) failed: {body['errors']}"
    return [(d["id"], d["name"], d["link"]) for d in body["data"]["usecaseDashboards"]]


def _wait_dashboards(page, provider_api, uc_id, check, what):
    seen = []
    try:
        page.wait_with_timeout(20).until(lambda d: seen.append(_dashboards(provider_api, uc_id)) or check(seen[-1]))
    except Exception:
        pass
    assert seen and check(seen[-1]), f"use case {uc_id}: after {what} the API holds the dashboards {seen[-1:]}"
    return seen[-1]


@pytest.fixture
def builder(driver, base_url, logged_in_provider, provider_api, cleanup, writable_org):
    title = f"zz-auto-uc-{uuid.uuid4().hex[:8]}"
    uc_id = provider_api.create_draft("usecase", title, writable_org)
    cleanup.track("usecase", uc_id, writable_org)
    driver.get(f"{base_url}/dashboard/organization/{provider_api.org_slug(writable_org)}/usecases/edit/{uc_id}/builder")
    return CreateUsecasePage(driver).wait_for_editor(), uc_id, title


def test_prv_func_215a_dashboard_is_saved_and_replaced(builder, provider_api):
    page, uc_id, title = builder
    first, second = ALLOWED.format(uuid.uuid4().hex[:8]), ALLOWED.format(uuid.uuid4().hex[:8])

    page.save_dashboard(first)
    [(dash_id, name, link)] = _wait_dashboards(page, provider_api, uc_id, lambda rows: len(rows) == 1, f"saving {first}")
    assert (name, link) == (title, first), f"use case {uc_id}: dashboard {dash_id} saved as {(name, link)}, expected {(title, first)}"

    page.reload()  # so the editor knows the saved dashboard; 215c covers saving again at once
    page.save_dashboard(second)
    rows = _wait_dashboards(page, provider_api, uc_id, lambda rows: [r[2] for r in rows] == [second], f"saving {second}")
    assert rows[0][0] == dash_id, f"use case {uc_id}: a second save added dashboard {rows[0][0]} instead of updating {dash_id}"

    page.reload()
    # the input is there before the saved dashboard has loaded into it
    page.wait_with_timeout(30).until(lambda d: page.dashboard_value() == second,
                                     message=f"use case {uc_id}: Dashboard URL never read {second} after a reload")


def test_prv_func_215b_refused_host_saves_nothing(builder, provider_api):
    page, uc_id, _ = builder
    link = REFUSED.format(uuid.uuid4().hex[:8])
    page.save_dashboard(link)
    assert page.is_text_shown("This dashboard link is not allowed.", timeout=15), (
        f"use case {uc_id}: Dashboard URL did not refuse {link}")
    page.wait_until_synced(confirm=False)
    assert _dashboards(provider_api, uc_id) == [], f"use case {uc_id}: the refused link {link} was saved"


def test_prv_func_215c_double_press_saves_one_dashboard(builder, provider_api):
    """Only one dashboard is allowed, also when Save Dashboard is pressed twice."""
    page, uc_id, _ = builder
    page.save_dashboard(ALLOWED.format(uuid.uuid4().hex[:8]), presses=2)
    page.wait_until_synced(confirm=False)
    rows = _wait_dashboards(page, provider_api, uc_id, lambda rows: rows, "a double press on Save Dashboard")
    assert len(rows) == 1, f"use case {uc_id}: a double press saved {len(rows)} dashboards: {rows}"
