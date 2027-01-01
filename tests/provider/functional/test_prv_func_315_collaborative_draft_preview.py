# tests/provider/functional/test_prv_func_315_collaborative_draft_preview.py
#
# Preview Collaborative on a draft's Review & Publish step (DataSpaceFrontend#608): its
# owner sees the draft's public page, and the same link answers 404 without a session
# and to a signed-in admin of another organization (DataSpaceBackend#411).

import uuid

import pytest
import requests
from selenium.webdriver.common.by import By

from pages.provider.create_collaborative_page import CreateCollaborativePage
from pages.provider.route_i_page import RouteIPage
from tests.api import collaborative_links as links

pytestmark = pytest.mark.functional

PREVIEW = (By.XPATH, "//a[normalize-space()='Preview Collaborative']")
HEADING = (By.CSS_SELECTOR, "main h1")
ROLES = "{ me { email organizationMemberships { role { name } organization { name } } } }"
SESSION = "const done = arguments[0]; fetch('/api/auth/session').then(r => r.json()).then(s => done(s?.user?.email), e => done(String(e)))"
STATUS = "const done = arguments[0]; fetch(location.href).then(r => done(r.status), e => done(String(e)))"
SECRET = "qa-matrix publish check"  # the description links.ready gives the draft
VIEWER = 5  # a view-only member of links.ORG (see test_api_056)


def test_prv_func_315_owner_previews_a_draft_and_nobody_else_can(
        driver, base_url, logged_in_provider, provider_api, writable_org, outsider):
    other = links.account(outsider).gql(ROLES)["data"]["me"]
    roles = {m["organization"]["name"]: m["role"]["name"] for m in other["organizationMemberships"]}
    assert writable_org not in roles and "admin" in roles.values(), (
        f"account {outsider} must be an admin elsewhere with no role in {writable_org}, has {roles}")

    name = f"zz-auto-preview-{uuid.uuid4().hex[:8]}"
    cid = links.ready(provider_api, "collaborative", writable_org, name)
    try:
        slug = provider_api.org_slug(writable_org)
        driver.get(f"{base_url}/dashboard/organization/{slug}/collaboratives/edit/{cid}/publish")
        page = CreateCollaborativePage(driver)
        wait = page.wait_with_timeout(40)
        link = wait.until(lambda d: d.find_element(*PREVIEW))
        href = link.get_attribute("href")
        tabs = set(driver.window_handles)
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'})", link)
        link.click()
        wait.until(lambda d: set(d.window_handles) - tabs, message="Preview opened no new tab")
        driver.switch_to.window((set(driver.window_handles) - tabs).pop())

        def text():
            return driver.execute_script("return document.body ? document.body.innerText : ''")

        wait.until(lambda d: name in text() or "Page not found" in text(),
                   message=f"{href} shows neither the draft nor a 404")
        shown = [h.text.strip() for h in driver.find_elements(*HEADING)]
        assert name in shown, f"the owner's preview {href} shows {text()[:200]!r}, not {name!r}"

        assert SECRET in text(), f"the owner's preview {href} does not show the draft's description"

        anonymous = requests.get(href, timeout=60)
        assert anonymous.status_code == 404, f"{href} answers {anonymous.status_code} without a session"
        # The 404 page repeats its own address, which holds the title; look for text only the draft has.
        assert SECRET not in anonymous.text, f"{href} gives the draft's description to an anonymous visitor"
        assert name not in anonymous.text.replace(href.rsplit("/", 1)[-1], ""), f"{href} names the draft to an anonymous visitor"

        RouteIPage(driver).sign_in_as(base_url, outsider)
        driver.get(href)
        wait.until(lambda d: name in text() or "Page not found" in text(),
                   message=f"{href} shows account {outsider} neither the draft nor a 404")
        # Without a live session this would only repeat the anonymous check.
        signed_in = driver.execute_async_script(SESSION)
        assert (signed_in or "").lower() == other["email"].lower(), f"the browser is not signed in as account {outsider}"
        assert SECRET not in driver.page_source, f"{href} gives the draft to account {outsider}, an admin of another organization"
        status = driver.execute_async_script(STATUS)
        assert status == 404, f"{href} answers {status} to account {outsider}, an admin of another organization"
    finally:
        links.remove(provider_api, "collaborative", cid, writable_org)


def test_prv_func_315b_view_only_member_cannot_open_a_colleagues_draft(driver, base_url, logged_in_provider):
    """DataSpaceBackend#411: neither its Preview link nor its editor shows the draft; the admin's Preview does."""
    admin = links.account(links.OWNER)
    name = f"zz-auto-preview-{uuid.uuid4().hex[:8]}"
    cid = links.ready(admin, "collaborative", links.ORG, name)
    try:
        org = admin.org_slug(links.ORG)
        url_slug = admin.gql("query($i: ID!){ collaborative(pk: $i){ urlSlug } }", {"i": cid})["data"]["collaborative"]["urlSlug"]
        preview = f"{base_url}/collaboratives/{url_slug}"
        page = RouteIPage(driver)
        page.sign_in_as(base_url, links.OWNER)
        assert SECRET in page.open(preview, expect=[SECRET], timeout=40), f"the admin's preview {preview} does not show the draft"

        page.sign_in_as(base_url, VIEWER)
        text = page.open(preview, expect=["Page not found", SECRET], timeout=40)
        assert "Page not found" in text and SECRET not in text, f"a view-only member opening {preview} got {text[:300]!r}"

        listing = f"{base_url}/dashboard/organization/{org}/collaboratives"
        text = page.open(listing, expect=[name], timeout=15)
        assert "collaborative" in text.lower(), f"{listing} did not load for a view-only member: {text[:300]!r}"
        assert name not in text, f"{listing} lists a colleague's draft to a view-only member"

        editor = f"{listing}/edit/{cid}/about"
        text = page.open(editor, expect=[name, SECRET], timeout=15)
        values = driver.execute_script("return [...document.querySelectorAll('input,textarea')].map(e => e.value).join(' ')")
        assert name not in text + values and SECRET not in text + values, f"{editor} shows a colleague's draft to a view-only member"
    finally:
        links.remove(admin, "collaborative", cid, links.ORG)
