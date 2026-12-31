# tests/api/collaborative_links.py
#
# Shared setup for the collaborative link tests (test_api_091..093): who calls,
# the drafts they link, and reading a collaborative back as its owner.
#
# Accounts on dev (re-checked by `outsider()`): account 4 is admin of
# test_org_4 (id 85) and editor of test_org_5 (id 86); account 2 is a member of
# neither. Not account 3: api_067 briefly adds it to both orgs, and the runs
# overlap under xdist. Every collaborative is a draft of test_org_4 owned by account 4.
# Both callers are ProviderAPI clients: their tokens renew, so a slow run never
# turns a signed-in outsider into an anonymous one.
#
# Link mutations answer `Type... | OperationInfo`; a caller without change
# rights gets a top-level error carrying REFUSED and `data: null`.

import os
import uuid
from contextlib import contextmanager

import pytest

from utils.provider_api import ProviderAPI

OWNER, OUTSIDER = 4, 2
ORG = "test_org_4"
REFUSED = "You don't have permission to change this collaborative"

# kind -> (publish mutation suffix, its id argument and type)
PUBLISH = {
    "dataset": ("Dataset", "datasetId", "UUID!"),
    "usecase": ("UseCase", "useCaseId", "String!"),
    "publication": ("Publication", "publicationId", "UUID!"),
    "event": ("Event", "eventId", "UUID!"),
    "collaborative": ("Collaborative", "collaborativeId", "String!"),
}
WRAPPED = ("publication", "event")  # these answer {success, errors, data}, the others the record itself


def account(n):
    email, password = os.getenv(f"TEST_EMAIL_{n}"), os.getenv(f"TEST_PASSWORD_{n}")
    if not (os.getenv("API_BASE_URL") and email and password):
        pytest.skip(f"API_BASE_URL / TEST_EMAIL_{n} / TEST_PASSWORD_{n} not set")
    return ProviderAPI(email, password)


def orgs(caller):
    """{organization name: id} for every organization the caller is a member of."""
    body = caller.gql("{ me { organizationMemberships { organization { id name } } } }")
    assert not body.get("errors"), f"reading memberships failed: {body['errors']}"
    return {m["organization"]["name"]: m["organization"]["id"] for m in body["data"]["me"]["organizationMemberships"]}


def outsider(owner):
    """Account 2, after checking it really has no role in the collaborative's organization."""
    caller = account(OUTSIDER)
    org_id = orgs(owner)[ORG]
    member_of = orgs(caller)
    assert org_id not in member_of.values(), (
        f"account {OUTSIDER} is a member of {ORG} (id {org_id}), so it is no outsider: {member_of}")
    return caller


def user_id(caller):
    return caller.gql("{ me { id } }")["data"]["me"]["id"]


def title(what):
    return f"zz-auto-collab-{what}-{uuid.uuid4().hex[:8]}"


@contextmanager
def draft(owner, kind, org=None):
    """A draft created through the API, deleted afterwards."""
    record_id = owner.create_draft(kind, title(kind), org)
    try:
        yield record_id
    finally:
        error = owner.delete(kind, record_id, org)
        assert error is None, f"could not delete {kind} {record_id} from dev: {error}"


def switch(owner, kind, record_id, publish=True):
    """Publish or unpublish a record; returns the whole body."""
    suffix, arg, gql_type = PUBLISH[kind]
    verb = "publish" if publish else "unPublish" if kind == "dataset" else "unpublish"
    answer = ("success errors { nonFieldErrors } data { status }" if kind in WRAPPED else
              "__typename ... on Type%s { status } ... on OperationInfo { messages { message } }" % suffix)
    return owner.gql("mutation($r: %s){ %s%s(%s: $r){ %s } }" % (gql_type, verb, suffix, arg, answer), {"r": record_id})


@contextmanager
def collaborative(owner):
    with draft(owner, "collaborative", ORG) as collaborative_id:
        yield collaborative_id


def ids(rows):
    return sorted(str(row["id"]) for row in rows or [])


def read(owner, collaborative_id, selection):
    """The collaborative as its owner sees it."""
    body = owner.gql("query($id: ID!){ collaborative(pk: $id){ %s } }" % selection, {"id": collaborative_id})
    assert not body.get("errors"), f"reading collaborative {collaborative_id} failed: {body['errors']}"
    return body["data"]["collaborative"]


def changed(owner, query, variables):
    """Run a link mutation as `owner` and return its payload; any refusal fails the test."""
    body = owner.gql(query, variables)
    assert not body.get("errors"), f"{query[:70]}... with {variables} was refused: {body['errors']}"
    payload = next(iter(body["data"].values()))
    assert not payload.get("messages"), f"{query[:70]}... with {variables} failed: {payload['messages']}"
    return payload


def assert_refused(body, what):
    """`body` must be the permission refusal, and nothing else."""
    messages = [e.get("message") for e in body.get("errors") or []]
    assert messages == [REFUSED] and body.get("data") is None, (
        f"{what} was not refused with {REFUSED!r}: {body}")
