# tests/api/smoke/test_api_091_collaborative_contributors_organizations.py
#
# People and organizations linked to a collaborative: addContributorToCollaborative,
# removeContributorFromCollaborative and updateCollaborativeContributors, read back
# through `collaborative` and `contributorsByCollaborative`; partner and supporting
# organizations added and removed one at a time, and
# updateCollaborativeOrganizationRelationships, which replaces every relationship.
#
# Contributors are the test accounts themselves (4 and 3); organizations are
# test_org_4 and test_org_5. A signed-in user with no role in the collaborative's
# organization, or a caller with no account, is refused and nothing changes; nor
# can the outsider list a draft's contributors. Setup in tests/api/collaborative_links.py.

from functools import partial

import pytest

from tests.api import collaborative_links as links
from tests.api.publications import gql

pytestmark = [pytest.mark.api, pytest.mark.smoke]

LINKS = ("contributors { id } partnerOrganizations { id } supportingOrganizations { id } "
         "organizationRelationships { relationshipType organization { id } }")
COLLABORATIVE = "__typename ... on TypeCollaborative { id } ... on OperationInfo { messages { message } }"
RELATIONSHIP = ("__typename ... on TypeCollaborativeOrganizationRelationship { relationshipType organization { id } } "
                "... on OperationInfo { messages { message } }")
ADD_CONTRIBUTOR = ("mutation($c: String!, $u: ID!){ addContributorToCollaborative(collaborativeId: $c, userId: $u)"
                   "{ %s } }" % COLLABORATIVE)
REMOVE_CONTRIBUTOR = ("mutation($c: String!, $u: ID!){ removeContributorFromCollaborative(collaborativeId: $c, "
                      "userId: $u){ %s } }" % COLLABORATIVE)
UPDATE_CONTRIBUTORS = ("mutation($c: String!, $u: [ID!]!){ updateCollaborativeContributors(collaborativeId: $c, "
                       "userIds: $u){ %s } }" % COLLABORATIVE)
ADD_PARTNER = ("mutation($c: String!, $o: ID!){ addPartnerOrganizationToCollaborative(collaborativeId: $c, "
               "organizationId: $o){ %s } }" % RELATIONSHIP)
REMOVE_PARTNER = ("mutation($c: String!, $o: ID!){ removePartnerOrganizationFromCollaborative(collaborativeId: $c, "
                  "organizationId: $o){ %s } }" % RELATIONSHIP)
ADD_SUPPORTER = ("mutation($c: String!, $o: ID!){ addSupportingOrganizationToCollaborative(collaborativeId: $c, "
                 "organizationId: $o){ %s } }" % RELATIONSHIP)
REMOVE_SUPPORTER = ("mutation($c: String!, $o: ID!){ removeSupportingOrganizationFromCollaborative("
                    "collaborativeId: $c, organizationId: $o){ %s } }" % RELATIONSHIP)
UPDATE_ORGANIZATIONS = ("mutation($c: String!, $s: [ID!]!, $p: [ID!]!){ updateCollaborativeOrganizationRelationships("
                        "collaborativeId: $c, supporterOrganizationIds: $s, partnerOrganizationIds: $p){ %s } }"
                        % COLLABORATIVE)
CONTRIBUTORS_BY = "query($c: String!){ contributorsByCollaborative(collaborativeId: $c){ id } }"


@pytest.fixture(scope="module")
def owner():
    return links.account(links.OWNER)


@pytest.fixture(scope="module")
def outsider(owner):
    return links.outsider(owner)


@pytest.fixture(scope="module")
def people(owner, outsider):
    """User ids to add as contributors: the owner's and the outsider's."""
    return links.user_id(owner), links.user_id(outsider)


@pytest.fixture(scope="module")
def organizations(owner):
    """Ids of test_org_4 and test_org_5, to relate."""
    ids = links.orgs(owner)
    return ids["test_org_4"], ids["test_org_5"]


