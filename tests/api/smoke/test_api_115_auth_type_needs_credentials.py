# tests/api/smoke/test_api_115_auth_type_needs_credentials.py
#
# A version provider whose auth type needs credentials (BEARER, API_KEY, BASIC,
# OAUTH2, CUSTOM) must be refused when created, or switched to that type, with
# no apiKey and no apiHeaders; with a key it is saved and read back. NONE needs
# none. Fake credentials only; URLs only on example.org; no /call/ endpoint.
#
# The owner (account 5) builds a draft model with one version in its
# organization; it is deleted at teardown. Not `readonly`: it writes.

import pytest

from tests.api.aimodel_files import ORG, OWNER, account, data, delete, ok, run, unique_name

pytestmark = [pytest.mark.api, pytest.mark.smoke]

NEEDS_CREDENTIALS = ["BEARER", "API_KEY", "BASIC", "OAUTH2", "CUSTOM"]
# Basic authentication takes the key as username:password (DataSpaceBackend#363's fix refuses anything else).
def _key(auth):
    return "user-test:key-test-not-real" if auth == "BASIC" else "key-test-not-real"


RESULT = "success errors { nonFieldErrors } data { id apiAuthType apiKey }"
NEW_VERSION = "mutation($i: CreateAIModelVersionInput!){ createAiModelVersion(input:$i){ success errors { nonFieldErrors } data { id } } }"
NEW_PROVIDER = "mutation($i: CreateVersionProviderInput!){ createVersionProvider(input:$i){ %s } }" % RESULT
UPDATE_PROVIDER = "mutation($i: UpdateVersionProviderInput!){ updateVersionProvider(input:$i){ %s } }" % RESULT
READ = "query($m: Int!){ getAiModel(modelId:$m){ versions { providers { id apiAuthType apiKey } } } }"
URL = "https://example.org/v1"


@pytest.fixture(scope="module")
def owner():
    return account(OWNER)


@pytest.fixture(scope="module")
def parts(owner):
    model = int(owner.create_draft("aimodel", unique_name(), ORG))
    try:
        version = ok(owner.gql(NEW_VERSION, {"i": {"modelId": model, "version": "1.0"}}), "createAiModelVersion", f"model {model}")["id"]
        yield {"model": model, "version": version}
    finally:
        delete(owner, "aimodel", model)


def _refused(body):
    payload = (body.get("data") or {}).get("createVersionProvider") or (body.get("data") or {}).get("updateVersionProvider")
    return "errors" in body or not payload or not payload["success"]


def _stored(owner, parts, provider_id):
    versions = data(run(owner, READ, {"m": parts["model"]}), "getAiModel", f"model {parts['model']}")["versions"]
    return next((p for v in versions for p in v["providers"] if p["id"] == provider_id), None)


@pytest.mark.parametrize("auth", NEEDS_CREDENTIALS)
def test_create_without_credentials_is_refused(owner, parts, auth):
    body = owner.gql(NEW_PROVIDER, {"i": {"versionId": parts["version"], "provider": "CUSTOM", "apiEndpointUrl": URL, "apiAuthType": auth}})
    assert _refused(body), f"createVersionProvider on version {parts['version']} saved auth type {auth} with no apiKey and no apiHeaders: {body}"


@pytest.mark.parametrize("auth", NEEDS_CREDENTIALS)
def test_create_with_credentials_is_saved(owner, parts, auth):
    sent = {"versionId": parts["version"], "provider": "CUSTOM", "apiEndpointUrl": URL, "apiAuthType": auth, "apiKey": _key(auth)}
    created = ok(owner.gql(NEW_PROVIDER, {"i": sent}), "createVersionProvider", f"version {parts['version']} {auth}")
    stored = _stored(owner, parts, created["id"])
    assert stored and (stored["apiAuthType"], stored["apiKey"]) == (auth, _key(auth)), (
        f"provider {created['id']} on version {parts['version']} read back {stored} after saving {auth} with a key")


def test_none_needs_no_credentials(owner, parts):
    ok(owner.gql(NEW_PROVIDER, {"i": {"versionId": parts["version"], "provider": "CUSTOM", "apiEndpointUrl": URL, "apiAuthType": "NONE"}}),
       "createVersionProvider", f"version {parts['version']} NONE")


@pytest.fixture
def keyless(owner, parts):
    return ok(owner.gql(NEW_PROVIDER, {"i": {"versionId": parts["version"], "provider": "CUSTOM", "apiEndpointUrl": URL, "apiAuthType": "NONE"}}),
              "createVersionProvider", f"version {parts['version']} NONE")["id"]


@pytest.mark.parametrize("auth", NEEDS_CREDENTIALS)
def test_switch_to_auth_type_without_credentials_is_refused(owner, parts, keyless, auth):
    body = owner.gql(UPDATE_PROVIDER, {"i": {"id": keyless, "apiAuthType": auth}})
    assert _refused(body), f"updateVersionProvider on provider {keyless} (version {parts['version']}) switched a key-less provider to {auth} with no credentials: {body}"


@pytest.mark.parametrize("auth", NEEDS_CREDENTIALS)
def test_switch_to_auth_type_with_credentials_is_saved(owner, parts, keyless, auth):
    ok(owner.gql(UPDATE_PROVIDER, {"i": {"id": keyless, "apiAuthType": auth, "apiKey": _key(auth)}}), "updateVersionProvider", f"provider {keyless} {auth}")
    stored = _stored(owner, parts, keyless)
    assert stored and (stored["apiAuthType"], stored["apiKey"]) == (auth, _key(auth)), f"provider {keyless} read back {stored} after switching to {auth} with a key"
