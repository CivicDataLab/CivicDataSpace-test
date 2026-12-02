# tests/api/smoke/test_api_094_aimodel_endpoints.py
#
# AI model endpoints: createModelEndpoint, updateModelEndpoint,
# deleteModelEndpoint and getModelEndpoints. What the owner saves reads back
# through getModelEndpoints; someone with no role in the model's organization
# can neither change the endpoints nor read them on a draft model.
#
# The owner (account 5) builds a draft model in its organization; it is deleted
# at teardown. Endpoints only point at example.org. Not `readonly`: it writes.

import pytest

from tests.api.aimodel_files import ORG, OUTSIDER, OWNER, account, anonymous, data, delete, ok, run, unique_name

pytestmark = [pytest.mark.api, pytest.mark.smoke]

FIELDS = ("id url httpMethod authType authHeaderName headers requestTemplate responsePath "
          "timeoutSeconds maxRetries isPrimary isActive rateLimitPerMinute")
READ = "query($m: Int!){ getModelEndpoints(modelId:$m){ %s } }" % FIELDS
RESULT = "success errors { nonFieldErrors } data { %s }" % FIELDS
CREATE = "mutation($i: CreateModelEndpointInput!){ createModelEndpoint(input:$i){ %s } }" % RESULT
UPDATE = "mutation($i: UpdateModelEndpointInput!){ updateModelEndpoint(input:$i){ %s } }" % RESULT
DELETE = "mutation($e: Int!){ deleteModelEndpoint(endpointId:$e){ success errors { nonFieldErrors } data } }"

SAVED = {"url": "https://example.org/v1", "httpMethod": "GET", "authType": "API_KEY", "authHeaderName": "X-Api-Key",
         "headers": {"X-Zz-Auto": "1"}, "requestTemplate": {"prompt": "{input}"}, "responsePath": "data.text",
         "timeoutSeconds": 12, "maxRetries": 1, "isPrimary": True, "isActive": True, "rateLimitPerMinute": 30}
EDITED = {"url": "https://example.org/v2", "httpMethod": "PUT", "timeoutSeconds": 45, "isActive": False,
          "headers": {"X-Zz-Auto": "2"}}


@pytest.fixture(scope="module")
def owner():
    return account(OWNER)


@pytest.fixture(scope="module")
def model(owner):
    model_id = int(owner.create_draft("aimodel", unique_name(), ORG))
    yield model_id
    delete(owner, "aimodel", model_id)


@pytest.fixture(scope="module")
def endpoint(owner, model):
    return ok(owner.gql(CREATE, {"i": {"modelId": model, "url": "https://example.org/v0"}}), "createModelEndpoint", f"model {model}")["id"]


def _endpoints(caller, model):
    return {e["id"]: e for e in data(run(caller, READ, {"m": model}), "getModelEndpoints", f"model {model}")}


def test_created_endpoint_reads_back(owner, model):
    created = ok(owner.gql(CREATE, {"i": {"modelId": model, **SAVED}}), "createModelEndpoint", f"model {model}")
    stored = _endpoints(owner, model).get(created["id"])
    assert stored, f"endpoint {created['id']} created on model {model} is not listed by getModelEndpoints"
    wrong = {k: (stored[k], v) for k, v in SAVED.items() if stored[k] != v}
    assert not wrong, f"endpoint {created['id']} on model {model} did not keep what was saved (stored, sent): {wrong}"


def test_update_changes_only_the_given_fields(owner, model, endpoint):
    before = _endpoints(owner, model)[endpoint]
    ok(owner.gql(UPDATE, {"i": {"id": endpoint, **EDITED}}), "updateModelEndpoint", f"endpoint {endpoint}")
    after = _endpoints(owner, model)[endpoint]
    wrong = {k: (after[k], v) for k, v in EDITED.items() if after[k] != v}
    assert not wrong, f"updateModelEndpoint on {endpoint} did not save (stored, sent): {wrong}"
    untouched = {k: (before[k], after[k]) for k in ("authType", "authHeaderName", "maxRetries", "responsePath")
                 if before[k] != after[k]}
    assert not untouched, f"updateModelEndpoint on {endpoint} changed fields it was not given (before, after): {untouched}"


def test_deleted_endpoint_is_gone(owner, model, endpoint):
    doomed = ok(owner.gql(CREATE, {"i": {"modelId": model, "url": "https://example.org/v9", "isPrimary": False}}),
                "createModelEndpoint", f"model {model}")["id"]
    result = data(owner.gql(DELETE, {"e": doomed}), "deleteModelEndpoint", f"endpoint {doomed}")
    assert result["success"] and result["data"] is True, f"deleteModelEndpoint {doomed} failed: {result}"
    left = _endpoints(owner, model)
    assert doomed not in left, f"endpoint {doomed} is still listed on model {model} after deleteModelEndpoint"
    assert endpoint in left, f"deleting endpoint {doomed} also removed endpoint {endpoint} of model {model}"


@pytest.fixture(scope="module")
def outsider():
    return account(OUTSIDER)


WRITES = {
    "createModelEndpoint": (CREATE, lambda m, e: {"i": {"modelId": m, "url": "https://example.org/outsider"}}),
    "updateModelEndpoint": (UPDATE, lambda m, e: {"i": {"id": e, "url": "https://example.org/outsider"}}),
    "deleteModelEndpoint": (DELETE, lambda m, e: {"e": e}),
}


@pytest.mark.parametrize("name", WRITES)
def test_outsider_cannot_change_endpoints(owner, outsider, model, endpoint, name):
    mutation, variables = WRITES[name]
    before = _endpoints(owner, model)
    result = data(outsider.gql(mutation, variables(model, endpoint)), name, f"model {model}")
    messages = " ".join((result["errors"] or {}).get("nonFieldErrors") or [])
    assert not result["success"] and "permission" in messages, (
        f"{name} by account {OUTSIDER} (no role in {ORG}) on model {model} / endpoint {endpoint} was not refused "
        f"for lack of permission: {result}")
    after = _endpoints(owner, model)
    assert after == before, f"{name} by an outsider was refused but changed model {model}'s endpoints: {before} -> {after}"


@pytest.mark.parametrize("who", ["outsider", "anonymous"])
def test_others_cannot_read_draft_endpoints(owner, outsider, model, endpoint, who):
    assert endpoint in _endpoints(owner, model), f"the owner cannot read endpoint {endpoint} of their draft model {model}"
    seen = _endpoints(outsider if who == "outsider" else anonymous(), model)
    assert not seen, f"getModelEndpoints shows draft model {model}'s endpoints to {who}: {list(seen)}"
