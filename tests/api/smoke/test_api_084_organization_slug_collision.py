# tests/api/smoke/test_api_084_organization_slug_collision.py
#
# DataSpaceBackend#336: createOrganization/updateOrganization refuse a name
# whose slug collides with another organization's ("CivicDataLab!" next to
# "civicdatalab"), and a name with no letters or digits (slug would be
# empty), both as a normal GraphQL error message rather than the database's
# own IntegrityError text.
#
# The messages are matched exactly: before the fix the database's own
# "duplicate key ... already exists" text came back, which a looser match
# would accept.

import pytest

from tests.api.publications import gql

pytestmark = [pytest.mark.api, pytest.mark.smoke]

NAME_TAKEN = "An organization with this or a very similar name already exists."
NAME_WITHOUT_LETTERS = "Organization name must contain letters or numbers."

CREATE = """
mutation($input: OrganizationInput!) {
  createOrganization(input: $input) {
    ... on TypeOrganization { id name slug }
    ... on OperationInfo { messages { message } }
  }
}
"""
UPDATE = """
mutation($input: OrganizationInputPartial!) {
  updateOrganization(input: $input) {
    ... on TypeOrganization { id name slug }
    ... on OperationInfo { messages { message } }
  }
}
"""
MEMBERSHIPS = "{ me { organizationMemberships { organization { id name slug } } } }"
# deleteOrganization refuses org admins (DataSpaceBackend compares the role
# object to the string "admin"), so the test can't clean up after itself.
# It reuses these two instead; the refused names are never created.
ANCHOR = "QA slug check anchor"
RENAMER = "QA slug check renamer"


def _messages(body, field):
    """Every message a refusal carries, whether a top-level error or OperationInfo."""
    messages = [e.get("message", "") for e in body.get("errors") or []]
    result = (body.get("data") or {}).get(field) or {}
    return messages + [m["message"] for m in result.get("messages") or []]


def _create(owner, name):
    return gql(owner, CREATE, {"input": {
        "name": name, "description": "test-sync coverage for DataSpaceBackend#336", "organizationTypes": "NGO",
    }})


@pytest.fixture
def owner(graphql_client_for):
    return graphql_client_for(1)


@pytest.fixture
def standing_org(owner):
    """The owner's organization with this name, created the first time only."""
    def get(name):
        memberships = gql(owner, MEMBERSHIPS)["data"]["me"]["organizationMemberships"]
        for m in memberships:
            if m["organization"]["name"] == name:
                return m["organization"]
        body = _create(owner, name)
        org = (body.get("data") or {}).get("createOrganization") or {}
        assert "id" in org, f"createOrganization failed: {body}"
        return org

    return get


def test_name_whose_slug_is_already_taken_is_refused(owner, standing_org):
    anchor = standing_org(ANCHOR)
    # Different case and punctuation, same slug.
    body = _create(owner, anchor["name"].upper() + "!!!")
    assert _messages(body, "createOrganization") == [NAME_TAKEN], body


def test_rename_to_a_taken_slug_is_refused(owner, standing_org):
    anchor, renamer = standing_org(ANCHOR), standing_org(RENAMER)
    body = gql(
        owner, UPDATE, {"input": {"id": str(renamer["id"]), "name": anchor["name"].upper() + "!!!"}},
        org=renamer["slug"],
    )
    assert _messages(body, "updateOrganization") == [NAME_TAKEN], body


def test_name_with_no_letters_or_digits_is_refused(owner):
    body = _create(owner, "!!! --- !!!")
    assert _messages(body, "createOrganization") == [NAME_WITHOUT_LETTERS], body
