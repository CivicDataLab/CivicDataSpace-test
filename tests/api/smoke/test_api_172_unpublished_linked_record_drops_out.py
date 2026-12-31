# tests/api/smoke/test_api_172_unpublished_linked_record_drops_out.py
#
# A published collaborative or use case shows an anonymous reader only the linked
# records that are published: unpublishing a linked record drops it from the list
# (and its count, where there is one), and republishing brings it back
# (DataSpaceBackend 1959145, "show each reader only the items they may see").
# api_022 is the same rule for publications on a use case. Account 4 owns every
# record in test_org_4; all are unpublished, then deleted at teardown.

import pytest

from tests.api import collaborative_links as links
from tests.api.publications import gql

pytestmark = [pytest.mark.api, pytest.mark.smoke,
              pytest.mark.xdist_group("activity-tracking")]

READ = {"collaborative": "collaborative", "usecase": "useCase"}
# (host, linked) -> (add mutation, linked list field, count field or None)
CASES = {
    ("collaborative", "usecase"): (
        "mutation($h: String!, $l: String!){ addUsecaseToCollaborative(collaborativeId: $h, usecaseId: $l){ %s } }",
        "useCases", "useCaseCount"),
    ("collaborative", "dataset"): (
        "mutation($h: String!, $l: UUID!){ addDatasetToCollaborative(collaborativeId: $h, datasetId: $l){ %s } }",
        "datasets", "datasetCount"),
    ("collaborative", "publication"): (
        "mutation($h: String!, $l: UUID!){ addPublicationToCollaborative(collaborativeId: $h, publicationId: $l){ %s } }",
        "publications", None),
    ("collaborative", "event"): (
        "mutation($h: String!, $l: UUID!){ addEventToCollaborative(collaborativeId: $h, eventId: $l){ %s } }",
        "events", None),
    ("usecase", "dataset"): (
        "mutation($h: String!, $l: UUID!){ addDatasetToUseCase(useCaseId: $h, datasetId: $l){ %s } }",
        "datasets", "datasetCount"),
}


@pytest.mark.parametrize("host,linked", [
    pytest.param(*case, id="-".join(case), marks=links.needs_events_api if "event" in case else ()) for case in CASES])
def test_api_172_unpublished_linked_record_drops_out(anon_graphql_client, host, linked):
    owner = links.account(links.OWNER)
    add, field, count = CASES[(host, linked)]
    made = []
    try:
        made.append((linked, linked_id := str(links.ready(owner, linked, links.ORG))))
        made.append((host, host_id := links.ready(owner, host, links.ORG)))
        links.set_published(owner, linked, linked_id)  # a publication or event can only be linked once published
        links.changed(owner, add % "__typename ... on OperationInfo { messages { message } }", {"h": host_id, "l": linked_id})
        links.set_published(owner, host, host_id)

        def shown():
            body = gql(anon_graphql_client, "query($h: ID!){ %s(pk: $h){ status %s { id } %s } }" % (READ[host], field, count or ""),
                       {"h": host_id})
            assert not body.get("errors"), f"anonymous read of {host} {host_id} failed: {body['errors']}"
            data = body["data"][READ[host]]
            ids = {str(r["id"]) for r in data[field]}
            assert data["status"] == "PUBLISHED" and (not count or data[count] == len(ids)), (
                f"{host} {host_id} as read anonymously: {data}")
            return linked_id in ids

        assert shown(), f"published {host} {host_id} does not show its published {linked} {linked_id}"
        links.set_published(owner, linked, linked_id, publish=False)
        assert not shown(), f"{host} {host_id} still shows {linked} {linked_id} to anonymous readers after it was unpublished"
        links.set_published(owner, linked, linked_id)
        assert shown(), f"republishing {linked} {linked_id} did not bring it back on {host} {host_id}"
    finally:
        for kind, record_id in reversed(made):
            links.remove(owner, kind, record_id, links.ORG)
