# tests/api/smoke/test_api_085_provider_endpoint_public_only.py
#
# DataSpaceBackend#315: an AI model provider's endpoint URL must point to a public
# internet address. Saving one that points at the server itself or a private
# network is refused, on create and on edit (GHSA-43xr-8hfp-wx79).
#
# Uses a model this test creates. Not `readonly`: it writes, and it runs only
# where the fix is deployed.

import os
import uuid

import pytest

from utils.provider_api import ProviderAPI

pytestmark = [pytest.mark.api, pytest.mark.smoke, pytest.mark.deployed_pr("DataSpaceBackend#315")]

PUBLIC = "https://api.example.com/v1/predict"
NOT_PUBLIC = {"loopback": "http://127.0.0.1:8000/", "private": "http://10.0.0.1/", "link-local": "http://169.254.169.254/"}
CREATE = "mutation($i: CreateVersionProviderInput!){ createVersionProvider(input:$i){ success errors { nonFieldErrors } data { id } } }"
UPDATE = "mutation($i: UpdateVersionProviderInput!){ updateVersionProvider(input:$i){ success errors { nonFieldErrors } data { id } } }"
REFUSAL = "must point to a public internet address"


def _owner():
    email, password = os.getenv("TEST_EMAIL_4"), os.getenv("TEST_PASSWORD_4")
    if not (email and password):
        pytest.skip("TEST_EMAIL_4/TEST_PASSWORD_4 not set")
    return ProviderAPI(email, password)


def _ok(body, name):
    assert "errors" not in body, body["errors"]
    payload = body["data"][name]
    assert payload["success"], payload
    return payload["data"]


def _refused(body, name):
    """True only when the save failed on the public-address check, not on some other error."""
    payload = (body.get("data") or {}).get(name) or {}
    return not payload.get("success") and any(REFUSAL in m for m in (payload.get("errors") or {}).get("nonFieldErrors") or [])


@pytest.fixture(scope="module")
def version():
    owner = _owner()
    model = _ok(owner.gql("mutation($i: CreateAIModelInput!){ createAiModel(input:$i){ success data { id } } }",
                          {"i": {"modelType": "TEXT_GENERATION", "provider": "CUSTOM", "name": f"qa-ssrf-{uuid.uuid4().hex[:10]}",
                                 "displayName": "[qa] provider endpoint check"}}), "createAiModel")
    model_id = int(model["id"])
    try:
        version = _ok(owner.gql("mutation($i: CreateAIModelVersionInput!){ createAiModelVersion(input:$i){ success data { id } } }",
                                {"i": {"modelId": model_id, "version": "1.0"}}), "createAiModelVersion")
        provider = _ok(owner.gql(CREATE, {"i": {"versionId": int(version["id"]), "provider": "CUSTOM", "apiAuthType": "NONE", "apiEndpointUrl": PUBLIC}}),
                       "createVersionProvider")
        yield owner, int(version["id"]), int(provider["id"])
    finally:
        owner.gql("mutation($id: Int!){ deleteAiModel(modelId:$id){ success } }", {"id": model_id})


@pytest.mark.parametrize("kind", NOT_PUBLIC)
def test_create_refuses_a_non_public_endpoint(version, kind):
    owner, version_id, _ = version
    body = owner.gql(CREATE, {"i": {"versionId": version_id, "provider": "CUSTOM", "apiEndpointUrl": NOT_PUBLIC[kind]}})
    assert _refused(body, "createVersionProvider"), f"a provider with a {kind} endpoint was not refused as non-public: {body} (GHSA-43xr-8hfp-wx79)"


@pytest.mark.parametrize("kind", NOT_PUBLIC)
def test_edit_refuses_a_non_public_endpoint(version, kind):
    owner, _, provider_id = version
    body = owner.gql(UPDATE, {"i": {"id": provider_id, "apiEndpointUrl": NOT_PUBLIC[kind]}})
    assert _refused(body, "updateVersionProvider"), f"a provider edit to a {kind} endpoint was not refused as non-public: {body} (GHSA-43xr-8hfp-wx79)"
