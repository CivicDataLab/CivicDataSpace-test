# tests/api/smoke/test_api_172_unpublished_use_case_leaves_collaborative.py
#
# A published collaborative shows an anonymous reader only the linked use cases
# that are published: unpublishing a linked use case drops it from the
# collaborative's useCases and useCaseCount, and republishing brings it back
# (DataSpaceBackend 1959145, "show each reader only the items they may see").
# api_022 is the same rule for publications on a use case. Account 4 owns both
# records in test_org_4; both are unpublished, then deleted at teardown.

import pytest

from tests.api import collaborative_links as links
from tests.api.publications import gql
from tests.api.smoke.test_api_170_publish_rights_by_role import ready_draft, remove, switch

pytestmark = [pytest.mark.api, pytest.mark.smoke]

LINK = ("mutation($c: String!, $u: [String!]!){ updateCollaborativeUseCases(collaborativeId: $c, useCaseIds: $u)"
        "{ __typename ... on OperationInfo { messages { message } } } }")
SEEN = "query($c: ID!){ collaborative(pk: $c){ status useCases { id } useCaseCount } }"


def test_api_172_unpublished_use_case_drops_out_of_a_published_collaborative(anon_graphql_client):
    owner = links.account(links.OWNER)
    made = []
    try:
        for kind in ("usecase", "collaborative"):
            made.append((kind, ready_draft(owner, kind, links.ORG)))
        (_, uc), (_, collab) = made
        links.changed(owner, LINK, {"c": collab, "u": [uc]})
        for kind, record_id in made:
            body = switch(owner, kind, "publish", record_id)
            assert not body.get("errors") and next(iter(body["data"].values())).get("status") == "PUBLISHED", (
                f"publishing {kind} {record_id} failed: {body}")

        def seen():
            body = gql(anon_graphql_client, SEEN, {"c": collab})
            assert not body.get("errors"), f"anonymous read of collaborative {collab} failed: {body['errors']}"
            data = body["data"]["collaborative"]
            assert data["status"] == "PUBLISHED", f"collaborative {collab} is not published: {data}"
            return [str(u["id"]) for u in data["useCases"]], data["useCaseCount"]

        assert seen() == ([uc], 1), f"published collaborative {collab} does not show its published use case {uc}"
        switch(owner, "usecase", "unpublish", uc)
        assert seen() == ([], 0), f"collaborative {collab} still shows use case {uc} to anonymous readers after it was unpublished"
        switch(owner, "usecase", "publish", uc)
        assert seen() == ([uc], 1), f"republishing use case {uc} did not bring it back on collaborative {collab}"
    finally:
        for kind, record_id in reversed(made):
            remove(owner, kind, record_id, links.ORG)
