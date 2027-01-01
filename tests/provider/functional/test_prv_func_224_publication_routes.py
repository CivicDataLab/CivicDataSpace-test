# tests/provider/functional/test_prv_func_224_publication_routes.py
#
# Every signed-in publication route, opened by URL as the individual and as the
# organisation's admin: the preview, the new-publication steps, the edit steps and
# the listing must show the draft the API holds, not just load. An account with no
# role in the organisation is refused its edit page. Drafts are deleted at teardown.

import os
import re
import time
import uuid

import pytest

from pages.home_page import HomePage
from pages.provider.listing_table_page import ListingTablePage
from pages.provider.route_l_routes_page import RouteLPage
from tests.api import publications as P

pytestmark = pytest.mark.functional

SCOPES = ["individual", "org"]
DESCRIPTION = "Route check description written by an automated test"
VIDEO = "https://youtu.be/dQw4w9WgXcQ"


def _draft(driver, open_listing, provider_api, cleanup, writable_org, scope):
    """(page, dashboard base URL, publication id, title) for a draft owned by `scope`."""
    title = f"zz-auto-rt-{uuid.uuid4().hex[:8]}"
    org = writable_org if scope == "org" else None
    pid = provider_api.create_draft("publication", title, org_name=org)
    cleanup.track("publication", pid, org)
    P.update(provider_api.client, pid, org=org, description=DESCRIPTION)
    P.add_youtube(provider_api.client, pid, VIDEO)
    open_listing(scope, "Publications")
    base = re.sub(r"/publications.*", "", driver.current_url)
    assert re.search(r"/dashboard/(self|organization)/[^/]+$", base), f"Unexpected dashboard URL {driver.current_url}"
    return RouteLPage(driver), base, pid, title


@pytest.mark.parametrize("scope", SCOPES)
def test_prv_func_224a_preview_shows_the_draft(driver, open_listing, provider_api, cleanup, writable_org, scope):
    page, base, pid, title = _draft(driver, open_listing, provider_api, cleanup, writable_org, scope)
    url = f"{base}/publications/preview/{pid}"
    text = page.open(url, "This is how the publication will look once published.", title, DESCRIPTION)
    assert "YouTube video" in text, f"{url}: the draft's video is not on the preview: {text[-500:]!r}"
    assert "CC BY 4.0 (Attribution)" in text, f"{url}: the draft's licence is not on the preview"
    assert "Publication not found" not in text, f"{url}: the preview reported the draft missing"


@pytest.mark.parametrize("scope", SCOPES)
def test_prv_func_224b_edit_steps_show_the_draft(driver, open_listing, provider_api, cleanup, writable_org, scope):
    page, base, pid, title = _draft(driver, open_listing, provider_api, cleanup, writable_org, scope)
    edit = f"{base}/publications/edit/{pid}"

    page.open(edit, "Upload Files", title)
    assert driver.current_url.split("?")[0] == f"{edit}/files", f"{edit} did not redirect to Files: {driver.current_url}"
    page.open(f"{edit}/files", "Files (1)", "Upload Files")

    details = f"{edit}/details"
    page.open(details, "Basic Information", "Resource Name")
    assert page.wait_for_value("resourceName", title), f"{details}: the name field does not hold {title!r}"
    assert page.wait_for_value("description", DESCRIPTION, "textarea"), f"{details}: the description is not shown"

    publish = f"{edit}/publish"
    text = page.open(publish, "Review & Publish", "Check your information before making this content available publicly.")
    assert title in text and "Needs attention" in text, f"{publish}: expected the title and a not-ready review: {text[-500:]!r}"
    assert "Add at least one contributor." in text, f"{publish}: the missing contributor is not reported"


@pytest.mark.parametrize("scope", SCOPES)
def test_prv_func_224c_new_publication_steps_open_empty(driver, open_listing, provider_api, cleanup, writable_org, scope):
    page, base, _, _ = _draft(driver, open_listing, provider_api, cleanup, writable_org, scope)
    new = f"{base}/publications/new"
    text = page.open(new, "Upload Files", "Untitled Publication")
    assert driver.current_url.split("?")[0] == f"{new}/files", f"{new} did not redirect to Files: {driver.current_url}"
    assert "Files (1)" not in text and "Files (" not in text.split("Files (0)")[0], f"{new}/files lists files for a new record"

    details = f"{new}/details"
    page.open(details, "Basic Information", "Resource Name", "Untitled Publication")
    assert page.value_of("resourceName") == "", f"{details}: the name is not empty: {page.value_of('resourceName')!r}"
    assert page.value_of("description", "textarea") == "", f"{details}: the description is not empty"


@pytest.mark.parametrize("scope", SCOPES)
def test_prv_func_224d_listing_shows_the_draft_with_its_edit_route(driver, open_listing, provider_api, cleanup, writable_org, scope):
    page, base, pid, title = _draft(driver, open_listing, provider_api, cleanup, writable_org, scope)
    text = page.open(f"{base}/publications", "Create Publication", title)
    assert "Draft" in text, f"{base}/publications: the draft {title!r} is not marked Draft"
    ListingTablePage(driver).row_action(title, "Edit")
    page.wait_with_timeout(30).until(
        lambda d: f"/publications/edit/{pid}" in d.current_url, f"Edit on {title!r} did not open /publications/edit/{pid}"
    )


def test_prv_func_224e_account_without_a_role_is_refused_the_edit_page(driver, base_url, provider_api, cleanup, writable_org, outsider):
    """The outsider has no role in the organisation: its draft's name and description must not be shown."""
    title = f"zz-auto-rt-{uuid.uuid4().hex[:8]}"
    pid = provider_api.create_draft("publication", title, org_name=writable_org)
    cleanup.track("publication", pid, writable_org)
    P.update(provider_api.client, pid, org=writable_org, description=DESCRIPTION)
    slug = provider_api.org_slug(writable_org)
    email, password = os.getenv(f"TEST_EMAIL_{outsider}"), os.getenv(f"TEST_PASSWORD_{outsider}")
    if not (email and password):
        pytest.skip(f"TEST_EMAIL_{outsider} / TEST_PASSWORD_{outsider} not set")
    home = HomePage(driver, base_url)
    home.load()
    home.go_to_login(flow="provider", email=email, password=password, reuse_session=False)
    page = RouteLPage(driver)
    url = f"{base_url.rstrip('/')}/dashboard/organization/{slug}/publications/edit/{pid}/details"
    driver.get(url)
    page.wait_with_timeout(30).until(lambda d: d.execute_script("return document.readyState") == "complete")
    time.sleep(8)  # the page asks for the draft after load; give a refusal time to show
    text = driver.find_element("tag name", "body").text
    values = page.values_of_inputs()
    assert title not in text and title not in values, f"{url}: a user with no role in {writable_org} was shown the draft's name"
    assert DESCRIPTION not in text and DESCRIPTION not in values, f"{url}: a user with no role was shown the draft's description"
