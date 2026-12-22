# tests/provider/functional/test_prv_func_250_description_image_upload.py
#
# DataSpaceFrontend#585: the image button in the description editor sends the file
# from the browser straight to S3 and embeds its public URL. Only a real browser
# enforces the bucket's CORS rules (test_api_130 checks the headers themselves).
# Runs on a draft collaborative's About step; the draft is deleted at teardown.

import uuid
from pathlib import Path

import pytest

from pages.provider.rich_text_image_page import RichTextImagePage

pytestmark = [pytest.mark.functional, pytest.mark.deployed_pr("DataSpaceBackend#386"),
              pytest.mark.deployed_pr("DataSpaceFrontend#585", site="HOME_URL_DEV")]

IMAGE = Path(__file__).parents[2] / "data" / "sample_profile_image.png"


def test_prv_func_250_image_uploads_into_the_description(driver, base_url, logged_in_provider, provider_api, cleanup, writable_org):
    co_id = provider_api.create_draft("collaborative", f"zz-auto-im-{uuid.uuid4().hex[:8]}", writable_org)
    cleanup.track("collaborative", co_id, writable_org)
    driver.get(f"{base_url}/dashboard/organization/{provider_api.org_slug(writable_org)}/collaboratives/edit/{co_id}/about")

    page = RichTextImagePage(driver).upload(IMAGE)
    url = page.image_url()
    assert url, f"collaborative {co_id}: no image appeared in the description after the upload"
    assert url.startswith("https://"), f"the image was embedded as {url[:60]!r}, not by its public URL"

    page.leave_editor()
    saved = []

    def in_summary(_):
        body = provider_api.gql("query($id: ID!){ collaborative(pk:$id){ summary } }", {"id": co_id})
        assert not body.get("errors"), f"collaborative({co_id}) read failed: {body['errors']}"
        saved.append(body["data"]["collaborative"]["summary"] or "")
        return url in saved[-1]

    try:
        page.wait_with_timeout(20).until(in_summary)
    except Exception:
        pass
    assert saved and url in saved[-1], f"collaborative {co_id}: {url} is not in the saved summary {saved[-1:]}"
