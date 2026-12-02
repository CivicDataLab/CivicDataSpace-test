# tests/provider/functional/test_prv_func_239_usecase_remove_thumbnail.py
#
# Use case Builder step: Remove on the thumbnail clears it. The image is uploaded
# through the API on a draft in the account's own org (deleted at teardown); the API
# is the judge of what Remove saved, and the thumbnail must stay gone after a reload.

import uuid

import pytest

from pages.provider.route_o_image_field_page import ImageFieldPage
from tests.api.publish_ready import add_logo

pytestmark = pytest.mark.functional

READ = "query($id: ID!){ useCase(pk:$id){ logo { name } } }"


def _has_logo(api, uc_id):
    body = api.gql(READ, {"id": uc_id})
    assert not body.get("errors"), f"useCase({uc_id}) read failed: {body['errors']}"
    logo = body["data"]["useCase"]["logo"]
    return bool(logo and logo["name"])


def test_prv_func_239_remove_the_thumbnail(driver, base_url, logged_in_provider, provider_api, cleanup, writable_org):
    uc_id = provider_api.create_draft("usecase", f"zz-auto-th-{uuid.uuid4().hex[:8]}", writable_org)
    cleanup.track("usecase", uc_id, writable_org)
    provider_api._renew()
    add_logo(provider_api.client, "UseCase", uc_id)
    assert _has_logo(provider_api, uc_id), f"use case {uc_id} did not start with a thumbnail"

    driver.get(f"{base_url}/dashboard/organization/{provider_api.org_slug(writable_org)}/usecases/edit/{uc_id}/builder")
    page = ImageFieldPage(driver)
    assert page.has_image(timeout=30), f"use case {uc_id}: the Builder step shows no thumbnail to remove"

    page.remove()
    seen = []
    try:
        page.wait_with_timeout(20).until(lambda d: seen.append(_has_logo(provider_api, uc_id)) or seen[-1] is False)
    except Exception:
        pass
    assert seen and seen[-1] is False, f"use case {uc_id}: after Remove on the thumbnail the API still holds a logo"
    driver.refresh()
    assert not page.has_image(timeout=5), f"use case {uc_id}: the thumbnail came back after a reload"
