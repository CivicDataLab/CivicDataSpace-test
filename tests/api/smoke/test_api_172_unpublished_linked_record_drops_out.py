# tests/api/smoke/test_api_172_unpublished_linked_record_drops_out.py
#
# A published collaborative or use case shows an anonymous reader only the linked
# use cases and datasets that are published: unpublishing a linked record drops it
# from the list and its count, and republishing brings it back (DataSpaceBackend
# 1959145, "show each reader only the items they may see"). api_022 is the same
# rule for publications on a use case. Account 4 owns every record in test_org_4;
# all are unpublished, then deleted at teardown.

import uuid

import pytest

from tests.api import collaborative_links as links
from tests.api.publications import gql
from tests.api.publish_ready import make_dataset_publishable
from tests.api.smoke.test_api_170_publish_rights_by_role import KINDS, ready_draft, remove, switch

pytestmark = [pytest.mark.api, pytest.mark.smoke]

# (host, linked) -> (add mutation, linked list field, count field)
CASES = {
    ("collaborative", "usecase"): (
        "mutation($h: String!, $l: String!){ addUsecaseToCollaborative(collaborativeId: $h, usecaseId: $l){ %s } }",
        "useCases", "useCaseCount"),
    ("collaborative", "dataset"): (
        "mutation($h: String!, $l: UUID!){ addDatasetToCollaborative(collaborativeId: $h, datasetId: $l){ %s } }",
        "datasets", "datasetCount"),
    ("usecase", "dataset"): (
        "mutation($h: String!, $l: UUID!){ addDatasetToUseCase(useCaseId: $h, datasetId: $l){ %s } }",
        "datasets", "datasetCount"),
}
DATASET_SWITCH = {"publish": "publishDataset", "unpublish": "unPublishDataset"}


def ready(owner, kind):
    if kind != "dataset":
        return ready_draft(owner, kind, links.ORG)
    record_id = owner.create_draft("dataset", f"zz-auto-shown-{uuid.uuid4().hex[:8]}", links.ORG)
    make_dataset_publishable(owner.client, record_id)
    return record_id


def set_published(owner, kind, record_id, verb):
    if kind == "dataset":
        body = owner.gql("mutation($id: UUID!){ %s(datasetId: $id){ __typename ... on TypeDataset { status } } }"
                         % DATASET_SWITCH[verb], {"id": record_id})
    else:
        body = switch(owner, kind, verb, record_id)
    status = (next(iter((body.get("data") or {}).values())) or {}).get("status")
    assert status == ("PUBLISHED" if verb == "publish" else "DRAFT"), f"{verb} {kind} {record_id} failed: {body}"


@pytest.mark.parametrize("host,linked", list(CASES), ids=lambda v: v)
def test_api_172_unpublished_linked_record_drops_out(anon_graphql_client, host, linked):
    owner = links.account(links.OWNER)
    add, field, count = CASES[(host, linked)]
    made = []
    try:
        made.append((linked, ready(owner, linked)))
        made.append((host, ready(owner, host)))
        (_, linked_id), (_, host_id) = made
        links.changed(owner, add % "__typename ... on OperationInfo { messages { message } }", {"h": host_id, "l": linked_id})
        for kind, record_id in made:
            set_published(owner, kind, record_id, "publish")

        def shown():
            read = KINDS[host][1]
            body = gql(anon_graphql_client, "query($h: ID!){ %s(pk: $h){ status %s { id } %s } }" % (read, field, count),
                       {"h": host_id})
            assert not body.get("errors"), f"anonymous read of {host} {host_id} failed: {body['errors']}"
            data = body["data"][read]
            ids = {str(r["id"]) for r in data[field]}
            assert data["status"] == "PUBLISHED" and data[count] == len(ids), f"{host} {host_id} as read anonymously: {data}"
            return linked_id in ids

        assert shown(), f"published {host} {host_id} does not show its published {linked} {linked_id}"
        set_published(owner, linked, linked_id, "unpublish")
        assert not shown(), f"{host} {host_id} still shows {linked} {linked_id} to anonymous readers after it was unpublished"
        set_published(owner, linked, linked_id, "publish")
        assert shown(), f"republishing {linked} {linked_id} did not bring it back on {host} {host_id}"
    finally:
        for kind, record_id in reversed(made):
            if kind == "dataset":
                owner.gql("mutation($id: UUID!){ unPublishDataset(datasetId: $id){ __typename } }", {"id": record_id})
                error = owner.delete(kind, record_id, links.ORG)
                assert error is None, f"could not delete dataset {record_id} from dev: {error}"
            else:
                remove(owner, kind, record_id, links.ORG)
