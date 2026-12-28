# tests/api/smoke/test_api_171_published_record_is_frozen.py
#
# A published use case or collaborative is changed only by unpublishing it first:
# every edit, metadata and link mutation must refuse it with "not in draft status"
# and leave it as it was. func_003 checks updateUseCase alone; this covers the
# edit, metadata, contributor, dataset, partner/supporter and list-replace
# mutations (plus updateCollaborativeUseCases) for both kinds, called by the owner
# (account 4, admin of test_org_4), so a refusal can only come from the status
# check. Not covered: add/remove of a single publication or use case.
#
# One record per kind, with a contributor, a dataset, a partner and a supporter
# linked while it was a draft, so each removal aims at something really linked
# (removing what is not linked errors too, for another reason). Unpublished, then
# deleted at teardown.
# Known failure: remove{Partner,Supporting}OrganizationFrom{UseCase,Collaborative}
# have no status check and apply to a published record.

import uuid

import pytest

from tests.api import collaborative_links as links
from tests.api.publish_ready import public_dataset_id
from tests.api.smoke.test_api_170_publish_rights_by_role import KINDS, ready_draft, remove, switch

pytestmark = [pytest.mark.api, pytest.mark.smoke]

SEL = "__typename ... on OperationInfo { messages { message } }"
STATE = ("status title contributors { id } datasets { id } sectors { id } "
         "partnerOrganizations { id } supportingOrganizations { id }")
LIST = {"usecase": "Usecase", "collaborative": "Collaborative"}  # spelling of the update<List> mutations

# name -> (mutation template, argument, GraphQL type, value key in the fixture)
# {S}: UseCase / Collaborative, {L}: Usecase / Collaborative
ATTEMPTS = {
    "add-contributor": ("addContributorTo{S}", "userId", "ID!", "me"),
    "remove-contributor": ("removeContributorFrom{S}", "userId", "ID!", "me"),
    "update-contributors": ("update{L}Contributors", "userIds", "[ID!]!", "none"),
    "add-dataset": ("addDatasetTo{S}", "datasetId", "UUID!", "dataset"),
    "remove-dataset": ("removeDatasetFrom{S}", "datasetId", "UUID!", "dataset"),
    "update-datasets": ("update{L}Datasets", "datasetIds", "[UUID!]!", "none"),
    "update-publications": ("update{L}Publications", "publicationIds", "[UUID!]!", "none"),
    "update-use-cases": ("updateCollaborativeUseCases", "useCaseIds", "[String!]!", "none"),  # collaborative only
    "add-partner": ("addPartnerOrganizationTo{S}", "organizationId", "ID!", "supporter"),
    "remove-partner": ("removePartnerOrganizationFrom{S}", "organizationId", "ID!", "partner"),
    "add-supporter": ("addSupportingOrganizationTo{S}", "organizationId", "ID!", "partner"),
    "remove-supporter": ("removeSupportingOrganizationFrom{S}", "organizationId", "ID!", "supporter"),
}


def attempt(owner, kind, name, record_id, values):
    suffix, _, arg, _, _ = KINDS[kind]
    if name == "update":
        return owner.gql("mutation($d: %sInputPartial!){ update%s(data: $d){ __typename } }" % (suffix, suffix),
                         {"d": {"id": record_id, "title": f"zz-auto-frozen-{uuid.uuid4().hex[:6]}"}})
    if name == "metadata":
        return owner.gql("mutation($i: Update%sMetadataInput!){ addUpdate%sMetadata(updateMetadataInput: $i){ %s } }"
                         % (suffix, LIST[kind], SEL),
                         {"i": {"id": record_id, "metadata": [], "tags": None, "sectors": [],
                                "sdgs": [], "geographies": []}})
    if name == "update-organizations":
        return owner.gql("mutation($r: String!, $x: [ID!]!){ update%sOrganizationRelationships(%s: $r, "
                         "supporterOrganizationIds: $x, partnerOrganizationIds: $x){ %s } }" % (LIST[kind], arg, SEL),
                         {"r": record_id, "x": []})
    template, var, gql_type, key = ATTEMPTS[name]
    op = template.format(S=suffix, L=LIST[kind])
    return owner.gql("mutation($r: String!, $x: %s){ %s(%s: $r, %s: $x){ %s } }" % (gql_type, op, arg, var, SEL),
                     {"r": record_id, "x": values[key]})


def messages(body):
    found = [e.get("message", "") for e in body.get("errors") or []]
    for payload in (body.get("data") or {}).values():
        found += [m["message"] for m in ((payload or {}).get("messages") or [])]
    return found


@pytest.fixture(scope="module")
def owner():
    return links.account(links.OWNER)


@pytest.fixture(scope="module")
def published(owner):
    """kind -> (record id, values), made on first use: a published record with every kind of link."""
    orgs = links.orgs(owner)
    values = {"me": links.user_id(owner), "dataset": str(public_dataset_id(owner.client)), "none": [],
              "partner": orgs["test_org_5"], "supporter": orgs[links.ORG]}
    made = {}

    def get(kind):
        if kind not in made:
            record_id = ready_draft(owner, kind, links.ORG)
            made[kind] = record_id
            # ATTEMPTS adds each org in the other role; swapped, the draft gets them in their own
            swapped = {**values, "partner": values["supporter"], "supporter": values["partner"]}
            for name in ("add-contributor", "add-partner", "add-supporter"):
                body = attempt(owner, kind, name, record_id, swapped)
                assert not messages(body), f"{name} on draft {kind} {record_id} failed: {body}"
            body = switch(owner, kind, "publish", record_id)
            assert not messages(body), f"publishing {kind} {record_id} failed: {body}"
        return made[kind], values

    yield get
    for kind, record_id in made.items():
        remove(owner, kind, record_id, links.ORG)


def state(owner, kind, record_id):
    field = KINDS[kind][1]
    body = owner.gql("query($r: ID!){ %s(pk: $r){ %s } }" % (field, STATE), {"r": record_id})
    assert not body.get("errors"), f"reading {kind} {record_id} failed: {body['errors']}"
    record = body["data"][field]
    return {k: sorted(r["id"] for r in v) if isinstance(v, list) else v for k, v in record.items()}


NAMES = ["update", "metadata", *ATTEMPTS, "update-organizations"]


@pytest.mark.parametrize("kind,name", [pytest.param(k, n, id=f"{k}-{n}") for k in KINDS for n in NAMES
                                       if not (k == "usecase" and n == "update-use-cases")])
def test_api_171_published_record_refuses_changes(owner, published, kind, name):
    record_id, values = published(kind)
    before = state(owner, kind, record_id)
    assert before["status"] == "PUBLISHED", f"{kind} {record_id} is not published: {before}"
    target = {"remove-partner": "partnerOrganizations", "remove-supporter": "supportingOrganizations",
              "remove-contributor": "contributors", "remove-dataset": "datasets"}.get(name)
    if target:
        assert str(values[ATTEMPTS[name][3]]) in before[target], f"{name}: nothing to remove on {kind} {record_id}: {before}"
    body = attempt(owner, kind, name, record_id, values)
    assert any("not in draft status" in m for m in messages(body)), (
        f"{name} on published {kind} {record_id} was not refused as not a draft: {body}")
    assert state(owner, kind, record_id) == before, f"{name} changed published {kind} {record_id}"
