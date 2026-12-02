# tests/api/smoke/test_api_109_invalid_input_refused.py
#
# Invalid input that the write operations of api_094..096 must refuse rather
# than save: a model endpoint whose URL is not a URL, a model version with an
# empty version label, and a schema update naming a column the resource does
# not have. Each must be refused and leave nothing behind.
#
# The owner (account 5) builds a draft model and a draft dataset with one
# few-row CSV in its organization; both are deleted at teardown. Not
# `readonly`: it writes.

import pytest

from tests.api.aimodel_files import ORG, OWNER, account, data, delete, unique_name, upload

pytestmark = [pytest.mark.api, pytest.mark.smoke]

RESULT = "success errors { nonFieldErrors } data { id }"
ENDPOINT = "mutation($i: CreateModelEndpointInput!){ createModelEndpoint(input:$i){ %s } }" % RESULT
VERSION = "mutation($i: CreateAIModelVersionInput!){ createAiModelVersion(input:$i){ %s } }" % RESULT
MODEL = "query($m: Int!){ getModelEndpoints(modelId:$m){ id url } getAiModel(modelId:$m){ versions { id version } } }"
UPLOAD = "mutation($i: CreateFileResourceInput!){ createFileResources(fileResourceInput:$i){ id } }"
SCHEMA = ("mutation($i: SchemaUpdateInput!){ updateFileResourceSchema(schemaUpdateInput:$i){ "
          "__typename ... on TypeResource { id } ... on OperationInfo { messages { message } } } }")
COLUMNS = "query($r: UUID!){ resourceById(resourceId:$r){ schema { id fieldName format description } } }"


@pytest.fixture(scope="module")
def owner():
    return account(OWNER)


@pytest.fixture(scope="module")
def model(owner):
    model_id = int(owner.create_draft("aimodel", unique_name(), ORG))
    yield model_id
    delete(owner, "aimodel", model_id)


@pytest.fixture(scope="module")
def resource(owner):
    dataset = owner.create_draft("dataset", unique_name(), ORG)
    try:
        body = upload(owner, UPLOAD, {"i": {"dataset": dataset, "files": [None]}}, "variables.i.files.0", f"{unique_name()}.csv")
        yield data(body, "createFileResources", f"dataset {dataset}")[0]["id"]
    finally:
        delete(owner, "dataset", dataset)


def _model(owner, model):
    body = owner.gql(MODEL, {"m": model})
    return data(body, "getModelEndpoints", f"model {model}"), data(body, "getAiModel", f"model {model}")["versions"]


def test_endpoint_url_that_is_not_a_url_is_refused(owner, model):
    result = data(owner.gql(ENDPOINT, {"i": {"modelId": model, "url": "not a url"}}), "createModelEndpoint", f"model {model}")
    assert not result["success"], f"createModelEndpoint on model {model} saved url 'not a url': {result}"
    endpoints, _ = _model(owner, model)
    assert not endpoints, f"a refused createModelEndpoint left endpoints on model {model}: {endpoints}"


def test_empty_version_label_is_refused(owner, model):
    result = data(owner.gql(VERSION, {"i": {"modelId": model, "version": ""}}), "createAiModelVersion", f"model {model}")
    assert not result["success"], f"createAiModelVersion on model {model} saved an empty version label: {result}"
    _, versions = _model(owner, model)
    assert not versions, f"a refused createAiModelVersion left versions on model {model}: {versions}"


def test_schema_update_for_an_unknown_column_is_refused(owner, resource):
    before = data(owner.gql(COLUMNS, {"r": resource}), "resourceById", f"resource {resource}")["schema"]
    body = owner.gql(SCHEMA, {"i": {"resource": resource, "updates": [
        {"id": "999999999", "description": "zz-auto unknown column", "format": "STRING"}]}})
    result = (body.get("data") or {}).get("updateFileResourceSchema") or {}
    assert body.get("errors") or result.get("__typename") != "TypeResource", (
        f"updateFileResourceSchema on resource {resource} reported success for column id 999999999, "
        f"which the resource does not have: {body}")
    after = data(owner.gql(COLUMNS, {"r": resource}), "resourceById", f"resource {resource}")["schema"]
    assert after == before, f"a refused updateFileResourceSchema changed resource {resource}'s columns: {before} -> {after}"
