# tests/api/smoke/test_api_180_publish_and_read_by_role.py
#
# Publishing, unpublishing and reading an organisation's draft events and publications,
# by role. Publishing needs the admin or owner role; an editor submits for review
# instead (test_api_func_011), and could publish only before that was deployed.
# Reading a draft needs any role in the organisation.
# The org's admin makes a complete draft, so a refusal can only come from the role check.
# Accounts and roles as in api_056. Every record is deleted by the admin at teardown.

import uuid

import pytest

from tests.api.review import assert_refused, review_flow_live
from tests.api.smoke.test_api_056_org_role_matrix import ROLES, accounts  # noqa: F401 (fixture)

pytestmark = [pytest.mark.api, pytest.mark.smoke]

RESULT = "success errors { nonFieldErrors } data { id status }"
KINDS = {
    "event": {
        "publish": "mutation($id: UUID!){ publishEvent(eventId:$id){ %s } }" % RESULT,
        "unpublish": "mutation($id: UUID!){ unpublishEvent(eventId:$id){ %s } }" % RESULT,
        "read": "query($id: UUID!){ event(eventId:$id){ id status } }",
        "refused": "You don't have permission to publish this event",
    },
    "publication": {
        "publish": "mutation($id: UUID!){ publishPublication(publicationId:$id){ %s } }" % RESULT,
        "unpublish": "mutation($id: UUID!){ unpublishPublication(publicationId:$id){ %s } }" % RESULT,
        "read": "query($id: UUID!){ getPublication(publicationId:$id){ id status } }",
        "refused": "You don't have permission to publish this resource",
    },
}
MAY_PUBLISH = {"viewer": False, "editor": True, "outsider": False}
MAY_READ = {"viewer": True, "editor": True, "outsider": False}
EVENT_FIELDS = {"location": "Online", "startDate": "2030-01-01", "endDate": "2030-01-02",
                "lumaEmbed": "https://lu.ma/embed/event/evt-zzauto/simple"}
LOOKUPS = "{ resourceTypes { id } activeSectors(pagination: {limit: 1}) { id } geographies { id } me { id } }"


def _payload(body, name):
    assert "errors" not in body, f"{name}: GraphQL errors {body['errors']}"
    return next(iter(body["data"].values()))


def _complete_draft(admin, kind, org):
    """A draft that passes every publish check, made by the org's admin."""
    name = f"zz-auto-pub-{uuid.uuid4().hex[:8]}"
    rid = admin.create_draft(kind, name, org)
    slug = admin.org_slug(org)
    if kind == "event":
        body = admin.gql("mutation($i: UpdateEventInput!){ updateEvent(input:$i){ success errors { nonFieldErrors } } }",
                         {"i": {"id": rid, **EVENT_FIELDS}}, slug)
    else:
        look = admin.gql(LOOKUPS)["data"]
        if not look["resourceTypes"]:
            pytest.skip("no active resource types on this backend, so nothing can be published")
        body = admin.gql(
            "mutation($i: UpdatePublicationInput!){ updatePublication(input:$i){ success errors { nonFieldErrors } } }",
            {"i": {"id": rid, "description": "zz-auto publish by role", "contributorIds": [look["me"]["id"]],
                   "publicationDate": "2024-01-01", "resourceTypeId": look["resourceTypes"][0]["id"],
                   "sectorIds": [look["activeSectors"][0]["id"]], "geographyIds": [int(look["geographies"][0]["id"])]}}, slug)
    assert _payload(body, f"filling {kind} {rid}")["success"], f"could not complete {kind} {rid}: {body}"
    return rid


def _status(admin, kind, rid):
    return _payload(admin.gql(KINDS[kind]["read"], {"id": rid}), f"reading {kind} {rid}")["status"]


def _try(caller, kind, action, rid, org):
    return _payload(caller.gql(KINDS[kind][action], {"id": rid}, caller._owner(org)), f"{action} {kind} {rid}")


def _check(result, allowed, kind, who, action, rid):
    if allowed:
        assert result["success"], f"{who} could not {action} {kind} {rid}: {result['errors']}"
    else:
        messages = (result["errors"] or {}).get("nonFieldErrors")
        assert not result["success"] and messages == [KINDS[kind]["refused"]], f"{who} was not refused {action} on {kind} {rid}: {result}"


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("role", ROLES)
def test_api_180_publish_and_unpublish_follow_the_role(accounts, kind, role):
    slot, org, admin_slot = ROLES[role]
    caller, admin = accounts[slot], accounts[admin_slot]
    who = f"account {slot} ({role} of {org})"
    rid = _complete_draft(admin, kind, org)
    try:
        if role == "editor" and review_flow_live(caller):
            send = lambda action: caller.gql(KINDS[kind][action], {"id": rid}, caller._owner(org))
            assert_refused(send("publish"), f"{who} publishing {kind} {rid}")
            assert _status(admin, kind, rid) == "DRAFT", f"{who} published {kind} {rid}"
            assert _try(admin, kind, "publish", rid, org)["success"], f"the admin could not publish {kind} {rid}"
            assert_refused(send("unpublish"), f"{who} unpublishing {kind} {rid}")
            assert _status(admin, kind, rid) == "PUBLISHED", f"{who} unpublished {kind} {rid}"
            return
        _check(_try(caller, kind, "publish", rid, org), MAY_PUBLISH[role], kind, who, "publish", rid)
        want = "PUBLISHED" if MAY_PUBLISH[role] else "DRAFT"
        assert _status(admin, kind, rid) == want, f"{kind} {rid} is not {want} after {who} tried to publish it"

        if not MAY_PUBLISH[role]:
            assert _try(admin, kind, "publish", rid, org)["success"], f"the admin could not publish {kind} {rid}"
        _check(_try(caller, kind, "unpublish", rid, org), MAY_PUBLISH[role], kind, who, "unpublish", rid)
        want = "DRAFT" if MAY_PUBLISH[role] else "PUBLISHED"
        assert _status(admin, kind, rid) == want, f"{kind} {rid} is not {want} after {who} tried to unpublish it"
    finally:
        admin.delete(kind, rid, org)


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("role", ROLES)
def test_api_180_draft_is_readable_only_with_a_role(accounts, kind, role):
    slot, org, admin_slot = ROLES[role]
    caller, admin = accounts[slot], accounts[admin_slot]
    rid = admin.create_draft(kind, f"zz-auto-read-{uuid.uuid4().hex[:8]}", org)
    try:
        body = caller.gql(KINDS[kind]["read"], {"id": rid})
        got = next(iter((body.get("data") or {}).values()), None)
        if MAY_READ[role]:
            assert got and got["id"] == rid, f"account {slot} ({role} of {org}) cannot read draft {kind} {rid}: {body}"
        else:
            assert got is None and body.get("errors"), f"account {slot} (no role in {org}) read draft {kind} {rid}: {body}"
    finally:
        admin.delete(kind, rid, org)
