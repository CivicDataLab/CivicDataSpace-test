# tests/api/smoke/test_api_170_publish_rights_by_role.py
#
# Who may publish and unpublish an organization's use case or collaborative.
# api_056 covers create/update/delete/list per role; this is the publish switch,
# and 170d/170e who may open a draft (DataSpaceBackend#411).
# Accounts on dev (see api_056): 4 admin of test_org_4 and editor of test_org_5,
# 5 admin of test_org_5 and viewer of test_org_4, 2 member of neither.
#
# The org's admin creates every record: the creator may always change it, so a
# record made by the caller would pass for the wrong reason. Each draft is made
# publish-ready first, so a refusal can only come from the permission check, and
# the status is read back through the admin. Unpublished, then deleted at teardown.

import uuid

import pytest

from tests.api import collaborative_links as links
from tests.api.publications import gql
from tests.api.publish_ready import make_collaborative_publishable, make_use_case_publishable
from tests.api.review import review_flow_live

pytestmark = [pytest.mark.api, pytest.mark.smoke]

# kind -> (GraphQL type suffix, read field, id argument, noun in the refusal, make ready)
KINDS = {
    "usecase": ("UseCase", "useCase", "useCaseId", "use case", make_use_case_publishable),
    "collaborative": ("Collaborative", "collaborative", "collaborativeId", "collaborative", make_collaborative_publishable),
}
VIEWER, OUTSIDER, EDITOR_ORG, EDITOR_ORG_ADMIN = 5, 2, "test_org_5", 5


def switch(api_or_client, kind, verb, record_id):
    """publish / unpublish as the given caller; returns the whole body."""
    suffix, _, arg, _, _ = KINDS[kind]
    query = ("mutation($r: String!){ %s%s(%s: $r){ __typename ... on Type%s { status } "
             "... on OperationInfo { messages { message } } } }" % (verb, suffix, arg, suffix))
    if hasattr(api_or_client, "gql"):
        return api_or_client.gql(query, {"r": record_id})
    return gql(api_or_client, query, {"r": record_id})


def status(admin, kind, record_id):
    _, field, _, _, _ = KINDS[kind]
    body = admin.gql("query($r: ID!){ %s(pk: $r){ status } }" % field, {"r": record_id})
    assert not body.get("errors"), f"reading {kind} {record_id} failed: {body['errors']}"
    return body["data"][field]["status"]


def ready_draft(admin, kind, org):
    record_id = admin.create_draft(kind, f"zz-auto-pubrole-{uuid.uuid4().hex[:8]}", org)
    KINDS[kind][4](admin.client, record_id)
    return record_id


def remove(admin, kind, record_id, org):
    switch(admin, kind, "unpublish", record_id)  # deleting while published leaves it in search (DataSpaceBackend#396)
    error = admin.delete(kind, record_id, org)
    assert error is None, f"could not delete {kind} {record_id} from dev: {error}"


@pytest.fixture(scope="module")
def owner():
    return links.account(links.OWNER)


@pytest.fixture(scope="module")
def callers(owner, anon_graphql_client):
    viewer = links.account(VIEWER)
    assert links.orgs(owner)[links.ORG] in links.orgs(viewer).values(), (
        f"account {VIEWER} is not a member of {links.ORG}, so it cannot stand for a viewer")
    return {"viewer": viewer, "outsider": links.outsider(owner), "anonymous": anon_graphql_client}


@pytest.fixture(scope="module", params=list(KINDS))
def record(request, owner):
    """(kind, id) of a publish-ready draft of test_org_4, made by its admin."""
    record_id = ready_draft(owner, request.param, links.ORG)
    yield request.param, record_id
    remove(owner, request.param, record_id, links.ORG)


def assert_refused(body, kind, what):
    noun = KINDS[kind][3]
    messages = [e.get("message") for e in body.get("errors") or []]
    # The second wording comes with the review flow (test_api_func_011).
    expected = (f"You don't have permission to change this {noun}", "You don't have permission to publish or unpublish this")
    assert len(messages) == 1 and messages[0].startswith(expected) and body.get("data") is None, (
        f"{what} was not refused: {body}")


@pytest.mark.parametrize("caller", ["viewer", "outsider", "anonymous"])
def test_api_170a_caller_without_change_rights_cannot_publish(owner, callers, record, caller):
    kind, record_id = record
    body = switch(callers[caller], kind, "publish", record_id)
    assert_refused(body, kind, f"{caller} publishing {kind} {record_id}")
    assert status(owner, kind, record_id) == "DRAFT", f"{caller} published {kind} {record_id}"


