# tests/api/smoke/test_api_131_search_cache_after_delete.py
#
# DataSpaceBackend#396: deleting a published dataset, use case or collaborative does
# not clear the search cache, so a search answered before the delete keeps listing it
# for up to an hour. Unpublishing does clear it, so unpublishing first hides the bug.
# test_api_120 covers publications.
#
# Each backend worker keeps its own cached answer, so every check asks READS times to
# reach them all. A save by anyone else between the two checks would hide the bug, so
# the gaps are listed in known_failures.txt. Writes to dev only; cleans up after itself.

import uuid

import pytest
import requests

from tests.api import publish_ready as ready
from tests.api.publications import gql

pytestmark = [pytest.mark.api, pytest.mark.functional]

READS = 10
# search path: (create, rename, make publishable, publish, unpublish, delete); $id is the record, $t its title
KINDS = {
    "dataset": (
        "mutation{ addDataset(createInput:{datasetType: DATA}){ data { id } } }",
        "mutation($id: UUID!, $t: String!){ updateDataset(updateDatasetInput:{dataset:$id, title:$t}){ __typename } }",
        ready.make_dataset_publishable,
        "mutation($id: UUID!){ publishDataset(datasetId:$id){ __typename ... on TypeDataset { status } } }",
        "mutation($id: UUID!){ unPublishDataset(datasetId:$id){ __typename ... on TypeDataset { status } } }",
        "mutation($id: UUID!){ deleteDataset(datasetId:$id) }",
    ),
    "usecase": (
        "mutation{ addUseCase{ ... on TypeUseCase { id } } }",
        "mutation($id: String!, $t: String!){ updateUseCase(data:{id:$id, title:$t}){ __typename } }",
        ready.make_use_case_publishable,
        "mutation($id: String!){ publishUseCase(useCaseId:$id){ __typename ... on TypeUseCase { status } } }",
        "mutation($id: String!){ unpublishUseCase(useCaseId:$id){ __typename ... on TypeUseCase { status } } }",
        "mutation($id: String!){ deleteUseCase(useCaseId:$id) }",
    ),
    "collaborative": (
        "mutation{ addCollaborative{ ... on TypeCollaborative { id } } }",
        "mutation($id: String!, $t: String!){ updateCollaborative(data:{id:$id, title:$t}){ __typename } }",
        ready.make_collaborative_publishable,
        "mutation($id: String!){ publishCollaborative(collaborativeId:$id){ __typename ... on TypeCollaborative { status } } }",
        "mutation($id: String!){ unpublishCollaborative(collaborativeId:$id){ __typename ... on TypeCollaborative { status } } }",
        "mutation($id: String!){ deleteCollaborative(collaborativeId:$id) }",
    ),
}


def _run(client, query, **variables):
    body = gql(client, query, variables)
    assert not body.get("errors"), f"{query[:70]}... failed: {body['errors']}"
    return next(iter(body["data"].values()))


def _create(client, kind):
    made = _run(client, KINDS[kind][0])
    return (made.get("data") or made)["id"]


@pytest.fixture
def owner(graphql_client_for):
    return graphql_client_for(1)


@pytest.fixture(params=list(KINDS))
def published(request, owner):
    """A published record: its kind, its id and the unique word that finds it."""
    kind, word = request.param, uuid.uuid4().hex[:10]
    _, rename, make_publishable, publish, _, delete = KINDS[kind]
    record_id = _create(owner, kind)
    try:
        _run(owner, rename, id=record_id, t=f"zz-auto search cache {word}")
        make_publishable(owner, record_id)
        assert _run(owner, publish, id=record_id).get("status") == "PUBLISHED", f"{kind} {record_id} was not published"
        yield kind, record_id, word
    finally:
        gql(owner, delete, {"id": record_id})  # an error once it's gone
        # Saving a draft clears the cache: otherwise the public listings could go on
        # showing the deleted record and fail whichever listing test runs next.
        spare = _create(owner, "dataset")
        _run(owner, KINDS["dataset"][1], id=spare, t=f"zz-auto search cache spare {word}")
        _run(owner, KINDS["dataset"][5], id=spare)


def _totals(api_base_url, kind, word):
    """The totals READS identical searches answer; more than one value means the workers disagree."""
    totals = []
    for _ in range(READS):
        resp = requests.get(f"{api_base_url}/api/search/{kind}/", timeout=30,
                            params={"query": word, "page": 1, "size": 9, "sort": "recent"})
        resp.raise_for_status()
        totals.append(resp.json()["total"])
    return totals


def _assert_dropped(api_base_url, kind, word, what):
    after = _totals(api_base_url, kind, word)
    assert set(after) == {0}, f"{what} {kind} {word}: {READS - after.count(0)} of {READS} searches still list it"


def test_api_131a_unpublishing_drops_it_from_a_cached_search(owner, published, api_base_url):
    kind, record_id, word = published
    assert set(_totals(api_base_url, kind, word)) == {1}, f"the published {kind} {word} is not found"
    assert _run(owner, KINDS[kind][4], id=record_id).get("status") == "DRAFT"
    _assert_dropped(api_base_url, kind, word, "unpublished")


def test_api_131b_deleting_drops_it_from_a_cached_search(owner, published, api_base_url):
    kind, record_id, word = published
    assert set(_totals(api_base_url, kind, word)) == {1}, f"the published {kind} {word} is not found"
    _run(owner, KINDS[kind][5], id=record_id)
    _assert_dropped(api_base_url, kind, word, "deleted")
