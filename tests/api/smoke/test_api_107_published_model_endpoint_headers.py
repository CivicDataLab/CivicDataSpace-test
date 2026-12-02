# tests/api/smoke/test_api_107_published_model_endpoint_headers.py
#
# A model endpoint's `headers` come back only to people who can edit the model,
# also once the model is published (api_062 checks the same for providers).
# Anyone may see a published model's endpoints, but with headers {} and the
# saved value nowhere in getModelEndpoints, getAiModel or GET /api/aimodels/<id>/.
#
# The owner (account 5) publishes a model in its organization with one endpoint
# on example.org holding a dummy header; it is deleted at teardown. Not
# `readonly`: it writes.

import json
import os

import pytest
import requests

from tests.api.aimodel_files import ORG, OUTSIDER, OWNER, account, anonymous, data, delete, ok, run, unique_name

pytestmark = [pytest.mark.api, pytest.mark.smoke]

DUMMY = f"{unique_name()}-dummy-header-not-a-secret"
CREATE = ("mutation($i: CreateModelEndpointInput!){ createModelEndpoint(input:$i){ "
          "success errors { nonFieldErrors } data { id } } }")
PUBLISH = ("mutation($i: UpdateAIModelInput!){ updateAiModel(input:$i){ "
           "success errors { nonFieldErrors } data { id } } }")
READ = ("query($m: Int!){ getModelEndpoints(modelId:$m){ id headers } getAiModel(modelId:$m){ id "
        "endpoints { id headers } primaryEndpoint { id headers } } }")


@pytest.fixture(scope="module")
def owner():
    return account(OWNER)


@pytest.fixture(scope="module")
def published(owner):
    model = int(owner.create_draft("aimodel", unique_name(), ORG))
    try:
        ok(owner.gql(CREATE, {"i": {"modelId": model, "url": "https://example.org/v1", "isPrimary": True,
                                    "headers": {"X-Zz-Auto": DUMMY}}}), "createModelEndpoint", f"model {model}")
        ok(owner.gql(PUBLISH, {"i": {"id": model, "isPublic": True, "status": "ACTIVE"}}), "updateAiModel", f"model {model}")
        assert data(run(anonymous(), READ, {"m": model}), "getAiModel", f"model {model}"), (
            f"model {model} is not public after updateAiModel(isPublic, ACTIVE), so the checks below would prove nothing")
        yield model
    finally:
        delete(owner, "aimodel", model)


def _headers(body, model):
    """Every endpoint `headers` value in a READ response."""
    found = data(body, "getModelEndpoints", f"model {model}")
    m = data(body, "getAiModel", f"model {model}") or {}
    return [e["headers"] for e in found + (m.get("endpoints") or []) + [m.get("primaryEndpoint") or {"headers": {}}]]


def test_owner_reads_the_saved_headers(owner, published):
    headers = _headers(owner.gql(READ, {"m": published}), published)
    assert headers and all(h == {"X-Zz-Auto": DUMMY} for h in headers), (
        f"the owner of model {published} does not read back the saved endpoint headers: {headers}")


@pytest.mark.parametrize("who", ["outsider", "anonymous"])
def test_others_get_no_endpoint_headers(published, who):
    caller = account(OUTSIDER) if who == "outsider" else anonymous()
    body = run(caller, READ, {"m": published})
    shown = [h for h in _headers(body, published) if h != {}]
    assert not shown and DUMMY not in json.dumps(body), (
        f"{who} reads endpoint headers of published model {published} they cannot edit: {shown or body}")

    auth = {"Authorization": caller.client.session.headers["Authorization"]} if who == "outsider" else {}
    resp = requests.get(f"{os.environ['API_BASE_URL'].rstrip('/')}/api/aimodels/{published}/", headers=auth, timeout=30)
    assert resp.status_code == 200, f"GET /api/aimodels/{published}/ by {who} answered HTTP {resp.status_code}"
    assert DUMMY not in resp.text, f"GET /api/aimodels/{published}/ shows {who} the endpoint headers of model {published}"
