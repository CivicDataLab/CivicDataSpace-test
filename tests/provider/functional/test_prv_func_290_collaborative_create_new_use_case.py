# tests/provider/functional/test_prv_func_290_collaborative_create_new_use_case.py
#
# Create Use Case on a collaborative's Resources card opens the use case's own
# editor in the drawer (DataSpaceFrontend#617). Closing it leaves a draft of the
# collaborative's organization linked, and the provider still on the Content step.
# The API is the judge of the link and of what was made.

import uuid

import pytest
from selenium.webdriver.common.by import By

from pages.provider.create_collaborative_page import CreateCollaborativePage
from pages.provider.create_usecase_page import CreateUsecasePage
from tests.api import collaborative_links as links

pytestmark = [pytest.mark.functional, pytest.mark.deployed_pr("DataSpaceFrontend#617", site="HOME_URL_DEV")]

READ = """query($c: ID!){ collaborative(pk:$c){ useCases { id title status organization { id } } } }"""


def linked(api, collaborative_id):
    body = api.gql(READ, {"c": collaborative_id})
    assert not body.get("errors"), f"reading collaborative {collaborative_id} failed: {body['errors']}"
    return body["data"]["collaborative"]["useCases"]


def test_prv_func_290_create_new_use_case_links_it(driver, base_url, logged_in_provider, provider_api, cleanup,
                                                   writable_org):
    cid = provider_api.create_draft("collaborative", f"zz-auto-newuc-{uuid.uuid4().hex[:8]}", writable_org)
    cleanup.track("collaborative", cid, writable_org)
    driver.get(f"{base_url}/dashboard/organization/{provider_api.org_slug(writable_org)}/collaboratives/edit/{cid}/content")
    page = CreateCollaborativePage(driver)
    page.wait_for_editor()
    title = f"zz-auto-newuc-{uuid.uuid4().hex[:8]}"

    page.open_editor("Create Use Case")
    try:
        with page.in_editor("Create Use Case"):
            editor = CreateUsecasePage(driver)
            editor.enter_title(title)
            editor.wait_until_synced()
            page.js_click((By.CSS_SELECTOR, "a[aria-label='Close editor']"))
        page.wait_for_no_drawer(60)
        assert page.is_connected("Use Cases", title), f"{title!r} is not listed under Use Cases after it was made"
        assert driver.current_url.split("?")[0].endswith(f"/collaboratives/edit/{cid}/content"), (
            f"making a use case left the Content step for {driver.current_url}")
        made = linked(provider_api, cid)
        got = [(u["title"], u["status"], str((u["organization"] or {}).get("id"))) for u in made]
        assert got == [(title, "DRAFT", str(links.orgs(provider_api)[writable_org]))], got
    finally:
        for use_case in linked(provider_api, cid):
            cleanup.track("usecase", use_case["id"], writable_org)
