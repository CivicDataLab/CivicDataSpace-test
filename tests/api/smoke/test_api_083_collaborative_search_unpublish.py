# tests/api/smoke/test_api_083_collaborative_search_unpublish.py
#
# DataSpaceBackend#331: unpublishing a collaborative (or any save that moves
# it out of PUBLISHED) now removes it from the search index, the same as
# datasets/use cases/AI models already do. Before the fix, an unpublished
# collaborative stayed in the public `/api/search/collaborative/` listing.

import time
import uuid

import pytest

from tests.api.publications import gql
from tests.api.publish_ready import make_collaborative_publishable

pytestmark = [pytest.mark.api, pytest.mark.smoke]

CREATE = """
mutation($data: CollaborativeInput!) {
  createCollaborative(data: $data) { id publicId slug status }
}
"""
# collaborativeId is String! on the live schema, not ID! -- a variable typed
# ID! is not an allowed usage for a String! argument position.
PUBLISH = """
mutation($id: String!) {
  publishCollaborative(collaborativeId: $id) {
    ... on TypeCollaborative { id publicId status }
    ... on OperationInfo { messages { message } }
  }
}
"""
DELETE = "mutation($id: String!){ deleteCollaborative(collaborativeId: $id) }"
UNPUBLISH = """
mutation($id: String!) {
  unpublishCollaborative(collaborativeId: $id) {
    ... on TypeCollaborative { id publicId status }
    ... on OperationInfo { messages { message } }
  }
}
"""


@pytest.fixture
def owner(graphql_client_for):
    return graphql_client_for(1)


@pytest.fixture
def owner_id(owner):
    return gql(owner, "{ me { id } }")["data"]["me"]["id"]


@pytest.fixture
def collaborative(owner, owner_id):
    title = f"test-sync collaborative {uuid.uuid4().hex[:8]}"
    body = gql(owner, CREATE, {"data": {
        "title": title, "summary": "test-sync coverage for #331", "user": {"set": owner_id},
        # Required by the schema (CollaborativeInput.publicId: String!) but
        # ignored by the resolver, which always overwrites it with "" so the
        # model generates a fresh one -- any value satisfies the variable type.
        "publicId": f"ignored-{uuid.uuid4().hex[:8]}",
    }})
    assert "errors" not in body, f"createCollaborative failed: {body.get('errors')}"
    data = body["data"]["createCollaborative"]
    # `id` is what PUBLISH/UNPUBLISH's collaborativeId looks up by (and what the
    # permission check looks up by first); `public_id` is only what the search
    # endpoint's results are matched against below.
    yield {"id": data["id"], "public_id": data["publicId"], "title": title}
    gql(owner, DELETE, {"id": data["id"]})


def _search_ids(api_client, title, attempts=4, delay=5):
    for _ in range(attempts):
        resp = api_client.get(f"/api/search/collaborative/?query={title}")
        resp.raise_for_status()
        yield {r["public_id"] for r in resp.json().get("results", [])}
        time.sleep(delay)


def _mutation_result(body, field):
    assert not body.get("errors"), f"{field}: GraphQL errors {body['errors']}"
    return body["data"][field]


def test_unpublished_collaborative_leaves_search(owner, anon_api_client, collaborative):
    collaborative_id = collaborative["id"]
    public_id, title = collaborative["public_id"], collaborative["title"]

    # DataSpaceBackend#310: publishing needs a sector, an SDG and a connected
    # dataset or use case; createCollaborative's bare draft has none of these.
    make_collaborative_publishable(owner, collaborative_id)

    publish_result = _mutation_result(gql(owner, PUBLISH, {"id": collaborative_id}), "publishCollaborative")
    assert "messages" not in publish_result, f"publishCollaborative failed: {publish_result}"

    found = any(public_id in ids for ids in _search_ids(anon_api_client, title))
    assert found, f"published collaborative {public_id} never showed up in search for {title!r}"

    unpublish_result = _mutation_result(gql(owner, UNPUBLISH, {"id": collaborative_id}), "unpublishCollaborative")
    assert "messages" not in unpublish_result, f"unpublishCollaborative failed: {unpublish_result}"

    gone = any(public_id not in ids for ids in _search_ids(anon_api_client, title))
    assert gone, f"unpublished collaborative {public_id} still appears in search for {title!r} (DataSpaceBackend#331)"
