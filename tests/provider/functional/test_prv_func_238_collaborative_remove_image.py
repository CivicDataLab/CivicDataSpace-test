# tests/provider/functional/test_prv_func_238_collaborative_remove_image.py
#
# Collaborative About step: Remove on the Logo image clears the logo and leaves the
# cover image alone. Both images are uploaded through the API on a draft in the
# account's own org (deleted at teardown); the API is the judge of what Remove saved.

import uuid

import pytest

from pages.provider.route_o_image_field_page import ImageFieldPage
from tests.api.publish_ready import PNG_1PX, _upload

pytestmark = pytest.mark.functional

READ = "query($id: ID!){ collaborative(pk:$id){ logo { name } coverImage { name } } }"


def _images(api, co_id):
    body = api.gql(READ, {"id": co_id})
    assert not body.get("errors"), f"collaborative({co_id}) read failed: {body['errors']}"
    record = body["data"]["collaborative"]
    return bool(record["logo"] and record["logo"]["name"]), bool(record["coverImage"] and record["coverImage"]["name"])


def test_prv_func_238_remove_the_logo_keeps_the_cover(driver, base_url, logged_in_provider, provider_api, cleanup, writable_org):
    co_id = provider_api.create_draft("collaborative", f"zz-auto-im-{uuid.uuid4().hex[:8]}", writable_org)
    cleanup.track("collaborative", co_id, writable_org)
    provider_api._renew()
    for field in ("logo", "coverImage"):
        body = _upload(provider_api.client, "mutation($d: CollaborativeInputPartial!){ updateCollaborative(data:$d){ id } }",
                       {"d": {"id": co_id, field: None}}, f"variables.d.{field}", f"{field}.png", PNG_1PX)
        assert not body.get("errors"), f"uploading the {field} to collaborative {co_id} failed: {body['errors']}"
    assert _images(provider_api, co_id) == (True, True), f"collaborative {co_id} did not start with both images"

    driver.get(f"{base_url}/dashboard/organization/{provider_api.org_slug(writable_org)}/collaboratives/edit/{co_id}/about")
    page = ImageFieldPage(driver)
    assert page.has_image("Logo", timeout=30) and page.has_image("Cover Image"), f"collaborative {co_id}: the About step does not show both images"

    page.remove("Logo")
    seen = []
    try:
        page.wait_with_timeout(20).until(lambda d: seen.append(_images(provider_api, co_id)) or seen[-1] == (False, True))
    except Exception:
        pass
    assert seen and seen[-1] == (False, True), (
        f"collaborative {co_id}: after Remove on Logo the API holds (logo, cover) {seen[-1:]}, expected (False, True)")
    driver.refresh()
    assert not page.has_image("Logo", timeout=5) and page.has_image("Cover Image"), f"collaborative {co_id}: the Logo came back after a reload"
