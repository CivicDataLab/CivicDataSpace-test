# tests/api/smoke/test_api_083_collaborative_search_unpublish.py
#
# DataSpaceBackend#331: unpublishing a collaborative (or any save that moves
# it out of PUBLISHED) now removes it from the search index, the same as
# datasets/use cases/AI models already do. Before the fix, an unpublished
# collaborative stayed in the public `/api/search/collaborative/` listing.
#
# UNVERIFIED -- not executed, no credentials in this environment (no
# TEST_EMAIL_1/TEST_PASSWORD_1). Needs an authenticated run to confirm.
# Collection was checked (1 test collects with no errors). The mutation
# shapes (createCollaborative(data:), the publish/unpublish payload unions,
# the user{set:} ownership input) are taken from this environment's live
# schema introspection, not executed against it.
#
# The read side (search) is the anonymous REST endpoint PR#331's own body
# names (`/api/search/collaborative/`); only creating/publishing/unpublishing
# the collaborative needs a token, via `graphql_client_for`.

import time
import uuid

import pytest

from tests.api.publications import gql

pytestmark = [pytest.mark.api, pytest.mark.smoke]

CREATE = """
mutation($data: CollaborativeInput!) {
  createCollaborative(data: $data) { id publicId slug status }
}
"""
PUBLISH = """
mutation($id: ID!) {
  publishCollaborative(collaborativeId: $id) {
    ... on TypeCollaborative { id publicId status }
    ... on OperationInfo { messages { message } }
  }
}
"""
UNPUBLISH = """
mutation($id: ID!) {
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
    return gql(owner, "{ user { id } }")["data"]["user"]["id"]


@pytest.fixture
def collaborative(owner, owner_id):
    title = f"test-sync collaborative {uuid.uuid4().hex[:8]}"
    body = gql(owner, CREATE, {"data": {
        "title": title, "summary": "test-sync coverage for #331", "user": {"set": owner_id},
    }})
    data = body["data"]["createCollaborative"]
    return {"public_id": data["publicId"], "title": title}


def _search_ids(api_client, title, attempts=4, delay=5):
    for _ in range(attempts):
        resp = api_client.get(f"/api/search/collaborative/?query={title}")
        resp.raise_for_status()
        yield {r["public_id"] for r in resp.json().get("results", [])}
        time.sleep(delay)


def test_unpublished_collaborative_leaves_search(owner, anon_api_client, collaborative):
    public_id, title = collaborative["public_id"], collaborative["title"]

    publish_result = gql(owner, PUBLISH, {"id": public_id})["data"]["publishCollaborative"]
    assert "messages" not in publish_result, f"publishCollaborative failed: {publish_result}"

    found = any(public_id in ids for ids in _search_ids(anon_api_client, title))
    assert found, f"published collaborative {public_id} never showed up in search for {title!r}"

    unpublish_result = gql(owner, UNPUBLISH, {"id": public_id})["data"]["unpublishCollaborative"]
    assert "messages" not in unpublish_result, f"unpublishCollaborative failed: {unpublish_result}"

    gone = any(public_id not in ids for ids in _search_ids(anon_api_client, title))
    assert gone, f"unpublished collaborative {public_id} still appears in search for {title!r} (DataSpaceBackend#331)"
