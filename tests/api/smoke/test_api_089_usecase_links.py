# tests/api/smoke/test_api_089_usecase_links.py
#
# A use case's contributors, datasets and partner/supporting organizations:
# each add, remove and replace persists and reads back through
# contributorsByUseCase / datasetByUseCase / useCase. A signed-in user with no
# role in the use case's org, and an anonymous caller, can change none of it
# and cannot read the draft's links. Account 2 owns one draft in "test org 2"
# for the module; it is deleted at teardown.

import pytest

from tests.api import usecase_links as links
from tests.api.publications import gql
from tests.api.publish_ready import public_dataset_id

pytestmark = [pytest.mark.api, pytest.mark.smoke]

PARTNER_ORG, SUPPORTER_ORG = "my test agency", "test org name"  # test orgs of accounts 2 and 3

UC = "__typename ... on TypeUseCase { id } ... on OperationInfo { messages { message } }"
REL = ("__typename ... on TypeUseCaseOrganizationRelationship { relationshipType organization { id } } "
       "... on OperationInfo { messages { message } }")
M = {
    "addContributorToUseCase": f"mutation($u: String!, $x: ID!){{ addContributorToUseCase(useCaseId:$u, userId:$x){{ {UC} }} }}",
    "removeContributorFromUseCase":
        f"mutation($u: String!, $x: ID!){{ removeContributorFromUseCase(useCaseId:$u, userId:$x){{ {UC} }} }}",
    "updateUsecaseContributors":
        f"mutation($u: String!, $x: [ID!]!){{ updateUsecaseContributors(useCaseId:$u, userIds:$x){{ {UC} }} }}",
    "addDatasetToUseCase": f"mutation($u: String!, $x: UUID!){{ addDatasetToUseCase(useCaseId:$u, datasetId:$x){{ {UC} }} }}",
    "removeDatasetFromUseCase":
        f"mutation($u: String!, $x: UUID!){{ removeDatasetFromUseCase(useCaseId:$u, datasetId:$x){{ {UC} }} }}",
    "addPartnerOrganizationToUseCase":
        f"mutation($u: String!, $x: ID!){{ addPartnerOrganizationToUseCase(useCaseId:$u, organizationId:$x){{ {REL} }} }}",
    "removePartnerOrganizationFromUseCase":
        f"mutation($u: String!, $x: ID!){{ removePartnerOrganizationFromUseCase(useCaseId:$u, organizationId:$x){{ {REL} }} }}",
    "addSupportingOrganizationToUseCase":
        f"mutation($u: String!, $x: ID!){{ addSupportingOrganizationToUseCase(useCaseId:$u, organizationId:$x){{ {REL} }} }}",
    "removeSupportingOrganizationFromUseCase":
        f"mutation($u: String!, $x: ID!){{ removeSupportingOrganizationFromUseCase(useCaseId:$u, organizationId:$x){{ {REL} }} }}",
    "updateUsecaseOrganizationRelationships": (
        "mutation($u: String!, $s: [ID!]!, $p: [ID!]!){ updateUsecaseOrganizationRelationships("
        f"useCaseId:$u, supporterOrganizationIds:$s, partnerOrganizationIds:$p){{ {UC} }} }}"),
}
LINKS = """query($id: ID!, $s: String!){
  useCase(pk:$id){ contributors { id } datasets { id } datasetCount
                   partnerOrganizations { id } supportingOrganizations { id } }
  contributorsByUseCase(useCaseId:$s){ id }
  datasetByUseCase(useCaseId:$s){ id } }"""


@pytest.fixture(scope="module")
def setup():
    owner, outsider, org = links.accounts()
    partner, supporter = owner.org_ids.get(PARTNER_ORG), outsider.org_ids.get(SUPPORTER_ORG)
    if not (partner and supporter):
        pytest.skip(f"{PARTNER_ORG!r} (account 2) or {SUPPORTER_ORG!r} (account 3) is missing on this environment")
    body = links.create(owner, org, links.new_title())
    assert not body.get("errors"), f"createUseCase failed: {body['errors']}"
    uc_id = body["data"]["createUseCase"]["id"]
    yield {"owner": owner, "outsider": outsider, "uc": uc_id, "partner": partner, "supporter": supporter,
           "dataset": str(public_dataset_id(owner.client))}
    links.delete(owner, use_case_id=uc_id)


