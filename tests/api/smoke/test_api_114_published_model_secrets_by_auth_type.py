# tests/api/smoke/test_api_114_published_model_secrets_by_auth_type.py
#
# Credentials saved with the auth types that have no UI path (BASIC, OAUTH2,
# CUSTOM) and with a Huggingface token come back only to people who can edit
# the model. Others read the published model with those fields null, and the
# saved values appear nowhere in getAiModel or GET /api/aimodels/<id>/
# (api_062 checks the same for a CUSTOM / BEARER provider; api_107 for
# endpoint headers).
#
# The owner (account 5) publishes a model in its organization for the length
# of the module; it is deleted at teardown. Not `readonly`: it writes.

import json
import os

import pytest
import requests

from tests.api.aimodel_files import ORG, OUTSIDER, OWNER, account, anonymous, data, delete, ok, run, unique_name

pytestmark = [pytest.mark.api, pytest.mark.smoke]

SECRET_KEY = f"user-test:{unique_name()}-key-test-not-real"  # username:password, as BASIC now requires
SECRET_HF = f"hf_{unique_name()}_not_real"
SECRET_HEADER = f"{unique_name()}-header-not-real"
CASES = [("BASIC", "CUSTOM"), ("OAUTH2", "LLAMA_CUSTOM"), ("CUSTOM", "HUGGINGFACE")]
RESULT = "success errors { nonFieldErrors } data { id }"
NEW_VERSION = "mutation($i: CreateAIModelVersionInput!){ createAiModelVersion(input:$i){ %s } }" % RESULT
NEW_PROVIDER = "mutation($i: CreateVersionProviderInput!){ createVersionProvider(input:$i){ %s } }" % RESULT
PUBLISH = "mutation($i: UpdateAIModelInput!){ updateAiModel(input:$i){ %s } }" % RESULT
READ = ("query($m: Int!){ getAiModel(modelId:$m){ id versions { providers { id apiAuthType apiKey apiKeyPrefix "
        "hfAuthToken apiHeaders } } } }")


@pytest.fixture(scope="module")
def owner():
    return account(OWNER)


@pytest.fixture(scope="module")
def published(owner):
    model = int(owner.create_draft("aimodel", unique_name(), ORG))
    try:
        version = ok(owner.gql(NEW_VERSION, {"i": {"modelId": model, "version": "1.0"}}), "createAiModelVersion", f"model {model}")["id"]
        for auth, provider in CASES:
            ok(owner.gql(NEW_PROVIDER, {"i": {"versionId": version, "provider": provider, "apiAuthType": auth,
                                              "apiEndpointUrl": "https://example.org/v1", "apiKey": SECRET_KEY,
                                              "hfAuthToken": SECRET_HF, "apiHeaders": {"X-Zz-Auto": SECRET_HEADER}}}),
               "createVersionProvider", f"version {version} {auth}")
        ok(owner.gql(PUBLISH, {"i": {"id": model, "isPublic": True, "status": "ACTIVE"}}), "updateAiModel", f"model {model}")
        assert data(run(anonymous(), READ, {"m": model}), "getAiModel", f"model {model}"), (
            f"model {model} is not public after updateAiModel(isPublic, ACTIVE), so the checks below would prove nothing")
        yield model
    finally:
        delete(owner, "aimodel", model)


def _providers(body, model):
    found = data(body, "getAiModel", f"model {model}")
    return [p for v in found["versions"] for p in v["providers"]]


def test_owner_reads_the_saved_credentials(owner, published):
    providers = _providers(owner.gql(READ, {"m": published}), published)
    assert {p["apiAuthType"] for p in providers} == {a for a, _ in CASES}, f"model {published} lists providers {providers}"
    assert all(p["apiKey"] == SECRET_KEY and p["hfAuthToken"] == SECRET_HF and p["apiHeaders"] == {"X-Zz-Auto": SECRET_HEADER}
               for p in providers), f"the owner of model {published} does not read back the saved credentials: {providers}"


@pytest.mark.parametrize("who", ["outsider", "anonymous"])
def test_others_get_no_credentials(published, who):
    caller = account(OUTSIDER) if who == "outsider" else anonymous()
    body = run(caller, READ, {"m": published})
    shown = [{k: p[k] for k in ("apiKey", "hfAuthToken", "apiHeaders") if p[k] not in (None, {})} for p in _providers(body, published)]
    text = json.dumps(body)
    assert not any(shown) and not any(s in text for s in (SECRET_KEY, SECRET_HF, SECRET_HEADER)), (
        f"{who} reads credentials of published model {published} they cannot edit: {shown}")

    auth = {"Authorization": caller.client.session.headers["Authorization"]} if who == "outsider" else {}
    resp = requests.get(f"{os.environ['API_BASE_URL'].rstrip('/')}/api/aimodels/{published}/", headers=auth, timeout=30)
    assert resp.status_code == 200, f"GET /api/aimodels/{published}/ by {who} answered HTTP {resp.status_code}"
    assert not any(s in resp.text for s in (SECRET_KEY, SECRET_HF, SECRET_HEADER)), (
        f"GET /api/aimodels/{published}/ shows {who} credentials saved on model {published}")
