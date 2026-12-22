# tests/api/smoke/test_api_130_asset_upload_round_trip.py
#
# DataSpaceBackend#386, the signed-in half of test_api_129: requestAssetUpload ->
# POST to S3 -> confirmAssetUpload -> the public URL serves the image -> deleteAssets.
# The browser reads S3's answer cross-origin, so the bucket's CORS rules must allow
# POST from the frontend. They live in the AWS console, not in a repo: on 2026-12-22
# the dev bucket had none, and only a browser would have noticed.

import os
from pathlib import Path

import pytest
import requests

from tests.api import collaborative_links as links

pytestmark = [pytest.mark.api, pytest.mark.smoke, pytest.mark.deployed_pr("DataSpaceBackend#386")]

IMAGE = (Path(__file__).parents[2] / "data" / "sample_profile_image.png").read_bytes()
REQUEST = ("mutation($c: String!, $u: AssetUsage!, $n: String){ requestAssetUpload(contentType: $c, usedIn: $u, name: $n){ "
           "success errors { nonFieldErrors } data { url fields { name value } asset { id } } } }")
CONFIRM = "mutation($a: UUID!){ confirmAssetUpload(assetId: $a){ success errors { nonFieldErrors } data { url } } }"
DELETE = "mutation($a: [UUID!]!){ deleteAssets(assetIds: $a){ success errors { nonFieldErrors } } }"


@pytest.fixture(scope="module")
def owner():
    return links.account(links.OWNER)


@pytest.fixture
def frontend():
    origin = os.getenv("HOME_URL_DEV", "").rstrip("/")
    if not origin:
        pytest.skip("HOME_URL_DEV not set")
    return origin


def call(owner, query, variables):
    body = owner.gql(query, variables)
    assert not body.get("errors"), f"{query[:60]}... failed: {body['errors']}"
    return next(iter(body["data"].values()))


@pytest.fixture
def upload(owner):
    """A requested upload; its asset is deleted afterwards (ids already gone are skipped)."""
    result = call(owner, REQUEST, {"c": "image/png", "u": "DATASETS", "n": links.title("asset")})
    assert result["success"], f"requestAssetUpload was refused: {result['errors']}"
    yield result["data"]
    deleted = call(owner, DELETE, {"a": [result["data"]["asset"]["id"]]})
    assert deleted["success"], f"deleteAssets failed: {deleted['errors']}"


def send(upload, content, origin):
    """POST the file the way the editor does: every signed field, then `file` last."""
    return requests.post(upload["url"], data={f["name"]: f["value"] for f in upload["fields"]},
                         files={"file": ("image.png", content, "image/png")}, headers={"Origin": origin}, timeout=60)


def test_api_130a_image_goes_to_s3_and_is_served_publicly(owner, upload, frontend):
    sent = send(upload, IMAGE, frontend)
    assert sent.ok, f"S3 refused the presigned POST: {sent.status_code} {sent.text[:300]}"
    allowed = sent.headers.get("Access-Control-Allow-Origin")
    assert allowed in (frontend, "*"), f"{upload['url']} has no CORS rule for POST from {frontend} (Allow-Origin {allowed!r})"

    confirmed = call(owner, CONFIRM, {"a": upload["asset"]["id"]})
    assert confirmed["success"], f"confirmAssetUpload was refused: {confirmed['errors']}"
    served = requests.get(confirmed["data"]["url"], timeout=60)
    assert served.ok and served.content == IMAGE, (
        f"{confirmed['data']['url']} answered {served.status_code} with {len(served.content)} bytes, uploaded {len(IMAGE)}")


def test_api_130b_html_named_png_is_refused(owner, upload, frontend):
    sent = send(upload, b"<!doctype html><script>alert(1)</script>", frontend)
    assert sent.ok, f"S3 refused the presigned POST: {sent.status_code} {sent.text[:300]}"
    confirmed = call(owner, CONFIRM, {"a": upload["asset"]["id"]})
    assert confirmed["success"] is False and not confirmed["data"], f"an HTML file was published as an image: {confirmed}"
    assert "not an allowed image" in str(confirmed["errors"]), f"refused for another reason: {confirmed['errors']}"


def test_api_130c_bucket_refuses_an_unknown_origin(upload):
    resp = requests.options(upload["url"], timeout=30, headers={
        "Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    assert "Access-Control-Allow-Origin" not in resp.headers, f"the bucket allows any origin to POST: {dict(resp.headers)}"