@pytest.fixture
def collaborative(owner):
    with links.collaborative(owner) as collaborative_id:
        yield collaborative_id


def _linked(owner, collaborative_id):
    data = links.read(owner, collaborative_id, LINKS)
    body = owner.gql(CONTRIBUTORS_BY, {"c": collaborative_id})
    assert not body.get("errors"), f"contributorsByCollaborative({collaborative_id}) failed: {body['errors']}"
    return {
        "contributors": links.ids(data["contributors"]),
        "contributorsByCollaborative": links.ids(body["data"]["contributorsByCollaborative"]),
        "partners": links.ids(data["partnerOrganizations"]),
        "supporters": links.ids(data["supportingOrganizations"]),
        "relationships": sorted((r["relationshipType"], r["organization"]["id"])
                                for r in data["organizationRelationships"]),
    }


def _contributors(user_ids):
    return {"contributors": sorted(user_ids), "contributorsByCollaborative": sorted(user_ids)}


def _organizations(partners=(), supporters=()):
    return {"partners": sorted(partners), "supporters": sorted(supporters),
            "relationships": sorted([("PARTNER", o) for o in partners] + [("SUPPORTER", o) for o in supporters])}


NONE = {**_contributors([]), **_organizations()}


def test_api_091_contributor_is_added_and_removed(owner, people, collaborative):
    _, user = people
    links.changed(owner, ADD_CONTRIBUTOR, {"c": collaborative, "u": user})
    linked = _linked(owner, collaborative)
    assert linked == {**NONE, **_contributors([user])}, (
        f"user {user} added as a contributor to collaborative {collaborative} does not read back: {linked}")

    links.changed(owner, REMOVE_CONTRIBUTOR, {"c": collaborative, "u": user})
    linked = _linked(owner, collaborative)
    assert linked == NONE, f"user {user} removed from collaborative {collaborative} is still listed: {linked}"


def test_api_091_update_contributors_replaces_the_list(owner, people, collaborative):
    first, second = people
    links.changed(owner, UPDATE_CONTRIBUTORS, {"c": collaborative, "u": [first, second]})
    linked = _linked(owner, collaborative)
    assert linked == {**NONE, **_contributors([first, second])}, (
        f"collaborative {collaborative} should list contributors {first} and {second}: {linked}")

    links.changed(owner, UPDATE_CONTRIBUTORS, {"c": collaborative, "u": [second]})
    linked = _linked(owner, collaborative)
    assert linked == {**NONE, **_contributors([second])}, (
        f"updating collaborative {collaborative} to contributor {second} alone did not drop {first}: {linked}")


@pytest.mark.parametrize("role,add,remove", [
    ("PARTNER", ADD_PARTNER, REMOVE_PARTNER),
    ("SUPPORTER", ADD_SUPPORTER, REMOVE_SUPPORTER),
], ids=["partner", "supporter"])
def test_api_091_organization_is_added_and_removed(owner, organizations, collaborative, role, add, remove):
    _, organization = organizations
    added = links.changed(owner, add, {"c": collaborative, "o": organization})
    assert (added.get("relationshipType"), added.get("organization", {}).get("id")) == (role, organization), (
        f"adding organization {organization} as {role} to collaborative {collaborative} answered {added}")
    linked = _linked(owner, collaborative)
    expected = _organizations(**{"partners" if role == "PARTNER" else "supporters": [organization]})
    assert linked == {**NONE, **expected}, (
        f"organization {organization} added as {role} to collaborative {collaborative} does not read back: {linked}")

    links.changed(owner, remove, {"c": collaborative, "o": organization})
    linked = _linked(owner, collaborative)
    assert linked == NONE, f"{role} {organization} removed from collaborative {collaborative} is still related: {linked}"


