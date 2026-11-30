# tests/api/smoke/test_api_083_collaborative_search_unpublish.py
#
# DataSpaceBackend#331: unpublishing a collaborative (or any save that moves
# it out of PUBLISHED) now removes it from the search index, the same as
# datasets/use cases/AI models already do. Before the fix, an unpublished
# collaborative stayed in the public `/api/search/collaborative/` listing.
#
# UNVERIFIED -- fix applied but not re-executed, no credentials in this
# environment (no TEST_EMAIL_1/TEST_PASSWORD_1). Needs an authenticated run
# to confirm. Collection was checked (1 test collects with no errors). The
# mutation shapes (createCollaborative(data:), the publish/unpublish payload
# unions, the user{set:} ownership input) are taken from this environment's
# live schema introspection, not executed against it.
#
# Three bugs were found and fixed after the first CI run (DataSpaceBackend
# run 46345172683) failed at fixture setup with
# `TypeError: 'NoneType' object is not subscriptable`, all confirmed against
# this environment's live schema introspection and the backend source:
#   1. `owner_id` queried `{ user { id } }` with no arguments. `user` without
#      `id`/`username` resolves to `null` (it does not default to the caller)
#      -- confirmed live: an unauthenticated `{ user { id } }` returns
#      `{"data": {"user": null}}`. The self-lookup query is `me`, as already
#      used in test_api_072_user_lookup_privacy.py.
#   2. `createCollaborative`'s `data` did not send `publicId`, which
#      `CollaborativeInput` requires (`publicId: String!`, no default).
#      `create_in_organization` (api/schema/create_in_organization.py on the
#      backend) overwrites it with `""` server-side either way -- the model
#      then generates a fresh one -- so any string satisfies the schema.
#   3. `PUBLISH`/`UNPUBLISH` declared `$id: ID!` but `collaborativeId` is
#      `String!`; GraphQL does not consider `ID` and `String` interchangeable
#      for variable usage, so this failed query validation before execution
#      -- confirmed live: "Variable '$id' of type 'ID!' used in position
#      expecting type 'String!'."
#
# Fixing those surfaced two more bugs on the next CI run (same PR, run
# 46348482958), both in how PUBLISH was called, not in PUBLISH itself:
#   4. PUBLISH/UNPUBLISH were called with the collaborative's `publicId`
#      (e.g. "fi7bbxwooy2e"), not its `id`. `collaborativeId` is looked up as
#      a primary key on the backend (`Collaborative.objects.get(id=...)`,
#      and `ChangeCollaborativePermission.item()` does the same lookup for
#      the permission check that runs first) -- a `publicId` never matches,
#      so the permission check silently denies it ("a missing item is
#      refused like a forbidden one", per `OwnedItemPermission`'s own
#      docstring on the backend) before the resolver's own "doesn't exist"
#      branch is ever reached. Confirmed live (anonymously, so unconditionally
#      denied either way, but the shape matches): passing a numeric-looking
#      id to `publishCollaborative` returns `{"data": null, "errors":
#      [{"message": "You don't have permission to change this
#      collaborative", ...}]}`, the same top-level-error, `data: null` shape
#      as the other bugs here. Fixed by keeping both ids from `createCollaborative`
#      and using `id` (not `publicId`) for PUBLISH/UNPUBLISH; `publicId` is
#      still the right field to match against `/api/search/collaborative/`
#      results (confirmed live: an anonymous GET of that endpoint returns
#      both `id` and `public_id` per result).
#   5. Even with the right id, `publishCollaborative` would still refuse: the
#      backend's `assert_collaborative_ready` (api/services/publish_requirements.py)
#      requires a sector, an SDG, and a connected dataset or use case before
#      any collaborative can publish (DataSpaceBackend#310), none of which
#      `createCollaborative`'s minimal `data` provides. This suite already
#      has a helper for exactly this, `make_collaborative_publishable` in
#      tests/api/publish_ready.py, used the same way by
#      test_api_061_long_summary_publish.py; this file now calls it before
#      publishing instead of assuming a bare draft is publishable.
#
# The read side (search) is the anonymous REST endpoint PR#331's own body
# names (`/api/search/collaborative/`); only creating/publishing/unpublishing
# the collaborative needs a token, via `graphql_client_for`.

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
    return {"id": data["id"], "public_id": data["publicId"], "title": title}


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
