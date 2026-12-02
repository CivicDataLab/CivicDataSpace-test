# tests/provider/functional/test_prv_func_235_publication_files_order_remove.py
#
# Publication editor, Files step: the arrows reorder the items and Delete removes
# one after a confirm. Two YouTube items are added through the API, the UI acts, and
# the API's block list (order by position) is the judge. The draft is made in the
# account's own org through the API and deleted at teardown.

import uuid

import pytest

from pages.provider.route_o_publication_files_page import PublicationFilesPage
from tests.api import publications as pub

pytestmark = pytest.mark.functional

VIDEO = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


def _order(api, pub_id):
    body = pub.get(api.client, pub_id)
    assert not body.get("errors"), f"getPublication({pub_id}) failed: {body['errors']}"
    blocks = sorted(body["data"]["getPublication"]["blocks"], key=lambda b: b["position"])
    return [b["title"] for b in blocks]


def _wait_order(page, api, pub_id, want, what):
    seen = []
    try:
        page.wait_with_timeout(20).until(lambda d: seen.append(_order(api, pub_id)) or seen[-1] == want)
    except Exception:
        pass
    assert seen and seen[-1] == want, f"publication {pub_id}: after {what} the API orders {seen[-1:]}, expected {want}"


def test_prv_func_235_reorder_and_remove_files(driver, base_url, logged_in_provider, provider_api, cleanup, writable_org):
    stem = f"zz-auto-fl-{uuid.uuid4().hex[:6]}"
    pub_id = provider_api.create_draft("publication", f"{stem}-pub", writable_org)
    cleanup.track("publication", pub_id, writable_org)
    first, second = f"{stem}-one", f"{stem}-two"
    provider_api._renew()
    for title in (first, second):
        pub.add_youtube(provider_api.client, pub_id, VIDEO, title=title)
    assert _order(provider_api, pub_id) == [first, second], f"publication {pub_id} did not start as [first, second]"

    driver.get(f"{base_url}/dashboard/organization/{provider_api.org_slug(writable_org)}/publications/edit/{pub_id}/files")
    page = PublicationFilesPage(driver)
    page.wait_for_titles([first, second])

    page.move(first, "Move down")
    page.wait_for_titles([second, first])
    _wait_order(page, provider_api, pub_id, [second, first], "moving the first item down")

    page.remove(second)
    _wait_order(page, provider_api, pub_id, [first], f"removing {second!r}")
    driver.refresh()
    page.wait_for_titles([first])