@pytest.mark.parametrize("caller", ["viewer", "outsider", "anonymous"])
def test_api_170b_caller_without_change_rights_cannot_unpublish(owner, callers, record, caller):
    kind, record_id = record
    assert switch(owner, kind, "publish", record_id)["data"]["publish" + KINDS[kind][0]]["status"] == "PUBLISHED"
    try:
        body = switch(callers[caller], kind, "unpublish", record_id)
        assert_refused(body, kind, f"{caller} unpublishing {kind} {record_id}")
        assert status(owner, kind, record_id) == "PUBLISHED", f"{caller} unpublished {kind} {record_id}"
    finally:
        switch(owner, kind, "unpublish", record_id)


@pytest.mark.parametrize("kind", list(KINDS))
def test_api_170c_editor_publishes_and_unpublishes(owner, kind):
    """Refused both ways once the review flow is deployed; before that, an editor may."""
    admin = links.account(EDITOR_ORG_ADMIN)
    record_id = ready_draft(admin, kind, EDITOR_ORG)
    try:
        if review_flow_live(owner):
            assert_refused(switch(owner, kind, "publish", record_id), kind, f"editor publishing {kind} {record_id}")
            assert status(admin, kind, record_id) == "DRAFT", f"an editor published {kind} {record_id}"
            assert not switch(admin, kind, "publish", record_id).get("errors")
            assert_refused(switch(owner, kind, "unpublish", record_id), kind, f"editor unpublishing {kind} {record_id}")
            assert status(admin, kind, record_id) == "PUBLISHED", f"an editor unpublished {kind} {record_id}"
            return
        for verb, expected in (("publish", "PUBLISHED"), ("unpublish", "DRAFT")):
            body = switch(owner, kind, verb, record_id)
            assert not body.get("errors"), f"editor {verb} of {kind} {record_id} was refused: {body}"
            assert status(admin, kind, record_id) == expected, f"editor {verb} of {kind} {record_id} did not apply"
    finally:
        remove(admin, kind, record_id, EDITOR_ORG)


def opens(api_or_client, kind, record_id, public_id):
    """{read: the id it returned, or None} for every way to open this record."""
    _, field, _, _, _ = KINDS[kind]
    reads = {field: ("query($r: ID!){ %s(pk: $r){ id } }" % field, record_id)}
    if kind == "collaborative":  # what its Preview page reads; a use case's page serves published ones only
        reads["collaborativeBySlug"] = ("query($r: String!){ collaborativeBySlug(publicId: $r){ id } }", public_id)
    out = {}
    for name, (query, value) in reads.items():
        body = api_or_client.gql(query, {"r": value}) if hasattr(api_or_client, "gql") else gql(api_or_client, query, {"r": value})
        row = (body.get("data") or {}).get(name)
        if row is None:
            messages = [e.get("message", "") for e in body.get("errors") or []]
            assert messages and all("does not exist" in m for m in messages), f"{name} of {value} failed for another reason: {body}"
        out[name] = row and str(row["id"])
    return out


def public_id_of(admin, kind, record_id):
    field = KINDS[kind][1]
    return admin.gql("query($r: ID!){ %s(pk: $r){ publicId } }" % field, {"r": record_id})["data"][field]["publicId"]


@pytest.mark.parametrize("caller", ["viewer", "outsider", "anonymous"])
def test_api_170d_caller_without_change_rights_cannot_open_a_draft(owner, callers, record, caller):
    kind, record_id = record
    public_id = public_id_of(owner, kind, record_id)
    assert set(opens(owner, kind, record_id, public_id).values()) == {record_id}, f"its admin cannot open draft {kind} {record_id}"
    seen = opens(callers[caller], kind, record_id, public_id)
    assert set(seen.values()) == {None}, f"{caller} opened draft {kind} {record_id}: {seen}"


@pytest.mark.parametrize("kind", list(KINDS))
def test_api_170e_editor_opens_a_colleagues_draft(owner, kind):
    admin = links.account(EDITOR_ORG_ADMIN)
    record_id = admin.create_draft(kind, f"zz-auto-pubrole-{uuid.uuid4().hex[:8]}", EDITOR_ORG)
    try:
        seen = opens(owner, kind, record_id, public_id_of(admin, kind, record_id))
        assert set(seen.values()) == {record_id}, f"editor cannot open draft {kind} {record_id}: {seen}"
    finally:
        error = admin.delete(kind, record_id, EDITOR_ORG)
        assert error is None, f"could not delete {kind} {record_id} from dev: {error}"
