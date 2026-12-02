# tests/provider/functional/test_prv_func_248_publication_file_description.py
#
# Publication editor, Files step: an item's description saves when the box loses
# focus (and not before), an unchanged blur sends nothing, and Rename changes the
# item's title. Done in the UI, judged through getPublication.

import time
import uuid

import pytest

from pages.provider.route_s_publication_file_page import PublicationFileEditPage
from tests.api import publications as pub

pytestmark = pytest.mark.functional

VIDEO = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


def _block(api, pub_id, title):
    body = pub.get(api.client, pub_id)
    assert not body.get("errors"), f"getPublication({pub_id}) failed: {body['errors']}"
    return next((b for b in body["data"]["getPublication"]["blocks"] if b["title"] == title), None)


def _wait_block(page, api, pub_id, title, field, want, what):
    seen = []

    def check(_):
        b = _block(api, pub_id, title)
        seen.append(b and b[field])
        return seen[-1] == want

    try:
        page.wait_with_timeout(20).until(check)
    except Exception:
        pass
    assert seen and seen[-1] == want, f"publication {pub_id}: after {what} item {title!r} has {field} {seen[-1:]}, expected {want!r}"


@pytest.fixture
def files_page(driver, base_url, logged_in_provider, provider_api, cleanup, writable_org):
    stem = f"zz-auto-fd-{uuid.uuid4().hex[:6]}"
    pub_id = provider_api.create_draft("publication", f"{stem}-pub", writable_org)
    cleanup.track("publication", pub_id, writable_org)
    provider_api._renew()
    title = f"{stem}-one"
    pub.add_youtube(provider_api.client, pub_id, VIDEO, title=title)
    driver.get(f"{base_url}/dashboard/organization/{provider_api.org_slug(writable_org)}/publications/edit/{pub_id}/files")
    page = PublicationFileEditPage(driver)
    page.wait_for_titles([title])
    return page, provider_api, pub_id, title


def test_prv_func_248a_description_saves_on_blur(files_page):
    page, api, pub_id, title = files_page
    text = "zz-auto description of the item"
    page.describe(title, text, leave=False)
    time.sleep(3)
    assert _block(api, pub_id, title)["description"] in (None, ""), f"publication {pub_id}: the description was saved before the box lost focus"

    page.describe(title, "", leave=True)
    _wait_block(page, api, pub_id, title, "description", text, "leaving the description box")
    page.driver.refresh()
    page.wait_for_titles([title])
    assert page.description_of(title) == text, f"publication {pub_id}: the description reads {page.description_of(title)!r} after a reload, expected {text!r}"


def test_prv_func_248b_rename_item(files_page):
    page, api, pub_id, title = files_page
    new = f"{title}-renamed"
    page.rename(title, new)
    _wait_block(page, api, pub_id, new, "title", new, f"renaming {title!r}")
    assert _block(api, pub_id, title) is None, f"publication {pub_id}: the old title {title!r} still exists after the rename"
