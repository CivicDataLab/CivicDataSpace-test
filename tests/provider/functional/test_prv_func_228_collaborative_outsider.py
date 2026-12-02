# tests/provider/functional/test_prv_func_228_collaborative_outsider.py
#
# An account with no role in the organization must be refused the organization's
# collaborative editor (About and Content steps). The org's admin opens the same URLs
# first and must get the editor. Known failure: DataSpaceFrontend#574.
# The draft is deleted at teardown.

import uuid

import pytest

from pages.provider.route_i_page import RouteIPage
from pages.provider.route_j_page import RouteJPage
from tests.provider.functional.test_prv_func_219_dataset_routes import OUTSIDER

pytestmark = pytest.mark.functional

STEPS = ("about", "content")


def test_prv_func_228a_collaborative_editor_is_refused_to_an_account_with_no_role(
    driver, base_url, logged_in_provider, provider_api, cleanup, writable_org
):
    title = f"zz-auto-co-out-{uuid.uuid4().hex[:8]}"
    cid = provider_api.create_draft("collaborative", title, writable_org)
    cleanup.track("collaborative", cid, writable_org)
    base = f"{base_url}/dashboard/organization/{provider_api.org_slug(writable_org)}/collaboratives/edit/{cid}"
    page = RouteJPage(driver)

    page.open(f"{base}/about", "/about", ["Basic Information", "Review & Publish"], values={"title": title})
    page.open(f"{base}/content", "/content", ["Review & Publish"])

    RouteIPage(driver).sign_in_as(base_url, OUTSIDER)
    for step in STEPS:
        url = f"{base}/{step}"
        page.driver.get(url)
        page.wait_for_text("Review & Publish", 20)
        text = page.main_text()
        assert "Review & Publish" not in text and title not in text and page.input_value("title") != title, (
            f"account {OUTSIDER} (no role in {writable_org}) was given the collaborative editor at {url}: {text[:300]!r}")