def run(api, name, uc, **variables):
    return api.gql(M[name], {"u": uc, **variables})


def stored(s):
    """The draft's links as the owner reads them, each as a set of ids."""
    body = s["owner"].gql(LINKS, {"id": s["uc"], "s": s["uc"]})
    assert not body.get("errors"), f"reading use case {s['uc']} links failed: {body['errors']}"
    uc, ids = body["data"]["useCase"], lambda rows: {r["id"] for r in rows or []}
    out = {"contributors": ids(uc["contributors"]), "datasets": ids(uc["datasets"]),
           "partners": ids(uc["partnerOrganizations"]), "supporters": ids(uc["supportingOrganizations"]),
           "contributorsByUseCase": ids(body["data"]["contributorsByUseCase"]),
           "datasetByUseCase": ids(body["data"]["datasetByUseCase"])}
    assert out["contributors"] == out["contributorsByUseCase"], f"use case {s['uc']}: contributors disagree: {out}"
    assert out["datasets"] == out["datasetByUseCase"] and uc["datasetCount"] == len(out["datasets"]), (
        f"use case {s['uc']}: datasets disagree (datasetCount {uc['datasetCount']}): {out}")
    return out


def test_contributors_add_remove_and_replace(setup):
    s, owner = setup, setup["owner"]
    me, other = owner.user_id, setup["outsider"].user_id
    links.payload(run(owner, "updateUsecaseContributors", s["uc"], x=[]), "updateUsecaseContributors")

    links.payload(run(owner, "addContributorToUseCase", s["uc"], x=other), "addContributorToUseCase")
    assert stored(s)["contributorsByUseCase"] == {other}, f"use case {s['uc']}: user {other} was not added: {stored(s)}"

    links.payload(run(owner, "removeContributorFromUseCase", s["uc"], x=other), "removeContributorFromUseCase")
    assert stored(s)["contributors"] == set(), f"use case {s['uc']}: user {other} was not removed: {stored(s)}"

    links.payload(run(owner, "updateUsecaseContributors", s["uc"], x=[other]), "updateUsecaseContributors")
    links.payload(run(owner, "updateUsecaseContributors", s["uc"], x=[me]), "updateUsecaseContributors")
    assert stored(s)["contributors"] == {me}, (
        f"use case {s['uc']}: updateUsecaseContributors([{me}]) after [{other}] should replace the list: {stored(s)}")


def test_datasets_add_and_remove(setup):
    s, owner, dataset = setup, setup["owner"], setup["dataset"]
    links.payload(run(owner, "addDatasetToUseCase", s["uc"], x=dataset), "addDatasetToUseCase")
    assert stored(s)["datasetByUseCase"] == {dataset}, f"use case {s['uc']}: dataset {dataset} was not added: {stored(s)}"

    links.payload(run(owner, "removeDatasetFromUseCase", s["uc"], x=dataset), "removeDatasetFromUseCase")
    assert stored(s)["datasetByUseCase"] == set(), f"use case {s['uc']}: dataset {dataset} was not removed: {stored(s)}"


