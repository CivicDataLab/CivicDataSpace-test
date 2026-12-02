# tests/provider/functional/test_prv_func_249_profile_picture_remove.py
#
# Profile page: Remove on a SAVED profile picture / organization logo must delete it
# (DataSpaceFrontend#578: today it only shows an "isn't available yet" toast; the
# backend also skips a null image, DataSpaceBackend#361).
#
# The picture belongs to a shared account and nothing can clear a saved one today, so
# the Remove tests never upload one: they run only when this account (or test_org_4)
# already has a saved image, keep its bytes, and put it back through the UI in a
# finally block (asserting the restore). The control, Remove on a picked but unsaved
# file, works today and proves the Remove button and the page object can pass.

import os
import tempfile

import pytest
import requests

from pages.provider.profile_picture_page import ProfilePictureFieldPage
from pages.provider.route_j_page import RouteJPage

pytestmark = pytest.mark.functional

ME = "{ me { profilePicture { url } } }"
ORGS = "{ organizations { name logo { url } } }"


def _user_picture(api):
    return ((api.gql(ME)["data"]["me"] or {}).get("profilePicture") or {}).get("url")


def _org_logo(api, org):
    body = api.gql(ORGS)
    rec = next((o for o in body["data"]["organizations"] if o["name"] == org), None)
    return ((rec or {}).get("logo") or {}).get("url")


def _bytes(url):
    r = requests.get(url, timeout=30)
    assert r.status_code == 200, f"downloading {url} gave {r.status_code}"
    return r.content


def _case(kind, base_url, logged_in_provider, provider_api, writable_org):
    """(profile url, input id, reader of the API's current image url)."""
    if kind == "user":
        url = f"{RouteJPage(logged_in_provider.driver).individual_base(logged_in_provider)}/profile"
        return url, "profile-picture", lambda: _user_picture(provider_api)
    if writable_org != "test_org_4":
        pytest.skip(f"the organization-logo case needs test_org_4 as the writable org, got {writable_org!r}")
    url = f"{base_url}/dashboard/organization/{provider_api.org_slug(writable_org)}/profile"
    return url, "organization-logo", lambda: _org_logo(provider_api, writable_org)


@pytest.fixture(params=["user", "org"])
def target(request, driver, base_url, logged_in_provider, provider_api, writable_org):
    url, field_id, read = _case(request.param, base_url, logged_in_provider, provider_api, writable_org)
    original = read()
    if not original:
        pytest.skip(f"{request.param}: no saved picture/logo on this account to remove; the test never uploads one "
                    "(nothing can clear it again), so the owner must seed one first")
    return request.param, url, field_id, read, original, _bytes(original)


def _open(driver, url, field_id):
    driver.get(url)
    page = ProfilePictureFieldPage(driver, field_id)
    page.is_loaded()
    page.wait_for_saved_image()
    return page


def _restore(driver, url, field_id, read, original_bytes, kind):
    current = read()
    if current and _bytes(current) == original_bytes:
        return
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "original.png")
        with open(path, "wb") as f:
            f.write(original_bytes)
        driver.get(url)
        page = ProfilePictureFieldPage(driver, field_id)
        page.is_loaded()
        page.pick(path)
        assert page.has_preview(), f"{kind}: restoring the picture, the picked file shows no preview at {url}"
        page.click_save()
    now = read()
    assert now and _bytes(now) == original_bytes, f"{kind}: restoring the original picture at {url} failed, API holds {now!r}"


def test_prv_func_249a_remove_on_an_unsaved_file_restores_the_saved_picture(driver, target, sample_profile_image_path):
    kind, url, field_id, read, original, _ = target
    page = _open(driver, url, field_id)
    shown = page.saved_src()
    page.pick(sample_profile_image_path)
    assert page.has_preview(), f"{kind}: the picked file shows no preview at {url}"
    page.click_remove()
    page.wait_with_timeout(10).until(lambda d: not page.has_preview(), message=f"{kind}: Remove left the preview at {url}")
    assert page.saved_src() == shown, f"{kind}: after Remove on an unsaved file the saved image {shown} was replaced by {page.saved_src()}"
    assert read() == original, f"{kind}: the API's saved image changed without Save"


def test_prv_func_249b_remove_on_a_saved_picture_deletes_it(driver, target):
    kind, url, field_id, read, original, original_bytes = target
    try:
        page = _open(driver, url, field_id)
        page.click_remove()
        toast = page.unavailable_toast_shown()
        try:
            page.click_save()
        except Exception:
            pass
        seen = []
        try:
            page.wait_with_timeout(20).until(lambda d: seen.append(read()) or not seen[-1])
        except Exception:
            pass
        assert not toast, f"{kind}: Remove on the saved picture only showed an 'isn't available yet' toast at {url}"
        assert seen and not seen[-1], f"{kind}: after Remove and Save the API still holds the picture {seen[-1:]} (was {original})"
    finally:
        _restore(driver, url, field_id, read, original_bytes, kind)
