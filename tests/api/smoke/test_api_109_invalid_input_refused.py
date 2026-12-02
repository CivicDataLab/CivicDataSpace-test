# tests/api/smoke/test_api_109_invalid_input_refused.py
#
# Invalid input that the write operations of api_089..096 must refuse rather
# than save: a model endpoint whose URL is not a URL, a model version with an
# empty version label, a schema update naming a column the resource does not
# have, and a use case or collaborative list replace naming an id that does not
# exist (the single add of the same id is refused). Each must be refused and
# leave nothing behind.
#
# The owner (account 5) builds a draft model and a draft dataset with one
# few-row CSV in its organization; the use case and collaborative drafts belong
# to the owners in usecase_links / collaborative_links. All are deleted at
# teardown. Not `readonly`: it writes.

import uuid

import pytest

from tests.api import collaborative_links, usecase_links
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


UNKNOWN = "999999999"
UC = "__typename ... on TypeUseCase { id } ... on OperationInfo { messages { message } }"
CO = "__typename ... on TypeCollaborative { id } ... on OperationInfo { messages { message } }"
UC_LINKS = "query($id: ID!){ useCase(pk:$id){ contributors { id } partnerOrganizations { id } supportingOrganizations { id } } }"
CO_LINKS = ("query($id: ID!){ collaborative(pk:$id){ contributors { id } partnerOrganizations { id } "
            "supportingOrganizations { id } useCases { id } publications { id } } }")
# name: (use case or collaborative, mutation, variables for the unknown id)
REPLACES = {
    "updateUsecaseContributors": ("usecase", "mutation($c: String!, $x: [ID!]!){ updateUsecaseContributors("
                                  "useCaseId:$c, userIds:$x){ %s } }" % UC, {"x": [UNKNOWN]}),
    "updateUsecaseOrganizationRelationships": ("usecase", "mutation($c: String!, $s: [ID!]!, $p: [ID!]!){ "
                                               "updateUsecaseOrganizationRelationships(useCaseId:$c, "
                                               "supporterOrganizationIds:$s, partnerOrganizationIds:$p){ %s } }" % UC,
                                               {"s": [UNKNOWN], "p": []}),
    "updateCollaborativeContributors": ("collaborative", "mutation($c: String!, $x: [ID!]!){ "
                                        "updateCollaborativeContributors(collaborativeId:$c, userIds:$x){ %s } }" % CO,
                                        {"x": [UNKNOWN]}),
    "updateCollaborativeOrganizationRelationships": ("collaborative", "mutation($c: String!, $s: [ID!]!, $p: [ID!]!){ "
                                                     "updateCollaborativeOrganizationRelationships(collaborativeId:$c, "
                                                     "supporterOrganizationIds:$s, partnerOrganizationIds:$p){ %s } }" % CO,
                                                     {"s": [UNKNOWN], "p": []}),
    "updateCollaborativeUseCases": ("collaborative", "mutation($c: String!, $x: [String!]!){ "
                                    "updateCollaborativeUseCases(collaborativeId:$c, useCaseIds:$x){ %s } }" % CO,
                                    {"x": [UNKNOWN]}),
    "updateCollaborativePublications": ("collaborative", "mutation($c: String!, $x: [UUID!]!){ "
                                        "updateCollaborativePublications(collaborativeId:$c, publicationIds:$x){ %s } }"
                                        % CO, {"x": [str(uuid.UUID(int=int(UNKNOWN)))]}),
}


@pytest.fixture(scope="module")
def use_case():
    owner = usecase_links.account(usecase_links.OWNER)
    org = owner.org_ids.get(usecase_links.ORG)
    if not org:
        pytest.skip(f"account {usecase_links.OWNER} is not a member of {usecase_links.ORG!r} on this environment")
    body = usecase_links.create(owner, org, usecase_links.new_title())
    assert not body.get("errors"), f"createUseCase failed: {body['errors']}"
    uc_id = body["data"]["createUseCase"]["id"]
    yield owner, uc_id
    usecase_links.delete(owner, use_case_id=uc_id)


@pytest.fixture(scope="module")
def collaborative():
    owner = collaborative_links.account(collaborative_links.OWNER)
    with collaborative_links.collaborative(owner) as collaborative_id:
        yield owner, collaborative_id


def _links(owner, kind, record):
    query, field = (UC_LINKS, "useCase") if kind == "usecase" else (CO_LINKS, "collaborative")
    return data(owner.gql(query, {"id": record}), field, f"{kind} {record}")


@pytest.mark.parametrize("name", REPLACES)
def test_list_replace_with_an_unknown_id_is_refused(request, name):
    kind, mutation, variables = REPLACES[name]
    owner, record = request.getfixturevalue("use_case" if kind == "usecase" else "collaborative")
    before = _links(owner, kind, record)
    body = owner.gql(mutation, {"c": str(record), **variables})
    assert usecase_links.refused(body, name), (
        f"{name} on {kind} {record} with {variables} (no such id) reported success: {body}")
    after = _links(owner, kind, record)
    assert after == before, f"a refused {name} changed {kind} {record}: {before} -> {after}"