def test_partner_and_supporting_organizations(setup):
    s, owner, a, b = setup, setup["owner"], setup["partner"], setup["supporter"]
    links.payload(run(owner, "updateUsecaseOrganizationRelationships", s["uc"], s=[], p=[]),
                  "updateUsecaseOrganizationRelationships")

    rel = links.payload(run(owner, "addPartnerOrganizationToUseCase", s["uc"], x=a), "addPartnerOrganizationToUseCase")
    assert (rel["relationshipType"], rel["organization"]["id"]) == ("PARTNER", a), f"partner {a} answered {rel}"
    now = stored(s)
    assert (now["partners"], now["supporters"]) == ({a}, set()), f"use case {s['uc']}: org {a} added as partner: {now}"

    wrong = run(owner, "removeSupportingOrganizationFromUseCase", s["uc"], x=a)
    assert links.refused(wrong, "removeSupportingOrganizationFromUseCase"), (
        f"removing partner {a} as a supporter of use case {s['uc']} was accepted: {wrong}")
    assert stored(s)["partners"] == {a}, f"use case {s['uc']}: partner {a} lost to a supporter removal: {stored(s)}"

    rel = links.payload(run(owner, "addSupportingOrganizationToUseCase", s["uc"], x=b), "addSupportingOrganizationToUseCase")
    assert (rel["relationshipType"], rel["organization"]["id"]) == ("SUPPORTER", b), f"supporter {b} answered {rel}"
    assert stored(s)["supporters"] == {b}, f"use case {s['uc']}: org {b} was not added as supporter: {stored(s)}"

    links.payload(run(owner, "removePartnerOrganizationFromUseCase", s["uc"], x=a), "removePartnerOrganizationFromUseCase")
    links.payload(run(owner, "removeSupportingOrganizationFromUseCase", s["uc"], x=b),
                  "removeSupportingOrganizationFromUseCase")
    now = stored(s)
    assert (now["partners"], now["supporters"]) == (set(), set()), f"use case {s['uc']}: orgs not removed: {now}"

    links.payload(run(owner, "updateUsecaseOrganizationRelationships", s["uc"], s=[a], p=[b]),
                  "updateUsecaseOrganizationRelationships")
    links.payload(run(owner, "updateUsecaseOrganizationRelationships", s["uc"], s=[b], p=[]),
                  "updateUsecaseOrganizationRelationships")
    now = stored(s)
    assert (now["supporters"], now["partners"]) == ({b}, set()), (
        f"use case {s['uc']}: updateUsecaseOrganizationRelationships(supporters [{b}], partners []) "
        f"should replace both lists: {now}")


@pytest.mark.parametrize("caller", ["outsider", "anonymous"])
def test_caller_without_a_role_cannot_change_or_read_links(setup, anon_graphql_client, caller):
    s, owner = setup, setup["owner"]
    me, other, a, b, dataset = owner.user_id, setup["outsider"].user_id, s["partner"], s["supporter"], s["dataset"]
    links.payload(run(owner, "updateUsecaseContributors", s["uc"], x=[me]), "updateUsecaseContributors")
    links.payload(run(owner, "addDatasetToUseCase", s["uc"], x=dataset), "addDatasetToUseCase")
    links.payload(run(owner, "updateUsecaseOrganizationRelationships", s["uc"], s=[], p=[a]),
                  "updateUsecaseOrganizationRelationships")
    before = stored(s)

    class Anonymous:
        def gql(self, query, variables):
            return gql(anon_graphql_client, query, variables)

    api = s["outsider"] if caller == "outsider" else Anonymous()
    attempts = [("addContributorToUseCase", {"x": other}), ("removeContributorFromUseCase", {"x": me}),
                ("updateUsecaseContributors", {"x": [other]}), ("removeDatasetFromUseCase", {"x": dataset}),
                ("removePartnerOrganizationFromUseCase", {"x": a}), ("addSupportingOrganizationToUseCase", {"x": b}),
                ("updateUsecaseOrganizationRelationships", {"s": [], "p": []})]
    allowed = {}
    for name, extra in attempts:
        body = run(api, name, s["uc"], **extra)
        if not links.refused(body, name):
            allowed[name] = body
    assert not allowed, f"{caller} changed draft use case {s['uc']} through {sorted(allowed)}: {allowed}"
    assert stored(s) == before, f"{caller}'s refused calls changed use case {s['uc']}: {before} -> {stored(s)}"

    seen = api.gql("query($s: String!){ datasetByUseCase(useCaseId:$s){ id } }", {"s": s["uc"]})
    assert not (seen.get("data") or {}).get("datasetByUseCase"), f"{caller} read draft {s['uc']}'s datasets: {seen}"
    seen = api.gql("query($s: String!){ contributorsByUseCase(useCaseId:$s){ id } }", {"s": s["uc"]})
    assert not (seen.get("data") or {}).get("contributorsByUseCase"), (
        f"{caller} read draft {s['uc']}'s contributors: {seen}")
    links.payload(run(owner, "removeDatasetFromUseCase", s["uc"], x=dataset), "removeDatasetFromUseCase")
