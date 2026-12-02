# tests/api/smoke/test_api_100_taxonomy_delete_non_superuser.py
#
# DataSpaceBackend#339: deleting metadata fields and tags is for superusers only. A signed-in
# user who is not a superuser must be refused on permission, before anything is looked up.
# test_api_073 covers anonymous callers. Every attempt targets id 0, which no auto-increment
# row has, so nothing real is deleted even if the check is missing.

import json

import pytest

from tests.api.publications import gql

pytestmark = [pytest.mark.api, pytest.mark.smoke, pytest.mark.deployed_pr("DataSpaceBackend#339")]

PROBE = "0"
ATTEMPTS = {
    "deleteMetadata": ("mutation($i: String!){ deleteMetadata(metadataId: $i) }", {"i": PROBE}),
    "deleteTag": ("mutation($i: String!){ deleteTag(tagId: $i) }", {"i": PROBE}),
    "deleteTags": (
        "mutation($i: [String!]!){ deleteTags(tagIds: $i){ success errors { nonFieldErrors fieldErrors { messages } } } }",
        {"i": [PROBE]},
    ),
}


@pytest.fixture(scope="module")
def non_superuser(graphql_client):
    data = graphql_client.query("{ me { id } users(limit: 1) { id } }")
    if data["users"]:  # users() answers superusers only
        pytest.skip(f"user {data['me']['id']} is a superuser")
    return graphql_client, data["me"]["id"]


@pytest.mark.parametrize("case", ATTEMPTS)
def test_api_100_non_superuser_cannot_delete_metadata_or_tags(non_superuser, case):
    client, uid = non_superuser
    body = gql(client, *ATTEMPTS[case])
    result = (body.get("data") or {}).get(case)
    payload = result if isinstance(result, dict) else {}
    deleted = result is True or bool(payload.get("success"))
    said = json.dumps([body.get("errors"), payload.get("errors")]).lower()
    assert not deleted and "permission" in said, (
        f"user {uid} (not a superuser): {case} on id {PROBE} was not refused on permission; "
        f"result {result!r}, errors {said[:150]}")
