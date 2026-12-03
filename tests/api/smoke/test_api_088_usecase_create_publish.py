# tests/api/smoke/test_api_088_usecase_create_publish.py
#
# createUseCase, useCaseBySlug and unpublishUseCase. createUseCase takes every
# model field, but the owner, organization (from the header), status and
# public id are the server's to set (api/schema/create_in_organization.py).
# A published use case is found by its public id or its whole link; a draft is
# not. Only the use case's owner or its org's editors may create in the org or
# unpublish. Account 2 writes in "test org 2"; account 3 has no role there.
# Every use case made here is deleted at teardown.

import uuid

import pytest

from tests.api import usecase_links as links
from tests.api.publications import gql
from tests.api.publish_ready import make_use_case_publishable

pytestmark = [pytest.mark.api, pytest.mark.smoke]

READ = "query($id: ID!){ useCase(pk:$id){ id title status publicId user { id } organization { id } } }"
BY_SLUG = "query($p: String!){ useCaseBySlug(publicId:$p){ id status } }"
PUBLISH = "mutation($id: String!){ publishUseCase(useCaseId:$id){ __typename ... on TypeUseCase { status } } }"
UNPUBLISH = """mutation($id: String!){ unpublishUseCase(useCaseId:$id){
  __typename ... on TypeUseCase { status } ... on OperationInfo { messages { message } } } }"""
TABLE = """query($f: [FilterSpec!]){ useCasesTable(filters:$f){ totalItemsCount data { id } } }"""


@pytest.fixture(scope="module")
def accounts():
    return links.accounts()


def test_create_use_case_sets_owner_org_and_status_itself(accounts):
    owner, outsider, org = accounts
    title, sent_public_id = links.new_title(), f"zzauto{uuid.uuid4().hex[:6]}"
    other_org = next(iter(outsider.org_ids.values()), None)
    body = links.create(owner, org, title, summary="api_088 create check", status="PUBLISHED",
                        publicId=sent_public_id, user={"set": outsider.user_id},
                        **({"organization": {"set": other_org}} if other_org else {}))
    assert not body.get("errors") and body["data"]["createUseCase"], f"createUseCase failed: {body}"
    use_case = body["data"]["createUseCase"]
    try:
        stored = owner.gql(READ, {"id": use_case["id"]})
        assert not stored.get("errors"), f"use case {use_case['id']} cannot be read back: {stored['errors']}"
        stored = stored["data"]["useCase"]
        assert stored["title"] == title, f"use case {use_case['id']}: title {stored['title']!r}, sent {title!r}"
        assert stored["user"]["id"] == owner.user_id, (
            f"use case {use_case['id']} belongs to user {stored['user']['id']}, not the caller {owner.user_id} "
            f"(the input named {outsider.user_id})")
        assert (stored["organization"] or {}).get("id") == org, (
            f"use case {use_case['id']} is in org {stored['organization']}, not {org} from the header "
            f"(the input named {other_org})")
        assert stored["status"] == "DRAFT", f"use case {use_case['id']} was created {stored['status']}, not DRAFT"
        assert stored["publicId"] and stored["publicId"] != sent_public_id, (
            f"use case {use_case['id']} kept the public id the caller chose: {stored['publicId']!r}")
    finally:
        links.delete(owner, outsider, use_case_id=use_case["id"])


@pytest.mark.parametrize("caller", ["anonymous", "outsider"])
def test_create_use_case_in_org_refused_without_a_role(accounts, anon_graphql_client, caller):
    owner, outsider, org = accounts
    title = links.new_title()
    variables = {"d": {"title": title, "publicId": "", "user": {"set": owner.user_id}}}
    if caller == "anonymous":
        body = gql(anon_graphql_client, links.CREATE, variables, org)
    else:
        body = outsider.gql(links.CREATE, variables, org)
    made = (body.get("data") or {}).get("createUseCase")
    try:
        assert body.get("errors") and not made, f"{caller} created use case {made} in org {org}: {body}"
        table = owner.gql(TABLE, {"f": [{"field": "title", "value": title}]}, org)
        assert not table.get("errors"), f"listing org {org} failed: {table['errors']}"
        assert table["data"]["useCasesTable"]["totalItemsCount"] == 0, (
            f"org {org} lists a use case titled {title!r} after the {caller} create was refused: "
            f"{table['data']['useCasesTable']['data']}")
    finally:
        if made:
            links.delete(owner, outsider, use_case_id=made["id"])


def test_published_use_case_found_by_link_until_unpublished(accounts, anon_graphql_client):
    owner, outsider, org = accounts
    body = links.create(owner, org, links.new_title())
    assert not body.get("errors"), f"createUseCase failed: {body['errors']}"
    use_case = body["data"]["createUseCase"]
    uc_id, public_id, url_slug = use_case["id"], use_case["publicId"], use_case["urlSlug"]

    def by_slug(value):
        found = gql(anon_graphql_client, BY_SLUG, {"p": value})
        assert not found.get("errors"), f"useCaseBySlug({value!r}) failed: {found['errors']}"
        return found["data"]["useCaseBySlug"]

    try:
        assert by_slug(public_id) is None, f"draft use case {uc_id} is found by its public id {public_id}"
        owner._renew()
        make_use_case_publishable(owner.client, uc_id)
        published = links.payload(owner.gql(PUBLISH, {"id": uc_id}), "publishUseCase")
        assert published["status"] == "PUBLISHED", f"use case {uc_id} did not publish: {published}"

        for value in (public_id, url_slug):
            found = by_slug(value)
            assert found and found["id"] == uc_id, f"published use case {uc_id} not found by {value!r}: {found}"

        for name, call in (("outsider", lambda: outsider.gql(UNPUBLISH, {"id": uc_id})),
                           ("anonymous", lambda: gql(anon_graphql_client, UNPUBLISH, {"id": uc_id}))):
            body = call()
            assert links.refused(body, "unpublishUseCase"), f"{name} unpublished use case {uc_id}: {body}"
            assert by_slug(public_id), f"use case {uc_id} left the public pages after the {name} unpublish was refused"

        unpublished = links.payload(owner.gql(UNPUBLISH, {"id": uc_id}), "unpublishUseCase")
        assert unpublished["status"] == "DRAFT", f"unpublishUseCase({uc_id}) answered {unpublished}"
        assert by_slug(public_id) is None, f"unpublished use case {uc_id} is still found by {public_id}"
        stored = owner.gql(READ, {"id": uc_id})["data"]["useCase"]
        assert stored["status"] == "DRAFT", f"use case {uc_id} is stored as {stored['status']} after unpublish"
    finally:
        links.delete(owner, use_case_id=uc_id)