def test_api_091_update_organizations_replaces_every_relationship(owner, organizations, collaborative):
    org_4, org_5 = organizations
    links.changed(owner, ADD_PARTNER, {"c": collaborative, "o": org_4})

    links.changed(owner, UPDATE_ORGANIZATIONS, {"c": collaborative, "s": [org_5], "p": []})
    linked = _linked(owner, collaborative)
    assert linked == {**NONE, **_organizations(supporters=[org_5])}, (
        f"collaborative {collaborative} should have supporter {org_5} only; "
        f"partner {org_4}, left out of the update, should be gone: {linked}")

    links.changed(owner, UPDATE_ORGANIZATIONS, {"c": collaborative, "s": [org_4], "p": [org_5]})
    linked = _linked(owner, collaborative)
    assert linked == {**NONE, **_organizations(partners=[org_5], supporters=[org_4])}, (
        f"collaborative {collaborative} should have supporter {org_4} and partner {org_5}: {linked}")


@pytest.fixture(scope="module")
def seeded(owner, people, organizations):
    """A collaborative with the owner as contributor, test_org_4 as partner and test_org_5 as supporter."""
    org_4, org_5 = organizations
    with links.collaborative(owner) as collaborative_id:
        links.changed(owner, ADD_CONTRIBUTOR, {"c": collaborative_id, "u": people[0]})
        links.changed(owner, ADD_PARTNER, {"c": collaborative_id, "o": org_4})
        links.changed(owner, ADD_SUPPORTER, {"c": collaborative_id, "o": org_5})
        yield collaborative_id, _linked(owner, collaborative_id)


# Each attempt would visibly change the seeded links if it got through.
# (people, organizations) -> variables
ATTEMPTS = {
    "add-contributor": (ADD_CONTRIBUTOR, lambda p, o: {"u": p[1]}),
    "remove-contributor": (REMOVE_CONTRIBUTOR, lambda p, o: {"u": p[0]}),
    "update-contributors": (UPDATE_CONTRIBUTORS, lambda p, o: {"u": [p[1]]}),
    "add-partner": (ADD_PARTNER, lambda p, o: {"o": o[1]}),
    "remove-partner": (REMOVE_PARTNER, lambda p, o: {"o": o[0]}),
    "add-supporter": (ADD_SUPPORTER, lambda p, o: {"o": o[0]}),
    "remove-supporter": (REMOVE_SUPPORTER, lambda p, o: {"o": o[1]}),
    "update-organizations": (UPDATE_ORGANIZATIONS, lambda p, o: {"s": [], "p": []}),
}


@pytest.mark.parametrize("caller,attempt", [("outsider", a) for a in ATTEMPTS] + [("anonymous", "add-contributor")])
def test_api_091_caller_without_rights_cannot_change_links(
        owner, outsider, anon_graphql_client, people, organizations, seeded, caller, attempt):
    collaborative_id, before = seeded
    send = outsider.gql if caller == "outsider" else partial(gql, anon_graphql_client)
    query, variables = ATTEMPTS[attempt]
    body = send(query, {"c": collaborative_id, **variables(people, organizations)})
    links.assert_refused(body, f"{attempt} on collaborative {collaborative_id} by the {caller}")
    after = _linked(owner, collaborative_id)
    assert after == before, f"the {caller}'s refused {attempt} changed collaborative {collaborative_id}: {before} -> {after}"


def test_api_091_outsider_cannot_list_a_draft_collaboratives_contributors(outsider, seeded):
    collaborative_id, before = seeded
    assert before["contributorsByCollaborative"], f"seeded collaborative {collaborative_id} has no contributor to hide"
    body = outsider.gql(CONTRIBUTORS_BY, {"c": collaborative_id})
    # A draft the caller may not see answers like a missing id.
    messages = [e.get("message") for e in body.get("errors") or []]
    assert messages == [f"Collaborative with ID {collaborative_id} does not exist."] and body.get("data") is None, (
        f"an outsider listed the contributors of draft collaborative {collaborative_id}: {body}")
