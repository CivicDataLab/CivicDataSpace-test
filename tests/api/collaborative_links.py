# tests/api/collaborative_links.py
#
# Shared setup for the collaborative link tests (test_api_091..093, 172, 197 and
# the Resources tests prv_func_290/291/314 and con_func_309): who calls, the records
# they link, and reading a collaborative back as its owner.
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

from tests.api import publications as pub
from tests.api import publish_ready
from utils.provider_api import ProviderAPI

OWNER, OUTSIDER = 4, 2
ORG = "test_org_4"
REFUSED = "You don't have permission to change this collaborative"

# The pull requests behind events on a collaborative (API) and its Resources card (UI, needs the API one too).
# TODO: fill in both numbers once the PRs exist; until then every test marked with these skips.
TODO_BE_PR = "DataSpaceBackend#TODO"
TODO_FE_PR = "DataSpaceFrontend#TODO"
needs_events_api = pytest.mark.deployed_pr(TODO_BE_PR)
needs_resources_ui = pytest.mark.deployed_pr(TODO_FE_PR, site="HOME_URL_DEV")

# kind -> (list on the collaborative, link mutation suffix, its id argument and type)
LINKS = {
    "dataset": ("datasets", "DatasetToCollaborative", "datasetId", "UUID!"),
    "usecase": ("useCases", "UsecaseToCollaborative", "usecaseId", "String!"),
    "publication": ("publications", "PublicationToCollaborative", "publicationId", "UUID!"),
    "event": ("events", "EventToCollaborative", "eventId", "UUID!"),
}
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


def ready(owner, kind, org=None, name=None):
    """A draft with everything publishing asks for; returns its id."""
    name = name or title(kind)
    if kind == "publication":
        fields = pub.complete_fields(owner.client)
        return pub.create(owner.client, org=org, **{**fields, "title": name})["id"]
    record_id = owner.create_draft(kind, name, org)
    if kind == "event":
        publish_ready.make_event_publishable(owner.client, record_id)
    elif kind == "dataset":
        publish_ready.make_dataset_publishable(owner.client, record_id)
    elif kind == "usecase":
        publish_ready.make_use_case_publishable(owner.client, record_id)
    else:
        publish_ready.make_collaborative_publishable(owner.client, record_id)
    return record_id


def switch(owner, kind, record_id, publish=True):
    """Publish or unpublish a record; returns the whole body."""
    suffix, arg, gql_type = PUBLISH[kind]
    verb = "publish" if publish else "unPublish" if kind == "dataset" else "unpublish"
    answer = ("success errors { nonFieldErrors } data { status }" if kind in WRAPPED else
              "__typename ... on Type%s { status } ... on OperationInfo { messages { message } }" % suffix)
    return owner.gql("mutation($r: %s){ %s%s(%s: $r){ %s } }" % (gql_type, verb, suffix, arg, answer), {"r": record_id})


def set_published(owner, kind, record_id, publish=True):
    body = switch(owner, kind, record_id, publish)
    record = next(iter((body.get("data") or {}).values()), None) or {}
    if kind in WRAPPED:
        record = record.get("data") or {}
    want = "PUBLISHED" if publish else "DRAFT"
    assert record.get("status") == want, f"{kind} {record_id} did not become {want}: {body}"


def remove(owner, kind, record_id, org=None):
    switch(owner, kind, record_id, publish=False)  # deleting while published leaves it in search (DataSpaceBackend#396)
    error = owner.delete(kind, record_id, org)
    assert error is None, f"could not delete {kind} {record_id} from dev: {error}"


@contextmanager
def published(owner, kind, org=None, name=None):
    """A published record made through the API, unpublished and deleted afterwards."""
    record_id = ready(owner, kind, org, name)
    try:
        set_published(owner, kind, record_id)
        yield record_id
    finally:
        remove(owner, kind, record_id, org)


def link_mutation(kind):
    _, suffix, arg, gql_type = LINKS[kind]
    return ("mutation($c: String!, $r: %s){ add%s(collaborativeId: $c, %s: $r)"
            "{ __typename ... on OperationInfo { messages { message } } } }" % (gql_type, suffix, arg))


def connect(owner, collaborative_id, kind, record_id):
    changed(owner, link_mutation(kind), {"c": collaborative_id, "r": record_id})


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
